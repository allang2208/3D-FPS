#include "MinerZombie.h"
#include "ForemanSkillVFX.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterRagdollPhysics.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Skills/IceWallCombat.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

AMinerZombie::AMinerZombie(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    // Wearing safety hard hat (183 cm tall <= 184 cm Nurse NavMesh agent height -> zero NavData flip on helmet drop!);
    // shrinks cleanly to bare skull (28, 89 = 178 cm) upon helmet knock-off!
    GetCapsuleComponent()->InitCapsuleSize(29.f, 91.5f);
    Tags.Remove(TEXT("NurseZombie"));
    Tags.Add(TEXT("MinerZombie"));

    // Stats + unified LongMelee reach standard (190 * 1.5 = 285 cm, +30 cm pickaxe reach grace = 315 cm) & aggressive mine-predator cadence.
    Level = 4;
    Rank = EMonsterRank::Normal;
    MaxHealth = Health = 150.f;
    AttackDamage = 15.f;
    WalkSpeed = 235.f;
    AnimationWalkSpeed = 135.f;
    AggroRadius = 1800.f;
    LeashRadius = 3600.f;
    AttackRange = MonsterCombatTuning::LongMeleeRange;
    ContactTime = 0.56f;
    ContactEnd = 0.74f;
    SwingSoundTime = 0.40f;
    RecoveryTime = 0.85f;
    CorpseSeconds = 15.f;
    ExperienceReward = 241;
    GetCharacterMovement()->RotationRate = FRotator(0.f, 420.f, 0.f);
    ArcPathing.ArcStrength = 0.25f;

    Combat->DizzyPlayRate = 0.85f;

    static ConstructorHelpers::FObjectFinder<USkeletalMesh> Model(TEXT("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base.SK_MinerZombie_Base"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Idle(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle.A_MinerZombie_Idle"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleB(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_B.A_MinerZombie_Idle_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleC(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_C.A_MinerZombie_Idle_C"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Walk(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk.A_MinerZombie_Walk"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkB(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_B.A_MinerZombie_Walk_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkC(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_C.A_MinerZombie_Walk_C"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Attack(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack.A_MinerZombie_Attack"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> AttackB(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack_B.A_MinerZombie_Attack_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> AttackC(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack_C.A_MinerZombie_Attack_C"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Death(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Death.A_MinerZombie_Death"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> DeathB(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Death_B.A_MinerZombie_Death_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Hit(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Hit.A_MinerZombie_Hit"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> HitB(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Hit_B.A_MinerZombie_Hit_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Stagger(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Stagger.A_MinerZombie_Stagger"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> StaggerB(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Stagger_B.A_MinerZombie_Stagger_B"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Emerge(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Emerge.A_MinerZombie_Emerge"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> HelmetAsset(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerHelmet.SM_MinerHelmet"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> PickaxeAsset(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerPickaxe.SM_MinerPickaxe"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> BodyMat(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body.M_MinerZombie_Body"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> HeadMat(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head.M_MinerZombie_Head"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> HandMat(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand.M_MinerZombie_Hand"));
    static ConstructorHelpers::FObjectFinder<USoundBase> WalkSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk"));
    static ConstructorHelpers::FObjectFinder<USoundBase> SlamSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Slam.S_MinerZombie_Slam"));
    static ConstructorHelpers::FObjectFinder<USoundBase> DeathSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Death.S_MinerZombie_Death"));
    static ConstructorHelpers::FObjectFinder<USoundBase> HelmetClangSfx(TEXT("/Game/FreeGameSoundsVol1/SFX/Pickaxe_Strike_Metal_Vein/Pickaxe_Strike_Metal_Vein_01.Pickaxe_Strike_Metal_Vein_01"));
    static ConstructorHelpers::FClassFinder<AAIController> AI(TEXT("/Game/Monsters/AI/BP_MonsterAIController"));

    VisualMesh = Model.Object;
    IdleClip = Idle.Object;
    WalkClip = Walk.Object;
    AttackClip = Attack.Object;
    DeathClip = Death.Object;
    HitReactionClip = Hit.Object;
    StaggerClip = Stagger.Object;
    if (Emerge.Succeeded()) EmergeClip = Emerge.Object;
    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.Add(Seq); };
    AddIfValid(IdleVariants, Idle.Object); AddIfValid(IdleVariants, IdleB.Object); AddIfValid(IdleVariants, IdleC.Object);
    AddIfValid(WalkVariants, Walk.Object); AddIfValid(WalkVariants, WalkB.Object); AddIfValid(WalkVariants, WalkC.Object);
    AddIfValid(AttackVariants, Attack.Object); AddIfValid(AttackVariants, AttackB.Object); AddIfValid(AttackVariants, AttackC.Object);
    AddIfValid(HitVariants, Hit.Object); AddIfValid(HitVariants, HitB.Object);
    AddIfValid(StaggerVariants, Stagger.Object); AddIfValid(StaggerVariants, StaggerB.Object);
    AddIfValid(DeathVariants, Death.Object); AddIfValid(DeathVariants, DeathB.Object);
    if (BodyMat.Succeeded()) MinerBodyMaterial = BodyMat.Object;
    if (HeadMat.Succeeded()) MinerHeadMaterial = HeadMat.Object;
    if (HandMat.Succeeded()) MinerHandMaterial = HandMat.Object;

    if (WalkSfx.Succeeded()) { StepSoundA = WalkSfx.Object; StepSoundB = WalkSfx.Object; }
    // Sync swing SFX with actual downswing inside SetAttackAnimationTime rather than frame-0 windup!
    AttackSound = nullptr;
    if (SlamSfx.Succeeded()) SwingAttackSound = SlamSfx.Object;
    if (HelmetClangSfx.Succeeded()) HelmetDeflectSound = HelmetClangSfx.Object;
    if (DeathSfx.Succeeded()) NurseDeathSound = DeathSfx.Object;
    if (AI.Succeeded()) AIControllerClass = AI.Class;

    MinerHelmet = CreateDefaultSubobject<USecurityHatComponent>(TEXT("MinerHelmet"));
    MinerHelmet->SetupAttachment(GetMesh(), TEXT("Head"));
    MinerHelmet->HeadBone = TEXT("Head");
    MinerHelmet->bEnableHelmetHitbox = true;
    MinerHelmet->bOwnerHandlesDetach = true;
    if (HelmetAsset.Succeeded()) MinerHelmet->SetStaticMesh(HelmetAsset.Object);

    HeadlampLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadlampLight"));
    HeadlampLight->SetupAttachment(MinerHelmet);
    HeadlampLight->SetRelativeLocation(FVector(16.2f, 0.f, 4.2f));
    HeadlampLight->SetRelativeRotation(FRotator(-12.f, 0.f, 0.f));

    PrimaryWeaponMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryWeaponMesh"));
    PrimaryWeaponMesh->SetupAttachment(GetMesh(), TEXT("RightHand"));
    if (PickaxeAsset.Succeeded()) PrimaryWeaponMesh->SetStaticMesh(PickaxeAsset.Object);
    PrimaryWeaponMesh->SetMobility(EComponentMobility::Movable);
    PrimaryWeaponMesh->BodyInstance.bAutoWeld = false;
    PrimaryWeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PrimaryWeaponMesh->SetGenerateOverlapEvents(false);
    PrimaryWeaponMesh->SetCanEverAffectNavigation(false);

    ConfigureEquipmentLights();
    AlignVisual();
    AttachEquipment();
}

bool AMinerZombie::GetMeshRefBoneTransform(const USkeletalMesh* MeshAsset, FName BoneName, FTransform& OutTransform)
{
    if (!MeshAsset) return false;
    const FReferenceSkeleton& Ref = MeshAsset->GetRefSkeleton();
    const int32 Index = Ref.FindBoneIndex(BoneName);
    if (Index == INDEX_NONE) return false;
    FTransform Accum = Ref.GetRefBonePose()[Index];
    for (int32 Parent = Ref.GetParentIndex(Index); Parent != INDEX_NONE; Parent = Ref.GetParentIndex(Parent))
        Accum = Accum * Ref.GetRefBonePose()[Parent];
    OutTransform = Accum;
    return true;
}

FVector AMinerZombie::GetMeshRefForward2D(const USkeletalMesh* MeshAsset)
{
    FTransform HeadT, FrontT;
    if (GetMeshRefBoneTransform(MeshAsset, TEXT("Head"), HeadT) &&
        GetMeshRefBoneTransform(MeshAsset, TEXT("headfront"), FrontT))
    {
        const FVector Dir = (FrontT.GetLocation() - HeadT.GetLocation()).GetSafeNormal2D();
        if (!Dir.IsNearlyZero()) return Dir;
    }
    FTransform FootT, ToeT;
    if (GetMeshRefBoneTransform(MeshAsset, TEXT("LeftFoot"), FootT) &&
        GetMeshRefBoneTransform(MeshAsset, TEXT("LeftToeBase"), ToeT))
    {
        const FVector Dir = (ToeT.GetLocation() - FootT.GetLocation()).GetSafeNormal2D();
        if (!Dir.IsNearlyZero()) return Dir;
    }
    return FVector(0.f, 1.f, 0.f);
}

void AMinerZombie::AlignVisual()
{
    if (!VisualMesh) return;
    GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    if (MinerBodyMaterial) GetMesh()->SetMaterial(0, MinerBodyMaterial);
    if (MinerHeadMaterial) GetMesh()->SetMaterial(1, MinerHeadMaterial);
    if (MinerHandMaterial) GetMesh()->SetMaterial(2, MinerHandMaterial);
    const FVector Forward = GetMeshRefForward2D(VisualMesh);
    if (!Forward.IsNearlyZero())
        GetMesh()->SetRelativeRotation(FRotator(0.f, -Forward.Rotation().Yaw, 0.f));
    const FBoxSphereBounds Bounds = VisualMesh->GetBounds();
    // Compensate CharacterMovementComponent MIN_FLOOR_DIST (~2.0 cm capsule floor hover) so feet sit flush on ground even without IK.
    GetMesh()->SetRelativeLocation(FVector(0.f, 0.f,
        -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - (Bounds.Origin.Z - Bounds.BoxExtent.Z) - 1.8f));
}

void AMinerZombie::AttachEquipment()
{
    if (!VisualMesh) return;
    const FVector Forward = GetMeshRefForward2D(VisualMesh);
    const FVector Up = FVector::UpVector;

    FTransform HeadBoneT;
    if (MinerHelmet && GetMeshRefBoneTransform(VisualMesh, TEXT("Head"), HeadBoneT))
    {
        const FBoxSphereBounds Bounds = VisualMesh->GetBounds();
        const float SkullTopZ = Bounds.Origin.Z + Bounds.BoxExtent.Z;
        // Head bone is centered directly on the cranium/neck axis; seat helmet squarely over skull
        // with +6 deg front brow lift so both zombie eyes read clearly under the brim while occiput stays 100% enclosed.
        const FVector HelmetMeshPos(
            HeadBoneT.GetLocation().X - Forward.X * 0.35f,
            HeadBoneT.GetLocation().Y - Forward.Y * 0.35f,
            SkullTopZ - 10.0f);
        const float TiltRad = FMath::DegreesToRadians(6.f);
        const FVector PitchFwd = (Forward * FMath::Cos(TiltRad) + Up * FMath::Sin(TiltRad)).GetSafeNormal();
        const FVector PitchUp = (Up * FMath::Cos(TiltRad) - Forward * FMath::Sin(TiltRad)).GetSafeNormal();
        const FQuat HelmetMeshRot = FRotationMatrix::MakeFromXZ(PitchFwd, PitchUp).ToQuat();
        FTransform LocalHelmet = FTransform(HelmetMeshRot, HelmetMeshPos).GetRelativeTransform(HeadBoneT);
        LocalHelmet.SetScale3D(FVector(1.00f));
        MinerHelmet->HeadAttachmentTransform = LocalHelmet;
        MinerHelmet->SetRelativeTransform(LocalHelmet);
        MinerHelmet->SyncHelmetCollision();
    }

    FTransform RHandT, RForeT, RMidT, RIdxT, RPnkT;
    if (PrimaryWeaponMesh &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("RightHand"), RHandT) &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("RightForeArm"), RForeT))
    {
        FVector PalmPos;
        FQuat WeaponRot;
        if (GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandMiddle1"), RMidT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandIndex1"), RIdxT) &&
            GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandPinky1"), RPnkT))
        {
            // Exact V2 5-finger palm grip pocket directly from anatomical finger knuckles (zero clipping!).
            const FVector Hx = (RMidT.GetLocation() - RHandT.GetLocation()).GetSafeNormal();
            const FVector RadRaw = RIdxT.GetLocation() - RPnkT.GetLocation();
            const FVector Hy = (RadRaw - Hx * FVector::DotProduct(RadRaw, Hx)).GetSafeNormal();
            FVector Hz = FVector::CrossProduct(Hx, Hy).GetSafeNormal();
            if (FVector::DotProduct(Hz, Up) < 0.f) Hz = -Hz;
            PalmPos = RHandT.GetLocation() + Hx * 7.55f + Hy * 0.15f - Hz * 2.85f;
            // Ergonomic 28-deg heavy-tool grip tilt: drives pickaxe spike / hammer face cleanly forward-downward & clears forearm!
            const FVector PropZ = (Hy * 0.883f + Hx * 0.469f).GetSafeNormal();
            const FVector PropX = (Hx * 0.883f - Hy * 0.469f).GetSafeNormal();
            WeaponRot = FRotationMatrix::MakeFromXZ(PropX, PropZ).ToQuat();
        }
        else
        {
            const FVector ArmDir = (RHandT.GetLocation() - RForeT.GetLocation()).GetSafeNormal();
            PalmPos = RHandT.GetLocation() + ArmDir * 7.2f + Forward * 1.2f - Up * 0.8f;
            const float TiltRad = FMath::DegreesToRadians(PrimaryWeaponForwardTiltDeg);
            const FVector PropZ = (Forward * FMath::Sin(TiltRad) + Up * FMath::Cos(TiltRad)).GetSafeNormal();
            const FVector PropX = (Forward * FMath::Cos(TiltRad) - Up * FMath::Sin(TiltRad)).GetSafeNormal();
            WeaponRot = FRotationMatrix::MakeFromXZ(PropX, PropZ).ToQuat();
        }
        const FTransform LocalWeapon = FTransform(WeaponRot, PalmPos).GetRelativeTransform(RHandT);
        PrimaryWeaponMesh->SetRelativeTransform(LocalWeapon);
    }
}

void AMinerZombie::ConfigureEquipmentLights()
{
    if (!HeadlampLight) return;
    HeadlampLight->SetMobility(EComponentMobility::Movable);
    HeadlampLight->SetCastShadows(false);
    HeadlampLight->SetCastVolumetricShadow(false);
    HeadlampLight->SetUseInverseSquaredFalloff(false);
    HeadlampLight->SetIntensityUnits(ELightUnits::Unitless);
    HeadlampLight->SetLightFalloffExponent(7.5f);
    HeadlampLight->SetInverseExposureBlend(0.76f);
    HeadlampLight->SetIntensity(3.10f);
    HeadlampLight->SetLightColor(FLinearColor(1.0f, 0.86f, 0.62f));
    HeadlampLight->SetAttenuationRadius(750.f);
    HeadlampLight->SetInnerConeAngle(18.f);
    HeadlampLight->SetOuterConeAngle(40.f);
    HeadlampLight->SetSourceRadius(6.f);
    HeadlampLight->SetSoftSourceRadius(14.f);
    HeadlampLight->SetSpecularScale(0.18f);
    HeadlampLight->SetVolumetricScatteringIntensity(0.f);
    HeadlampLight->SetMaxDrawDistance(3600.f);
    HeadlampLight->SetMaxDistanceFadeRange(750.f);
}

void AMinerZombie::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    AlignVisual();
    AttachEquipment();
}

void AMinerZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMinerZombie, ReplicatedDeathPushDir);
    DOREPLIFETIME(AMinerZombie, ReplicatedDeathVariant);
    DOREPLIFETIME(AMinerZombie, bEmerging);
    DOREPLIFETIME(AMinerZombie, EmergeDuration);
    DOREPLIFETIME(AMinerZombie, EmergeStartServerTime);
}

double AMinerZombie::CurrentSyncedServerTime() const
{
    if (const UWorld* World = GetWorld())
    {
        if (const AGameStateBase* GS = World->GetGameState())
            return GS->GetServerWorldTimeSeconds();
        return World->GetTimeSeconds();
    }
    return 0.0;
}

USoundAttenuation* AMinerZombie::GetCachedSoundAttenuation(float FalloffDistance)
{
    const int32 Key = FMath::Max(100, FMath::RoundToInt(FalloffDistance));
    if (TObjectPtr<USoundAttenuation>* Found = CachedSoundAttenuations.Find(Key); Found && IsValid(Found->Get()))
        return Found->Get();
    USoundAttenuation* Atten = NewObject<USoundAttenuation>(this);
    Atten->Attenuation.bAttenuate = true;
    Atten->Attenuation.bSpatialize = true;
    Atten->Attenuation.FalloffDistance = float(Key);
    CachedSoundAttenuations.Add(Key, Atten);
    return Atten;
}

void AMinerZombie::BeginPlay()
{
    if (!Combat->HitClip && HitReactionClip) Combat->HitClip = HitReactionClip;
    if (!Combat->DizzyClip && StaggerClip) Combat->DizzyClip = StaggerClip;
    AlignVisual();
    AttachEquipment();
    Super::BeginPlay();

    if (GetNetMode() == NM_DedicatedServer && HeadlampLight)
    {
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetComponentTickEnabled(false);
    }
    if (bEmerging) ApplyEmergePresentation();
    UpdateEquipmentVisuals(0.f);
}

void AMinerZombie::BeginUndergroundEmerge(float DurationSeconds)
{
    if (State == ENurseState::Dead) return;
    EmergeDuration = FMath::Max(0.8f, EmergeClip ? EmergeClip->GetPlayLength() : DurationSeconds);
    EmergeStartServerTime = float(CurrentSyncedServerTime());
    EmergeElapsed = 0.f;
    bEmergeSmokeSpawned = false;
    bEmerging = true;
    if (GetCharacterMovement()) GetCharacterMovement()->StopMovementImmediately();
    ApplyEmergePresentation();
    if (HasAuthority()) ForceNetUpdate();
}

void AMinerZombie::OnRep_Emerging()
{
    if (bEmerging && State != ENurseState::Dead)
    {
        const float AlreadyElapsed = (EmergeStartServerTime > 0.f)
            ? FMath::Clamp(float(CurrentSyncedServerTime() - double(EmergeStartServerTime)), 0.f, EmergeDuration)
            : 0.f;
        EmergeElapsed = AlreadyElapsed;
        // Skip replaying emerge + full smoke if a late-joining client enters relevancy in the final 0.35s of climb!
        if (AlreadyElapsed < EmergeDuration - 0.35f)
            ApplyEmergePresentation();
    }
    else if (!bEmerging && GetMesh())
    {
        GetMesh()->SetBoundsScale(1.f);
        if (State != ENurseState::Dead && State != ENurseState::Attack && State != ENurseState::Stagger)
            StartStateAnimation(State == ENurseState::Chase ? WalkClip : IdleClip, true);
    }
}

void AMinerZombie::SpawnEmergeBlackSmoke()
{
    if (bEmergeSmokeSpawned || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    bEmergeSmokeSpawned = true;
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 91.5f;
    FVector GroundLoc = GetActorLocation() - FVector(0.f, 0.f, HalfH);
    FVector GroundNorm = FVector::UpVector;
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(MinerEmergeSmokeGround), false, this);
    const FVector TraceStart = GetActorLocation() + FVector(0.f, 0.f, 40.f);
    const FVector TraceEnd = GroundLoc - FVector(0.f, 0.f, 180.f);
    bool bHitGround = GetWorld()->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_WorldStatic, Params);
    if (!bHitGround)
    {
        bHitGround = GetWorld()->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_Visibility, Params)
            && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>());
    }
    if (bHitGround)
    {
        GroundLoc = Hit.ImpactPoint;
        if (Hit.ImpactNormal.Z > 0.55f) GroundNorm = Hit.ImpactNormal;
    }
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    const float RemainingSmoke = FMath::Max(0.6f, EmergeDuration - EmergeElapsed);
    if (auto* Smoke = GetWorld()->SpawnActor<AForemanSummonSmokeVFX>(AForemanSummonSmokeVFX::StaticClass(), GroundLoc, FRotator::ZeroRotator, SP))
        Smoke->InitializeEruption(GroundLoc, GroundNorm, RemainingSmoke, 94.f);
}

