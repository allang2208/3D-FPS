#include "ChestSerpentElite.h"
#include "../Combat/CombatControlImmunity.h"

#include "FPSCombatHealthComponent.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/MagicOcclusion.h"
#include "../Weapons/Throwables/XM108ExplosionFX.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"

namespace CofferImpact
{
    // V15 frame 48: lower hinge is 160 cm forward; the box feet straddle 180 cm.
    constexpr float ForwardCM=180.f;
    constexpr float MaxFloorDelta=115.f;
    constexpr float WindupSeekTolerance=.135f;
}

bool AChestSerpentElite::FindSlamGround(FVector Forward,FHitResult& Floor) const
{
    UWorld* World=GetWorld();
    if (!World || !GetCharacterMovement()->IsMovingOnGround()) return false;
    const FVector Feet=GetActorLocation()-FVector::UpVector*GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(SerpentSlamFloor),false,this);
    TArray<APawn*> Nearby;
    MonsterTargeting::GatherAreaOpponents(World,Feet,550.f,Nearby);
    for (APawn* Other:Nearby)
    {
        if (!IsValid(Other)) continue;
        Q.AddIgnoredActor(Other);
        if(const APawn* Body=MonsterTargeting::ContactBody(Other)) Q.AddIgnoredActor(Body);
    }
    // Never place a wave on the far side of a barrier erected during the wind-up.
    const FVector Up=FVector::UpVector;
    const FVector Start=Feet+Up*69.;
    FVector Spot=Feet+Forward*CofferImpact::ForwardCM;
    FHitResult Block;
    if (MagicOcclusion::TraceBlocker(World,Start,Spot+Up*69.,Q,Block,this))
        Spot=Feet+Forward*FMath::Max(0.f,Block.Distance-18.f);
    return World->LineTraceSingleByChannel(Floor,Spot+Up*96.,Spot-Up*130.,ECC_Visibility,Q)
        && !Floor.bStartPenetrating && GetCharacterMovement()->IsWalkable(Floor);
}

bool AChestSerpentElite::CanGroundSlam(APawn* Victim) const
{
    if (!HasAuthority() || IsDisguised() || !GroundSlamClip || !IsValid(Victim) || !GetWorld()
        || GetWorld()->GetTimeSeconds()<NextSlamAt || !MonsterTargeting::IsLivingOpponent(Victim)) return false;
    const APawn* Body=MonsterTargeting::ContactBody(Victim);
    if (!IsValid(Body))return false;
    const FVector Delta=Body->GetActorLocation()-GetActorLocation();
    if (Delta.SizeSquared2D()>FMath::Square(305.) || FMath::Abs(Delta.Z)>145. || !HasSerpentSight(Victim))return false;
    FHitResult Floor;
    if (!FindSlamGround(Delta.GetSafeNormal2D(UE_SMALL_NUMBER,GetActorForwardVector()),Floor))return false;
    float R=0.f,H=0.f;
    Body->GetSimpleCollisionCylinder(R,H);
    return FVector::Dist2D(Body->GetActorLocation(),Floor.ImpactPoint)<=SlamRadiusCM+R
        && FMath::Abs(Body->GetActorLocation().Z-H-Floor.ImpactPoint.Z)<=CofferImpact::MaxFloorDelta;
}

