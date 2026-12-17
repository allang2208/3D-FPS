#include "FPSBallisticsComponent.h"
#include "ASH12EclipseComponent.h"
#include "RoseLineFXSubsystem.h"
#include "RoseLineFlight.h"
#include "GameFramework/GameStateBase.h"
#include "FPSWeaponFXComponent.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Combat/RangedAttackQuery.h"
#include "../FPSGAMECharacter.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../Skills/MagicOcclusion.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"

namespace RoseLinePassive
{
constexpr float RadiusCM=RoseLineFlight::RangeCM;
constexpr int32 MaxHops=2;

// Use the shield throw's object set, mount exclusion and body samples. Shuffle
// unique actors, not individual colliders, and stop at the first exposed actor.
static AActor* FindNext(UWorld* World,AFPSGAMECharacter* Shooter,const FVector& From,
    const TArray<TWeakObjectPtr<AActor>>& Visited,FVector& Aim)
{
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Nearby(SCENE_QUERY_STAT(RoseLineNearby),false,Shooter);
    FFPSAttackQuery Sight(SCENE_QUERY_STAT(RoseLineSight),true,Shooter);
    if(const AActor* Mount=UHorseRiderComponent::MountOf(Shooter))Sight.AddIgnoredActor(Mount);
    for(const auto& Actor:Visited)if(Actor.IsValid())Sight.AddIgnoredActor(Actor.Get());
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,From,FQuat::Identity,Objects,
        FCollisionShape::MakeSphere(RadiusCM),Nearby);

    TSet<AActor*> Seen;
    TArray<AActor*,TInlineAllocator<16>> Options;
    for(const auto& Entry:Overlaps)
    {
        AActor* Enemy=Entry.GetActor();
        if(!Enemy || Seen.Contains(Enemy))continue;
        Seen.Add(Enemy);
        if(Visited.Contains(Enemy) || !UFPSBallisticsComponent::IsShatterEnemy(Enemy,Shooter)
            || FVector::DistSquared(From,Enemy->GetActorLocation())>FMath::Square(RadiusCM))continue;
        Options.Add(Enemy);
    }
    while(!Options.IsEmpty())
    {
        const int32 Pick=FMath::RandHelper(Options.Num());
        AActor* Enemy=Options[Pick];
        Options.RemoveAtSwap(Pick,1,EAllowShrinking::No);
        MagicOcclusion::FBodySamples Samples;
        MagicOcclusion::BodySamples(Enemy,From,Samples);
        for(const FVector& Point:Samples)
        {
            const double DistanceSq=FVector::DistSquared(From,Point);
            if(DistanceSq<.01 || DistanceSq>FMath::Square(RadiusCM))continue;
            FHitResult Cover;
            if(RangedAttackQuery::LineTraceSingle(World,Shooter,Cover,From,Point,ECC_Visibility,Sight)
                && Cover.GetActor()!=Enemy)continue;
            Aim=Point;
            return Enemy;
        }
    }
    return nullptr;
}
}

int32 UASH12EclipseComponent::ClaimRoseLineRounds(const FColdSteelSkillShot& Shot,bool bKilled)
{
    if(!GetOwner() || !GetOwner()->HasAuthority() || !Shot.bRoseLine || !Shot.FireSequence
        || Shot.ItemInstance.IsEmpty() || !GetWorld())return 0;

    // The launch sequence is per pawn. Keep it through weapon swaps and longer than
    // the server's 60-second launch acceptance window. No per-frame cleanup.
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now>=RoseLinePruneAt)
    {
        for(auto It=RoseLineClaims.CreateIterator();It;++It)
            if(It.Value().Expires<=Now)It.RemoveCurrent();
        RoseLinePruneAt=Now+5.;
    }
    FRoseLineClaim* Claim=RoseLineClaims.Find(Shot.FireSequence);
    int32 Rounds=0;
    if(!Claim)
    {
        // Continuations cannot start a new budget. A failed roll stays consumed.
        if(Shot.bRicochet || RoseLineClaims.Num()>=2048)return 0;
        Claim=&RoseLineClaims.Add(Shot.FireSequence);
        Claim->Instance=Shot.ItemInstance;
        Claim->Expires=Now+75.;
        if(FMath::FRand()<.5f)Rounds=1;
    }
    if(Claim->Instance!=Shot.ItemInstance)return 0;
    if(bKilled && !Claim->bKillPaid)
    {
        Claim->bKillPaid=true;
        Rounds+=3;
    }
    return Rounds;
}

bool UASH12EclipseComponent::BeginRoseLineChain(const FColdSteelSkillShot& Shot)
{
    // A piercing bullet can score multiple critical hits. Share the same launch
    // identity as the ammo claim, but do not spend another roll on a continuation.
    auto* Claim=RoseLineClaims.Find(Shot.FireSequence);
    if(!Claim || Claim->bChainStarted || Claim->Instance!=Shot.ItemInstance ||
        !GetWorld() || Claim->Expires<=GetWorld()->GetTimeSeconds())return false;
    Claim->bChainStarted=true;
    return true;
}