void AMinerZombie::ApplyEmergePresentation()
{
    if (GetMesh()) GetMesh()->SetBoundsScale(1.75f);
    if (GetNetMode() != NM_DedicatedServer)
    {
        SpawnEmergeBlackSmoke();
        if (EmergeClip)
        {
            if (auto* Animation = GetBlendedAnimation())
            {
                Animation->TransitionTo(EmergeClip, false, true, 0.04f);
                Animation->SetCombatTime(FMath::Clamp(EmergeElapsed, 0.f, EmergeClip->GetPlayLength()));
            }
        }
    }
}

void AMinerZombie::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bEmerging && State != ENurseState::Dead)
    {
        EmergeElapsed += DeltaSeconds;
        if (GetCharacterMovement()) GetCharacterMovement()->StopMovementImmediately();
        if (GetNetMode() != NM_DedicatedServer && EmergeClip)
        {
            if (auto* Animation = GetBlendedAnimation())
                Animation->SetCombatTime(FMath::Clamp(EmergeElapsed, 0.f, EmergeClip->GetPlayLength()));
        }
        if (HasAuthority() && EmergeElapsed >= EmergeDuration)
        {
            bEmerging = false;
            if (GetMesh()) GetMesh()->SetBoundsScale(1.f);
            StartStateAnimation(State == ENurseState::Chase ? WalkClip : IdleClip, true);
            ForceNetUpdate();
        }
        if (GetNetMode() != NM_DedicatedServer) UpdateEquipmentVisuals(DeltaSeconds);
        return;
    }
    // Anti-freeze walk guard: NEVER let any Miner/Lantern/Foreman freeze on a mid-stride walk frame when stationary!
    if (State == ENurseState::Chase && !(Knockdown && Knockdown->IsControlling()))
    {
        const float Speed2D = GetVelocity().Size2D();
        if (Speed2D < 16.f)
        {
            LowSpeedChaseSeconds += DeltaSeconds;
            if (LowSpeedChaseSeconds >= 0.18f)
            {
                if (HasAuthority())
                {
                    if (Combat) Combat->SetLocomotion(false);
                }
                else if (auto* Animation = GetBlendedAnimation(); Animation && IdleClip && Animation->ActiveClip != IdleClip)
                {
                    Animation->TransitionTo(IdleClip, true, false, AnimationBlendSeconds);
                    Animation->SetLocomotionRate(1.f);
                }
            }
        }
        else
        {
            LowSpeedChaseSeconds = 0.f;
            // On clients, if local velocity resumes while still replicated in Chase, blend smoothly back into Walk!
            if (!HasAuthority())
            {
                if (auto* Animation = GetBlendedAnimation(); Animation && WalkClip && Animation->ActiveClip == IdleClip)
                    Animation->TransitionTo(WalkClip, true, false, AnimationBlendSeconds);
            }
        }
    }
    else
    {
        LowSpeedChaseSeconds = 0.f;
    }
    // Track strafing targets during early attack windup (first ~65% before impact) so swings stay dangerous while remaining dodgeable!
    if (HasAuthority() && State == ENurseState::Attack && !bMinerMeleeConsumed && CombatTarget() && ActiveAttackTime < ContactTime * 0.65f)
        FaceCombatTarget(CombatTarget(), DeltaSeconds, 280.f);
    if (GetNetMode() != NM_DedicatedServer) UpdateEquipmentVisuals(DeltaSeconds);
}

