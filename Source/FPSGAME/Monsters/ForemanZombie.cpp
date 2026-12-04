#include "ForemanZombie.h"
#include "ForemanProceduralWhipComponent.h"
#include "ForemanSkillVFX.h"
#include "ForemanWhipAnimInstance.h"
#include "LanternMinerZombie.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/IceWallCombat.h"
#include "../UI/StatusEffectsComponent.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "NavigationSystem.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

AForemanZombie::AForemanZombie(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    // 230 cm hulking Lord brute wearing oversized brass-ribbed helmet (40x118 -> 38x114 bare skull!)
    GetCapsuleComponent()->InitCapsuleSize(40.f, 118.f);
    BareSkullCapsuleRadius = 38.f;
    BareSkullCapsuleHalfHeight = 114.f;
    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("ForemanZombie"));

    // Original ForemanZombie Lv8 Lord specification
    Level = 8;
    Rank = EMonsterRank::Lord;
    MaxHealth = Health = 1600.f;
    AttackDamage = 104.f; // 2x physical ATK bullwhip lash!
    WalkSpeed = 188.f;
    AnimationWalkSpeed = 188.f;
    AggroRadius = 2600.f;
    LeashRadius = 5200.f;
    AttackRange = WhipEffectiveReachCM / MonsterCombatTuning::AttackDistanceScale;
    MeleeReachGraceCM = WhipReachGraceCM;
    ContactTime = 0.45f;
    ContactEnd = 0.58f;
    SwingSoundTime = 0.40f;
    RecoveryTime = WhipRecoverySeconds;
    CorpseSeconds = 22.f;
    DeathRagdollFraction = 0.36f;
    RagdollImpulseSpeed = 195.f;
    ExperienceReward = 960;
    MeleeKnockbackSpeed = 280.f;
    MeleeKnockbackLift = 70.f;
    GetCharacterMovement()->RotationRate = FRotator(0.f, 340.f, 0.f);
    ArcPathing.ArcStrength = 0.14f;

    // Clear inherited static pickaxe mesh — Foreman wields the continuous 14-bone skeletal bullwhip!
    if (PrimaryWeaponMesh)
    {
        PrimaryWeaponMesh->SetStaticMesh(nullptr);
        PrimaryWeaponMesh->SetVisibility(false);
        PrimaryWeaponMesh->SetHiddenInGame(true);
    }

    static ConstructorHelpers::FObjectFinder<USkeletalMesh> Model(TEXT("/Game/Monsters/ForemanZombie/Meshes/SK_ForemanZombie.SK_ForemanZombie"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> HelmetAsset(TEXT("/Game/Monsters/ForemanZombie/Props/SM_ForemanHelmet.SM_ForemanHelmet"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> BodyMat(TEXT("/Game/Monsters/ForemanZombie/Materials/M_ForemanZombie_Body.M_ForemanZombie_Body"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> HeadMat(TEXT("/Game/Monsters/ForemanZombie/Materials/M_ForemanZombie_Head.M_ForemanZombie_Head"));

    static ConstructorHelpers::FObjectFinder<UAnimSequence> Idle(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Idle.A_ForemanZombie_Idle"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleB(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Idle_B.A_ForemanZombie_Idle_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Walk(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Walk.A_ForemanZombie_Walk"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkB(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Walk_B.A_ForemanZombie_Walk_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Whip(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Whip.A_ForemanZombie_Whip"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> WhipB(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Whip_B.A_ForemanZombie_Whip_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Howl(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Howl.A_ForemanZombie_Howl"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Hit(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Hit.A_ForemanZombie_Hit"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> HitB(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Hit_B.A_ForemanZombie_Hit_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Stagger(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Stagger.A_ForemanZombie_Stagger"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Death(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Death.A_ForemanZombie_Death"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> DeathB(TEXT("/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Death_B.A_ForemanZombie_Death_B"));

    static ConstructorHelpers::FObjectFinder<USoundBase> WalkSfx(TEXT("/Game/Monsters/ForemanZombie/Audio/S_ForemanZombie_Walk.S_ForemanZombie_Walk"));
    static ConstructorHelpers::FObjectFinder<USoundBase> WhipSfx(TEXT("/Game/Monsters/ForemanZombie/Audio/S_ForemanZombie_Whip.S_ForemanZombie_Whip"));
    static ConstructorHelpers::FObjectFinder<USoundBase> HowlSfx(TEXT("/Game/Monsters/ForemanZombie/Audio/S_ForemanZombie_Howl.S_ForemanZombie_Howl"));
    static ConstructorHelpers::FObjectFinder<USoundBase> DeathSfx(TEXT("/Game/Monsters/ForemanZombie/Audio/S_ForemanZombie_Death.S_ForemanZombie_Death"));

    if (Model.Succeeded()) VisualMesh = Model.Object;
    WhipSkeletalAsset = nullptr; // Retired in favor of full-length 760 cm UForemanProceduralWhipComponent (zero unused sync-load!)
    if (HelmetAsset.Succeeded() && MinerHelmet) MinerHelmet->SetStaticMesh(HelmetAsset.Object);
    if (BodyMat.Succeeded()) { ForemanBodyMaterial = BodyMat.Object; MinerBodyMaterial = BodyMat.Object; }
    if (HeadMat.Succeeded()) { ForemanHeadMaterial = HeadMat.Object; MinerHeadMaterial = HeadMat.Object; }
    MinerHandMaterial = nullptr;
    EmergeClip = nullptr; // Foreman spawns directly; his summoned Miner & LanternMiner minions emerge from underground!

    auto ResetAndAdd = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* A, UAnimSequence* B = nullptr)
    {
        Pool.Reset();
        if (A) Pool.Add(A);
        if (B) Pool.Add(B);
    };
    if (Idle.Succeeded()) { IdleClip = Idle.Object; ResetAndAdd(IdleVariants, Idle.Object, IdleB.Object); }
    if (Walk.Succeeded()) { WalkClip = Walk.Object; ResetAndAdd(WalkVariants, Walk.Object, WalkB.Object); }
    if (Whip.Succeeded()) { AttackClip = Whip.Object; ResetAndAdd(WhipVariants, Whip.Object, WhipB.Object); }
    if (Howl.Succeeded()) { HowlClip = Howl.Object; ResetAndAdd(HowlVariants, Howl.Object); }
    if (Hit.Succeeded()) { HitReactionClip = Hit.Object; ResetAndAdd(HitVariants, Hit.Object, HitB.Object); }
    if (Stagger.Succeeded()) { StaggerClip = Stagger.Object; ResetAndAdd(StaggerVariants, Stagger.Object); }
    if (Death.Succeeded()) { DeathClip = Death.Object; ResetAndAdd(DeathVariants, Death.Object, DeathB.Object); }
    AttackVariants.Reset();

    if (WalkSfx.Succeeded()) { StepSoundA = WalkSfx.Object; StepSoundB = WalkSfx.Object; }
    AttackSound = nullptr;
    if (WhipSfx.Succeeded()) { WhipCrackSound = WhipSfx.Object; SwingAttackSound = WhipSfx.Object; }
    if (HowlSfx.Succeeded()) HowlSound = HowlSfx.Object;
    if (DeathSfx.Succeeded()) NurseDeathSound = DeathSfx.Object;

    // Legacy skeletal whip subobject kept inert & hidden (preserves saved Blueprint compatibility)
    WhipMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("WhipMesh"));
    WhipMesh->SetupAttachment(GetMesh(), TEXT("RightHand"));
    WhipMesh->SetSkeletalMesh(nullptr);
    WhipMesh->SetVisibility(false);
    WhipMesh->SetHiddenInGame(true);
    WhipMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WhipMesh->SetComponentTickEnabled(false);
    WhipMesh->SetGenerateOverlapEvents(false);
    WhipMesh->SetCanEverAffectNavigation(false);

    // Full-length 760 cm procedural braided leather bullwhip (64-particle XPBD ground-drag + 96-ring Bishop 0-twist tube!)
    ProceduralWhip = CreateDefaultSubobject<UForemanProceduralWhipComponent>(TEXT("ProceduralWhip"));
    ProceduralWhip->SetupAttachment(GetRootComponent());
    ProceduralWhip->SetAbsolute(true, true, true);

    if (HeadlampLight)
    {
        HeadlampLight->SetRelativeLocation(FVector(21.5f, 0.f, 6.2f));
        HeadlampLight->SetRelativeRotation(FRotator(-10.f, 0.f, 0.f));
    }

    ConfigureEquipmentLights();
    AlignVisual();
    AttachEquipment();
}

void AForemanZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AForemanZombie, ActionCue);
}

void AForemanZombie::AlignVisual()
{
    Super::AlignVisual();
    if (ForemanBodyMaterial) GetMesh()->SetMaterial(0, ForemanBodyMaterial);
    if (ForemanHeadMaterial) GetMesh()->SetMaterial(1, ForemanHeadMaterial);
}

void AForemanZombie::AttachEquipment()
{
    if (!VisualMesh) return;
    const FVector Forward = GetMeshRefForward2D(VisualMesh);
    const FVector Up = FVector::UpVector;

    // 1) Seat oversized brass-ribbed SM_ForemanHelmet squarely over the 230 cm Foreman's bald skull
    FTransform HeadT, CrownT;
    if (MinerHelmet && GetMeshRefBoneTransform(VisualMesh, TEXT("Head"), HeadT))
    {
        const float CrownZ = GetMeshRefBoneTransform(VisualMesh, TEXT("head_end"), CrownT)
            ? float(CrownT.GetLocation().Z)
            : float(HeadT.GetLocation().Z + 21.f);
        const FVector HelmetPos(HeadT.GetLocation().X, HeadT.GetLocation().Y, CrownZ - 14.5f);
        const FQuat HelmetRot = FRotationMatrix::MakeFromXZ(Forward, Up).ToQuat() * FRotator(3.f, 0.f, 0.f).Quaternion();
        FTransform HelmetLocal = FTransform(HelmetRot, HelmetPos + Forward * 0.8f).GetRelativeTransform(HeadT);
        HelmetLocal.SetScale3D(FVector(1.08f));
        MinerHelmet->HeadBone = TEXT("Head");
        MinerHelmet->HeadAttachmentTransform = HelmetLocal;
        if (!MinerHelmet->IsDropped())
        {
            if (MinerHelmet->GetAttachParent() != GetMesh() || MinerHelmet->GetAttachSocketName() != TEXT("Head"))
                MinerHelmet->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("Head"));
            MinerHelmet->SetRelativeTransform(HelmetLocal);
        }
        MinerHelmet->SyncHelmetCollision();
    }

    // 2) Bind full-length 760 cm ProceduralWhip handle via exact ForemanGripR2_20261204 rigid FitShaft contract
    FTransform RHandT, RMidT, RIdxT, RPnkT, SpineT;
    if (ProceduralWhip && !bWhipDropped && GetMeshRefBoneTransform(VisualMesh, TEXT("RightHand"), RHandT))
    {
        FVector PalmPos = RHandT.GetLocation() + FVector(0.f, 0.f, -11.5f);
        FQuat WhipRot = FRotationMatrix::MakeFromXZ(Forward, -Up).ToQuat();
        if (GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandMiddle1"), RMidT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandIndex1"), RIdxT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandPinky1"), RPnkT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("Spine"), SpineT))
        {
            const FVector Hx = (RMidT.GetLocation() - RHandT.GetLocation()).GetSafeNormal();
            const FVector RadRaw = RIdxT.GetLocation() - RPnkT.GetLocation();
            const FVector Hy = (RadRaw - Hx * FVector::DotProduct(RadRaw, Hx)).GetSafeNormal();
            FVector Hz = FVector::CrossProduct(Hx, Hy).GetSafeNormal();
            if (FVector::DotProduct(Hz, SpineT.GetLocation() - RHandT.GetLocation()) < 0.f)
                Hz = -Hz;

            PalmPos = RHandT.GetLocation() + Hx * 13.4f + Hy * 0.3f + Hz * 6.93f;
            const FVector WhipZ = (Hx * 0.48f + Hy * 0.86f + Hz * 0.16f).GetSafeNormal();
            const FVector WhipXRaw = Hx * 0.86f - Hy * 0.50f + Hz * 0.08f;
            const FVector WhipX = (WhipXRaw - WhipZ * FVector::DotProduct(WhipXRaw, WhipZ)).GetSafeNormal(UE_SMALL_NUMBER, Forward);
            WhipRot = FRotationMatrix::MakeFromXZ(WhipX, WhipZ).ToQuat();
        }
        const FTransform LocalWhip = FTransform(WhipRot, PalmPos).GetRelativeTransform(RHandT);
        ProceduralWhip->BindToHand(GetMesh(), TEXT("RightHand"), LocalWhip);
    }
}

void AForemanZombie::ConfigureEquipmentLights()
{
    Super::ConfigureEquipmentLights();
    if (!HeadlampLight) return;
    HeadlampLight->SetIntensity(3.45f);
    HeadlampLight->SetLightColor(FLinearColor(1.0f, 0.80f, 0.46f));
    HeadlampLight->SetAttenuationRadius(880.f);
    HeadlampLight->SetOuterConeAngle(44.f);
}

void AForemanZombie::InitializeWhipPhysicsChain()
{
    if (bWhipPhysicsReady || !ProceduralWhip) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        ProceduralWhip->SetVisibility(false);
        ProceduralWhip->SetComponentTickEnabled(false);
        return;
    }
    bWhipPhysicsReady = true;
    const UCapsuleComponent* Cap = GetCapsuleComponent();
    const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 118.f;
    const float Radius = Cap ? Cap->GetScaledCapsuleRadius() : 40.f;
    const FVector ActorLoc = GetActorLocation();
    ProceduralWhip->AddTickPrerequisiteComponent(GetMesh());
    ProceduralWhip->SetEnvironment(ActorLoc.Z - HalfH, ActorLoc, HalfH, Radius + 6.f);
    ProceduralWhip->ResetDrapeToGround();
    WhipBlendToPhysics = 1.f;
}

void AForemanZombie::BeginPlay()
{
    Super::BeginPlay();
    if (GetWorld())
    {
        const double Now = GetWorld()->GetTimeSeconds();
        NextHowlAt = Now + 5.0;
        NextSummonAt = Now + 8.5; // First underground summon shortly after engagement, then every 45s!
    }
    InitializeWhipPhysicsChain();
    // Late-joiner protection: if joining while Foreman is already dead, drop procedural whip smoothly to ground!
    if (!HasAuthority() && State == ENurseState::Dead)
    {
        DropWhipWithPhysics();
    }
}

void AForemanZombie::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
}

void AForemanZombie::UpdateEquipmentVisuals(float DeltaSeconds)
{
    Super::UpdateEquipmentVisuals(DeltaSeconds);
    UpdateWhipPresentation(DeltaSeconds);
}

void AForemanZombie::UpdateWhipPresentation(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer || !ProceduralWhip || bWhipDropped) return;
    if (!bWhipPhysicsReady) InitializeWhipPhysicsChain();

    const UCapsuleComponent* Cap = GetCapsuleComponent();
    const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 118.f;
    const float Radius = Cap ? Cap->GetScaledCapsuleRadius() : 40.f;
    const FVector ActorLoc = GetActorLocation();
    const float FloorZ = ActorLoc.Z - HalfH;

    ProceduralWhip->SetEnvironment(FloorZ, ActorLoc, HalfH, Radius + 6.f);

    const FVector TargetWorld = !LockedStrikePoint.IsNearlyZero()
        ? LockedStrikePoint
        : (ActorLoc + GetActorForwardVector() * WhipEffectiveReachCM + FVector(0.f, 0.f, 105.f));

    const bool bStriking = (State == ENurseState::Attack && ActiveActionType == EForemanActionType::Whip && State != ENurseState::Dead);
    if (bStriking)
    {
        const float Duration = FMath::Max(0.4f, GetAttackDuration());
        ProceduralWhip->SetStrikeState(true, ActiveAttackTime, Duration, ContactTime, TargetWorld, ActionCue.VariantIndex);
    }
    else
    {
        ProceduralWhip->SetStrikeState(false, 0.f, 1.05f, ContactTime, TargetWorld, 0);
    }
}

void AForemanZombie::DropWhipWithPhysics()
{
    if (bWhipDropped || !ProceduralWhip) return;
    bWhipDropped = true;
    if (GetNetMode() == NM_DedicatedServer)
    {
        ProceduralWhip->SetVisibility(false);
        return;
    }

    FVector LinVel = GetVelocity() * 0.45f;
    FVector AngVel = FVector::ZeroVector;
    if (const auto* Hand = GetMesh()->GetBodyInstance(TEXT("RightHand")); Hand && Hand->IsInstanceSimulatingPhysics())
    {
        LinVel = Hand->GetUnrealWorldVelocityAtPoint(GetMesh()->GetSocketLocation(TEXT("RightHand")));
        AngVel = Hand->GetUnrealWorldAngularVelocityInRadians();
    }
    ProceduralWhip->DropToGround(LinVel, AngVel);
}

void AForemanZombie::ReleaseEquipmentOnDeath()
{
    DropWhipWithPhysics();
}

int32 AForemanZombie::CountLivingSummons()
{
    int32 Alive = 0;
    for (int32 I = SummonedMinions.Num() - 1; I >= 0; --I)
    {
        AActor* A = SummonedMinions[I].Get();
        const auto* N = Cast<ANurseZombie>(A);
        if (!IsValid(A) || (N && N->State == ENurseState::Dead))
            SummonedMinions.RemoveAtSwap(I);
        else
            ++Alive;
    }
    return Alive;
}

bool AForemanZombie::CanWhipTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack || !AttackCooldownReady())
        return false;
    const float TriggerDist = WhipEffectiveReachCM - 12.f;
    if (IceWallCombat::BlockingWall(this, Victim, TriggerDist)) return true;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    return D <= TriggerDist && FMath::Abs(Aim.Z - GetActorLocation().Z) < 220.f && HasMeleeSight(Victim);
}

