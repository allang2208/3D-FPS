#include "TemperateHillsWorld.h"
#include "TemperateHillsStreamingPrivate.h"
#include "ForestVillageRegion.h"
#include "HillsEntryTrace.h"
#include "HillsNightRaidSubsystem.h"
#include "LumberMillQuestSubsystem.h"
#include "QuarryQuestSubsystem.h"
#include "IronMineQuestSubsystem.h"
#include "WitchHutOutpostSubsystem.h"
#include "../Production/ProductionHarvestSubsystem.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/Level.h"
#include "Engine/NetConnection.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
using EOutpost=FTemperateHillsStreamingState::EOutpostEntry;
TAutoConsoleVariable<int32> MillEntry(TEXT("fps.Hills.Entry.LumberMill"),1,TEXT("Prepare the repaired mill independently on quick entry."));
TAutoConsoleVariable<int32> CampEntry(TEXT("fps.Hills.Entry.Quarry"),1,TEXT("Prepare quarry camp access independently on quick entry."));
TAutoConsoleVariable<int32> CavernEntry(TEXT("fps.Hills.Entry.CavernReturn"),1,TEXT("Prepare the quarry adit independently on quick return."));
TAutoConsoleVariable<int32> HutEntry(TEXT("fps.Hills.Entry.WitchHut"),1,TEXT("Prepare the occupied hut independently during the researcher's shift."));
TAutoConsoleVariable<int32> IronMineEntry(TEXT("fps.Hills.Entry.IronMine"),1,TEXT("Prepare the repaired iron mine independently on quick entry."));

bool IsQuarry(EOutpost Route)
{
    return Route==EOutpost::QuarryCamp || Route==EOutpost::CavernReturn;
}

FName AnchorTag(EOutpost Route)
{
    switch(Route)
    {
    case EOutpost::LumberMill: return TEXT("LumberMill.R49");
    case EOutpost::QuarryCamp: return TEXT("QuarryCamp.R1");
    case EOutpost::CavernReturn: return TEXT("QuarryCavern.Entrance");
    case EOutpost::WitchHut: return TEXT("WitchHut.R1");
    case EOutpost::IronMine: return TEXT("IronMine.R1");
    default: return NAME_None;
    }
}

// Verify restored, solid authored parts inside the permitted circle. The cave portal
// must also expose an actual Visibility trace target for the existing expedition action.
bool LocalBlockersReady(AActor& Anchor,EOutpost Route,const FVector& Start)
{
    const FName Solid=Route==EOutpost::LumberMill?FName(TEXT("LumberMill.Solid")):
        Route==EOutpost::WitchHut?FName(TEXT("WitchHut.Solid")):
        Route==EOutpost::IronMine?FName(TEXT("IronMine.Solid")):FName(TEXT("QuarryCamp.Solid"));
    const FName Ruin=Route==EOutpost::LumberMill?FName(TEXT("LumberMill.Ruin")):
        Route==EOutpost::WitchHut?FName(TEXT("WitchHut.Wild")):
        Route==EOutpost::IronMine?FName(TEXT("IronMine.Ruin")):FName(TEXT("QuarryCamp.Ruin"));
    bool HasBlocker=false,HasFocus=false;
    for(const auto* Part:TInlineComponentArray<UStaticMeshComponent*>(&Anchor))
    {
        if(!Part || !Part->ComponentHasTag(Solid) || Part->ComponentHasTag(Ruin))continue;
        if(const auto* Instances=Cast<UInstancedStaticMeshComponent>(Part); Instances && !Instances->GetInstanceCount())continue;
        const FBox Box=Part->Bounds.GetBox();
        const FVector Closest=Box.GetClosestPointTo(Start);
        if(FVector::DistSquared2D(Closest,Start)>FMath::Square(4000.))continue;
        if(!Part->IsRegistered() || !Part->GetStaticMesh() || Part->GetStaticMesh()->IsCompiling() ||
            !Part->IsPhysicsStateCreated() || !Part->IsQueryCollisionEnabled() ||
            Part->GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block)return false;
        HasBlocker=true;
        HasFocus|=Part->GetCollisionResponseToChannel(ECC_Visibility)==ECR_Block;
    }
    return HasBlocker && (Route!=EOutpost::CavernReturn || HasFocus);
}
}

