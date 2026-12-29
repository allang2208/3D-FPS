#include "FPSBallisticsComponent.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Skills/MagicOcclusion.h"
#include "FPSWeaponFXComponent.h"
#include "FPSShatterFXSubsystem.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

bool UFPSBallisticsComponent::IsShatterEnemy(AActor* Target,AActor* Shooter)
{
    if(!IsValid(Target)||Target==Shooter||Target->IsActorBeingDestroyed()||!Target->CanBeDamaged()
        ||Target->IsA<AFPSGAMECharacter>()||Target->ActorHasTag(TEXT("Player"))||Target->ActorHasTag(TEXT("Wildlife"))
        ||Target->ActorHasTag(TEXT("Friendly"))||Target->ActorHasTag(TEXT("Companion"))
        ||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))return false;
    const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
    return Combat&&!Combat->IsDead();
}

void UFPSBallisticsComponent::QueueShatter(const FHitResult& Hit,const FColdSteelSkillShot& Shot,const FWeaponDamageResult& Receipt)
{
    UWorld* World=GetWorld();AActor* Shooter=GetOwner();
    if(!World||!Shooter||!Shooter->HasAuthority()||Shot.bRicochet||Shot.ShatterRadiusCM<=0.f
        ||Shot.ShatterDamageScale<=0.f||Receipt.BeforeDefense.Total()<=0.)return;

    const FVector Origin=Hit.ImpactPoint;
    const float Radius=Shot.ShatterRadiusCM;
    AActor* Original=Hit.GetActor();
    FFPSAttackQuery Query(SCENE_QUERY_STAT(ShatterBulletTargets),false,Shooter);
    if(Original)Query.AddIgnoredActor(Original);
    TArray<FOverlapResult> Overlaps;
    FCollisionObjectQueryParams Objects(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    World->OverlapMultiByObjectType(Overlaps,Origin,FQuat::Identity,Objects,FCollisionShape::MakeSphere(Radius),Query);

    struct FContact { AActor* Target; FVector Point; };
    TArray<FContact> Candidates;
    TSet<AActor*> Seen;
    // Bodies do not occlude the all-enemy fan-out. World geometry still does.
    FFPSAttackQuery Sight(SCENE_QUERY_STAT(ShatterBulletSight),true,Shooter);
    if(Original)Sight.AddIgnoredActor(Original);
    for(const auto& Overlap:Overlaps)
    {
        AActor* Target=Overlap.GetActor();
        if(!Target||Target==Original||Seen.Contains(Target))continue;
        Seen.Add(Target);
        if(Cast<APawn>(Target)||Target->FindComponentByClass<UMonsterCombatComponent>())Sight.AddIgnoredActor(Target);
        if(IsShatterEnemy(Target,Shooter)&&FVector::DistSquared(Origin,Target->GetActorLocation())<=FMath::Square(Radius))
            Candidates.Add({Target,Target->GetActorLocation()});
    }
    for(int32 Index=Candidates.Num()-1;Index>=0;--Index)
    {
        auto& Candidate=Candidates[Index];
        MagicOcclusion::FBodySamples Samples;
        MagicOcclusion::BodySamples(Candidate.Target,Origin,Samples);
        bool bVisible=false;
        for(const FVector& Sample:Samples)
        {
            const double D2=FVector::DistSquared(Origin,Sample);
            if(D2<.01||D2>FMath::Square(Radius))continue;
            FHitResult Cover;
            if(RangedAttackQuery::LineTraceSingle(World,Shooter,Cover,Origin,Sample,ECC_Visibility,Sight))continue;
            Candidate.Point=Sample;
            bVisible=true;
            break;
        }
        if(!bVisible)Candidates.RemoveAtSwap(Index,1,EAllowShrinking::No);
    }
    if(Candidates.IsEmpty())return;
    if(!Receipt.bKilled)
    {
        const FContact Selected=Candidates[FMath::RandHelper(Candidates.Num())];
        Candidates.Reset();Candidates.Add(Selected);
    }

    // Preserve the original critical/weakpoint result and typed damage BEFORE
    // its victim's armor/remaining HP. New targets resolve their own defense once.
    FColdSteelSkillShot ChildShot=Shot;
    ChildShot.DamagePanel=Receipt.BeforeDefense.Scaled(Shot.ShatterDamageScale);
    ChildShot.ShatterRadiusCM=0.f;
    ChildShot.bRicochet=true;
    // A shatter affix spawns its own family. It cannot continue the RoseLine chain.
    ChildShot.bRoseLine=false;
    ChildShot.RoseLinePoisonStacks=0;
    ChildShot.bInheritedCritical=Receipt.bCritical;
    ChildShot.BulletSource=this;
    if(!ChildShot.BulletFX.IsValid())ChildShot.BulletFX=Shooter->FindComponentByClass<UFPSWeaponFXComponent>();
    const float Speed=Shot.BulletSpeedCM>0.f?Shot.BulletSpeedCM:50000.f;
    PendingShatterRounds.Reserve(PendingShatterRounds.Num()+Candidates.Num());
    const int32 FirstChild=PendingShatterRounds.Num();
    for(const auto& Candidate:Candidates)
    {
        const FVector Direction=(Candidate.Point-Origin).GetSafeNormal();
        if(Direction.IsNearlyZero())continue;
        FFPSFlyingRound Child;
        Child.Id=NextRoundId++;
        Child.Position=Origin;Child.LaunchOrigin=Origin;Child.Direction=Direction;
        Child.Speed=Speed;Child.Remaining=Radius;
        Child.Damage=ChildShot.DamagePanel.Total();
        // EffectiveRangeCM=0 means no second falloff over this short bounce.
        Child.Timestamp=World->GetTimeSeconds();Child.Training=ChildShot;
        Child.RicochetTarget=Candidate.Target;
        Child.bShatterFromKill=Receipt.bKilled;
        Child.bShowTracer=true;
        if(Original)Child.HitActors.Add(Original);
        // Piercing and poison-affix procs default to zero; captured ammo effects
        // and ordinary weapon damage/training still follow the shared hit path.
        PendingShatterRounds.Add(MoveTemp(Child));
    }
    if(PendingShatterRounds.Num()>FirstChild && World->GetNetMode()!=NM_DedicatedServer)
        if(auto* FX=World->GetSubsystem<UFPSShatterFXSubsystem>())
            FX->Burst(Origin,Hit.ImpactNormal,Receipt.bKilled?EShatterBurst::Kill:EShatterBurst::Hit);
    SetComponentTickEnabled(true);
}

void AFPSGAMECharacter::MulticastShatterSegments_Implementation(const TArray<FVector_NetQuantize10>& Endpoints,
    uint32 LethalOrigins,uint32 Contacts)
{
    if(GetNetMode()!=NM_Client||!GetWorld())return;
    auto* FX=GetWorld()->GetSubsystem<UFPSShatterFXSubsystem>();
    if(!FX)return;
    TSet<FVector> Origins;
    for(int32 I=0;I<32 && I*2+1<Endpoints.Num();++I)
    {
        const FVector Start=Endpoints[2*I],End=Endpoints[2*I+1];
        const FVector Normal=(Start-End).GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
        const uint32 Bit=1u<<I;
        if(!Origins.Contains(Start))
        {
            Origins.Add(Start);
            FX->Burst(Start,-Normal,(LethalOrigins&Bit)?EShatterBurst::Kill:EShatterBurst::Hit);
        }
        FX->Trace(this,ShatterTraceSerial++,Start,End,true);
        if(Contacts&Bit)FX->Burst(End,Normal,EShatterBurst::Arrival);
    }
}