bool AForemanZombie::CanHowlNow(APawn* Victim) const
{
    if (!IsValid(Victim) || !HowlClip || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack || !AttackCooldownReady())
        return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextHowlAt) return false;
    const float D = FVector::Dist2D(Victim->GetActorLocation(), GetActorLocation());
    return D <= HowlTriggerRangeCM && FMath::Abs(Victim->GetActorLocation().Z - GetActorLocation().Z) < 380.f;
}

bool AForemanZombie::CanSummonNow(APawn* Victim) const
{
    if (!IsValid(Victim) || !HowlClip || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack || !AttackCooldownReady())
        return false;
    if (SummonLanternCount <= 0 && SummonMinerCount <= 0) return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextSummonAt) return false;
    const float D = FVector::Dist2D(Victim->GetActorLocation(), GetActorLocation());
    if (D > SummonTriggerRangeCM || FMath::Abs(Victim->GetActorLocation().Z - GetActorLocation().Z) > 460.f)
        return false;
    // Count living tracked minions without mutating const array
    int32 Alive = 0;
    for (const auto& W : SummonedMinions)
    {
        if (const auto* N = Cast<ANurseZombie>(W.Get()); IsValid(N) && N->State != ENurseState::Dead)
            ++Alive;
    }
    return Alive < MaxAliveSummonedMinions;
}

