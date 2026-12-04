#include "LanternMinerZombie.h"
#include "LanternMinerProjectile.h"
#include "MonsterCombatTuning.h"
#include "MonsterTargeting.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

ALanternMinerZombie::ALanternMinerZombie(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("LanternMinerZombie"));

    // Stats + unified ToolMelee (175*1.5=262.5 cm) & MediumLob (280..1600 cm, zero deadzone!) & aggressive elite pressure!
    Level = 6;
    Rank = EMonsterRank::Elite;
    MaxHealth = Health = 650.f;
    AttackDamage = 52.f;
    WalkSpeed = 210.f;
    AnimationWalkSpeed = 135.f;
    AggroRadius = 2200.f;
    LeashRadius = 4200.f;
    AttackRange = MonsterCombatTuning::ToolMeleeRange;
    MeleeReachGraceCM = 25.f;
    ContactTime = 0.64f;
    ContactEnd = 0.84f;
    SwingSoundTime = 0.46f;
    RecoveryTime = MeleeRecoveryTime;
    ExperienceReward = 260;
    MeleeKnockbackSpeed = 340.f;
    MeleeKnockbackLift = 95.f;
    PrimaryWeaponForwardTiltDeg = 50.f;
    ArcPathing.ArcStrength = 0.20f;

    static ConstructorHelpers::FObjectFinder<UAnimSequence> Idle(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Idle.A_LanternMiner_Idle"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleB(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Idle_B.A_LanternMiner_Idle_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Walk(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Walk.A_LanternMiner_Walk"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkB(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Walk_B.A_LanternMiner_Walk_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Slam(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Slam.A_LanternMiner_Slam"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> SlamB(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Slam_B.A_LanternMiner_Slam_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Throw(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Throw.A_LanternMiner_Throw"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> ThrowB(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Throw_B.A_LanternMiner_Throw_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Emerge(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Emerge.A_LanternMiner_Emerge"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> HammerAsset(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerHammer.SM_MinerHammer"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> LanternAsset(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerLantern.SM_MinerLantern"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> BodyMat(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Body.M_LanternMiner_Body"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> HeadMat(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Head.M_LanternMiner_Head"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> HandMat(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Hand.M_LanternMiner_Hand"));
    static ConstructorHelpers::FObjectFinder<USoundBase> WalkSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Walk.S_LanternMiner_Walk"));
    static ConstructorHelpers::FObjectFinder<USoundBase> SlamSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Slam.S_LanternMiner_Slam"));
    static ConstructorHelpers::FObjectFinder<USoundBase> ThrowSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw"));
    static ConstructorHelpers::FObjectFinder<USoundBase> DeathSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Death.S_LanternMiner_Death"));

    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.Add(Seq); };
    if (Idle.Succeeded()) { IdleClip = Idle.Object; IdleVariants.Reset(); AddIfValid(IdleVariants, Idle.Object); AddIfValid(IdleVariants, IdleB.Object); }
    if (Walk.Succeeded()) { WalkClip = Walk.Object; WalkVariants.Reset(); AddIfValid(WalkVariants, Walk.Object); AddIfValid(WalkVariants, WalkB.Object); }
    if (Slam.Succeeded()) { SlamClip = Slam.Object; AttackClip = Slam.Object; AddIfValid(SlamVariants, Slam.Object); AddIfValid(SlamVariants, SlamB.Object); }
    if (Throw.Succeeded()) { ThrowClip = Throw.Object; AddIfValid(ThrowVariants, Throw.Object); AddIfValid(ThrowVariants, ThrowB.Object); }
    if (Emerge.Succeeded()) { EmergeClip = Emerge.Object; }
    AttackVariants.Reset();  // LanternMiner selects SlamVariants vs ThrowVariants explicitly via AttackCue.
    if (BodyMat.Succeeded()) LanternBodyMaterial = BodyMat.Object;
    if (HeadMat.Succeeded()) LanternHeadMaterial = HeadMat.Object;
    if (HandMat.Succeeded()) LanternHandMaterial = HandMat.Object;
    if (HammerAsset.Succeeded() && PrimaryWeaponMesh) PrimaryWeaponMesh->SetStaticMesh(HammerAsset.Object);

    if (WalkSfx.Succeeded()) { StepSoundA = WalkSfx.Object; StepSoundB = WalkSfx.Object; }
    AttackSound = nullptr;
    if (SlamSfx.Succeeded()) { SlamSound = SlamSfx.Object; SwingAttackSound = SlamSfx.Object; }
    if (ThrowSfx.Succeeded()) ThrowSound = ThrowSfx.Object;
    if (DeathSfx.Succeeded()) NurseDeathSound = DeathSfx.Object;

    HandLanternMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HandLanternMesh"));
    HandLanternMesh->SetupAttachment(GetMesh(), TEXT("LeftHand"));
    if (LanternAsset.Succeeded()) HandLanternMesh->SetStaticMesh(LanternAsset.Object);
    HandLanternMesh->SetMobility(EComponentMobility::Movable);
    HandLanternMesh->BodyInstance.bAutoWeld = false;
    HandLanternMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HandLanternMesh->SetGenerateOverlapEvents(false);
    HandLanternMesh->SetCanEverAffectNavigation(false);

    HandLanternLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("HandLanternLight"));
    HandLanternLight->SetupAttachment(HandLanternMesh);
    HandLanternLight->SetRelativeLocation(FVector(0.f, 0.f, -15.f));

    ConfigureEquipmentLights();
    AlignVisual();
    AttachEquipment();
}

void ALanternMinerZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ALanternMinerZombie, AttackCue);
}