void AMinerZombie::FaceCombatTarget(const APawn* Victim, float DeltaSeconds, float TurnRateDeg)
{
    if (!HasAuthority() || !IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger) return;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const FVector ToTarget = Aim - GetActorLocation();
    if (ToTarget.SizeSquared2D() < 16.f) return;
    const float DesiredYaw = ToTarget.Rotation().Yaw;
    const float CurrentYaw = GetActorRotation().Yaw;
    const float NextYaw = FMath::FixedTurn(CurrentYaw, DesiredYaw, FMath::Max(60.f, TurnRateDeg) * FMath::Max(0.f, DeltaSeconds));
    SetActorRotation(FRotator(0.f, NextYaw, 0.f));
}

bool AMinerZombie::CanMinerAttackTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack || !AttackCooldownReady())
        return false;
    const float TriggerDist = MonsterCombatTuning::AttackDistance(AttackRange) - 10.f;
    if (IceWallCombat::BlockingWall(this, Victim, TriggerDist)) return true;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    return D <= TriggerDist && FMath::Abs(Aim.Z - GetActorLocation().Z) < 115.f && HasMeleeSight(Victim);
}

float AMinerZombie::MinerCombatStoppingRange() const
{
    if (APawn* TargetPawn = CombatTarget(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
        return 60.f; // Never stop at melee range behind cover — keep stepping around to get clear sight!
    const float BaseDist = MonsterCombatTuning::AttackDistance(AttackRange);
    // Keep pressuring closer during brief cooldown so targets cannot passively kite out of reach between swings!
    return AttackCooldownReady() ? FMath::Max(60.f, BaseDist - 25.f) : FMath::Max(60.f, BaseDist - 85.f);
}

void AMinerZombie::UpdateEquipmentVisuals(float DeltaSeconds)
{
    if (!HeadlampLight) return;
    const bool bShouldLight = (State != ENurseState::Dead) && MinerHelmet && !MinerHelmet->IsDropped() && !MinerHelmet->bHiddenInGame && MinerHelmet->IsVisible();
    if (HeadlampLight->IsVisible() != bShouldLight) HeadlampLight->SetVisibility(bShouldLight);
}

bool AMinerZombie::IsHeadOrHelmetHit(const FHitResult& Hit) const
{
    if (MinerHelmet && !MinerHelmet->IsDropped() && Hit.GetComponent() == MinerHelmet)
        return true;
    if (Hit.BoneName == TEXT("Head") || Hit.BoneName == TEXT("head_end") || Hit.BoneName == TEXT("headfront"))
        return true;
    if (!Hit.BoneName.IsNone() && GetMesh() && GetMesh()->BoneIsChildOf(Hit.BoneName, TEXT("Head")))
        return true;
    return false;
}

void AMinerZombie::OnHelmetDetachedStateChanged(bool bDetached)
{
    if (HeadlampLight) HeadlampLight->SetVisibility(!bDetached && State != ENurseState::Dead);
    if (!bDetached || bHelmetCapsuleAdapted) return;
    bHelmetCapsuleAdapted = true;
    if (UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        const float OldHalfHeight = Cap->GetUnscaledCapsuleHalfHeight();
        const float BareRadius = BareSkullCapsuleRadius;
        const float BareHalfHeight = BareSkullCapsuleHalfHeight;
        if (OldHalfHeight > BareHalfHeight + 0.1f)
        {
            const float DeltaZ = OldHalfHeight - BareHalfHeight;
            Cap->SetCapsuleSize(BareRadius, BareHalfHeight, true);
            // Keep capsule bottom at identical floor elevation so feet never hop when helmet drops!
            if (HasAuthority() && State != ENurseState::Dead)
                AddActorWorldOffset(FVector(0.f, 0.f, -DeltaZ), false, nullptr, ETeleportType::TeleportPhysics);
            AlignVisual();
        }
    }
}

void AMinerZombie::MulticastHelmetDeflect_Implementation(FVector_NetQuantize Point)
{
    if (GetNetMode() == NM_DedicatedServer || !HelmetDeflectSound) return;
    UGameplayStatics::PlaySoundAtLocation(this, HelmetDeflectSound, Point, 1.05f, FMath::FRandRange(1.04f, 1.16f), 0.f, GetCachedSoundAttenuation(1800.f));
}

UFatZombieAnimInstance* AMinerZombie::GetBlendedAnimation()
{
    if (!Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    return Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
}

UAnimSequence* AMinerZombie::PickRandomVariant(const TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Fallback, TObjectPtr<UAnimSequence>& InOutLast)
{
    TArray<UAnimSequence*, TInlineAllocator<8>> Valid;
    for (const auto& Entry : Pool)
        if (Entry) Valid.Add(Entry.Get());
    if (Valid.IsEmpty()) return Fallback;
    if (Valid.Num() == 1) { InOutLast = Valid[0]; return Valid[0]; }
    int32 Pick = FMath::RandRange(0, Valid.Num() - 1);
    if (Valid[Pick] == InOutLast.Get()) Pick = (Pick + 1 + FMath::RandRange(0, Valid.Num() - 2)) % Valid.Num();
    InOutLast = Valid[Pick];
    return Valid[Pick];
}

void AMinerZombie::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (bEmerging && State != ENurseState::Dead)
        return;
    if (State == ENurseState::Attack)
    {
        bMinerMeleeConsumed = false;
        bSwingSoundPlayed = false;
        ActiveAttackTime = 0.f;
    }
    if (State == ENurseState::Idle && !IdleVariants.IsEmpty())
        Clip = PickRandomVariant(IdleVariants, Clip, LastIdleVariant);
    else if (State == ENurseState::Chase && !WalkVariants.IsEmpty())
        Clip = PickRandomVariant(WalkVariants, Clip, LastWalkVariant);
    else if (State == ENurseState::Attack && !AttackVariants.IsEmpty())
        Clip = PickRandomVariant(AttackVariants, Clip, LastAttackVariant);
    else if (State == ENurseState::Stagger && !StaggerVariants.IsEmpty())
        Clip = PickRandomVariant(StaggerVariants, Clip, LastStaggerVariant);

    if (auto* Animation = GetBlendedAnimation())
        Animation->TransitionTo(Clip, bLoop, !bLoop, AnimationBlendSeconds);
}

void AMinerZombie::SetAttackAnimationTime(float Seconds)
{
    ActiveAttackTime = Seconds;
    if (auto* Animation = GetBlendedAnimation()) Animation->SetCombatTime(Seconds);
    if (State == ENurseState::Attack && !bSwingSoundPlayed && Seconds >= SwingSoundTime)
    {
        bSwingSoundPlayed = true;
        if (GetNetMode() != NM_DedicatedServer && SwingAttackSound)
        {
            UGameplayStatics::PlaySoundAtLocation(this, SwingAttackSound, GetActorLocation() + FVector(0.f, 0.f, 125.f), 1.f, FMath::FRandRange(0.96f, 1.05f), 0.f, GetCachedSoundAttenuation(1500.f));
        }
    }
}

void AMinerZombie::SetWalkAnimationRate(float Rate)
{
    if (auto* Animation = GetBlendedAnimation())
    {
        // Floor at 0.35x during deceleration so Walk NEVER freezes dead on one mid-stride frame!
        // Sustained zero speed (>= 0.18s) cleanly transitions to Idle in Tick().
        const float SpeedRatio = GetVelocity().Size2D() / FMath::Max(1.f, AnimationWalkSpeed);
        Animation->SetLocomotionRate(FMath::Clamp(SpeedRatio, 0.35f, 2.2f));
    }
}

bool AMinerZombie::HasMeleeSight(const AActor* Actor) const
{
    if (!IsValid(Actor) || !GetWorld()) return false;
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(MinerMeleeSight), false, this);
    Params.AddIgnoredActor(Actor);
    Params.AddIgnoredActor(MonsterTargeting::ContactBody(Cast<APawn>(Actor)));
    const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 85.f);
    const FVector Aim = VillageDefenseCombat::Aim(Actor, GetActorLocation());
    if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, Aim, ECC_Visibility, Params)) return true;
    // Fellow monsters standing in front never blind a miner's melee sight!
    if (const auto* Blocker = Cast<APawn>(Hit.GetActor()); Blocker && !Blocker->IsPlayerControlled() && Blocker->FindComponentByClass<UMonsterCombatComponent>())
        return true;
    return false;
}

