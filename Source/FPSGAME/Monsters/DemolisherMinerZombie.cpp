#include "DemolisherMinerZombie.h"
#include "DemolisherBombProjectile.h"
#include "ExplosiveWarningSubsystem.h"
#include "FatZombieAnimInstance.h"
#include "MonsterCombatTuning.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

ADemolisherMinerZombie::ADemolisherMinerZombie(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("DemolisherMinerZombie"));

    // Lv6 Elite stats aligned with game-dev bombZombie + MineZombies AI cadence
    Level = 6;
    Rank = EMonsterRank::Elite;
    MaxHealth = Health = 600.f;
    AttackDamage = 34.f; // Plan A close-quarters shove/bash damage (primary threat is 72 AoE bomb & 115 death self-destruct)
    WalkSpeed = 195.f;
    AnimationWalkSpeed = 135.f;
    AggroRadius = 2200.f;
    LeashRadius = 4200.f;
    AttackRange = MonsterCombatTuning::UnarmedMeleeRange; // 145 * 1.5 = 217.5 cm close shove trigger (matches <240 cm)
    MeleeReachGraceCM = 28.f;
    ContactTime = 0.44f;
    ContactEnd = 0.62f;
    SwingSoundTime = 0.36f;
    RecoveryTime = ShoveRecoveryTime;
    ExperienceReward = 260;
    // Strong Plan A knockback pushes rushing players back out to bomb-throw range!
    MeleeKnockbackSpeed = 540.f;
    MeleeKnockbackLift = 155.f;
    bHelmetBlocksFirstHeadshot = true; // User Decision #1: same SM_MinerHelmet passive & drop
    ArcPathing.ArcStrength = 0.22f;
    AttackSound = nullptr;
    // Ranged-repositioning elite: extra-clean non-overlapping stride & restrained idle/chase audio.
    IdleVoiceVolume = 0.54f;
    ChaseSoundCooldown = 10.0f;
    ChaseSoundVolume = 0.30f;
    StepStrideDistanceCM = 98.f;
    MinStepIntervalSeconds = 0.48f;
    StepSoundVolume = 0.24f;
    if (BodyVoice) BodyVoice->VolumeMultiplier = IdleVoiceVolume;

    // Modular attachable gear (zero re-rigging of SK_MinerZombie_Base!)
    ChestHarnessMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChestHarnessMesh"));
    ChestHarnessMesh->SetupAttachment(GetMesh());
    ChestHarnessMesh->SetMobility(EComponentMobility::Movable);
    ChestHarnessMesh->BodyInstance.bAutoWeld = false;
    ChestHarnessMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ChestHarnessMesh->SetGenerateOverlapEvents(false);
    ChestHarnessMesh->SetCanEverAffectNavigation(false);
    ChestHarnessMesh->bAffectDistanceFieldLighting = false;
    ChestHarnessMesh->SetVisibleInRayTracing(false);
    ChestHarnessMesh->SetCullDistance(5000.f);

    WaistRigMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WaistRigMesh"));
    WaistRigMesh->SetupAttachment(GetMesh());
    WaistRigMesh->SetMobility(EComponentMobility::Movable);
    WaistRigMesh->BodyInstance.bAutoWeld = false;
    WaistRigMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WaistRigMesh->SetGenerateOverlapEvents(false);
    WaistRigMesh->SetCanEverAffectNavigation(false);
    WaistRigMesh->bAffectDistanceFieldLighting = false;
    WaistRigMesh->SetVisibleInRayTracing(false);
    WaistRigMesh->SetCullDistance(5000.f);

    SelfDestructWarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("SelfDestructWarningRing"));
    SelfDestructWarningRing->SetupAttachment(RootComponent);
    SelfDestructWarningRing->SetAbsolute(true, true, true);
    SelfDestructWarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SelfDestructWarningRing->SetGenerateOverlapEvents(false);
    SelfDestructWarningRing->SetCanEverAffectNavigation(false);
    SelfDestructWarningRing->SetCastShadow(false);
    SelfDestructWarningRing->bReceivesDecals = false;
    SelfDestructWarningRing->SetVisibleInRayTracing(false);
    SelfDestructWarningRing->bAffectDistanceFieldLighting = false;
    SelfDestructWarningRing->SetCullDistance(5500.f);
    SelfDestructWarningRing->SetVisibility(false);

    SelfDestructFlareLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SelfDestructFlareLight"));
    SelfDestructFlareLight->SetupAttachment(WaistRigMesh);
    SelfDestructFlareLight->SetRelativeLocation(FVector(12.f, 0.f, 8.f));

    SelfDestructFuseAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("SelfDestructFuseAudio"));
    SelfDestructFuseAudio->SetupAttachment(WaistRigMesh);
    SelfDestructFuseAudio->SetAutoActivate(false);
    SelfDestructFuseAudio->bAutoDestroy = false;
    SelfDestructFuseAudio->bOverrideAttenuation = true;
    FSoundAttenuationSettings Atten;
    Atten.bAttenuate = true;
    Atten.bSpatialize = true;
    Atten.DistanceAlgorithm = EAttenuationDistanceModel::Linear;
    Atten.AttenuationShapeExtents = FVector(180.f);
    Atten.FalloffDistance = 1400.f;
    SelfDestructFuseAudio->SetAttenuationOverrides(Atten);

    ConfigureEquipmentLights();
}

