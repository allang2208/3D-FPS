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
    AttackSound = nullptr;

    HandLanternMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HandLanternMesh"));
    HandLanternMesh->SetupAttachment(GetMesh());
    HandLanternMesh->SetMobility(EComponentMobility::Movable);
    HandLanternMesh->BodyInstance.bAutoWeld = false;
    HandLanternMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HandLanternMesh->SetGenerateOverlapEvents(false);
    HandLanternMesh->SetCanEverAffectNavigation(false);
    HandLanternMesh->bReceivesDecals = false;
    HandLanternMesh->SetVisibleInRayTracing(false);
    HandLanternMesh->bAffectDistanceFieldLighting = false;
    HandLanternMesh->SetCullDistance(5000.f);

    HandLanternLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("HandLanternLight"));
    HandLanternLight->SetupAttachment(HandLanternMesh);
    HandLanternLight->SetRelativeLocation(FVector(0.f, 0.f, -15.f));

    ConfigureEquipmentLights();
}

void ALanternMinerZombie::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    AMinerZombie::GatherSharedBasePaths(Out, bIncludeVisuals);
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Idle.A_LanternMiner_Idle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Idle_B.A_LanternMiner_Idle_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Walk.A_LanternMiner_Walk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Walk_B.A_LanternMiner_Walk_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Slam.A_LanternMiner_Slam")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Slam_B.A_LanternMiner_Slam_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Throw.A_LanternMiner_Throw")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Throw_B.A_LanternMiner_Throw_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Emerge.A_LanternMiner_Emerge")));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerHammer.SM_MinerHammer")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerLantern.SM_MinerLantern")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerLantern_Projectile.SM_MinerLantern_Projectile")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Body.M_LanternMiner_Body")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Head.M_LanternMiner_Head")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Hand.M_LanternMiner_Hand")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternBurnZone.M_LanternBurnZone")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Walk.S_LanternMiner_Walk")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Slam.S_LanternMiner_Slam")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Death.S_LanternMiner_Death")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_BurnLoop.S_LanternMiner_BurnLoop")));
    }
}

void ALanternMinerZombie::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();
    EnsureMinerSharedBodyAndBaseClips();

    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.AddUnique(Seq); };
    if (!IdleClip)
    {
        UAnimSequence* Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Idle.A_LanternMiner_Idle"));
        UAnimSequence* IdleB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Idle_B.A_LanternMiner_Idle_B"));
        IdleClip = Idle; IdleVariants.Reset(); AddIfValid(IdleVariants, Idle); AddIfValid(IdleVariants, IdleB);
    }
    if (!WalkClip)
    {
        UAnimSequence* Walk = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Walk.A_LanternMiner_Walk"));
        UAnimSequence* WalkB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Walk_B.A_LanternMiner_Walk_B"));
        WalkClip = Walk; WalkVariants.Reset(); AddIfValid(WalkVariants, Walk); AddIfValid(WalkVariants, WalkB);
    }
    if (!SlamClip)
    {
        UAnimSequence* Slam = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Slam.A_LanternMiner_Slam"));
        UAnimSequence* SlamB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Slam_B.A_LanternMiner_Slam_B"));
        SlamClip = Slam; AttackClip = Slam; SlamVariants.Reset(); AddIfValid(SlamVariants, Slam); AddIfValid(SlamVariants, SlamB);
    }
    if (!ThrowClip)
    {
        UAnimSequence* Throw = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Throw.A_LanternMiner_Throw"));
        UAnimSequence* ThrowB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Throw_B.A_LanternMiner_Throw_B"));
        ThrowClip = Throw; ThrowVariants.Reset(); AddIfValid(ThrowVariants, Throw); AddIfValid(ThrowVariants, ThrowB);
    }
    if (!EmergeClip)
        EmergeClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_LanternMiner_Emerge.A_LanternMiner_Emerge"));
    AttackVariants.Reset();  // LanternMiner selects SlamVariants vs ThrowVariants explicitly via AttackCue.

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (!LanternBodyMaterial)
            LanternBodyMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Body.M_LanternMiner_Body"));
        if (!LanternHeadMaterial)
            LanternHeadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Head.M_LanternMiner_Head"));
        if (!LanternHandMaterial)
            LanternHandMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_LanternMiner_Hand.M_LanternMiner_Hand"));
        if (PrimaryWeaponMesh && !PrimaryWeaponMesh->GetStaticMesh())
        {
            if (UStaticMesh* HammerAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Props/SM_MinerHammer.SM_MinerHammer")))
                PrimaryWeaponMesh->SetStaticMesh(HammerAsset);
        }
        if (HandLanternMesh && !HandLanternMesh->GetStaticMesh())
        {
            if (UStaticMesh* LanternAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Props/SM_MinerLantern.SM_MinerLantern")))
                HandLanternMesh->SetStaticMesh(LanternAsset);
        }
        if (!StepSoundA)
        {
            if (USoundBase* WalkSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Walk.S_LanternMiner_Walk")))
                { StepSoundA = WalkSfx; StepSoundB = WalkSfx; }
        }
        if (!SlamSound)
        {
            SlamSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Slam.S_LanternMiner_Slam"));
            SwingAttackSound = SlamSound;
        }
        if (!ThrowSound)
            ThrowSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw"));
        if (!NurseDeathSound)
            NurseDeathSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Death.S_LanternMiner_Death"));
    }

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
        if (!bHandLanternDropped && HandLanternMesh->GetAttachSocketName() != TEXT("LeftHand"))
            HandLanternMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("LeftHand"));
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

void ALanternMinerZombie::StartDeathPresentation()
{
    if (HandLanternLight) HandLanternLight->SetVisibility(false);
    // Preserve exact world orientation when clearing absolute-rotation lock so lantern falls naturally with LeftHand!
    if (HandLanternMesh && !bHandLanternDropped && HandLanternMesh->IsUsingAbsoluteRotation())
    {
        const FTransform WorldT = HandLanternMesh->GetComponentTransform();
        HandLanternMesh->SetUsingAbsoluteRotation(false);
        HandLanternMesh->SetWorldTransform(WorldT, false, nullptr, ETeleportType::TeleportPhysics);
    }
    Super::StartDeathPresentation();
}

void ALanternMinerZombie::ReleaseEquipmentOnDeath()
{
    Super::ReleaseEquipmentOnDeath();
    if (HandLanternLight) HandLanternLight->SetVisibility(false);
    if (!bHandLanternDropped && HandLanternMesh && HandLanternMesh->IsVisible())
    {
        bHandLanternDropped = true;
        // ReleaseMeshPropWithPhysics captures true world transform BEFORE clearing absolute rotation!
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