bool AForemanZombie::CanForemanAttackTarget(APawn* Victim) const
{
    return CanSummonNow(Victim) || CanHowlNow(Victim) || CanWhipTarget(Victim);
}

float AForemanZombie::ForemanStoppingRange() const
{
    if (APawn* TargetPawn = CombatTarget(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
        return 85.f;
    return AttackCooldownReady() ? FMath::Max(120.f, WhipEffectiveReachCM - 55.f) : FMath::Max(120.f, WhipEffectiveReachCM - 180.f);
}

bool AForemanZombie::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim)) return false;

    const bool bWantSummon = CanSummonNow(Victim);
    const bool bWantHowl = !bWantSummon && CanHowlNow(Victim);
    const bool bWantWhip = !bWantSummon && !bWantHowl && CanWhipTarget(Victim);
    if (!bWantSummon && !bWantHowl && !bWantWhip) return false;

    ActiveActionType = bWantSummon ? EForemanActionType::Summon
        : (bWantHowl ? EForemanActionType::Howl : EForemanActionType::Whip);
    bSkillEffectApplied = false;
    bMinerMeleeConsumed = false;
    bSwingSoundPlayed = false;
    ActiveAttackTime = 0.f;

    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    LockedStrikePoint = Aim + FVector(0.f, 0.f, 35.f);

    if (ActiveActionType == EForemanActionType::Summon)
    {
        if (GetWorld()) NextSummonAt = GetWorld()->GetTimeSeconds() + SummonCooldownSeconds;
        RecoveryTime = 0.95f;
        const int32 PoolNum = HowlVariants.Num();
        ActionCue.VariantIndex = PoolNum > 0 ? uint8(FMath::RandRange(0, PoolNum - 1)) : 0;
        AttackClip = (PoolNum > 0 && HowlVariants[ActionCue.VariantIndex]) ? HowlVariants[ActionCue.VariantIndex] : HowlClip;
    }
    else if (ActiveActionType == EForemanActionType::Howl)
    {
        if (GetWorld()) NextHowlAt = GetWorld()->GetTimeSeconds() + HowlCooldownSeconds;
        RecoveryTime = 0.85f;
        const int32 PoolNum = HowlVariants.Num();
        ActionCue.VariantIndex = PoolNum > 0 ? uint8(FMath::RandRange(0, PoolNum - 1)) : 0;
        AttackClip = (PoolNum > 0 && HowlVariants[ActionCue.VariantIndex]) ? HowlVariants[ActionCue.VariantIndex] : HowlClip;
    }
    else
    {
        RecoveryTime = WhipRecoverySeconds;
        const int32 PoolNum = WhipVariants.Num();
        ActionCue.VariantIndex = PoolNum > 0 ? uint8(FMath::RandRange(0, PoolNum - 1)) : 0;
        AttackClip = (PoolNum > 0 && WhipVariants[ActionCue.VariantIndex]) ? WhipVariants[ActionCue.VariantIndex] : AttackClip;
    }

    ActionCue.ActionType = ActiveActionType;
    ActionCue.StrikeTarget = LockedStrikePoint;
    bStrikeTargetFinalized = false;
    if (++ActionCue.Serial == 0) ActionCue.Serial = 1;
    HandledActionSerial = ActionCue.Serial;
    ForceNetUpdate();
    return true;
}