void ALanternMinerZombie::AlignVisual()
{
    Super::AlignVisual();
    if (LanternBodyMaterial) GetMesh()->SetMaterial(0, LanternBodyMaterial);
    if (LanternHeadMaterial) GetMesh()->SetMaterial(1, LanternHeadMaterial);
    if (LanternHandMaterial) GetMesh()->SetMaterial(2, LanternHandMaterial);
}

void ALanternMinerZombie::AttachEquipment()
{
    Super::AttachEquipment();
    if (!VisualMesh || !HandLanternMesh) return;
    const FVector Forward = GetMeshRefForward2D(VisualMesh);
    const FVector Up = FVector::UpVector;

    FTransform LHandT, LForeT, LMidT, LIdxT, LPnkT;
    if (GetMeshRefBoneTransform(VisualMesh, TEXT("LeftHand"), LHandT) &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("LeftForeArm"), LForeT))
    {
        FVector PalmPos;
        if (GetMeshRefBoneTransform(VisualMesh, TEXT("LeftHandMiddle1"), LMidT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("LeftHandIndex1"), LIdxT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("LeftHandPinky1"), LPnkT))
        {
            const FVector Hx = (LMidT.GetLocation() - LHandT.GetLocation()).GetSafeNormal();
            const FVector RadRaw = LIdxT.GetLocation() - LPnkT.GetLocation();
            const FVector Hy = (RadRaw - Hx * FVector::DotProduct(RadRaw, Hx)).GetSafeNormal();
            FVector Hz = FVector::CrossProduct(Hx, Hy).GetSafeNormal();
            if (FVector::DotProduct(Hz, Up) < 0.f) Hz = -Hz;
            PalmPos = LHandT.GetLocation() + Hx * 7.60f - Hz * 2.55f;
        }
        else
        {
            const FVector ArmDir = (LHandT.GetLocation() - LForeT.GetLocation()).GetSafeNormal();
            PalmPos = LHandT.GetLocation() + ArmDir * 7.5f + Forward * 1.2f - Up * 1.0f;
        }
        const FQuat LanternRot = FRotationMatrix::MakeFromXZ(Forward, Up).ToQuat();
        HandLanternRestRelativeTransform = FTransform(LanternRot, PalmPos).GetRelativeTransform(LHandT);
        HandLanternMesh->SetRelativeTransform(HandLanternRestRelativeTransform);
    }
}

void ALanternMinerZombie::ConfigureEquipmentLights()
{
    Super::ConfigureEquipmentLights();
    if (!HandLanternLight) return;
    HandLanternLight->SetMobility(EComponentMobility::Movable);
    HandLanternLight->SetCastShadows(false);
    HandLanternLight->SetCastVolumetricShadow(false);
    HandLanternLight->SetUseInverseSquaredFalloff(false);
    HandLanternLight->SetIntensityUnits(ELightUnits::Unitless);
    HandLanternLight->SetLightFalloffExponent(7.5f);
    HandLanternLight->SetInverseExposureBlend(0.76f);
    HandLanternLight->SetIntensity(2.95f);
    HandLanternLight->SetLightColor(FLinearColor(1.0f, 0.58f, 0.22f));
    HandLanternLight->SetAttenuationRadius(680.f);
    HandLanternLight->SetSourceRadius(12.f);
    HandLanternLight->SetSoftSourceRadius(24.f);
    HandLanternLight->SetSpecularScale(0.18f);
    HandLanternLight->SetVolumetricScatteringIntensity(0.f);
    HandLanternLight->SetMaxDrawDistance(3600.f);
    HandLanternLight->SetMaxDistanceFadeRange(750.f);
}