void AMinerZombie::TryMinerMelee()
{
    if (bMinerMeleeConsumed || !HasAuthority()) return;
    APawn* Victim = CombatTarget();
    if (!IsValid(Victim) || MonsterTargeting::IsDownedArtisan(Victim)) return;
    if (auto* Wall = VillageDefenseCombat::Blocking(this, Victim)) Victim = Wall;
    const float EffectiveReach = MonsterCombatTuning::AttackDistance(AttackRange) + MeleeReachGraceCM;
    if (IceWallCombat::ApplyMelee(this, Victim, EffectiveReach, AttackDamage, 0.48f))
    {
        bMinerMeleeConsumed = true;
        return;
    }
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const FVector Offset = Aim - GetActorLocation();
    if (Offset.Size2D() > EffectiveReach || FMath::Abs(Offset.Z) > 110.f ||
        FVector::DotProduct(GetActorForwardVector(), Offset.GetSafeNormal2D()) < 0.48f || !HasMeleeSight(Victim))
    {
        return;
    }
    bMinerMeleeConsumed = true;
    ApplyMeleeDamage(Victim);
    ++SuccessfulHits;
}

void AMinerZombie::ProcessAttackContact(float Previous, float Current)
{
    if (Previous <= ContactEnd && Current >= ContactTime) TryMinerMelee();
}