void ADemolisherMinerZombie::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    AMinerZombie::GatherSharedBasePaths(Out, bIncludeVisuals);
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Idle.A_Demolisher_Idle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Idle_B.A_Demolisher_Idle_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Walk.A_Demolisher_Walk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Walk_B.A_Demolisher_Walk_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Throw.A_Demolisher_Throw")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Throw_B.A_Demolisher_Throw_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Shove.A_Demolisher_Shove")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Shove_B.A_Demolisher_Shove_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_DeathDetonate.A_Demolisher_DeathDetonate")));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_DemolisherMiner_Body.M_DemolisherMiner_Body")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_DemolisherMiner_Head.M_DemolisherMiner_Head")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_DemolisherMiner_Hand.M_DemolisherMiner_Hand")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherDynamite.SM_DemolisherDynamite")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherDynamite_Projectile.SM_DemolisherDynamite_Projectile")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherChestHarness.SM_DemolisherChestHarness")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherWaistRig.SM_DemolisherWaistRig")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick.S_MeleeHit_Quick")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Audio/QuickCombat20260918/S_QuickCombatSwing.S_QuickCombatSwing")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Death.S_LanternMiner_Death")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/FireMagic20260921/S_MeteorBurn.S_MeteorBurn")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/BellowSacLobber/V04/Audio/S_BellowContact.S_BellowContact")));
    }
}

void ADemolisherMinerZombie::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();
    EnsureMinerSharedBodyAndBaseClips();

    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.AddUnique(Seq); };
    if (!IdleClip)
    {
        UAnimSequence* IdleA = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Idle.A_Demolisher_Idle"));
        UAnimSequence* IdleB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Idle_B.A_Demolisher_Idle_B"));
        IdleClip = IdleA; IdleVariants.Reset(); AddIfValid(IdleVariants, IdleA); AddIfValid(IdleVariants, IdleB);
    }
    if (!WalkClip)
    {
        UAnimSequence* WalkA = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Walk.A_Demolisher_Walk"));
        UAnimSequence* WalkB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Walk_B.A_Demolisher_Walk_B"));
        WalkClip = WalkA; WalkVariants.Reset(); AddIfValid(WalkVariants, WalkA); AddIfValid(WalkVariants, WalkB);
    }
    if (!ThrowClip)
    {
        UAnimSequence* ThrowA = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Throw.A_Demolisher_Throw"));
        UAnimSequence* ThrowB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Throw_B.A_Demolisher_Throw_B"));
        ThrowClip = ThrowA; ThrowVariants.Reset(); AddIfValid(ThrowVariants, ThrowA); AddIfValid(ThrowVariants, ThrowB);
    }
    if (!ShoveClip)
    {
        UAnimSequence* ShoveA = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Shove.A_Demolisher_Shove"));
        UAnimSequence* ShoveB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_Shove_B.A_Demolisher_Shove_B"));
        ShoveClip = ShoveA; AttackClip = ShoveA; ShoveVariants.Reset(); AddIfValid(ShoveVariants, ShoveA); AddIfValid(ShoveVariants, ShoveB);
    }
    if (!DeathDetonateClip)
    {
        UAnimSequence* DeathDet = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Animations/A_Demolisher_DeathDetonate.A_Demolisher_DeathDetonate"));
        DeathDetonateClip = DeathDet ? DeathDet : DeathClip.Get();
    }
    AttackVariants.Reset();

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (!DemolisherBodyMaterial)
            DemolisherBodyMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_DemolisherMiner_Body.M_DemolisherMiner_Body"));
        if (!DemolisherHeadMaterial)
            DemolisherHeadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_DemolisherMiner_Head.M_DemolisherMiner_Head"));
        if (!DemolisherHandMaterial)
            DemolisherHandMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_DemolisherMiner_Hand.M_DemolisherMiner_Hand"));
        if (!SelfDestructRingMaterial)
            SelfDestructRingMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone"));
        if (SelfDestructWarningRing && SelfDestructRingMaterial)
            SelfDestructWarningRing->SetMaterial(0, SelfDestructRingMaterial);
        if (PrimaryWeaponMesh && !PrimaryWeaponMesh->GetStaticMesh())
        {
            if (UStaticMesh* DynAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherDynamite.SM_DemolisherDynamite")))
                PrimaryWeaponMesh->SetStaticMesh(DynAsset);
        }
        if (ChestHarnessMesh && !ChestHarnessMesh->GetStaticMesh())
        {
            if (UStaticMesh* ChestAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherChestHarness.SM_DemolisherChestHarness")))
                ChestHarnessMesh->SetStaticMesh(ChestAsset);
        }
        if (WaistRigMesh && !WaistRigMesh->GetStaticMesh())
        {
            if (UStaticMesh* WaistAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherWaistRig.SM_DemolisherWaistRig")))
                WaistRigMesh->SetStaticMesh(WaistAsset);
        }
        if (!StepSoundA)
        {
            if (USoundBase* WalkSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")))
                { StepSoundA = WalkSfx; StepSoundB = WalkSfx; }
        }
        if (!ThrowSound)
            ThrowSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw"));
        if (!ShoveSound)
        {
            ShoveSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick.S_MeleeHit_Quick"));
            SwingAttackSound = ShoveSound;
        }
        if (!ShoveSwingSound)
            ShoveSwingSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/QuickCombat20260918/S_QuickCombatSwing.S_QuickCombatSwing"));
        if (!NurseDeathSound)
            NurseDeathSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Death.S_LanternMiner_Death"));
        if (!FuseCountdownSound)
            FuseCountdownSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Skills/FireMagic20260921/S_MeteorBurn.S_MeteorBurn"));
    }

    AlignVisual();
    AttachEquipment();
}

void ADemolisherMinerZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ADemolisherMinerZombie, AttackCue);
    DOREPLIFETIME(ADemolisherMinerZombie, DeathDetonateStartServerTime);
    DOREPLIFETIME(ADemolisherMinerZombie, DeathDetonateAtServerTime);
    DOREPLIFETIME(ADemolisherMinerZombie, bDeathDetonated);
}