void UFPSBallisticsComponent::QueueRoseLine(const FHitResult& Hit,const FColdSteelSkillShot& Shot,
    const FWeaponDamageResult& Receipt,const FFPSFlyingRound* Previous)
{
    auto* Shooter=Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World=GetWorld();
    if(!World || !Shooter || !Shooter->HasAuthority() || !Shot.bRoseLine
        || Shot.bRicochet!=(Previous!=nullptr) || Shot.bMelee || Shot.bMeleeStrike)return;
    // HitActors contains one entry per completed leg, even when the victim died.
    // A second leg is a continuation, never another critical-triggered split.
    if(Previous && Previous->HitActors.Num()>=RoseLinePassive::MaxHops)return;
    const FWeaponDamageParts& Panel=Previous?Shot.DamagePanel:Receipt.BeforeDefense;
    if(Panel.Total()<=0.)return;
    if(!Previous)
    {
        auto* Ledger=Shooter->FindComponentByClass<UASH12EclipseComponent>();
        if(!Ledger || !Ledger->BeginRoseLineChain(Shot))return;
    }
    const FVector Origin=Hit.ImpactPoint;
    FFPSFlyingRound Next;
    if(Previous)Next.HitActors=Previous->HitActors;
    Next.HitActors.Add(Hit.GetActor());
    FVector Aim;
    AActor* Target=RoseLinePassive::FindNext(World,Shooter,Origin,Next.HitActors,Aim);
    if(!Target)return;

    Next.Id=NextRoundId++;
    Next.Position=Next.LaunchOrigin=Origin;
    Next.Direction=(Aim-Origin).GetSafeNormal();
    Next.RicochetTarget=Target;
    Next.RoseAimOffset=Aim-Target->GetActorLocation();
    Next.Timestamp=World->GetTimeSeconds();
    Next.Speed=RoseLineFlight::Speed(float((Aim-Origin).Size()));
    Next.Remaining=RoseLinePassive::RadiusCM;
    // Freeze the typed pre-defense panel once, including the original critical.
    // Each recipient resolves its own armor, status and ammo effects once.
    Next.Damage=Panel.Total();
    Next.Training=Shot;
    Next.Training.DamagePanel=Panel;
    Next.Training.bRicochet=true;
    Next.Training.bInheritedCritical=Previous?Shot.bInheritedCritical:Receipt.bCritical;
    Next.Training.ShatterRadiusCM=0.f;
    Next.Training.BulletSource=this;
    Next.Poison=Shot.RoseLinePoisonStacks;
    if(!Next.Training.BulletFX.IsValid())Next.Training.BulletFX=Shooter->FindComponentByClass<UFPSWeaponFXComponent>();
    if(auto* Visual=Shooter->FindComponentByClass<UASH12EclipseComponent>())
        Visual->StartRoseLineTrace(Next.Id,Origin,Aim,Target,Previous!=nullptr);
    PendingShatterRounds.Add(MoveTemp(Next));
    SetComponentTickEnabled(true);
}

void UASH12EclipseComponent::StartRoseLineTrace(int32 Id,const FVector& Start,const FVector& Aim,AActor* Target,bool bSecondHop)
{
    UWorld* World=GetWorld();
    if(!World || !GetOwner() || !GetOwner()->HasAuthority() || !IsValid(Target))return;
    // Independent of the hit roll and target selection. Bits 0-1 select the take,
    // bit 2 marks the quieter second hop. Never repeat adjacent takes per shooter.
    FRandomStream Choice(Id);
    LastRoseSample=LastRoseSample<3 ? (LastRoseSample+Choice.RandRange(1,2))%3 : Choice.RandRange(0,2);
    const uint8 Cue=LastRoseSample | (bSecondHop?4:0);
    const auto* Clock=World->GetGameState();
    const float Stamp=Clock?Clock->GetServerWorldTimeSeconds():World->GetTimeSeconds();
    AActor* Tracked=(Target->GetIsReplicated() || World->GetNetMode()==NM_Standalone)?Target:nullptr;
    MulticastRoseLineStart(Id,Start,Aim,Tracked,Stamp,Cue);
}

void UASH12EclipseComponent::MulticastRoseLineStart_Implementation(int32 Id,FVector_NetQuantize10 Start,
    FVector_NetQuantize10 Aim,AActor* Target,float ServerSeconds,uint8 Cue)
{
    UWorld* World=GetWorld();
    if(!World || GetNetMode()==NM_DedicatedServer)return;
    const auto* Clock=World->GetGameState();
    const float Transit=Clock && GetNetMode()==NM_Client
        ? FMath::Max(0.f,float(Clock->GetServerWorldTimeSeconds()-ServerSeconds)) : 0.f;
    if(auto* FX=World->GetSubsystem<URoseLineFXSubsystem>())
        FX->BeginFlight(this,Id,Start,Aim,Target,Transit,Cue);
}

void UASH12EclipseComponent::FinishRoseLineTrace(int32 Id,const FVector& Start,const FVector& End,const FVector& Normal,bool bTargetHit)
{
    UWorld* World=GetWorld();
    if(!World || !GetOwner() || !GetOwner()->HasAuthority())return;
    const auto* ClockState=World->GetGameState();
    const float Stamp=ClockState?ClockState->GetServerWorldTimeSeconds():World->GetTimeSeconds();
    MulticastRoseLineTrace(Id,Start,End,Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector),bTargetHit,Stamp);
}

void UASH12EclipseComponent::MulticastRoseLineTrace_Implementation(int32 Id,FVector_NetQuantize10 Start,FVector_NetQuantize10 End,
    FVector_NetQuantizeNormal Normal,bool bTargetHit,float ServerSeconds)
{
    UWorld* World=GetWorld();
    if(!World || GetNetMode()==NM_DedicatedServer)return;
    const auto* ClockState=World->GetGameState();
    const float Transit=ClockState && GetNetMode()==NM_Client
        ? FMath::Max(0.f,float(ClockState->GetServerWorldTimeSeconds()-ServerSeconds)) : 0.f;
    if(auto* FX=World->GetSubsystem<URoseLineFXSubsystem>())
        FX->Play(this,Id,Start,End,Normal,bTargetHit,Transit);
}