float AMinerZombie::ApplyMeleeDamage(APawn* Victim)
{
    const auto* VictimHealth = Victim ? Victim->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const float HealthBefore = VictimHealth ? VictimHealth->Health : 0.f;
    const float Applied = Super::ApplyMeleeDamage(Victim);
    if (Applied > 0.f && MeleeKnockbackSpeed > 0.f && IsValid(Victim) &&
        (!VictimHealth || (!VictimHealth->IsDead() && VictimHealth->Health < HealthBefore)))
    {
        if (auto* VictimChar = Cast<ACharacter>(Victim))
        {
            const FVector PushDir = (VictimChar->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
            if (!PushDir.IsNearlyZero())
                VictimChar->LaunchCharacter(PushDir * MeleeKnockbackSpeed + FVector(0.f, 0.f, MeleeKnockbackLift), false, false);
        }
    }
    return Applied;
}

float AMinerZombie::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    IncomingHitDirection = -GetActorForwardVector();
    if (Event.IsOfType(FPointDamageEvent::ClassID))
        IncomingHitDirection = static_cast<const FPointDamageEvent&>(Event).ShotDirection;
    else if (Causer)
        IncomingHitDirection = GetActorLocation() - Causer->GetActorLocation();

    // Hard-Hat Passive: shooting the helmet OR head while wearing the safety helmet blocks 1 headshot completely,
    // knocks the physical hard hat onto the ground, shrinks head/capsule collision to bare skull, and plays steel clang!
    if (HasAuthority() && State != ENurseState::Dead && Damage > 0.f && bHelmetBlocksFirstHeadshot &&
        Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& Pt = static_cast<const FPointDamageEvent&>(Event);
        const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
        const bool bHelmetIntact = MinerHelmet && !MinerHelmet->IsDropped();
        const bool bWithinShotgunBurstGrace = !bHelmetIntact && (Now <= HelmetBlockGraceUntil);
        if ((bHelmetIntact || bWithinShotgunBurstGrace) && IsHeadOrHelmetHit(Pt.HitInfo))
        {
            if (bHelmetIntact)
            {
                FVector Dir = Pt.ShotDirection.GetSafeNormal();
                if (Dir.IsNearlyZero() && Causer) Dir = (Pt.HitInfo.ImpactPoint - Causer->GetActorLocation()).GetSafeNormal();
                const FVector ImpactLoc = Pt.HitInfo.bBlockingHit ? FVector(Pt.HitInfo.ImpactPoint) : MinerHelmet->GetComponentLocation();
                MinerHelmet->DetachFromHit(Dir, ImpactLoc, GetVelocity());
                // Short 60ms multi-pellet shotgun grace so one shotgun blast doesn't bypass the passive on pellet #2!
                HelmetBlockGraceUntil = Now + 0.06;
                MulticastHelmetDeflect(ImpactLoc);
                if (auto* AI = Cast<AMonsterAIController>(GetController()))
                    AI->RememberDamage(EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer));
            }
            return 0.f;
        }
    }

    return Super::TakeDamage(Damage, Event, EventInstigator, Causer);
}