void ADemolisherMinerZombie::AlignVisual()
{
    Super::AlignVisual();
    if (DemolisherBodyMaterial) GetMesh()->SetMaterial(0, DemolisherBodyMaterial);
    if (DemolisherHeadMaterial) GetMesh()->SetMaterial(1, DemolisherHeadMaterial);
    if (DemolisherHandMaterial) GetMesh()->SetMaterial(2, DemolisherHandMaterial);
}

void ADemolisherMinerZombie::AttachEquipment()
{
    Super::AttachEquipment();
    if (!VisualMesh) return;
    const FVector Forward = GetMeshRefForward2D(VisualMesh);
    const FVector Up = FVector::UpVector;
    const FQuat UprightQ = FRotationMatrix::MakeFromXZ(Forward, Up).ToQuat();

    FTransform Spine01T;
    if (ChestHarnessMesh && GetMeshRefBoneTransform(VisualMesh, TEXT("Spine01"), Spine01T))
    {
        const FTransform LocalChest = FTransform(UprightQ, Spine01T.GetLocation()).GetRelativeTransform(Spine01T);
        if (ChestHarnessMesh->GetAttachSocketName() != TEXT("Spine01"))
            ChestHarnessMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("Spine01"));
        ChestHarnessMesh->SetRelativeTransform(LocalChest);
    }

    FTransform HipsT;
    if (WaistRigMesh && GetMeshRefBoneTransform(VisualMesh, TEXT("Hips"), HipsT))
    {
        const FTransform LocalWaist = FTransform(UprightQ, HipsT.GetLocation()).GetRelativeTransform(HipsT);
        if (WaistRigMesh->GetAttachSocketName() != TEXT("Hips"))
            WaistRigMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("Hips"));
        WaistRigMesh->SetRelativeTransform(LocalWaist);
    }

    // Refine RightHand dynamite bundle grip orientation (compact bundle centered cleanly in 5-finger palm pocket)
    FTransform RHandT, RMidT, RIdxT, RPnkT;
    if (PrimaryWeaponMesh &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("RightHand"), RHandT) &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandMiddle1"), RMidT) &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandIndex1"), RIdxT) &&
        GetMeshRefBoneTransform(VisualMesh, TEXT("RightHandPinky1"), RPnkT))
    {
        const FVector Hx = (RMidT.GetLocation() - RHandT.GetLocation()).GetSafeNormal();
        const FVector RadRaw = RIdxT.GetLocation() - RPnkT.GetLocation();
        const FVector Hy = (RadRaw - Hx * FVector::DotProduct(RadRaw, Hx)).GetSafeNormal();
        FVector Hz = FVector::CrossProduct(Hx, Hy).GetSafeNormal();
        if (FVector::DotProduct(Hz, Up) < 0.f) Hz = -Hz;
        const FVector PalmPos = RHandT.GetLocation() + Hx * 7.55f + Hy * 0.15f - Hz * 2.85f;
        const FVector PropZ = (Hy * 0.90f + Hx * 0.43f).GetSafeNormal();
        const FVector PropX = (Hx * 0.90f - Hy * 0.43f).GetSafeNormal();
        const FQuat DynRot = FRotationMatrix::MakeFromXZ(PropX, PropZ).ToQuat();
        PrimaryWeaponMesh->SetRelativeTransform(FTransform(DynRot, PalmPos).GetRelativeTransform(RHandT));
    }
}

void ADemolisherMinerZombie::ConfigureEquipmentLights()
{
    Super::ConfigureEquipmentLights();
    if (!SelfDestructFlareLight) return;
    SelfDestructFlareLight->SetMobility(EComponentMobility::Movable);
    SelfDestructFlareLight->SetCastShadows(false);
    SelfDestructFlareLight->SetCastVolumetricShadow(false);
    SelfDestructFlareLight->SetUseInverseSquaredFalloff(false);
    SelfDestructFlareLight->SetIntensityUnits(ELightUnits::Unitless);
    SelfDestructFlareLight->SetLightFalloffExponent(7.5f);
    SelfDestructFlareLight->SetInverseExposureBlend(0.76f);
    SelfDestructFlareLight->SetIntensity(0.f);
    SelfDestructFlareLight->SetLightColor(FLinearColor(1.0f, 0.36f, 0.08f));
    SelfDestructFlareLight->SetAttenuationRadius(680.f);
    SelfDestructFlareLight->SetSourceRadius(14.f);
    SelfDestructFlareLight->SetSoftSourceRadius(26.f);
    SelfDestructFlareLight->SetSpecularScale(0.20f);
    SelfDestructFlareLight->SetVolumetricScatteringIntensity(0.f);
    SelfDestructFlareLight->SetMaxDrawDistance(3800.f);
    SelfDestructFlareLight->SetMaxDistanceFadeRange(750.f);
    SelfDestructFlareLight->SetVisibility(false);
}

