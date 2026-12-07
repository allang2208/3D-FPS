#include "HillsSurvivorGround.h"
#include "HillsNightRaidSubsystem.h"
#include "HillsNightRaidSave.h"
#include "HillsRaidRoster.h"
#include "HillsNavigationSystem.h"
#include "TemperateHillsStreamingPrivate.h"
#include "HillsUnifiedEntry.h"
#include "VillageDefenseSection.h"
#include "HighVillageDefense.h"
#include "ChapelShrine.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/World.h"
#include "NavigationData.h"

namespace HillsSurvivorGround
{
struct FPin
{
    int32 Profile;
    TWeakObjectPtr<AActor> Actor;
};

struct FState
{
    TArray<FPin> Pins;
    const TCHAR* Reason=TEXT("正在准备出生点与神像…");
    double NextProbe=0.;
    TArray<FVector> Confirmed;
};

void Release(TSharedPtr<FState>& State)
{
    if(!State)return;
    for(const FPin& Pin:State->Pins)
        if(AActor* Actor=Pin.Actor.Get())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*Actor);
            Actor->Destroy();
        }
    State.Reset();
}

const TCHAR* WaitingFor(const TSharedPtr<FState>& State)
{
    return State?State->Reason:TEXT("正在准备出生点与神像…");
}

// Only these outdoor surfaces have known geometry before the authored buildings appear.
// A save inside a house or on a raised floor waits for its real streamed level.
bool KnownOutdoor(const FTemperateVillageSite& Site,const FTemperateChapelSite& Chapel,const FVector& Position,double Radius)
{
    const FVector2D P=Site.Local(Position.X,Position.Y);
    if(FMath::Abs(P.X)>Site.PadHalfX+Radius || FMath::Abs(P.Y)>Site.PadHalfY+Radius)return true;
    const FVector2D C=Chapel.Local(FVector2D(Position));
    if(C.X>=FTemperateChapelSite::ShrineX-450. && C.X<=-640. && FMath::Abs(C.Y)+Radius<205.)return true;
    for(const auto& Road:TemperateVillageLayout::Roads)
    {
        const FVector2D A(Road.X,Road.Y),D(Road.DX,Road.DY);
        const FVector2D Closest=A+D*FMath::Clamp(FVector2D::DotProduct(P-A,D)/FMath::Max(1.,D.SizeSquared()),0.,1.);
        if(FVector2D::Distance(P,Closest)+Radius<=Road.HalfWidth)return true;
    }
    return false;
}

bool PinAt(ATemperateHillsWorld& Hills,FState& State,const FVector& Where,int32 Profile)
{
    for(const auto& Pin:State.Pins)
        if(AActor* P=Pin.Actor.Get();P && Pin.Profile==Profile && FVector::DistSquared2D(P->GetActorLocation(),Where)<FMath::Square(2400.))
            return true;
    FActorSpawnParameters Params;Params.Owner=&Hills;Params.ObjectFlags|=RF_Transient;Params.OverrideLevel=Hills.GetLevel();
    auto* Pin=Hills.GetWorld()->SpawnActor<AActor>(AActor::StaticClass(),FTransform::Identity,Params);
    if(!Pin)return false;
    auto* Root=NewObject<USceneComponent>(Pin,NAME_None,RF_Transient);
    Pin->SetRootComponent(Root);Pin->AddInstanceComponent(Root);
    Root->SetWorldLocation(Where);Root->RegisterComponent();
    Pin->SetActorHiddenInGame(true);Pin->SetActorEnableCollision(false);
    FNavAgentSelector Agents;Agents.Empty();Agents.Set(Profile);Agents.MarkInitialized();
    UNavigationSystemV1::RegisterNavigationInvoker(*Pin,5200.f,6300.f,Agents);
    State.Pins.Add({Profile,Pin});
    return true;
}
}