void AChestSerpentElite::ExecuteGroundSlam()
{
    if (!HasAuthority() || IsDisguised() || State!=ENurseState::Attack || !GetWorld())return;
    FHitResult Floor;
    if (!FindSlamGround(GetActorForwardVector().GetSafeNormal2D(),Floor))return;
    const FVector Origin=Floor.ImpactPoint;
    const FVector Source=Origin+Floor.ImpactNormal*36.f;
    MulticastSlamImpact(Origin,Floor.ImpactNormal,SlamRadiusCM,CurrentSyncedServerTime(),AttackCue.Serial);

    TArray<APawn*> Opponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,SlamRadiusCM+165.f,Opponents);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(SerpentSlamCover),false,this);
    for (auto* P:Opponents)
    {
        if (!IsValid(P))continue;
        Q.AddIgnoredActor(P);
        if (const APawn* Body=MonsterTargeting::ContactBody(P))Q.AddIgnoredActor(Body);
    }
    TSet<APawn*> Seen;
    for (APawn* P:Opponents)
    {
        if (State!=ENurseState::Attack || ActiveAttackKind!=EChestSerpentAttackKind::GroundSlam)break;
        if (!IsValid(P) || P==this || Seen.Contains(P) || !P->CanBeDamaged() ||
            !MonsterTargeting::IsLivingOpponent(P) || MonsterTargeting::IsDownedArtisan(P))continue;
        Seen.Add(P);
        const APawn* Body=MonsterTargeting::ContactBody(P);
        if (!IsValid(Body))continue;
        const FVector Center=Body->GetActorLocation();
        float R=0.f,H=0.f;
        Body->GetSimpleCollisionCylinder(R,H);
        const FVector Foot=Center-FVector::UpVector*H;
        if (FVector::Dist2D(Origin,Center)>SlamRadiusCM+R ||
            FMath::Abs(Foot.Z-Origin.Z)>CofferImpact::MaxFloorDelta)continue;
        FHitResult Block;
        const FVector Contact=Foot+FVector::UpVector*FMath::Clamp(H*.65f,24.f,75.f);
        if (MagicOcclusion::TraceBlocker(GetWorld(),Source,Contact,Q,Block,this))continue;
        const FVector Direction=(Center-Origin).GetSafeNormal2D(UE_SMALL_NUMBER,GetActorForwardVector());
        const auto* HealthComp=P->FindComponentByClass<UFPSCombatHealthComponent>();
        const float Before=HealthComp ? HealthComp->Health : 0.f;
        const FHitResult Hit(P,Cast<UPrimitiveComponent>(P->GetRootComponent()),Contact,-Direction);
        const float Damage=UGameplayStatics::ApplyPointDamage(P,AttackDamage*SlamDamageMultiplier,Direction,Hit,
            GetController(),this,UEnemyMeleeDamage::StaticClass());
        if (!IsValid(P) || !MonsterTargeting::IsLivingOpponent(P) || MonsterTargeting::IsDownedArtisan(P))continue;
        if (IsValid(HealthComp) ? HealthComp->Health>=Before : Damage<=0.f)continue;
        if(CombatControl::IsImmune(P))continue;
        if (auto* Status=UCombatStatusFormula::GetOrAdd(P))Status->AddStun(1.5f);
        if (auto* Victim=Cast<ACharacter>(P))
            Victim->LaunchCharacter(Direction*635.f+FVector::UpVector*215.f,true,true);
    }
}

void AChestSerpentElite::PlaySlamWindup(float Seconds)
{
    if (GetNetMode()==NM_DedicatedServer || !AttackCue.Serial || !GetWorld())return;
    if (WindupSerial!=AttackCue.Serial)
    {
        WindupSerial=AttackCue.Serial;
        WindupMask=0;
    }
    auto Cue=[&](uint8 Bit,float Time,USoundBase* Sound,float Pitch)
    {
        if (Seconds<Time || (WindupMask&Bit))return;
        WindupMask|=Bit;
        if (Sound && Seconds<Time+CofferImpact::WindupSeekTolerance)
            UGameplayStatics::PlaySoundAtLocation(this,Sound,GetActorLocation()+GetActorForwardVector()*80.f,
                .78f,Pitch,0.f,GetCachedSoundAttenuation(1700.f));
    };
    Cue(1,.22f,SlamSealSound,.93f);
    Cue(2,.615f,SlamSwingSound,.83f);
}

void AChestSerpentElite::MulticastSlamImpact_Implementation(FVector_NetQuantize Origin,FVector_NetQuantizeNormal Normal,
    float Radius,double ServerTime,uint8 Serial)
{
    if (GetNetMode()==NM_DedicatedServer || !GetWorld() ||
        (AttackCue.StartServerTime>ServerTime&&AttackCue.Serial!=Serial)||ServerTime<LastImpactTime ||
        (ServerTime==LastImpactTime && Serial==LastSlamSerial))return;
    LastImpactTime=ServerTime;
    LastSlamSerial=Serial;
    const float Late=FMath::Max(0.f,float(CurrentSyncedServerTime()-ServerTime));
    if (Late>1.55f)return;
    AXM108ExplosionFX::SpawnGroundStrikeLocal(GetWorld(),Origin,Normal,Radius,this,Late,Serial);
    if (Late>.42f)return;
    if (USoundBase* Impact=SlamImpactSound ? SlamImpactSound.Get() : JawSnapSound.Get())
        UGameplayStatics::PlaySoundAtLocation(this,Impact,Origin,1.2f,.89f,Late,GetCachedSoundAttenuation(2600.f));
    if (JawCrunchSound)
        UGameplayStatics::PlaySoundAtLocation(this,JawCrunchSound,Origin,.61f,.78f,Late,GetCachedSoundAttenuation(1750.f));
}