void ADemolisherMinerZombie::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (SelfDestructFlareLight)
        {
            SelfDestructFlareLight->SetVisibility(false);
            SelfDestructFlareLight->SetComponentTickEnabled(false);
        }
        return;
    }

    if (PrimaryWeaponMesh && PrimaryWeaponMesh->GetNumMaterials() > 4)
    {
        HandFuseEmberMID = PrimaryWeaponMesh->CreateAndSetMaterialInstanceDynamic(4);
        if (HandFuseEmberMID) HandFuseEmberMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 8.f);
    }
    if (WaistRigMesh && WaistRigMesh->GetNumMaterials() > 5)
    {
        WaistFuseEmberMID = WaistRigMesh->CreateAndSetMaterialInstanceDynamic(5);
        // Keep waist self-destruct fuses smoldering dark until fatal detonation countdown!
        if (WaistFuseEmberMID) WaistFuseEmberMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 0.4f);
    }

    // Late-join client state sync if spawning into relevancy while dead / counting down
    if (State == ENurseState::Dead)
    {
        if (bDeathDetonated)
        {
            if (ChestHarnessMesh) ChestHarnessMesh->SetVisibility(false);
            if (WaistRigMesh) WaistRigMesh->SetVisibility(false);
            if (PrimaryWeaponMesh) PrimaryWeaponMesh->SetVisibility(false);
        }
        else if (DeathDetonateStartServerTime > 0.0)
        {
            BeginSelfDestructCountdownVisuals();
        }
    }
}

void ADemolisherMinerZombie::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(SelfDestructTimer);
    UnregisterSelfDestructWarning();
    if (SelfDestructFuseAudio) SelfDestructFuseAudio->Stop();
    Super::EndPlay(Reason);
}

void ADemolisherMinerZombie::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    // Keep tracking target cleanly through overhand throw windup so the forward hurl faces the player at release.
    if (HasAuthority() && State == ENurseState::Attack && bActiveAttackIsThrow && !bBombReleased)
    {
        if (APawn* AimTarget = LockedThrowTarget.IsValid() ? LockedThrowTarget.Get() : CombatTarget())
            FaceCombatTarget(AimTarget, DeltaSeconds, 360.f);
    }

    // Defensive guard: if killed while knocked-down/ragdolled (when ANurseZombie skips StartDeathPresentation),
    // arm the 1.5s self-destruct countdown anyway so death self-destruct NEVER silently fails!
    if (HasAuthority() && State == ENurseState::Dead && DeathDetonateStartServerTime < 0.0 && !bDeathDetonated)
    {
        DeathDetonateStartServerTime = CurrentSyncedServerTime();
        DeathDetonateAtServerTime = -1.0;
        ForceNetUpdate();
        GetWorldTimerManager().SetTimer(SelfDestructTimer, this, &ADemolisherMinerZombie::ExecuteDeathSelfDestruct, FMath::Max(0.4f, SelfDestructDelay), false);
        BeginSelfDestructCountdownVisuals();
    }

    // Keep ground warning ring synced if Super::Tick lowered Demolisher onto lower stairs/slopes during countdown!
    if (IsSelfDestructCountingDown() && GetNetMode() != NM_DedicatedServer &&
        SelfDestructWarningRing && SelfDestructRingMaterial && SelfDestructWarningRing->IsVisible())
    {
        const float CurZ = GetActorLocation().Z;
        if (FMath::Abs(CurZ - LastWarningRingGroundZ) > 4.f)
        {
            LastWarningRingGroundZ = CurZ;
            ADemolisherBombProjectile::BuildGroundWarningSurface(
                GetWorld(), this, GetActorLocation(), FVector::UpVector, false, SelfDestructRadius, SelfDestructWarningRing);
        }
    }

    if (GetNetMode() == NM_DedicatedServer) return;

    FusePulseClock += DeltaSeconds;
    if (IsSelfDestructCountingDown())
    {
        const float P = SelfDestructProgress();
        if (SelfDestructWarningRing && SelfDestructWarningRing->IsVisible())
            ADemolisherBombProjectile::UpdateGroundWarningMaterial(SelfDestructWarningRing, P, 1.0f, SelfDestructRadius);
        const float Pulse = 0.5f + 0.5f * FMath::Sin(FusePulseClock * FMath::Lerp(10.f, 28.f, P) * 2.f * PI);
        if (WaistFuseEmberMID)
        {
            WaistFuseEmberMID->SetScalarParameterValue(TEXT("EmissiveBoost"), FMath::Lerp(22.f, 80.f, P) * (0.6f + 0.8f * Pulse));
            WaistFuseEmberMID->SetVectorParameterValue(TEXT("EmberColor"), FMath::Lerp(FLinearColor(1.0f, 0.30f, 0.04f), FLinearColor(1.0f, 0.90f, 0.45f), P * Pulse));
        }
        if (SelfDestructFlareLight)
        {
            SelfDestructFlareLight->SetVisibility(true);
            SelfDestructFlareLight->SetIntensity(FMath::Lerp(3.2f, 6.4f, P) * (0.65f + 0.65f * Pulse));
        }
        // Pooled high-intensity spark shower from waist rig during self-destruct countdown
        SparkAccum += DeltaSeconds;
        if (SparkAccum >= FMath::Lerp(0.065f, 0.025f, P))
        {
            SparkAccum = 0.f;
            if (auto* FX = GetWorld()->GetSubsystem<UFPSImpactFXSubsystem>())
            {
                for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
                {
                    const APlayerController* PC = It->Get();
                    if (PC && PC->IsLocalController() && PC->GetPawn())
                    {
                        if (auto* Cam = PC->GetPawn()->FindComponentByClass<UCameraComponent>())
                        {
                            const FVector WaistLoc = WaistRigMesh ? WaistRigMesh->GetComponentLocation() : GetActorLocation();
                            FX->ShedTorchEmbers(WaistLoc + FVector(0.f, 0.f, 6.f), FVector(0.f, 0.f, 160.f), Cam);
                        }
                        break;
                    }
                }
            }
        }
    }
    else if (State != ENurseState::Dead && HandFuseEmberMID)
    {
        // Brighter sparking fuse during throw windup, calm warm ember while holding
        const bool bLightingThrow = (State == ENurseState::Attack && bActiveAttackIsThrow && !bBombReleased);
        const float Boost = bLightingThrow
            ? (26.f + 16.f * FMath::Sin(FusePulseClock * 26.f))
            : (6.f + 2.5f * FMath::Sin(FusePulseClock * 7.f));
        HandFuseEmberMID->SetScalarParameterValue(TEXT("EmissiveBoost"), Boost);
    }
}