void AForemanZombie::OnRep_ActionCue()
{
    // Always sync late-locked StrikeTarget updates even when Serial didn't change
    LockedStrikePoint = FVector(ActionCue.StrikeTarget);
    if (HasAuthority() || ActionCue.Serial == HandledActionSerial) return;
    HandledActionSerial = ActionCue.Serial;
    ActiveActionType = ActionCue.ActionType;
    if (ActiveActionType != EForemanActionType::Whip)
    {
        if (HowlVariants.IsValidIndex(ActionCue.VariantIndex) && HowlVariants[ActionCue.VariantIndex])
            AttackClip = HowlVariants[ActionCue.VariantIndex];
        else if (HowlClip)
            AttackClip = HowlClip;
    }
    else if (WhipVariants.IsValidIndex(ActionCue.VariantIndex) && WhipVariants[ActionCue.VariantIndex])
    {
        AttackClip = WhipVariants[ActionCue.VariantIndex];
    }
    // Critical multiplayer ordering fix: UE invokes parent OnRep_State() BEFORE child OnRep_ActionCue().
    // If State already transitioned to Attack using the stale prior ActionType/Variant, re-sync immediately!
    if (State == ENurseState::Attack && AttackClip)
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->TransitionTo(AttackClip, false, true, AnimationBlendSeconds);
            if (ActiveAttackTime > 0.f)
                Animation->SetCombatTime(ActiveAttackTime);
        }
    }
}

