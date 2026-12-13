#include "ChapelShrine.h"
#include "TownEnergyMotion.h"
#include "TownEnergy.h"
#include "VillageDefenseSection.h"
#include "VillageRoadLamp.h"
#include "SmithYardLamp.h"
#include "TemperateHillsWorld.h"
#include "../Building/BronzeTorch.h"
#include "../Building/ColdSteelCampfire.h"
#include "Components/BillboardComponent.h"
#include "Components/MaterialBillboardComponent.h"
#include "Engine/Level.h"
#include "UObject/UObjectIterator.h"
#include "Components/LocalLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"
#include "Engine/StreamableManager.h"

namespace CoreArt
{
    static FSoftObjectPath Asset(const TCHAR* Name)
    {
        return FSoftObjectPath(FString::Printf(TEXT("/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4/%s.%s"),Name,Name));
    }
    const FSoftObjectPath Stone=Asset(TEXT("SM_TE_Plinth")),Crystal=Asset(TEXT("SM_TE_Crystal")),
        Harness=Asset(TEXT("SM_TE_Harness")),Vein=Asset(TEXT("SM_TE_Veins")),
        Link=Asset(TEXT("SM_TE_Link")),Dust=Asset(TEXT("SM_TE_Dust")),Dead=Asset(TEXT("M_TE_Dark"));
}
void AChapelShrine::AddCorePaths(TArray<FSoftObjectPath>& Paths)
{
    Paths.AddUnique(CoreArt::Stone);Paths.AddUnique(CoreArt::Crystal);
    if(!IsRunningDedicatedServer())
        for(const auto& Path:{CoreArt::Harness,CoreArt::Dust,CoreArt::Vein,CoreArt::Dead,CoreArt::Link})Paths.AddUnique(Path);
}
void AChapelShrine::BindCore()
{
    if(bBound || !IsCore() || IsActorBeingDestroyed())return;
    const bool Visual=GetNetMode()!=NM_DedicatedServer;
    auto* Gem=Cast<UStaticMesh>(CoreArt::Crystal.ResolveObject());
    auto* Base=Cast<UStaticMesh>(CoreArt::Stone.ResolveObject());
    if(!Gem||!Base){UE_LOG(LogTemp,Error,TEXT("TownEnergy: missing core mesh"));return;}
    const FVector Offset(0,0,-102);
    Statue->SetRelativeLocation(Offset);
    Statue->SetStaticMesh(Gem);Statue->SetReceivesDecals(false);
    Statue->SetCanEverAffectNavigation(HasAuthority());
    Statue->SetCastShadow(false);
    // Keep the authoritative collision/nav proxy still. Only the local display bobs.
    Statue->SetRenderInMainPass(false);Statue->SetRenderInDepthPass(false);
    Statue->SetVisibleInRayTracing(false);
    Statue->SetAffectDistanceFieldLighting(false);
    Statue->bAffectDynamicIndirectLighting=false;
    auto Part=[&](const TCHAR* Name,const FSoftObjectPath& Path,bool Solid,float Cull)
    {
        auto* M=NewObject<UStaticMeshComponent>(this,FName(Name));
        M->SetupAttachment(Body);AddInstanceComponent(M);
        M->SetMobility(EComponentMobility::Movable);M->SetRelativeLocation(Offset);
        M->SetCanEverAffectNavigation(Solid && HasAuthority());
        M->SetStaticMesh(Cast<UStaticMesh>(Path.ResolveObject()));
        M->SetCollisionProfileName(Solid?TEXT("BlockAll"):TEXT("NoCollision"));
        M->SetGenerateOverlapEvents(false);M->SetCastShadow(Solid);
        M->SetReceivesDecals(Solid);
        if(!Solid)
        {
            M->SetVisibleInRayTracing(false);
            M->SetAffectDistanceFieldLighting(false);
        }
        if(Cull>0.f)M->SetCullDistance(Cull);
        M->RegisterComponent();
        return M;
    };
    RaidPedestal=Part(TEXT("RockPedestal"),CoreArt::Stone,true,0);
    bBound=true;
    if(Visual)
    {
        auto* Display=Part(TEXT("AmberDisplay"),CoreArt::Crystal,false,0);
        auto* Belt=Part(TEXT("Harness"),CoreArt::Harness,false,14500);
        Veins=Part(TEXT("Fissures"),CoreArt::Vein,false,5200);
        Motes=Part(TEXT("GoldDust"),CoreArt::Dust,false,1650);
        Veins->bAffectDynamicIndirectLighting=false;
        Motes->bAffectDynamicIndirectLighting=false;
        for(auto* Detail:{Belt,Veins.Get(),Motes.Get()})
        {
            Detail->AttachToComponent(Display,FAttachmentTransformRules::SnapToTargetNotIncludingScale);
            Detail->ComponentTags.AddUnique(TEXT("TownEnergy.NoFocus"));
        }
        RaidPedestal->ComponentTags.AddUnique(TEXT("TownEnergy.NoFocus"));
        MotionComp=NewObject<UTownEnergyMotion>(this,TEXT("CrystalSuspension"));
        AddInstanceComponent(MotionComp);
        MotionComp->RegisterComponent();
        MotionComp->Assemble(Display,Cast<UStaticMesh>(CoreArt::Link.ResolveObject()));
        Glow=NewObject<UPointLightComponent>(this,TEXT("CorePenumbra"));
        AddInstanceComponent(Glow);Glow->SetupAttachment(Body);
        Glow->SetRelativeLocation(FVector(0,0,66));
        Glow->SetMobility(EComponentMobility::Movable);Glow->SetCastShadows(false);
        Glow->SetIntensityUnits(ELightUnits::Unitless);
        Glow->SetUseInverseSquaredFalloff(false);Glow->SetLightFalloffExponent(7.f);
        Glow->SetInverseExposureBlend(.76f);Glow->SetVolumetricScatteringIntensity(0.f);
        Glow->SetMaxDrawDistance(3800.f);Glow->SetMaxDistanceFadeRange(850.f);
        // The receiving slab supplies its own caustic. Leave the centre dark
        // enough to see the focused strands and keep the spill local to the ring.
        Glow->SetAttenuationRadius(555.f);Glow->SetSourceRadius(41.f);
        Glow->SetLightColor(FLinearColor(1.f,.537f,.122f));Glow->SetIntensity(2.95f);
        Glow->SetSpecularScale(.16f);Glow->SetVisibility(false);Glow->RegisterComponent();
        GetWorldTimerManager().SetTimer(EffectsTimer,this,&AChapelShrine::CoreEffects,.35f,true);
    }
    OnRep_Power();
}
void AChapelShrine::CoreEffects()
{
    if(!Glow||!Motes)return;
    double D=1.e18;
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
            if(auto* PC=It->Get();PC && PC->IsLocalController() && PC->GetPawn())
                D=FMath::Min(D,FVector::DistSquared(GetActorLocation(),PC->GetPawn()->GetActorLocation()));
    if(MotionComp)MotionComp->SetViewDistanceSquared(D);
    bLocalGlow=!IsDormant() && D<FMath::Square(bLocalGlow?3800.:3200.);
    bDust=!IsDormant() && D<FMath::Square(bDust?1340.:1050.);
    if(Glow->IsVisible()!=bLocalGlow)Glow->SetVisibility(bLocalGlow);
    if(Motes->IsVisible()!=bDust)Motes->SetVisibility(bDust);
}
void AChapelShrine::OnRep_Power()
{
    if(!IsCore() || (!HasActorBegunPlay()&&!IsActorBeginningPlay()))return;
    EnsureCoreConsumers();
    if(!bBound)return;
    const bool bDormant=IsDormant();
    const bool bBlackoutChanged=LastBlackout!=int8(bDormant);
    if(MotionComp)
        MotionComp->SetCondition(Durability,Cast<UMaterialInterface>(CoreArt::Dead.ResolveObject()));
    if(bBlackoutChanged)
    {
        if(Veins)
        {
            Veins->SetVisibility(!bDormant);
            RaidPedestal->SetCustomPrimitiveDataFloat(0,bDormant?1.f:0.f);
            CoreEffects();
        }
        if(GetNetMode()!=NM_DedicatedServer)UpdateGridLights();
        LastBlackout=int8(bDormant);
        RefreshConsumersPower();
    }
}
void AChapelShrine::MaskLights(AActor* A)
{
    if(!IsValid(A)||A==this||A->IsA<APawn>()||A->IsA<AVillageDefenseSection>()||A->IsA<AColdSteelCampfire>()||
        (A->IsA<ABronzeTorch>() && !A->IsA<AVillageRoadLamp>() && !A->IsA<AVillageShopChainLamp>()))return;
    if(A->GetAttachParentActor() && A->GetAttachParentActor()->IsA<APawn>())return;
    const auto* H=Cast<ATemperateHillsWorld>(GetOwner());
    if(!H || !H->GetVillageSite().bPlaced)return;
    const auto& Site=H->GetVillageSite();
    TInlineComponentArray<ULocalLightComponent*> Lights(A);
    for(auto* Light:Lights)
    {
        const auto P=Light->GetComponentLocation();
        const auto XY=Site.Local(P.X,P.Y).GetAbs();
        if(XY.X>Site.PadHalfX+300.||XY.Y>Site.PadHalfY+300.||FMath::Abs(P.Z-Site.Ground.Z)>3000.)continue;
        if(Light->ComponentHasTag(TEXT("Torch"))||A->ActorHasTag(TEXT("Torch")))continue;
        auto Hide=[this](USceneComponent* Part)
        {
            if(!Part->bHiddenInGame){HiddenFixtures.Add(Part);Part->SetHiddenInGame(true);}
        };
        Hide(Light);
        for(USceneComponent* Child:Light->GetAttachChildren())
            if(Cast<UBillboardComponent>(Child)||Cast<UMaterialBillboardComponent>(Child))Hide(Child);
    }
}
void AChapelShrine::WatchBlackout(AActor* Actor)
{
    if(IsValid(Actor) && !Actor->IsA<APawn>())PendingLighting.Add(Actor);
}
void AChapelShrine::RefreshFixtures()
{
    if(bPendingBlackoutRescan)
    {
        if(const auto* H=Cast<ATemperateHillsWorld>(GetOwner()); H && H->GetVillageSite().bPlaced)
        {
            bPendingBlackoutRescan=false;
            TSet<AActor*> Owners;
            for(TObjectIterator<ULocalLightComponent> It;It;++It)
                if(It->GetWorld()==GetWorld() && It->IsRegistered())Owners.Add(It->GetOwner());
            for(AActor* A:Owners)MaskLights(A);
        }
    }
    for(auto& Ref:PendingLighting)MaskLights(Ref.Get());
    PendingLighting.Reset();
    for(auto It=HiddenFixtures.CreateIterator();It;++It)
    {
        if(auto* Part=It->Get()){if(!Part->bHiddenInGame)Part->SetHiddenInGame(true);}
        else It.RemoveCurrent();
    }
}
void AChapelShrine::RestoreLights()
{
    bPendingBlackoutRescan=false;
    if(SpawnWatch.IsValid()){GetWorld()->RemoveOnActorSpawnedHandler(SpawnWatch);SpawnWatch.Reset();}
    if(StreamWatch.IsValid()){FWorldDelegates::LevelAddedToWorld.Remove(StreamWatch);StreamWatch.Reset();}
    GetWorldTimerManager().ClearTimer(BlackoutTimer);
    for(auto Ref:HiddenFixtures)if(auto* Part=Ref.Get())Part->SetHiddenInGame(false);
    HiddenFixtures.Reset();PendingLighting.Reset();
}
void AChapelShrine::UpdateGridLights()
{
    if(LastBlackout==int8(IsDormant()))return;
    if(!IsDormant()){RestoreLights();return;}
    // Enumerate only light owners once on a transition. No world scan in the timer.
    const auto* H=Cast<ATemperateHillsWorld>(GetOwner());
    if(H && H->GetVillageSite().bPlaced)
    {
        bPendingBlackoutRescan=false;
        TSet<AActor*> Owners;
        for(TObjectIterator<ULocalLightComponent> It;It;++It)
            if(It->GetWorld()==GetWorld() && It->IsRegistered())Owners.Add(It->GetOwner());
        for(AActor* A:Owners)MaskLights(A);
    }
    else bPendingBlackoutRescan=true;
    StreamWatch=FWorldDelegates::LevelAddedToWorld.AddWeakLambda(this,[this](ULevel* Level,UWorld* World)
    {
        if(!Level || World!=GetWorld())return;
        for(AActor* A:Level->Actors)WatchBlackout(A);
    });
    SpawnWatch=GetWorld()->AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateUObject(this,&AChapelShrine::WatchBlackout));
    GetWorldTimerManager().SetTimer(BlackoutTimer,this,&AChapelShrine::RefreshFixtures,.6f,true);
}