void ADemolisherMinerZombie::UpdateEquipmentVisuals(float DeltaSeconds)
{
    Super::UpdateEquipmentVisuals(DeltaSeconds);
}

void ADemolisherMinerZombie::SetDynamiteInHand(bool bVisible)
{
    if (State == ENurseState::Dead) bVisible = false;
    if (PrimaryWeaponMesh) PrimaryWeaponMesh->SetVisibility(bVisible);
}

void ADemolisherMinerZombie::ReleaseEquipmentOnDeath()
{
    // Demolisher's dynamite bundle & explosive rigs have zero static collision and are destroyed on death/detonation;
    // ALWAYS hide them so zero-collision props can NEVER detach and hang frozen in mid-air!
    bPrimaryWeaponDropped = true;
    if (PrimaryWeaponMesh) PrimaryWeaponMesh->SetVisibility(false);
    if (ChestHarnessMesh) ChestHarnessMesh->SetVisibility(false);
    if (WaistRigMesh) WaistRigMesh->SetVisibility(false);
}

bool ADemolisherMinerZombie::HasThrowSight(const APawn* Victim) const
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(DemolisherThrowSight), false, this);
    Query.AddIgnoredActor(Victim);
    Query.AddIgnoredActor(MonsterTargeting::ContactBody(Victim));
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const bool bBlocked = RangedAttackQuery::LineTraceSingle(GetWorld(), this, Hit, GetActorLocation() + FVector(0.f, 0.f, 95.f), Aim, ECC_Visibility, Query);
    const auto* Wall = Cast<AFPSIceWall>(Hit.GetActor());
    return !bBlocked || (Wall && Wall->IsSolid());
}

bool ADemolisherMinerZombie::CanShoveTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || !AttackCooldownReady()) return false;
    const float MaxDist = FMath::Max(ThrowMinRange, MonsterCombatTuning::AttackDistance(AttackRange));
    if (IceWallCombat::BlockingWall(this, Victim, MaxDist)) return true;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    return D <= MaxDist && FMath::Abs(Aim.Z - GetActorLocation().Z) < 130.f && HasThrowSight(Victim);
}

bool ADemolisherMinerZombie::CanThrowAt(APawn* Victim) const
{
    if (!IsValid(Victim) || !ThrowClip || !AttackCooldownReady()) return false;
    if (GetWorld()->GetTimeSeconds() < NextThrowAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    if (D < ThrowMinRange || D > ThrowMaxRange || FMath::Abs(Aim.Z - GetActorLocation().Z) > 460.f) return false;
    return HasThrowSight(Victim);
}

bool ADemolisherMinerZombie::CanAttackTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack) return false;
    return CanShoveTarget(Victim) || CanThrowAt(Victim);
}

float ADemolisherMinerZombie::CombatStoppingRange() const
{
    APawn* TargetPawn = CombatTarget();
    const bool bClearLane = !IsValid(TargetPawn) || HasThrowSight(TargetPawn);
    if (!bClearLane)
        return 70.f; // Sightline blocked by corner/prop: keep advancing until clear throw/shove lane!
    if (GetWorld() && GetWorld()->GetTimeSeconds() >= NextThrowAt)
        return FMath::Clamp(ThrowMaxRange * 0.68f, ThrowMinRange + 140.f, 1100.f);
    // While bomb throw cools down, maintain assertive mid-close pressure (520 cm); if player rushes inside 240 cm, triggers Plan A shove!
    return 520.f;
}