void AForemanZombie::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State == ENurseState::Attack)
    {
        bMinerMeleeConsumed = false;
        bSwingSoundPlayed = false;
        bSkillEffectApplied = false;
        ActiveAttackTime = 0.f;
        if (ActiveActionType != EForemanActionType::Whip && HowlClip)
            Clip = (HowlVariants.IsValidIndex(ActionCue.VariantIndex) && HowlVariants[ActionCue.VariantIndex])
                ? HowlVariants[ActionCue.VariantIndex].Get() : HowlClip.Get();
        else if (ActiveActionType == EForemanActionType::Whip && !WhipVariants.IsEmpty())
            Clip = WhipVariants.IsValidIndex(ActionCue.VariantIndex) && WhipVariants[ActionCue.VariantIndex]
                ? WhipVariants[ActionCue.VariantIndex].Get() : WhipVariants[0].Get();
        if (auto* Animation = GetBlendedAnimation())
            Animation->TransitionTo(Clip, false, true, AnimationBlendSeconds);
        return;
    }
    Super::StartStateAnimation(Clip, bLoop);
}

void AForemanZombie::SetAttackAnimationTime(float Seconds)
{
    ActiveAttackTime = Seconds;
    if (auto* Animation = GetBlendedAnimation()) Animation->SetCombatTime(Seconds);
    if (State != ENurseState::Attack) return;

    if (ActiveActionType != EForemanActionType::Whip)
    {
        if (!bSwingSoundPlayed && Seconds >= 0.30f)
        {
            bSwingSoundPlayed = true;
            if (GetNetMode() != NM_DedicatedServer && HowlSound)
            {
                const float Pitch = (ActiveActionType == EForemanActionType::Summon)
                    ? FMath::FRandRange(0.79f, 0.85f)
                    : FMath::FRandRange(0.95f, 1.03f);
                UGameplayStatics::PlaySoundAtLocation(this, HowlSound, GetActorLocation() + FVector(0.f, 0.f, 185.f), 1.18f, Pitch, 0.f, GetCachedSoundAttenuation(3000.f));
            }
        }
    }
    else
    {
        if (HasAuthority())
        {
            if (Seconds < 0.25f && CombatTarget())
            {
                LockedStrikePoint = VillageDefenseCombat::Aim(CombatTarget(), GetActorLocation()) + FVector(0.f, 0.f, 35.f);
            }
            else if (!bStrikeTargetFinalized && Seconds >= 0.25f)
            {
                // Push final locked strike point once before forward rolling-loop crack so remote clients crack dead-on!
                bStrikeTargetFinalized = true;
                ActionCue.StrikeTarget = LockedStrikePoint;
                ForceNetUpdate();
            }
        }

        if (!bSwingSoundPlayed && Seconds >= SwingSoundTime)
        {
            bSwingSoundPlayed = true;
            if (GetNetMode() != NM_DedicatedServer && WhipCrackSound)
            {
                const FVector CrackPos = !LockedStrikePoint.IsNearlyZero()
                    ? FMath::Lerp(GetActorLocation() + FVector(0.f, 0.f, 130.f), LockedStrikePoint, 0.65f)
                    : (GetActorLocation() + GetActorForwardVector() * (WhipEffectiveReachCM * 0.65f) + FVector(0.f, 0.f, 120.f));
                UGameplayStatics::PlaySoundAtLocation(this, WhipCrackSound, CrackPos, 1.10f, FMath::FRandRange(0.95f, 1.06f), 0.f, GetCachedSoundAttenuation(2200.f));
            }
        }
    }
}