bool UHillsNightRaidSubsystem::GetSurvivorNavigationAt(const FVector& Position,FNavAgentProperties& Out) const
{
    const ACharacter* Source=nullptr;
    for(const auto& Raider:Raiders)
        if(const auto* Body=Raider.Character.Get();Body && !Raider.Defeated && Body->GetActorLocation().Equals(Position,1.))
        {Source=Body;break;}
    if(!Source && PendingSave)
        for(const auto& Saved:PendingSave->Raiders)
            if(Saved.Health>0.f && Saved.Transform.GetLocation().Equals(Position,1.))
            {
                const auto Kind=HillsRaidRoster::FromSaveName(Saved.Kind);
                auto* Class=Kind.IsSet()?SavedRaiderClass(Kind.GetValue()):nullptr;
                Source=Class?Class->GetDefaultObject<ACharacter>():nullptr;
                break;
            }
    if(!Source || !Source->GetCharacterMovement())return false;
    Out=Source->GetCharacterMovement()->NavAgentProps;
    if(Out.AgentRadius<=0.f)Out.AgentRadius=Source->GetCapsuleComponent()->GetScaledCapsuleRadius();
    if(Out.AgentHeight<=0.f)Out.AgentHeight=2.f*Source->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    return Out.AgentRadius>0.f && Out.AgentHeight>0.f;
}

bool ATemperateHillsWorld::HasClosedSurvivorPerimeter(const FVector& From) const
{
    if(!Streaming || !Streaming->ForestEastWhole || !IsVillageWallRepaired())return false;
    const auto P=VillageSite.Local(From.X,From.Y),Extent=VillageSite.WallHalfSize();
    if(FMath::Abs(P.X)<=Extent.X+150. && FMath::Abs(P.Y)<=Extent.Y+150.)return false;
    int32 Gates=0,Standing=0;
    for(const auto& Weak:VillageDefenseParts)
    {
        const auto* Wall=Weak.Get();
        if(!IsValid(Wall))return false;
        if(Wall->IsA<AVillageDefenseGate>() || Wall->IsA<AHighVillageGate>())
        {
            if(!Wall->BlocksPassage() || Wall->GetHealth()<=0.f)return false;
            ++Gates;
        }
        else if(!Wall->IsGateCovered())
        {
            if(Wall->GetHealth()<=0.f)return false;
            ++Standing;
        }
    }
    return Gates==2 && Standing>0;
}

bool ATemperateHillsWorld::HasReleasedSurvivorEntry() const
{
    return Streaming && Streaming->ForestEntryReported && !Streaming->Stopping && !Streaming->Failed &&
        !GetWorld()->bIsTearingDown;
}