bool ADemolisherMinerZombie::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim)) return false;
    const bool bDoShove = CanShoveTarget(Victim);
    const bool bDoThrow = !bDoShove && CanThrowAt(Victim);
    if (!bDoShove && !bDoThrow) return false;

    bActiveAttackIsThrow = bDoThrow;
    bBombReleased = false;
    LockedThrowTarget = bDoThrow ? Victim : nullptr;
    LockedThrowAimLoc = bDoThrow ? VillageDefenseCombat::Aim(Victim, GetActorLocation()) : FVector::ZeroVector;
    const auto& ActivePool = bDoThrow ? ThrowVariants : ShoveVariants;
    const uint8 VarIdx = ActivePool.Num() > 1 ? static_cast<uint8>(FMath::RandRange(0, ActivePool.Num() - 1)) : 0;
    AttackClip = (ActivePool.IsValidIndex(VarIdx) && ActivePool[VarIdx])
        ? ActivePool[VarIdx].Get()
        : (bDoThrow ? ThrowClip.Get() : ShoveClip.Get());
    SwingAttackSound = bDoThrow ? ThrowSound : ShoveSound;
    SwingSoundTime = bDoThrow ? FMath::Max(0.15f, ThrowReleaseTime - 0.16f) : 0.36f;
    RecoveryTime = bDoThrow ? ThrowRecoveryTime : ShoveRecoveryTime;
    if (bDoThrow) NextThrowAt = GetWorld()->GetTimeSeconds() + ThrowCooldown;

    AttackCue.Serial = static_cast<uint8>(AttackCue.Serial + 1);
    if (AttackCue.Serial == 0) AttackCue.Serial = 1;
    AttackCue.bThrowing = bDoThrow;
    AttackCue.VariantIndex = VarIdx;
    HandledCueSerial = AttackCue.Serial;
    ForceNetUpdate();
    return true;
}

void ADemolisherMinerZombie::OnRep_AttackCue()
{
    if (HasAuthority() || AttackCue.Serial == 0 || AttackCue.Serial == HandledCueSerial) return;
    HandledCueSerial = AttackCue.Serial;
    bActiveAttackIsThrow = AttackCue.bThrowing;
    bBombReleased = false;
    const auto& ActivePool = bActiveAttackIsThrow ? ThrowVariants : ShoveVariants;
    AttackClip = (ActivePool.IsValidIndex(AttackCue.VariantIndex) && ActivePool[AttackCue.VariantIndex])
        ? ActivePool[AttackCue.VariantIndex].Get()
        : (bActiveAttackIsThrow ? ThrowClip.Get() : ShoveClip.Get());
    SwingAttackSound = bActiveAttackIsThrow ? ThrowSound : ShoveSound;
    SwingSoundTime = bActiveAttackIsThrow ? FMath::Max(0.15f, ThrowReleaseTime - 0.16f) : 0.36f;
    if (State == ENurseState::Attack && AttackClip)
        Super::StartStateAnimation(AttackClip, false);
}

void ADemolisherMinerZombie::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State == ENurseState::Attack)
    {
        bBombReleased = false;
        const auto& ActivePool = bActiveAttackIsThrow ? ThrowVariants : ShoveVariants;
        Clip = (ActivePool.IsValidIndex(AttackCue.VariantIndex) && ActivePool[AttackCue.VariantIndex])
            ? ActivePool[AttackCue.VariantIndex].Get()
            : (bActiveAttackIsThrow ? ThrowClip.Get() : ShoveClip.Get());
        SetDynamiteInHand(true);
    }
    else
    {
        SetDynamiteInHand(State != ENurseState::Dead);
    }
    Super::StartStateAnimation(Clip, bLoop);
}

void ADemolisherMinerZombie::SetAttackAnimationTime(float Seconds)
{
    // Match Player Bow Quick-Melee layered audio (S_MeleeHit_Quick @ 1.1x vol / 0.84x pitch + S_QuickCombatSwing @ 0.32x vol)
    if (State == ENurseState::Attack && !bActiveAttackIsThrow && !bSwingSoundPlayed && Seconds >= SwingSoundTime)
    {
        bSwingSoundPlayed = true;
        const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
            || IsRunningDedicatedServer()
            || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
        if (!bIsDedicated)
        {
            const FVector SoundLoc = GetActorLocation() + GetActorForwardVector() * 48.f + FVector(0.f, 0.f, 118.f);
            USoundAttenuation* Atten = GetCachedSoundAttenuation(1500.f);
            if (ShoveSound)
                UGameplayStatics::PlaySoundAtLocation(this, ShoveSound, SoundLoc, 1.1f, 0.84f * FMath::FRandRange(0.97f, 1.03f), 0.f, Atten);
            if (ShoveSwingSound)
                UGameplayStatics::PlaySoundAtLocation(this, ShoveSwingSound, SoundLoc, 0.32f, FMath::FRandRange(0.97f, 1.03f), 0.f, Atten);
        }
    }
    Super::SetAttackAnimationTime(Seconds);
    if (State == ENurseState::Attack && bActiveAttackIsThrow && !bBombReleased && Seconds >= ThrowReleaseTime)
    {
        bBombReleased = true;
        SetDynamiteInHand(false);
        if (HasAuthority()) ReleaseDynamiteProjectile();
    }
}

void ADemolisherMinerZombie::ProcessAttackContact(float Previous, float Current)
{
    if (bActiveAttackIsThrow) return;
    Super::ProcessAttackContact(Previous, Current);
}

void ADemolisherMinerZombie::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    bBombReleased = true;
    LockedThrowTarget.Reset();
    SetDynamiteInHand(true);
    Super::StartHitPresentation(Clip, Duration);
}