void AForemanZombie::ProcessAttackContact(float Previous, float Current)
{
    if (!HasAuthority()) return;
    if (ActiveActionType == EForemanActionType::Howl)
    {
        if (!bSkillEffectApplied && Current >= 0.42f)
        {
            bSkillEffectApplied = true;
            ExecuteHowlBuff();
        }
    }
    else if (ActiveActionType == EForemanActionType::Summon)
    {
        if (!bSkillEffectApplied && Current >= 0.45f)
        {
            bSkillEffectApplied = true;
            ExecuteSummonSquad();
        }
    }
    else
    {
        if (Previous <= ContactEnd && Current >= ContactTime)
            ExecuteWhipStrike();
    }
}

void AForemanZombie::ExecuteWhipStrike()
{
    if (bMinerMeleeConsumed || !HasAuthority()) return;
    APawn* Victim = CombatTarget();
    if (!IsValid(Victim) || MonsterTargeting::IsDownedArtisan(Victim)) return;
    if (auto* Wall = VillageDefenseCombat::Blocking(this, Victim)) Victim = Wall;

    const float EffectiveReach = WhipEffectiveReachCM + WhipReachGraceCM;
    if (IceWallCombat::ApplyMelee(this, Victim, EffectiveReach, AttackDamage, 0.50f))
    {
        bMinerMeleeConsumed = true;
        return;
    }

    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const FVector Offset = Aim - GetActorLocation();
    if (Offset.Size2D() > EffectiveReach || FMath::Abs(Offset.Z) > 220.f ||
        FVector::DotProduct(GetActorForwardVector(), Offset.GetSafeNormal2D()) < 0.50f || !HasMeleeSight(Victim))
    {
        return;
    }

    bMinerMeleeConsumed = true;
    const float Applied = ApplyMeleeDamage(Victim);
    ++SuccessfulHits;
    UE_LOG(LogTemp, Display, TEXT("FOREMAN_WHIP_HIT target=%s dmg=%.1f"), *Victim->GetName(), Applied);
}

float AForemanZombie::ApplyMeleeDamage(APawn* Victim)
{
    const auto* VictimHealth = Victim ? Victim->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const float HealthBefore = VictimHealth ? VictimHealth->Health : 0.f;
    const float Applied = Super::ApplyMeleeDamage(Victim);

    if (Applied > 0.f && IsValid(Victim) &&
        (!VictimHealth || (!VictimHealth->IsDead() && VictimHealth->Health < HealthBefore)))
    {
        if (auto* VictimStatus = UCombatStatusFormula::GetOrAdd(Victim))
        {
            FHitResult SyntheticHit;
            SyntheticHit.ImpactPoint = Victim->GetActorLocation() + FVector(0.f, 0.f, 35.f);
            SyntheticHit.ImpactNormal = (GetActorLocation() - Victim->GetActorLocation()).GetSafeNormal();
            VictimStatus->AddBleedingHit(this, 1, SyntheticHit);
        }
    }
    return Applied;
}

