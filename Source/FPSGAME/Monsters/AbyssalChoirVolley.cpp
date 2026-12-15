#include "AbyssalChoirMatriarch.h"

#include "MonsterAIController.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace ChoirVolley
{
    constexpr TCHAR Shard[] = TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Volley/SM_Choir_ShardFlight.SM_Choir_ShardFlight");
    constexpr TCHAR FlightSurface[] = TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Volley/MI_Choir_ShardFlight.MI_Choir_ShardFlight");
    constexpr TCHAR Rip[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact.S_OreSpider_CrystalImpact");
    constexpr TCHAR Attenuation[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");
    constexpr float LockTime=30.f/60.f;
    constexpr float ReleaseTime=37.f/60.f;
    constexpr float FlightTime=30.f/60.f;
    constexpr float Duration=94.f/60.f;
    constexpr float Radius=1500.f;
    constexpr float BelowCentre=95.f;
    constexpr float HeightLimit=185.f;
    constexpr float HalfAngle=60.f;
    constexpr float InitialRadius=225.f;
    constexpr int32 BleedStacks=5;
    constexpr int32 Lanes=40;
    constexpr int32 ShardsPerLane=3;
    constexpr int32 Count=Lanes*ShardsPerLane;

    float Front(float Progress)
    {
        return FMath::Lerp(InitialRadius,Radius,FMath::Clamp(Progress,0.f,1.f));
    }

    FVector LaneAxis(int32 Lane,float Yaw,float Offset=0.f)
    {
        const float Angle=Yaw-HalfAngle+(Lane+.5f+Offset)*(2.f*HalfAngle/Lanes);
        return FRotator(0,Angle,0).Vector();
    }
}

bool AAbyssalChoirMatriarch::CanVolley(APawn* Victim) const
{
    using namespace ChoirVolley;
    // ChooseAttack has already reserved the currently available melee band.
    return Now()>=NextVolley && Clips.FindRef(TEXT("WingVolley_V3")) &&
        InRangedArc(Victim,Radius,FMath::Cos(FMath::DegreesToRadians(HalfAngle)),BelowCentre,HeightLimit);
}

void AAbyssalChoirMatriarch::BeginVolley(APawn* Victim)
{
    AttackTarget=Victim;
    LastVolleyAge=0.f;
    VolleyContacts.Reset();
    Enter(EChoirAction::WingVolley,ChoirVolley::Duration);
    NextVolley=Clock.Start+VolleyCooldown;
    NextAttack=Clock.Start+Clock.Duration+AttackInterval;
}

void AAbyssalChoirMatriarch::AdvanceVolley(float Age,float Delta)
{
    using namespace ChoirVolley;
    const auto* AI=Cast<AMonsterAIController>(GetController());
    APawn* Focus=AttackTarget.Get();
    if (!AI || !AI->bDecisionEnabled || (!Clock.bAimLocked && !MonsterTargeting::IsLivingOpponent(Focus)))
    {
        Enter(EChoirAction::Free);
        return;
    }
    if (Age<LockTime)
    {
        if (MonsterSpellAim::ClearSegment(this,Focus,GetPawnViewLocation(),Focus->GetActorLocation()))
            FaceTarget(Focus,Delta);
        return;
    }
    if (!Clock.bAimLocked)
    {
        Clock.AimYaw=GetActorRotation().Yaw;
        Clock.AimOrigin=GetActorLocation()-FVector(0,0,BelowCentre);
        Clock.bAimLocked=true;
        ForceNetUpdate();
    }
    const float Previous=LastVolleyAge;
    LastVolleyAge=Age;
    if (Age>=ReleaseTime && Previous<ReleaseTime+FlightTime)
    {
        // Resolve the dense fan as a travelling sector. Sampling the swept
        // interval preserves a hit across hitches without per-shard damage.
        const float From=Previous<ReleaseTime?0.f:Front((Previous-ReleaseTime)/FlightTime);
        const float To=Front((Age-ReleaseTime)/FlightTime);
        const FVector Origin=Clock.AimOrigin;
        const FVector Forward=FRotator(0,Clock.AimYaw,0).Vector();
        const float MinDot=FMath::Cos(FMath::DegreesToRadians(HalfAngle));
        const uint16 Token=Clock.Serial;
        TArray<APawn*> Targets;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,Radius+220.f,Targets);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ChoirShardCover),true,this);
        for (APawn* Target : Targets) if (IsValid(Target)) Query.AddIgnoredActor(Target);
        for (APawn* Target : Targets)
        {
            if (Clock.Serial!=Token || HardControl()) return;
            if (!MonsterTargeting::IsLivingOpponent(Target)) continue;
            const TWeakObjectPtr<APawn> Key(Target);
            if (VolleyContacts.Contains(Key)) continue;
            const FVector Point=Target->GetActorLocation();
            const FVector Offset=Point-Origin;
            const float Distance=Offset.Size2D();
            if (Distance>Radius || Distance+35.f<From || Distance-35.f>To ||
                FMath::Abs(Offset.Z)>HeightLimit || FVector::DotProduct(Offset.GetSafeNormal2D(),Forward)<MinDot) continue;

            // Consume contact before invoking combat callbacks. Neither successive
            // splinters nor leaving cover mid-frame can reapply a missed attack.
            VolleyContacts.Add(Key);
            FHitResult Block;
            if (RangedAttackQuery::LineTraceSingle(GetWorld(),this,Block,Origin,Point,ECC_Visibility,Query)) continue;
            const FVector Direction=Offset.GetSafeNormal();
            FHitResult Hit(Target,Cast<UPrimitiveComponent>(Target->GetRootComponent()),Point,-Direction);
            Hit.TraceStart=Origin;
            Hit.TraceEnd=Point;
            const float Accepted=UGameplayStatics::ApplyPointDamage(Target,VolleyDamage,Direction,Hit,
                GetController(),this,UEnemyRangedDamage::StaticClass());
            if (Accepted>0.f && MonsterTargeting::IsLivingOpponent(Target))
            {
                if (auto* Effects=UCombatStatusFormula::GetOrAdd(Target))
                    Effects->AddBleedingHit(this,BleedStacks,Hit);
            }
            if (Clock.Serial!=Token) return;
        }
    }
    if (Age>=Clock.Duration) Enter(EChoirAction::Free);
}