TSharedPtr<FStreamableHandle> ATemperateHillsWorld::RequestIndependentOutpostEntry()
{
    auto& S=*Streaming;
    if(!S.RemoteForestDestination || !S.ProgressiveForestEntry)return {};
    if(ForestArrivalOption==TEXT("QuarryCavernReturn"))
        S.OutpostEntry=CavernEntry.GetValueOnGameThread()?EOutpost::CavernReturn:EOutpost::None;
    else if(ForestArrivalOption==TEXT("VisitQuarry"))
        S.OutpostEntry=CampEntry.GetValueOnGameThread()?EOutpost::QuarryCamp:EOutpost::None;
    else if(ForestArrivalOption==TEXT("VisitLumberMill"))
        S.OutpostEntry=MillEntry.GetValueOnGameThread()?EOutpost::LumberMill:EOutpost::None;
    else if(ForestArrivalOption==TEXT("VisitWitchHut"))
        S.OutpostEntry=HutEntry.GetValueOnGameThread()?EOutpost::WitchHut:EOutpost::None;
    else if(ForestArrivalOption==TEXT("VisitIronMine"))
        S.OutpostEntry=IronMineEntry.GetValueOnGameThread()?EOutpost::IronMine:EOutpost::None;
    if(S.OutpostEntry==EOutpost::None)return {};
    // Clients may receive the saved repair state after BeginPlay. Only the authority
    // can rule out an unsecured destination from its loaded world identity here.
    if(HasAuthority() && !IsSecuredForestDestination()){S.OutpostEntry=EOutpost::None;return {};}
    if(HillsEntryTrace::Enabled(this))HillsEntryTrace::Mark(this,TEXT("IndependentOutpostRequested"),AnchorTag(S.OutpostEntry).ToString());
    TArray<FSoftObjectPath> AssetsToLoad;
    if(S.OutpostEntry==EOutpost::LumberMill)
    {
        for(const auto& Tree:Assets->Trees)AssetsToLoad.AddUnique(Tree.ToSoftObjectPath());
        AssetsToLoad.AddUnique(Assets->TrunkCollisionMesh.ToSoftObjectPath());
    }
    else if(IsQuarry(S.OutpostEntry))UQuarryQuestSubsystem::AddRestoredEntryAssets(AssetsToLoad);
    else if(S.OutpostEntry==EOutpost::IronMine)UIronMineQuestSubsystem::AddRestoredEntryAssets(AssetsToLoad);
    else if(auto* Hut=GetWorld()->GetSubsystem<UWitchHutOutpostSubsystem>())Hut->PreloadOccupiedEntryAssets();
    // The hut already owns its character asset request; its late-replicated dialogue
    // target must exist on each client before input can be released there.
    if(AssetsToLoad.IsEmpty())return {};
    HillsEntryTrace::Paths(this,AnchorTag(S.OutpostEntry),AssetsToLoad);
    auto Request=UAssetManager::GetStreamableManager().RequestAsyncLoad(AssetsToLoad,
        FStreamableDelegate(),FStreamableManager::AsyncLoadHighPriority);
    S.OutpostEntryAssets=Request;
    return Request;
}