void AForemanZombie::ExecuteHowlBuff()
{
    if (!HasAuthority() || !GetWorld()) return;
    int32 InspiredCount = 0;
    const FVector Origin = GetActorLocation();
    const float RadiusSq = FMath::Square(HowlBuffRadiusCM);

    for (TActorIterator<APawn> It(GetWorld()); It; ++It)
    {
        APawn* Candidate = *It;
        if (!IsValid(Candidate) || Candidate->IsPlayerControlled()) continue;
        if (FVector::DistSquared(Candidate->GetActorLocation(), Origin) > RadiusSq) continue;

        const auto* OtherCombat = Candidate->FindComponentByClass<UMonsterCombatComponent>();
        if (!OtherCombat || OtherCombat->IsDead()) continue;

        if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
        {
            if (!Status->IsImmune())
            {
                Status->AddInspire(InspireDurationSeconds, InspireSpeedMultiplier, InspireAttackMultiplier);
                ++InspiredCount;
            }
        }
    }

    // Resolve exact ground contact beneath Foreman for horizontal expanding red-white shockwave ring!
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 118.f;
    FVector GroundPt = Origin - FVector(0.f, 0.f, HalfH);
    FVector GroundNorm = FVector::UpVector;
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ForemanHowlGround), false, this);
    const FVector TraceStart = Origin + FVector(0.f, 0.f, 40.f);
    const FVector TraceEnd = GroundPt - FVector(0.f, 0.f, 180.f);
    bool bHitGround = GetWorld()->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_WorldStatic, Params);
    if (!bHitGround)
    {
        bHitGround = GetWorld()->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_Visibility, Params)
            && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>());
    }
    if (bHitGround)
    {
        GroundPt = Hit.ImpactPoint;
        if (Hit.ImpactNormal.Z > 0.55f) GroundNorm = Hit.ImpactNormal;
    }

    MulticastForemanHowl(GroundPt, GroundNorm, HowlBuffRadiusCM);
    UE_LOG(LogTemp, Display, TEXT("FOREMAN_HOWL_INSPIRE %s buffed=%d radius=%.0f dur=%.1fs"), *GetName(), InspiredCount, HowlBuffRadiusCM, InspireDurationSeconds);
}

bool AForemanZombie::FindSummonSpot(const FVector& Origin, const FVector& ForwardDir, float PreferredAngleDeg, float PreferredDistCM,
                                    const TArray<FVector>& ExistingSpots, FVector& OutGroundPoint) const
{
    UWorld* World = GetWorld();
    if (!World) return false;
    UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 118.f;
    const float RefFloorZ = Origin.Z - HalfH;

    static constexpr float AngleOffsets[] = { 0.f, 22.f, -22.f, 48.f, -48.f, 82.f, -82.f, 125.f, -125.f };
    const float DistTries[] = { PreferredDistCM, FMath::Lerp(SummonMinRadiusCM, SummonMaxRadiusCM, 0.35f), SummonMaxRadiusCM, SummonMinRadiusCM };

    FCollisionQueryParams Params(SCENE_QUERY_STAT(ForemanSummonSpot), false, this);
    for (float AngOff : AngleOffsets)
    {
        const FVector Dir = ForwardDir.RotateAngleAxis(PreferredAngleDeg + AngOff, FVector::UpVector).GetSafeNormal2D();
        for (float Dist : DistTries)
        {
            const FVector ProbeXY = Origin + Dir * Dist;
            FHitResult Ground;
            if (!World->LineTraceSingleByChannel(Ground, ProbeXY + FVector(0.f, 0.f, 240.f), ProbeXY - FVector(0.f, 0.f, 380.f), ECC_WorldStatic, Params))
                continue;
            if (Ground.ImpactNormal.Z < 0.72f || FMath::Abs(Ground.ImpactPoint.Z - RefFloorZ) > 210.f)
                continue;

            FVector FinalPt = Ground.ImpactPoint;
            if (Nav)
            {
                FNavLocation NavLoc;
                if (Nav->ProjectPointToNavigation(Ground.ImpactPoint, NavLoc, FVector(110.f, 110.f, 160.f)))
                {
                    // Re-trace to true ground surface at projected XY
                    FHitResult SnapHit;
                    if (World->LineTraceSingleByChannel(SnapHit, NavLoc.Location + FVector(0.f, 0.f, 160.f), NavLoc.Location - FVector(0.f, 0.f, 220.f), ECC_WorldStatic, Params) &&
                        SnapHit.ImpactNormal.Z >= 0.72f)
                    {
                        FinalPt = SnapHit.ImpactPoint;
                    }
                    else
                    {
                        FinalPt = NavLoc.Location;
                    }
                }
            }

            // Ensure clear spacing from Foreman and other emergence pits (>= 108 cm)
            if (FVector::Dist2D(FinalPt, Origin) < 135.f) continue;
            bool bTooClose = false;
            for (const FVector& Other : ExistingSpots)
            {
                if (FVector::Dist2D(FinalPt, Other) < 108.f) { bTooClose = true; break; }
            }
            if (bTooClose) continue;

            // Verify body clearance above ground (avoid spawning inside walls or low solid pillars)
            const FVector CapCenter = FinalPt + FVector(0.f, 0.f, 94.f);
            if (World->OverlapBlockingTestByChannel(CapCenter, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeCapsule(32.f, 82.f), Params))
                continue;

            OutGroundPoint = FinalPt;
            return true;
        }
    }
    return false;
}