void ADemolisherMinerZombie::ReleaseDynamiteProjectile()
{
    if (!HasAuthority() || State != ENurseState::Attack || !GetWorld()) return;
    APawn* TargetPawn = LockedThrowTarget.IsValid() ? LockedThrowTarget.Get() : CombatTarget();
    const bool bLiveSight = IsValid(TargetPawn) && HasThrowSight(TargetPawn);
    if (!bLiveSight && LockedThrowAimLoc.IsNearlyZero()) return;

    GetMesh()->TickAnimation(0.f, false);
    GetMesh()->RefreshBoneTransforms();
    const FVector StartLoc = PrimaryWeaponMesh
        ? PrimaryWeaponMesh->GetComponentLocation()
        : GetMesh()->GetSocketLocation(TEXT("RightHand"));

    // Target prediction with max-range clamp (falls back to last-seen position if player ducks behind cover mid-windup)
    FVector AimLoc = bLiveSight ? VillageDefenseCombat::Aim(TargetPawn, StartLoc) : LockedThrowAimLoc;
    const float RawDist2D = FVector::Dist2D(StartLoc, AimLoc);
    const float FlightSec = FMath::Clamp(0.75f + RawDist2D / 2400.f, 0.80f, 1.20f);
    if (bLiveSight)
    {
        const FVector Lead2D = (FVector(TargetPawn->GetVelocity().X, TargetPawn->GetVelocity().Y, 0.f) * (FlightSec * 0.45f)).GetClampedToMaxSize(260.f);
        AimLoc += Lead2D;
    }

    const FVector Offset2D = FVector(AimLoc.X - StartLoc.X, AimLoc.Y - StartLoc.Y, 0.f);
    if (Offset2D.Size() > ThrowMaxRange)
    {
        const FVector Clamped = Offset2D.GetSafeNormal() * ThrowMaxRange;
        AimLoc.X = StartLoc.X + Clamped.X;
        AimLoc.Y = StartLoc.Y + Clamped.Y;
    }

    // Solve exact parabolic launch velocity for FlightSec under world gravity
    const float GravZ = GetWorld()->GetGravityZ();
    const FVector Delta = AimLoc - StartLoc;
    const FVector LaunchVel(
        Delta.X / FlightSec,
        Delta.Y / FlightSec,
        (Delta.Z - 0.5f * GravZ * FlightSec * FlightSec) / FlightSec);

    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Bomb = GetWorld()->SpawnActor<ADemolisherBombProjectile>(StartLoc, GetActorRotation(), Params))
    {
        if (ActorHasTag(TEXT("DevelopmentSpawned"))) Bomb->Tags.Add(TEXT("DevelopmentSpawned"));
        Bomb->Launch(this, LaunchVel, BombBlastDamage, BombBlastRadius, BombFuseSeconds);
    }
}

// ============================================================================
// Death Self-Destruct (1.5s Kneeling Countdown -> 3.8m Hostile-Only Blast)
// ============================================================================

float ADemolisherMinerZombie::SelfDestructRemaining() const
{
    if (!IsSelfDestructCountingDown()) return 0.f;
    return FMath::Max(0.f, SelfDestructDelay - float(CurrentSyncedServerTime() - DeathDetonateStartServerTime));
}

float ADemolisherMinerZombie::SelfDestructProgress() const
{
    if (!IsSelfDestructCountingDown()) return bDeathDetonated ? 1.f : 0.f;
    return FMath::Clamp(1.f - SelfDestructRemaining() / FMath::Max(0.05f, SelfDestructDelay), 0.f, 1.f);
}

bool ADemolisherMinerZombie::SelfDestructExposureTo(APawn* Player, float& OutDistance) const
{
    if (!Player || !GetWorld()) { OutDistance = BIG_NUMBER; return false; }
    const APawn* ContactPawn = MonsterTargeting::ContactBody(Player);
    const FVector Origin = GetActorLocation() + FVector(0.f, 0.f, 36.f);
    FVector Closest = ContactPawn->GetActorLocation();
    if (const auto* Shape = Cast<UPrimitiveComponent>(ContactPawn->GetRootComponent()))
        Shape->GetClosestPointOnCollision(Origin, Closest);
    OutDistance = FVector::Dist(Origin, Closest);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(DemolisherSelfDestructExposure), false, this);
    Query.AddIgnoredActor(Player);
    if (ContactPawn != Player) Query.AddIgnoredActor(ContactPawn);
    return !RangedAttackQuery::LineTraceTest(GetWorld(), this, Origin, Closest, ECC_Visibility, Query);
}

void ADemolisherMinerZombie::StartDeathPresentation()
{
    bEmerging = false;
    DeathFallVelocityZ = 0.f;
    ClientFreezeRetryCount = 0;
    LastWarningRingGroundZ = GetActorLocation().Z;
    if (GetMesh()) GetMesh()->SetBoundsScale(1.f);
    if (HeadlampLight) HeadlampLight->SetVisibility(false);
    if (MinerHelmet) MinerHelmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SetDynamiteInHand(false);
    GetMesh()->SetSimulatePhysics(false);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    if (HasAuthority())
    {
        DeathDetonateStartServerTime = CurrentSyncedServerTime();
        DeathDetonateAtServerTime = -1.0;
        bDeathDetonated = false;
        ForceNetUpdate();
        GetWorldTimerManager().SetTimer(SelfDestructTimer, this, &ADemolisherMinerZombie::ExecuteDeathSelfDestruct, FMath::Max(0.4f, SelfDestructDelay), false);
    }

    BeginSelfDestructCountdownVisuals();
}