void ALanternMinerZombie::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer && HandLanternLight)
    {
        HandLanternLight->SetVisibility(false);
        HandLanternLight->SetComponentTickEnabled(false);
    }
}

FQuat ALanternMinerZombie::ComputeThrowLanternRotation(float ElapsedSeconds) const
{
    const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D();
    const FQuat UprightQ = FRotationMatrix::MakeFromXZ(Forward2D.IsNearlyZero() ? FVector::ForwardVector : Forward2D, FVector::UpVector).ToQuat();
    // Swiveling-bail underhand pendulum physics (zero frame-0 pop from plumb carry, zero upside-down flip!):
    //   - Backswing (0 .. 58% of ThrowReleaseTime): lantern bottom trails backward (-34 deg Pitch, -10 deg outward Roll)
    //   - Forward sling whip (58% .. 100%): lantern whips cleanly forward-upward (+56 deg Pitch, +6 deg Roll) along launch arc!
    const float RelT = FMath::Max(0.15f, ThrowReleaseTime);
    const float BackEnd = RelT * 0.58f;
    float PitchDeg = 0.f;
    float RollDeg = 0.f;
    if (ElapsedSeconds <= BackEnd)
    {
        const float A = FMath::SmoothStep(0.f, BackEnd, FMath::Max(0.f, ElapsedSeconds));
        PitchDeg = -34.f * A;
        RollDeg = -10.f * A;
    }
    else
    {
        const float A = FMath::SmoothStep(BackEnd, RelT, FMath::Clamp(ElapsedSeconds, BackEnd, RelT));
        PitchDeg = FMath::Lerp(-34.f, 56.f, A);
        RollDeg = FMath::Lerp(-10.f, 6.f, A);
    }
    return (UprightQ * FRotator(PitchDeg, 0.f, RollDeg).Quaternion()).GetNormalized();
}

void ALanternMinerZombie::UpdateEquipmentVisuals(float DeltaSeconds)
{
    Super::UpdateEquipmentVisuals(DeltaSeconds);
    const bool bLanternHeld = (State != ENurseState::Dead) && HandLanternMesh && HandLanternMesh->IsVisible() && !bHandLanternDropped;
    if (bLanternHeld) FlickerClock += DeltaSeconds;
    if (!(State == ENurseState::Attack && bActiveAttackIsThrow)) ThrowVisualElapsed = 0.f;
    if (GetNetMode() != NM_DedicatedServer && bLanternHeld)
    {
        if (!HandLanternMesh->IsUsingAbsoluteRotation()) HandLanternMesh->SetUsingAbsoluteRotation(true);
        const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D();
        const FQuat UprightQ = FRotationMatrix::MakeFromXZ(Forward2D.IsNearlyZero() ? FVector::ForwardVector : Forward2D, FVector::UpVector).ToQuat();
        if (State == ENurseState::Attack && bActiveAttackIsThrow)
        {
            ThrowVisualElapsed += FMath::Max(0.f, DeltaSeconds);
            const float EvalTime = ActiveAttackTime > 0.f ? ActiveAttackTime : ThrowVisualElapsed;
            HandLanternMesh->SetWorldRotation(ComputeThrowLanternRotation(EvalTime));
        }
        else
        {
            ThrowVisualElapsed = 0.f;
            const float SwayPitch = FMath::Sin(FlickerClock * 2.4f) * 3.5f;
            const float SwayRoll = FMath::Cos(FlickerClock * 1.9f) * 2.8f;
            HandLanternMesh->SetWorldRotation(UprightQ * FRotator(SwayPitch, 0.f, SwayRoll).Quaternion());
        }
    }
    if (!HandLanternLight) return;
    if (HandLanternLight->IsVisible() != bLanternHeld) HandLanternLight->SetVisibility(bLanternHeld);
    if (bLanternHeld)
    {
        const float Flicker = 1.f + 0.10f * FMath::Sin(FlickerClock * 13.3f * 2.f * PI) + 0.05f * FMath::Sin(FlickerClock * 19.1f);
        HandLanternLight->SetIntensity(2.95f * Flicker);
    }
}

void ALanternMinerZombie::SetLanternInHand(bool bVisible)
{
    if (bHandLanternDropped) bVisible = false;
    if (HandLanternMesh) HandLanternMesh->SetVisibility(bVisible);
    if (HandLanternLight && GetNetMode() != NM_DedicatedServer) HandLanternLight->SetVisibility(bVisible && State != ENurseState::Dead);
}