void AForemanZombie::ExecuteSummonSquad()
{
    if (!HasAuthority() || !GetWorld()) return;
    UWorld* World = GetWorld();

    const int32 Living = CountLivingSummons();
    const int32 Budget = FMath::Max(0, MaxAliveSummonedMinions - Living);
    if (Budget <= 0) return;

    const FVector Origin = GetActorLocation();
    APawn* Victim = CombatTarget();
    FVector Fwd = IsValid(Victim)
        ? (Victim->GetActorLocation() - Origin).GetSafeNormal2D()
        : GetActorForwardVector().GetSafeNormal2D();
    if (Fwd.IsNearlyZero()) Fwd = FVector::ForwardVector;

    // Semicircle formation in front/flanks of Foreman: center slot = LanternMiner, flanking 4 slots = Miners!
    const int32 WantLanterns = FMath::Min(SummonLanternCount, Budget);
    const int32 WantMiners = FMath::Min(SummonMinerCount, FMath::Max(0, Budget - WantLanterns));

    TArray<bool> SpawnRoles;
    for (int32 I = 0; I < WantLanterns; ++I) SpawnRoles.Add(true);
    for (int32 I = 0; I < WantMiners; ++I) SpawnRoles.Add(false);

    static constexpr float FormationAngles[] = { 0.f, -46.f, 46.f, -92.f, 92.f, -135.f, 135.f, 175.f };
    static constexpr float FormationDists[]  = { 275.f, 255.f, 255.f, 310.f, 310.f, 345.f, 345.f, 360.f };

    TArray<FVector> UsedSpots;
    int32 SpawnedLanterns = 0;
    int32 SpawnedMiners = 0;

    for (int32 Idx = 0; Idx < SpawnRoles.Num(); ++Idx)
    {
        const bool bIsLantern = SpawnRoles[Idx];
        const float PrefAng = FormationAngles[Idx % UE_ARRAY_COUNT(FormationAngles)];
        const float PrefDist = FMath::Clamp(FormationDists[Idx % UE_ARRAY_COUNT(FormationDists)], SummonMinRadiusCM, SummonMaxRadiusCM);

        FVector GroundSpot = FVector::ZeroVector;
        if (!FindSummonSpot(Origin, Fwd, PrefAng, PrefDist, UsedSpots, GroundSpot))
            continue;
        UsedSpots.Add(GroundSpot);

        const FVector SpawnLoc = GroundSpot + FVector(0.f, 0.f, 92.5f); // Miner/Lantern capsule half-height = 91.5 cm
        const FVector FaceTarget = IsValid(Victim) ? (Victim->GetActorLocation() - SpawnLoc).GetSafeNormal2D() : Fwd;
        const FRotator SpawnRot = FaceTarget.IsNearlyZero() ? Fwd.Rotation() : FaceTarget.Rotation();

        FActorSpawnParameters SP;
        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

        AMinerZombie* Spawned = bIsLantern
            ? static_cast<AMinerZombie*>(World->SpawnActor<ALanternMinerZombie>(ALanternMinerZombie::StaticClass(), SpawnLoc, SpawnRot, SP))
            : World->SpawnActor<AMinerZombie>(AMinerZombie::StaticClass(), SpawnLoc, SpawnRot, SP);
        if (!Spawned) continue;

        SummonedMinions.Add(Spawned);
        if (bIsLantern) ++SpawnedLanterns;
        else ++SpawnedMiners;

        // Play underground climb-out animation + billowing subterranean black smoke eruption!
        Spawned->BeginUndergroundEmerge(SummonEmergeSeconds);

        // Immediately lock onto Foreman's target so summoned minions charge straight in upon finishing climb-out!
        if (IsValid(Victim))
        {
            if (auto* AI = Cast<AMonsterAIController>(Spawned->GetController()))
                AI->RememberDamage(Victim);
        }
    }

    UE_LOG(LogTemp, Display, TEXT("FOREMAN_SUMMON_SQUAD %s lanterns=%d miners=%d living=%d next_cd=%.0fs"),
        *GetName(), SpawnedLanterns, SpawnedMiners, SummonedMinions.Num(), SummonCooldownSeconds);
}

void AForemanZombie::MulticastForemanHowl_Implementation(FVector_NetQuantize GroundOrigin, FVector_NetQuantizeNormal GroundNormal, float MaxRadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Wave = GetWorld()->SpawnActor<AForemanRallyWaveVFX>(AForemanRallyWaveVFX::StaticClass(), FVector(GroundOrigin), FRotator::ZeroRotator, SP))
    {
        Wave->InitializeWave(FVector(GroundOrigin), FVector(GroundNormal), MaxRadiusCM, 1.15f);
    }
}

void AForemanZombie::MulticastWhipCrackFX_Implementation(FVector_NetQuantize ImpactPoint)
{
    // Client-side crack point cue hook
}

bool AForemanZombie::QueryInspireHudStatus(AActor* Target, float& OutRemainingSeconds, FString& OutDisplayName)
{
    OutRemainingSeconds = 0.f;
    OutDisplayName.Reset();
    if (!IsValid(Target)) return false;
    if (const auto* Effects = Target->FindComponentByClass<UStatusEffectsComponent>())
    {
        for (const FStatusEffectView& V : Effects->Snapshot())
        {
            if (V.Type == TEXT("inspire"))
            {
                OutRemainingSeconds = V.Remaining;
                OutDisplayName = V.Name;
                return true;
            }
        }
    }
    return false;
}