void AAbyssalChoirMatriarch::GatherVolleyAssets(TArray<FSoftObjectPath>& Out)
{
    Out.AddUnique(FSoftObjectPath(ChoirVolley::Shard));
    Out.AddUnique(FSoftObjectPath(ChoirVolley::FlightSurface));
    Out.AddUnique(FSoftObjectPath(ChoirVolley::Rip));
    Out.AddUnique(FSoftObjectPath(ChoirVolley::Attenuation));
}

void AAbyssalChoirMatriarch::PrepareVolley()
{
    using namespace ChoirVolley;
    UStaticMesh* Shape=LoadObject<UStaticMesh>(nullptr,Shard);
    if (!Shape) return;
    VolleySound=LoadObject<USoundBase>(nullptr,Rip);
    VolleyAttenuation=LoadObject<USoundAttenuation>(nullptr,Attenuation);
    WingShards=NewObject<UInstancedStaticMeshComponent>(this);
    WingShards->SetupAttachment(GetRootComponent());
    WingShards->SetAbsolute(true,true,true);
    WingShards->SetMobility(EComponentMobility::Movable);
    WingShards->SetStaticMesh(Shape);
    WingShards->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WingShards->SetGenerateOverlapEvents(false);
    WingShards->SetCanEverAffectNavigation(false);
    WingShards->SetCastShadow(false);
    WingShards->SetVisibleInRayTracing(false);
    WingShards->bAffectDistanceFieldLighting=false;
    WingShards->SetReceivesDecals(false);
    WingShards->SetCullDistance(6500.f);
    WingShards->SetVisibility(false);
    WingShards->RegisterComponent();
    // A single exposure-compensated material drives all 120 flying crystals.
    ShardFlightMaterial=WingShards->CreateDynamicMaterialInstance(0,LoadObject<UMaterialInterface>(nullptr,FlightSurface));
    ShardPoses.Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),Count);
    WingShards->AddInstances(ShardPoses,false,false,false);
}

void AAbyssalChoirMatriarch::StopVolley()
{
    if (WingShards) WingShards->SetVisibility(false);
    VolleyContacts.Reset();
    ShardLimits.Reset();
}