void AMinerZombie::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    if (!HitVariants.IsEmpty()) Clip = PickRandomVariant(HitVariants, Clip, LastHitVariant);
    if (auto* Animation = GetBlendedAnimation())
        Animation->BeginHitReaction(Clip, Combat->IsParryReaction() ? Combat->GetParryDirection() : IncomingHitDirection, Combat->IsParryReaction());
}

void AMinerZombie::SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining)
{
    const float ReactionElapsed = Combat->IsParryReaction() ? FMath::Max(0.f, Elapsed - 0.1f) : Elapsed;
    if (auto* Animation = GetBlendedAnimation()) Animation->SetHitReactionTime(ReactionElapsed, Remaining);
}

void AMinerZombie::ReleaseMeshPropWithPhysics(UStaticMeshComponent* Prop, FName HandBone, float MassKg)
{
    if (!Prop || !Prop->GetStaticMesh() || !Prop->IsVisible()) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        Prop->SetVisibility(false);
        Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        return;
    }
    FTransform Release = Prop->GetComponentTransform();
    FVector Linear = GetVelocity() * 0.5f;
    FVector Angular = FVector::ZeroVector;
    if (const auto* Hand = GetMesh()->GetBodyInstance(HandBone); Hand && Hand->IsInstanceSimulatingPhysics())
    {
        Linear = Hand->GetUnrealWorldVelocityAtPoint(Release.GetLocation());
        Angular = Hand->GetUnrealWorldAngularVelocityInRadians();
    }
    Prop->BodyInstance.bAutoWeld = false;
    Prop->SetMobility(EComponentMobility::Movable);
    Prop->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    Prop->SetWorldTransform(Release, false, nullptr, ETeleportType::TeleportPhysics);
    Prop->SetCollisionProfileName(TEXT("PhysicsActor"));
    Prop->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    Prop->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Prop->SetEnableGravity(true);
    Prop->SetLinearDamping(0.15f);
    Prop->SetAngularDamping(0.35f);
    Prop->SetMassOverrideInKg(NAME_None, MassKg, true);
    Prop->BodyInstance.SetUseCCD(true);
    Prop->BodyInstance.SetMaxDepenetrationVelocity(80.f);
    Prop->SetSimulatePhysics(true);
    Prop->SetPhysicsLinearVelocity(Linear);
    Prop->SetPhysicsAngularVelocityInRadians(Angular);
    Prop->WakeAllRigidBodies();
}