void ADemolisherMinerZombie::BeginSelfDestructCountdownVisuals()
{
    if (bSelfDestructCountdownPresented || bDeathDetonated) return;
    bSelfDestructCountdownPresented = true;

    UAnimSequence* KneelClip = DeathDetonateClip ? DeathDetonateClip.Get() : DeathClip.Get();
    if (KneelClip && !bRagdollActive && GetMesh() && !GetMesh()->IsSimulatingPhysics())
    {
        if (auto* Animation = GetBlendedAnimation())
            Animation->TransitionTo(KneelClip, false, false, 0.10f);
    }

    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;

    // Ground 3.8m high-danger Cold Steel translucent warning zone + HUD alert
    if (SelfDestructWarningRing && SelfDestructRingMaterial)
    {
        if (ADemolisherBombProjectile::BuildGroundWarningSurface(
                GetWorld(), this, GetActorLocation(), FVector::UpVector, false, SelfDestructRadius, SelfDestructWarningRing))
        {
            ADemolisherBombProjectile::UpdateGroundWarningMaterial(SelfDestructWarningRing, SelfDestructProgress(), 1.0f, SelfDestructRadius);
        }
    }
    if (!bSelfDestructWarningRegistered)
    {
        if (auto* Registry = GetWorld()->GetSubsystem<UExplosiveWarningSubsystem>())
        {
            Registry->RegisterThreat(this);
            bSelfDestructWarningRegistered = true;
        }
    }
    if (SelfDestructFuseAudio && FuseCountdownSound && !SelfDestructFuseAudio->IsPlaying())
    {
        SelfDestructFuseAudio->SetSound(FuseCountdownSound);
        SelfDestructFuseAudio->SetVolumeMultiplier(0.42f);
        SelfDestructFuseAudio->SetPitchMultiplier(1.55f);
        SelfDestructFuseAudio->Play();
    }
}

void ADemolisherMinerZombie::UnregisterSelfDestructWarning()
{
    if (!bSelfDestructWarningRegistered) return;
    bSelfDestructWarningRegistered = false;
    if (UWorld* World = GetWorld())
        if (auto* Registry = World->GetSubsystem<UExplosiveWarningSubsystem>())
            Registry->UnregisterThreat(this);
}

void ADemolisherMinerZombie::ExecuteDeathSelfDestruct()
{
    if (!HasAuthority() || bDeathDetonated) return;
    bDeathDetonated = true;
    DeathDetonateAtServerTime = CurrentSyncedServerTime();
    ForceNetUpdate();

    const FVector BlastOrigin = GetActorLocation() + FVector(0.f, 0.f, 38.f);
    // User Decision #3: ZERO friendly fire on other monsters — damages hostile players/allies/IceWalls only!
    ADemolisherBombProjectile::ApplyHostileBlastDamage(
        GetWorld(),
        BlastOrigin,
        SelfDestructRadius,
        SelfDestructDamage,
        0.35f,
        SelfDestructKnockback,
        210.f,
        GetController(),
        this,
        this);

    PresentDeathDetonation();
}

void ADemolisherMinerZombie::OnRep_DeathDetonateState()
{
    if (HasAuthority()) return;
    if (bDeathDetonated)
    {
        PresentDeathDetonation();
    }
    else if (DeathDetonateStartServerTime > 0.0 && State == ENurseState::Dead)
    {
        BeginSelfDestructCountdownVisuals();
    }
}

void ADemolisherMinerZombie::PresentDeathDetonation()
{
    if (bSelfDestructBurstPresented) return;
    bSelfDestructBurstPresented = true;

    UnregisterSelfDestructWarning();
    if (SelfDestructWarningRing) SelfDestructWarningRing->SetVisibility(false);
    if (SelfDestructFlareLight) SelfDestructFlareLight->SetVisibility(false);
    if (SelfDestructFuseAudio) SelfDestructFuseAudio->Stop();

    // Hide blown-apart demolition harness & waist satchel
    if (PrimaryWeaponMesh) PrimaryWeaponMesh->SetVisibility(false);
    if (ChestHarnessMesh) ChestHarnessMesh->SetVisibility(false);
    if (WaistRigMesh) WaistRigMesh->SetVisibility(false);

    // Late-join client guard: never replay an explosion older than 0.45s!
    const bool bFreshBlast = (DeathDetonateAtServerTime <= 0.0) || ((CurrentSyncedServerTime() - DeathDetonateAtServerTime) < 0.45);
    if (bFreshBlast && GetNetMode() != NM_DedicatedServer)
    {
        ADemolisherBombProjectile::SpawnExplosionPresentation(
            GetWorld(), GetActorLocation() + FVector(0.f, 0.f, 24.f), FVector::UpVector, SelfDestructRadius, true, this);
    }

    // Hand corpse immediately to Chaos ragdoll ON THE EXACT DETONATION FRAME (preserving kneeling convulsion end pose!)
    if (bRagdollActive || (GetMesh() && GetMesh()->IsSimulatingPhysics()))
    {
        // Already ragdolled (e.g. killed during knockdown): kick corpse cleanly upward-back with blast impulse
        if (GetMesh())
            GetMesh()->AddImpulseToAllBodiesBelow((-GetActorForwardVector().GetSafeNormal2D() * 180.f + FVector(0.f, 0.f, 220.f)), TEXT("Hips"), true);
        return;
    }
    DeathClip = DeathDetonateClip ? DeathDetonateClip.Get() : DeathClip.Get();
    ActiveDeathHandoffTime = DeathClip ? FMath::Min(SelfDestructDelay, DeathClip->GetPlayLength() * 0.92f) : 0.f;
    RagdollImpulseSpeed = 240.f;
    if (HasAuthority())
    {
        const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
        ReplicatedDeathPushDir = BackDir.IsNearlyZero() ? FVector::BackwardVector : BackDir;
        ForceNetUpdate();
    }
    if (bDeathRagdoll)
        StartDeathRagdoll();
}