void ALanternMinerZombie::ReleaseEquipmentOnDeath()
{
    Super::ReleaseEquipmentOnDeath();
    if (HandLanternLight) HandLanternLight->SetVisibility(false);
    if (!bHandLanternDropped && HandLanternMesh && HandLanternMesh->IsVisible())
    {
        bHandLanternDropped = true;
        HandLanternMesh->SetUsingAbsoluteRotation(false);
        ReleaseMeshPropWithPhysics(HandLanternMesh, TEXT("LeftHand"), 1.6f);
    }
}

bool ALanternMinerZombie::HasThrowSight(const APawn* Victim) const
{
    if (!IsValid(Victim)) return false;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternThrowSight), false, this);
    Query.AddIgnoredActor(Victim);
    Query.AddIgnoredActor(MonsterTargeting::ContactBody(Victim));
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const bool bBlocked = RangedAttackQuery::LineTraceSingle(GetWorld(), this, Hit, GetActorLocation() + FVector(0, 0, 95), Aim, ECC_Visibility, Query);
    const auto* Wall = Cast<AFPSIceWall>(Hit.GetActor());
    return !bBlocked || (Wall && Wall->IsSolid());
}

bool ALanternMinerZombie::CanMeleeTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || !AttackCooldownReady()) return false;
    const float MaxDist = MonsterCombatTuning::AttackDistance(AttackRange) - 10.f;
    if (IceWallCombat::BlockingWall(this, Victim, MaxDist)) return true;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    return D <= MaxDist && FMath::Abs(Aim.Z - GetActorLocation().Z) < 130.f && HasThrowSight(Victim);
}

bool ALanternMinerZombie::CanThrowAt(APawn* Victim) const
{
    if (!IsValid(Victim) || !ThrowClip || !AttackCooldownReady()) return false;
    if (GetWorld()->GetTimeSeconds() < NextThrowAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    if (D < ThrowMinRange || D > ThrowMaxRange || FMath::Abs(Aim.Z - GetActorLocation().Z) > 450.f) return false;
    return HasThrowSight(Victim);
}

bool ALanternMinerZombie::CanAttackTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack) return false;
    return CanMeleeTarget(Victim) || CanThrowAt(Victim);
}

float ALanternMinerZombie::CombatStoppingRange() const
{
    APawn* TargetPawn = CombatTarget();
    const bool bHasClearLane = !IsValid(TargetPawn) || HasThrowSight(TargetPawn);
    if (!bHasClearLane)
        return 70.f; // Sightline blocked by low prop/corner: keep advancing until clear throw or hammer angle!
    if (GetWorld() && GetWorld()->GetTimeSeconds() >= NextThrowAt)
        return FMath::Clamp(ThrowMaxRange * 0.85f, ThrowMinRange + 60.f, 1380.f);
    // While lantern throw cools down, relentlessly close in to hammer distance!
    return FMath::Max(60.f, MonsterCombatTuning::AttackDistance(AttackRange) - 70.f);
}

bool ALanternMinerZombie::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim)) return false;
    const bool bDoMelee = CanMeleeTarget(Victim);
    const bool bDoThrow = !bDoMelee && CanThrowAt(Victim);
    if (!bDoMelee && !bDoThrow) return false;

    bActiveAttackIsThrow = bDoThrow;
    bLanternReleased = false;
    LockedThrowTarget = bDoThrow ? Victim : nullptr;
    const auto& ActivePool = bDoThrow ? ThrowVariants : SlamVariants;
    const uint8 VarIdx = ActivePool.Num() > 1 ? static_cast<uint8>(FMath::RandRange(0, ActivePool.Num() - 1)) : 0;
    AttackClip = (ActivePool.IsValidIndex(VarIdx) && ActivePool[VarIdx]) ? ActivePool[VarIdx].Get() : (bDoThrow ? ThrowClip.Get() : SlamClip.Get());
    SwingAttackSound = bDoThrow ? ThrowSound : SlamSound;
    SwingSoundTime = bDoThrow ? 0.36f : 0.46f;
    RecoveryTime = bDoThrow ? ThrowRecoveryTime : MeleeRecoveryTime;
    if (bDoThrow) NextThrowAt = GetWorld()->GetTimeSeconds() + ThrowCooldown;

    AttackCue.Serial = static_cast<uint8>(AttackCue.Serial + 1);
    if (AttackCue.Serial == 0) AttackCue.Serial = 1;
    AttackCue.bThrowing = bDoThrow;
    AttackCue.VariantIndex = VarIdx;
    HandledCueSerial = AttackCue.Serial;
    ForceNetUpdate();
    return true;
}