void AAbyssalChoirMatriarch::ShowVolley(float Age)
{
    using namespace ChoirVolley;
    if (!WingShards) return;
    const float P=(Age-ReleaseTime)/FlightTime;
    if (Age<.10f || P>=1.f || (P>=0.f && !Clock.bAimLocked))
    {
        WingShards->SetVisibility(false);
        return;
    }
    const FVector Origin=Clock.bAimLocked ? FVector(Clock.AimOrigin) : GetActorLocation()-FVector(0,0,BelowCentre);
    const float Yaw=Clock.bAimLocked ? Clock.AimYaw : GetActorRotation().Yaw;
    if (P>=0.f && ShardLimits.IsEmpty())
    {
        // Once per release, shorten the visible lanes at solid cover.
        TArray<APawn*> Targets;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,Radius+220.f,Targets);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ChoirShardDisplay),true,this);
        for (APawn* Target:Targets) if (IsValid(Target)) Query.AddIgnoredActor(Target);
        ShardLimits.SetNumUninitialized(Lanes);
        for (int32 Lane=0;Lane<Lanes;++Lane)
        {
            FHitResult Hit;
            const FVector End=Origin+LaneAxis(Lane,Yaw)*Radius;
            ShardLimits[Lane]=RangedAttackQuery::LineTraceSingle(GetWorld(),this,Hit,Origin,End,ECC_Visibility,Query)
                ? Hit.Distance : Radius;
        }
        if (VolleySound && P<.25f)
            UGameplayStatics::PlaySoundAtLocation(this,VolleySound,Origin,1.f,1.f,0.f,VolleyAttenuation);
    }
    // One instanced batch, synchronised from the action clock even for late viewers.
    const FVector Elbow[] = {GetMesh()->GetSocketLocation(TEXT("Elbow_L")),GetMesh()->GetSocketLocation(TEXT("Elbow_R"))};
    const FVector Wrist[] = {GetMesh()->GetSocketLocation(TEXT("Wrist_L")),GetMesh()->GetSocketLocation(TEXT("Wrist_R"))};
    const float Fade=1.f-FMath::SmoothStep(.92f,1.f,P);
    if (ShardFlightMaterial)
    {
        const float Flash=FMath::SmoothStep(LockTime,ReleaseTime,Age)*
            (1.f-FMath::SmoothStep(ReleaseTime+.025f,ReleaseTime+.14f,Age));
        const float Charge=FMath::SmoothStep(.1f,LockTime,Age);
        ShardFlightMaterial->SetScalarParameterValue(TEXT("FlightGain"),.72f+.28f*Charge+1.05f*Flash);
    }
    for (int32 I=0;I<Count;++I)
    {
        const int32 Lane=I/ShardsPerLane;
        const int32 Layer=I%ShardsPerLane;
        const int32 Side=Lane<Lanes/2?0:1;
        const float Seed=FMath::Frac(.618034f*(I+1));
        // Keep the cluster on the moving membrane until the downstroke. The
        // heavier splinters straighten first; the burst follows the strike clock.
        const float LaunchBlend=FMath::SmoothStep(ReleaseTime-(6.f-2.f*Seed)/60.f,ReleaseTime,Age);
        const float Skew=(Layer-1)*.30f+(Seed-.5f)*.16f;
        const FVector Axis=LaneAxis(Lane,Yaw,Skew);
        const float T=FMath::Clamp(P,0.f,1.f);
        const float Distance=Front(T)-Layer*(32.f+Seed*31.f)*(1.f-T);
        const float Elevation=(Layer-1)*39.f+(Seed-.5f)*46.f;
        const FVector InFlight=Origin+Axis*Distance+FVector(0,0,Elevation+(1-T)*45.f);
        const FVector Wing=FMath::Lerp(Elbow[Side],Wrist[Side],Seed)
            +FVector(0,0,Elevation*.63f)+Axis*(10.f+Layer*9.f);
        const FVector Pos=FMath::Lerp(Wing,InFlight,LaunchBlend);
        const float Grow=FMath::SmoothStep(.1f+.24f*Seed,LockTime,Age);
        float Size=Grow*Fade*(.60f+.45f*Seed);
        if (P>=0.f && Distance>=ShardLimits[Lane]) Size=0.f;
        const FVector Growth=(Axis+FVector(0,0,.75f+Seed*.55f)).GetSafeNormal();
        const FVector Aim=FMath::Lerp(Growth,Axis-FVector(0,0,.036f),LaunchBlend).GetSafeNormal();
        const float Spin=Seed*2.f*PI+Age*(3.f+Seed*5.f);
        const FQuat Orientation=FRotationMatrix::MakeFromZ(Aim).ToQuat()*FQuat(FVector::UpVector,Spin);
        ShardPoses[I]=FTransform(Orientation,Pos,FVector(.85f,.85f,1.06f+.27f*LaunchBlend)*Size);
    }
    WingShards->BatchUpdateInstancesTransforms(0,ShardPoses,true,true,true);
    WingShards->SetVisibility(true);
}