void AMinerZombie::ReleaseEquipmentOnDeath()
{
    if (!bPrimaryWeaponDropped && PrimaryWeaponMesh)
    {
        bPrimaryWeaponDropped = true;
        ReleaseMeshPropWithPhysics(PrimaryWeaponMesh, TEXT("RightHand"), 3.2f);
    }
}

void AMinerZombie::ComputeDeathMomentum(FVector& OutExtraLinear, FVector& OutAngular) const
{
    const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
    FVector PushDir = FVector(ReplicatedDeathPushDir).GetSafeNormal2D();
    if (PushDir.IsNearlyZero())
    {
        const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
        PushDir = !Hit2D.IsNearlyZero() ? (BackDir * 0.72f + Hit2D * 0.28f).GetSafeNormal2D() : BackDir;
    }
    if (PushDir.IsNearlyZero()) PushDir = BackDir;

    // Wall-clearance scale: prevent blasting corpses into solid walls right behind the zombie.
    float WallScale = 1.f;
    if (UWorld* World = GetWorld())
    {
        FHitResult WallHit;
        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(MinerDeathWallGuard), false, this);
        const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 75.f);
        if (World->LineTraceSingleByObjectType(WallHit, Start, Start + PushDir * 120.f, Objects, Query))
            WallScale = FMath::Clamp((WallHit.Distance - 30.f) / 90.f, 0.15f, 1.f);
    }

    OutExtraLinear = PushDir * (FMath::Clamp(RagdollImpulseSpeed, 0.f, 300.f) * WallScale);
    OutAngular = FVector::CrossProduct(FVector::UpVector, PushDir) * (1.15f * WallScale);
}

void AMinerZombie::StartDeathPresentation()
{
    bEmerging = false;
    if (GetMesh()) GetMesh()->SetBoundsScale(1.f);
    if (HeadlampLight) HeadlampLight->SetVisibility(false);
    if (MinerHelmet) MinerHelmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetSimulatePhysics(false);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    if (HasAuthority())
    {
        const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
        const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
        const FVector BlendDir = (!Hit2D.IsNearlyZero() && FVector::DotProduct(BackDir, Hit2D) > -0.2f)
            ? (BackDir * 0.72f + Hit2D * 0.28f).GetSafeNormal2D() : BackDir;
        ReplicatedDeathPushDir = BlendDir.IsNearlyZero() ? BackDir : BlendDir;
        if (!DeathVariants.IsEmpty())
        {
            UAnimSequence* Chosen = PickRandomVariant(DeathVariants, DeathClip, LastDeathVariant);
            const int32 FoundIdx = DeathVariants.IndexOfByKey(Chosen);
            ReplicatedDeathVariant = FoundIdx != INDEX_NONE ? static_cast<uint8>(FoundIdx) : 0;
            DeathClip = Chosen;
        }
        ForceNetUpdate();
    }
    else if (DeathVariants.IsValidIndex(ReplicatedDeathVariant) && DeathVariants[ReplicatedDeathVariant])
    {
        DeathClip = DeathVariants[ReplicatedDeathVariant];
    }

    if (DeathClip)
        if (auto* Animation = GetBlendedAnimation())
            Animation->TransitionTo(DeathClip, false, false, AnimationBlendSeconds);
    if (!bDeathRagdoll) return;

    float HandoffFrac = FMath::Clamp(DeathRagdollFraction, 0.25f, 0.80f);
    // If dying with back right up against a solid wall, engage Chaos ragdoll earlier so body slumps against wall cleanly!
    if (UWorld* World = GetWorld())
    {
        FHitResult BackHit;
        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(MinerDeathBackWall), false, this);
        const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 75.f);
        const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
        if (World->LineTraceSingleByObjectType(BackHit, Start, Start + BackDir * 105.f, Objects, Query))
            HandoffFrac = FMath::Lerp(0.32f, HandoffFrac, FMath::Clamp((BackHit.Distance - 25.f) / 80.f, 0.f, 1.f));
    }

    ActiveDeathHandoffTime = DeathClip ? DeathClip->GetPlayLength() * HandoffFrac : FMath::Max(0.f, RagdollDelay);
    if (ActiveDeathHandoffTime > 0.f)
        GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::StartDeathRagdoll, ActiveDeathHandoffTime, false);
    else
        StartDeathRagdoll();
}