void ATemperateHillsWorld::PrepareIndependentOutpostEntry()
{
    auto& S=*Streaming;
    const auto Route=S.OutpostEntry;
    if(Route==EOutpost::None || !HasSecuredForestEntryGround())return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now<S.NextOutpostPreparation)return;
    S.NextOutpostPreparation=Now+.25;
    const bool AlreadyPrepared=S.OutpostInteractionPrepared && S.PreparedOutpostAnchor.IsValid();
    if(AlreadyPrepared && Route!=EOutpost::WitchHut)return;
    S.OutpostInteractionPrepared=false;
    if(Route!=EOutpost::WitchHut)
    {
        const auto Handle=S.OutpostEntryAssets.Pin();
        const bool Ready=Handle && !Handle->WasCanceled() && Handle->HasLoadCompleted();
        HillsEntryTrace::State(this,TEXT("OutpostLocalRequestCompleted"),Ready);
        if(!Ready)return;
    }
    else
    {
        // Never spawn a researcher using a transient pre-restore hour.
        const auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
        if(HasAuthority() && Raid && Raid->IsEnabled() && (!Raid->IsSessionReady() ||
            !(Raid->IsQuietForRemoteArrival() || (S.UnifiedForestEntry && Raid->HasDaylightSurvivorWindow() && Raid->HasSafeLocalEntryState()))))return;
        if(!HasAuthority() && RemoteForestAdmission!=EForestRemoteAdmission::SecuredOutpost)return;
    }
    ULevel* Level=nullptr;
    bool bNeedsDynamicLevel=false;
    if(IsQuarry(Route))
    {
        bNeedsDynamicLevel=true;
        Level=S.ForestRegion->GetVisibleQuarryEntryLevel();
    }
    else if(Route==EOutpost::LumberMill && !S.ForestRegion->LumberMillLevel.IsNull())
    {
        bNeedsDynamicLevel=true;
        Level=S.ForestRegion->GetVisibleLumberMillLevel();
    }
    else if(Route==EOutpost::WitchHut && !S.ForestRegion->WitchHutLevel.IsNull())
    {
        bNeedsDynamicLevel=true;
        Level=S.ForestRegion->GetVisibleWitchHutLevel();
    }
    else if(Route==EOutpost::IronMine)
    {
        bNeedsDynamicLevel=true;
        Level=S.ForestRegion->GetVisibleIronMineLevel();
    }
    if(bNeedsDynamicLevel && !Level)return;
    AActor* Anchor=S.PreparedOutpostAnchor.Get();
    if(!Anchor || (Level && Anchor->GetLevel()!=Level))
    {
        const FName Tag=AnchorTag(Route);
        Anchor=nullptr;
        if(Level)
        {
            for(AActor* A:Level->Actors)if(IsValid(A) && A->ActorHasTag(Tag)){Anchor=A;break;}
        }
        else
        {
            for(TActorIterator<AActor> It(GetWorld());It;++It)if(It->ActorHasTag(Tag)){Anchor=*It;break;}
        }
        S.PreparedOutpostAnchor=Anchor;
    }
    const bool Registered=IsValid(Anchor) && Anchor->HasActorBegunPlay() && Anchor->GetRootComponent() &&
        Anchor->GetRootComponent()->IsRegistered();
    HillsEntryTrace::State(this,TEXT("OutpostAnchorRegistered"),Registered);
    if(!Registered)return;
    bool Interaction=false;
    const FVector Start=GetStartLocation();
    if(Route==EOutpost::LumberMill)
    {
        auto* Quest=GetWorld()->GetSubsystem<ULumberMillQuestSubsystem>();
        auto* Harvest=GetWorld()->GetSubsystem<UProductionHarvestSubsystem>();
        Interaction=Quest && Harvest && Quest->PrepareRestoredEntry(*this,*Anchor) && Harvest->PrepareForestMillEntry(*this,Start);
    }
    else if(IsQuarry(Route))
    {
        auto* Quest=GetWorld()->GetSubsystem<UQuarryQuestSubsystem>();
        Interaction=Quest && Quest->PrepareRestoredEntry(*this,*Level,*Anchor,Route==EOutpost::CavernReturn);
        if(Interaction && Route==EOutpost::CavernReturn)
            Interaction=ColdSteelWorldInteraction::IsQuarryCavernEntrance(Anchor) && ColdSteelWorldInteraction::IsQuarryCavernUnlocked(GetWorld());
    }
    else if(Route==EOutpost::IronMine)
    {
        auto* Quest=GetWorld()->GetSubsystem<UIronMineQuestSubsystem>();
        Interaction=Quest && Quest->PrepareRestoredEntry(*this,*Level,*Anchor);
    }
    else if(auto* Hut=GetWorld()->GetSubsystem<UWitchHutOutpostSubsystem>())
        Interaction=Hut->PrepareOccupiedEntry(*this,Anchor);
    HillsEntryTrace::State(this,TEXT("OutpostLocalInteractionPrepared"),Interaction);
    S.OutpostInteractionPrepared=Interaction && (AlreadyPrepared || LocalBlockersReady(*Anchor,Route,Start));
    HillsEntryTrace::State(this,TEXT("OutpostLocalBlockersAndUseReady"),S.OutpostInteractionPrepared);
    if(S.OutpostInteractionPrepared)S.ForestEntryInteraction=Anchor;
}