void ALanternMinerZombie::OnRep_AttackCue()
{
    if (HasAuthority() || AttackCue.Serial == HandledCueSerial) return;
    HandledCueSerial = AttackCue.Serial;
    bActiveAttackIsThrow = AttackCue.bThrowing;
    bLanternReleased = false;
    const auto& ActivePool = bActiveAttackIsThrow ? ThrowVariants : SlamVariants;
    AttackClip = (ActivePool.IsValidIndex(AttackCue.VariantIndex) && ActivePool[AttackCue.VariantIndex])
        ? ActivePool[AttackCue.VariantIndex].Get()
        : (bActiveAttackIsThrow ? ThrowClip.Get() : SlamClip.Get());
    SwingAttackSound = bActiveAttackIsThrow ? ThrowSound : SlamSound;
    SwingSoundTime = bActiveAttackIsThrow ? 0.36f : 0.46f;
    if (State == ENurseState::Attack && AttackClip)
        Super::StartStateAnimation(AttackClip, false);
}

void ALanternMinerZombie::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State == ENurseState::Attack)
    {
        bLanternReleased = false;
        const auto& ActivePool = bActiveAttackIsThrow ? ThrowVariants : SlamVariants;
        Clip = (ActivePool.IsValidIndex(AttackCue.VariantIndex) && ActivePool[AttackCue.VariantIndex])
            ? ActivePool[AttackCue.VariantIndex].Get()
            : (bActiveAttackIsThrow ? ThrowClip.Get() : SlamClip.Get());
        SetLanternInHand(true);
    }
    else
    {
        SetLanternInHand(State != ENurseState::Dead);
    }
    Super::StartStateAnimation(Clip, bLoop);
}

void ALanternMinerZombie::SetAttackAnimationTime(float Seconds)
{
    Super::SetAttackAnimationTime(Seconds);
    if (State == ENurseState::Attack && bActiveAttackIsThrow && !bLanternReleased && Seconds >= ThrowReleaseTime)
    {
        bLanternReleased = true;
        SetLanternInHand(false);
        if (HasAuthority()) ReleaseLanternProjectile();
    }
}

void ALanternMinerZombie::ProcessAttackContact(float Previous, float Current)
{
    if (bActiveAttackIsThrow) return;
    Super::ProcessAttackContact(Previous, Current);
}

void ALanternMinerZombie::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    bLanternReleased = true;
    LockedThrowTarget.Reset();
    SetLanternInHand(true);
    Super::StartHitPresentation(Clip, Duration);
}

void ALanternMinerZombie::ReleaseLanternProjectile()
{
    if (!HasAuthority() || State != ENurseState::Attack) return;
    APawn* TargetPawn = LockedThrowTarget.IsValid() ? LockedThrowTarget.Get() : CombatTarget();
    if (!IsValid(TargetPawn)) return;

    GetMesh()->TickAnimation(0.f, false);
    GetMesh()->RefreshBoneTransforms();
    const FTransform HandWorldT = GetMesh()->GetSocketTransform(TEXT("LeftHand"), RTS_World);
    const FVector BailWorldPos = HandWorldT.TransformPosition(HandLanternRestRelativeTransform.GetLocation());
    const FQuat PendulumQ = ComputeThrowLanternRotation(ThrowReleaseTime);
    // SM_MinerLantern pivot sits at top bail (origin Z=-13.85 cm); SM_MinerLantern_Projectile pivot sits at COM (origin Z=+2.65 cm).
    // Compute directly from live LeftHand bail pocket + exact pendulum rotation so Host, Client & DedicatedServer match with 0-cm/0-deg pop!
    const FVector StartLoc = BailWorldPos + PendulumQ.RotateVector(FVector(0.f, 0.f, -16.5f));
    const FRotator StartRot = PendulumQ.Rotator();
    const FVector Lead = (TargetPawn->GetVelocity() * 0.35f).GetClampedToMaxSize(220.f);
    const FVector AimLoc = VillageDefenseCombat::Aim(TargetPawn, StartLoc) + FVector(Lead.X, Lead.Y, 0.f);

    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Proj = GetWorld()->SpawnActor<ALanternMinerProjectile>(StartLoc, StartRot, Params))
    {
        const float BurnTickDamage = FMath::Max(1.f, FMath::RoundToFloat(MagicAttack * 0.75f));
        Proj->Launch(this, AimLoc, BurnTickDamage, BurnZoneRadius, BurnZoneDuration);
    }
}