void AMinerZombie::StartDeathRagdoll()
{
    if (State != ENurseState::Dead || bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    const auto* Physics = BodyMesh->GetPhysicsAsset();
    const bool bHasPhysicsRoot = Physics && (
        Physics->FindBodyIndex(TEXT("Hips")) != INDEX_NONE ||
        Physics->FindBodyIndex(TEXT("MinerZombieRoot")) != INDEX_NONE ||
        Physics->FindBodyIndex(TEXT("ForemanZombieRoot")) != INDEX_NONE);
    if (!bHasPhysicsRoot || Physics->ConstraintSetup.IsEmpty())
    {
        ReleaseEquipmentOnDeath();
        UE_LOG(LogTemp, Error, TEXT("MINER_RAGDOLL_ASSET_MISSING %s: run PrepareCombatPhysics"), *GetName());
        return;
    }
    const float HandoffTime = ActiveDeathHandoffTime > 0.f ? ActiveDeathHandoffTime
        : (DeathClip ? DeathClip->GetPlayLength() * FMath::Clamp(DeathRagdollFraction, 0.25f, 0.80f) : 0.f);
    if (DeathClip)
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->HoldClipAtTime(HandoffTime);
            BodyMesh->TickAnimation(0.f, false);
        }
    BodyMesh->RefreshBoneTransforms();

    // Ground-clearance guard: trace real terrain under the dying body so Chaos ragdoll NEVER spawns submerged below slopes/floors!
    if (UWorld* World = GetWorld())
    {
        const FVector PelvisLoc = BodyMesh->GetBoneLocation(TEXT("Hips"));
        FHitResult FloorHit;
        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(MinerRagdollGroundGuard), false, this);
        if (World->LineTraceSingleByObjectType(FloorHit, PelvisLoc + FVector(0.f, 0.f, 120.f), PelvisLoc - FVector(0.f, 0.f, 220.f), Objects, Query))
        {
            double LowestBoneZ = TNumericLimits<double>::Max();
            for (const TCHAR* CheckBone : {TEXT("Hips"), TEXT("Spine02"), TEXT("Spine01"), TEXT("Spine"), TEXT("Head"), TEXT("LeftFoot"), TEXT("RightFoot")})
            {
                if (BodyMesh->GetBoneIndex(CheckBone) != INDEX_NONE)
                    LowestBoneZ = FMath::Min(LowestBoneZ, BodyMesh->GetBoneLocation(CheckBone).Z);
            }
            const double MinAllowedZ = FloorHit.ImpactPoint.Z + 7.5;
            if (LowestBoneZ < MinAllowedZ && LowestBoneZ > FloorHit.ImpactPoint.Z - 120.0)
            {
                BodyMesh->AddWorldOffset(FVector(0.f, 0.f, static_cast<float>(MinAllowedZ - LowestBoneZ)), false, nullptr, ETeleportType::TeleportPhysics);
                BodyMesh->RefreshBoneTransforms();
            }
        }
    }

    FVector ExtraLinear = FVector::ZeroVector;
    FVector ExtraAngular = FVector::ZeroVector;
    ComputeDeathMomentum(ExtraLinear, ExtraAngular);

    ReleaseEquipmentOnDeath();
    if (HasAuthority() && Knockdown)
    {
        Knockdown->StartDeath(DeathClip, HandoffTime, ExtraLinear, ExtraAngular);
        bRagdollActive = BodyMesh->IsSimulatingPhysics();
        return;
    }
    // Non-authority client ragdoll parity: inherit identical backward momentum & pitch angular velocity!
    FVector ClientVel = ExtraLinear;
    if (DeathClip && HandoffTime > 0.01f && BodyMesh->GetSkeletalMeshAsset())
    {
        const FVector PrevPelvis = BodyMesh->GetBoneLocation(TEXT("Hips"));
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->HoldClipAtTime(FMath::Max(0.f, HandoffTime - 1.f / 30.f));
            BodyMesh->TickAnimation(0.f, false);
            BodyMesh->RefreshBoneTransforms();
            const FVector EarlierPelvis = BodyMesh->GetBoneLocation(TEXT("Hips"));
            Animation->HoldClipAtTime(HandoffTime);
            BodyMesh->TickAnimation(0.f, false);
            BodyMesh->RefreshBoneTransforms();
            FVector ClipVel = ((PrevPelvis - EarlierPelvis) * 30.f).GetClampedToMaxSize(360.f);
            ClipVel.Z = FMath::Min(0.0, ClipVel.Z);
            FVector Horiz(ClipVel.X + ExtraLinear.X, ClipVel.Y + ExtraLinear.Y, 0.0);
            Horiz = Horiz.GetClampedToMaxSize(420.0);
            ClientVel = FVector(Horiz.X, Horiz.Y, ClipVel.Z);
        }
    }
    BodyMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    BodyMesh->SetCollisionProfileName(TEXT("Ragdoll"));
    BodyMesh->SetCollisionObjectType(ECC_Pawn);
    BodyMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    BodyMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    BodyMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    BodyMesh->UpdateKinematicBonesToAnim(BodyMesh->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);
    MonsterRagdollPhysics::AlignContainerRoot(BodyMesh, TEXT("Hips"));
    MonsterRagdollPhysics::RelaxJointDrives(BodyMesh);
    BodyMesh->bPauseAnims = true;
    BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    BodyMesh->SetAllBodiesSimulatePhysics(true);
    BodyMesh->SetSimulatePhysics(true);
    BodyMesh->SetAllBodiesPhysicsBlendWeight(1.f);
    FMonsterRagdollHandoff ClientHandoff;
    MonsterRagdollPhysics::BeginHandoff(BodyMesh, TEXT("Hips"), ClientVel, ExtraAngular, ClientHandoff);
    bRagdollActive = true;
    GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::FreezeDeathRagdoll, 4.5f, false);
}

void AMinerZombie::FreezeDeathRagdoll()
{
    if (State != ENurseState::Dead || !bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    if (!BodyMesh) return;
    BodyMesh->PutAllRigidBodiesToSleep();
    BodyMesh->SetSimulatePhysics(false);
    BodyMesh->SetAllBodiesSimulatePhysics(false);
    BodyMesh->SetAllBodiesPhysicsBlendWeight(0.f);
    GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
}

void AMinerZombie::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(DeathRagdollTimer);
    Super::EndPlay(Reason);
}