bool ATemperateHillsWorld::PrepareDaylightSurvivorGround(const TArray<FVector>& Positions)
{
    using namespace HillsSurvivorGround;
    if(!HasAuthority() || !Streaming || !Streaming->UnifiedForestEntry || !HillsUnifiedEntry::IsEnabled(this) ||
        Streaming->Failed || Streaming->Stopping || !Streaming->ForestGroundBuilt || !WorldId.IsValid() ||
        !ChapelSite.bPlaced || Positions.IsEmpty())return false;
    if(!Streaming->SurvivorGround)Streaming->SurvivorGround=MakeShared<FState>();
    auto& S=*Streaming->SurvivorGround;
    if(S.Confirmed==Positions && IsValid(ChapelShrine) && Streaming->SurvivorDefenseReady &&
        Streaming->ForestEastWhole && Streaming->ForestEastGeneration==VillageDefenseGeneration &&
        Streaming->ForestEastRepaired==IsVillageWallRepaired() && Streaming->ForestEastHigh==HasVillageHighWall())return true;
    const double Now=FPlatformTime::Seconds();
    if(Now<S.NextProbe)return false;
    S.NextProbe=Now+.2;
    S.Reason=TEXT("正在恢复神像与已保存的村庄防线…");
    if(!PrepareDaylightSurvivorDefenses() || !IsValid(ChapelShrine))return false;
    const auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    if(!Nav || !Raid)return false;
    const FVector Target=ChapelShrine->GetActorLocation();
    const auto* Village=Streaming->VillageLevel.Get();
    FCollisionResponseParams Responses;Responses.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(HillsSavedSurvivorSupport),false,ChapelShrine.Get());
    for(const FVector& P:Positions)
    {
        FNavAgentProperties Agent;
        S.Reason=TEXT("正在准备存档幸存敌人的资源…");
        if(P.ContainsNaN() || !Raid->GetSurvivorNavigationAt(P,Agent))return false;
        S.Reason=TEXT("正在接入幸存敌人原位置的建筑碰撞…");
        if((!Village || !Village->IsLevelVisible() || !Streaming->ForestBuildingsBound) &&
            !KnownOutdoor(VillageSite,ChapelSite,P,Agent.AgentRadius))
        {
            Streaming->SurvivorRequiresVillageLevel=true;
            return false;
        }
        FHitResult Ground;
        S.Reason=TEXT("正在等待幸存敌人原位置的地面…");
        if(!GetWorld()->LineTraceSingleByChannel(Ground,P+FVector(0,0,20.),P-FVector(0,0,Agent.AgentHeight+100.),ECC_Visibility,Query,Responses) ||
            Ground.ImpactNormal.Z<.5 || !Ground.GetComponent() || !Ground.GetComponent()->IsPhysicsStateCreated())return false;
        S.Reason=TEXT("正在准备幸存敌人的行动路线…");
        int32 Profile=Nav->GetSupportedAgentIndex(Agent);
        if(Profile==INDEX_NONE)
            if(const auto* Existing=Nav->GetNavDataForProps(Agent,Ground.ImpactPoint))
                if(Existing->GetConfig().AgentRadius+KINDA_SMALL_NUMBER>=Agent.AgentRadius &&
                    Existing->GetConfig().AgentHeight+KINDA_SMALL_NUMBER>=Agent.AgentHeight)
                    Profile=Nav->GetSupportedAgentIndex(Existing);
        if(Profile==INDEX_NONE)return false;
        if(auto* HillsNav=Cast<UHillsNavigationSystem>(Nav))HillsNav->PrepareRaidRoute(Agent);
        // Invoker-only navigation needs demand at the original saved location before a pawn exists.
        // Connect the local tiles toward the actual village, for this species only.
        const double Distance=FVector::Dist2D(Ground.ImpactPoint,Target);
        if(Distance>SizeMeters*100.*1.5)return false;
        const int32 Steps=FMath::Max(1,FMath::CeilToInt(Distance/6500.));
        for(int32 I=0;I<=Steps;++I)
        {
            FVector At=FMath::Lerp(Ground.ImpactPoint,Target,double(I)/Steps);
            if(I>0 && I<Steps)At.Z=Height(At.X,At.Y);
            if(!PinAt(*this,S,At,Profile))return false;
        }
        FNavLocation Local;
        const auto* Data=Nav->GetNavDataForProps(Agent,Ground.ImpactPoint);
        if(!Data || Data->GetConfig().AgentRadius+KINDA_SMALL_NUMBER<Agent.AgentRadius ||
            Data->GetConfig().AgentHeight+KINDA_SMALL_NUMBER<Agent.AgentHeight ||
            !Nav->ProjectPointToNavigation(Ground.ImpactPoint,Local,FVector(Agent.AgentRadius,Agent.AgentRadius,80.),Data) ||
            FMath::Abs(Local.Location.Z-Ground.ImpactPoint.Z)>80.)return false;
    }
    S.Confirmed=Positions;S.Reason=TEXT("正在原位恢复幸存敌人并确认行动路线…");
    UE_LOG(LogTemp,Display,TEXT("HILLS_RAID survivor_ground_ready count=%d nav_invokers=%d world=%s"),
        Positions.Num(),S.Pins.Num(),*WorldId.ToString());
    return true;
}