bool ATemperateHillsWorld::HasOutpostAdmissionGround() const
{
    if(!Streaming || Streaming->OutpostEntry==EOutpost::None)return HasRemoteForestGround();
    return Streaming->OutpostInteractionPrepared && Streaming->PreparedOutpostAnchor.IsValid() && HasSecuredForestEntryGround();
}

bool ATemperateHillsWorld::HasOutpostLevelForPlayer(const APlayerController& Player) const
{
    if(!HasAuthority() || Player.IsLocalController() || !IsForestVillage())return true;
    const ULevel* Level=nullptr;
    if(IsQuarryForestArrival())
    {
        // A late join can occur after the host opened the village. The camp/adit
        // still lives in a different streaming level on that connection.
        if(Streaming && Streaming->ForestRegion.IsValid())
            Level=Streaming->ForestRegion->GetVisibleQuarryEntryLevel();
    }
    else if(ForestArrivalOption==TEXT("VisitIronMine"))
    {
        if(Streaming && Streaming->ForestRegion.IsValid())Level=Streaming->ForestRegion->GetVisibleIronMineLevel();
    }
    else if(ForestArrivalOption==TEXT("VisitLumberMill") && Streaming && Streaming->ForestRegion.IsValid() && !Streaming->ForestRegion->LumberMillLevel.IsNull())
    {
        Level=Streaming->ForestRegion->GetVisibleLumberMillLevel();
    }
    else if(ForestArrivalOption==TEXT("VisitWitchHut") && Streaming && Streaming->ForestRegion.IsValid() && !Streaming->ForestRegion->WitchHutLevel.IsNull())
    {
        Level=Streaming->ForestRegion->GetVisibleWitchHutLevel();
    }
    else
    {
        if(bSurfaceReady || !Streaming || Streaming->OutpostEntry==EOutpost::None ||
            RemoteForestAdmission!=EForestRemoteAdmission::SecuredOutpost)return true;
        if(const auto* Anchor=Streaming->PreparedOutpostAnchor.Get())Level=Anchor->GetLevel();
    }
    if(Level && Level==GetWorld()->PersistentLevel)return true;
    const auto* Connection=Player.GetNetConnection();
    const bool Ready=Level && Connection && Connection->ClientHasInitializedLevel(Level);
    HillsEntryTrace::State(this,TEXT("ConnectionOutpostLevelInitialized"),Ready,&Player);
    return Ready;
}

bool ATemperateHillsWorld::CanHarvestAtForestMillEntry(const FVector& Position) const
{
    return Streaming && !Streaming->Failed && Streaming->OutpostEntry==EOutpost::LumberMill &&
        RemoteForestAdmission==EForestRemoteAdmission::SecuredOutpost && HasOutpostAdmissionGround() &&
        FVector::DistSquared2D(Position,GetStartLocation())<=FMath::Square(4000.);
}
