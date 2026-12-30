#include "Weapons/QBZ191HeatComponent.h"
#include "Weapons/AKMFireLanceRotorComponent.h"
#include "Weapons/AKMFireLanceKineticComponent.h"
#include "Weapons/LegendaryIronSightAssets.h"
#include "Monsters/ShadowPlate.h"
#include "Monsters/DrownedNunShield.h"
#include "Weapons/QBZ191VentComponent.h"
#include "Weapons/HK416HeavyHydraulicComponent.h"
#include "Weapons/HK416HeavyHydraulic.h"
#include "Weapons/HK416SilentHunterPulseComponent.h"
#include "FPSGAMECharacter.h"
#include "Monsters/HandBrainEffects.h"
#include "Movement/FPSFurnitureRestComponent.h"
#include "Movement/HorseRiderComponent.h"
#include "Weapons/StarMarrowComponent.h"
#include "Weapons/Super90WeaponAssets.h"
#include "Weapons/TubeShotgunAssets.h"
#include "Weapons/ShotgunSuppressorAssets.h"
#include "Weapons/Super90Spread.h"
#include "Weapons/Super90SpeedloaderAssets.h"
#include "WorldGeneration/RiverPilotFXSubsystem.h"
#include "Weapons/JingangRuneComponent.h"
#include "Weapons/ASH12EclipseComponent.h"
#include "Weapons/ASH12MotionAudio.h"
#include "Weapons/ASH12Eclipse.h"
#include "Weapons/ASH12RoseLinePresentation.h"
#include "Weapons/TangDaoGuardComponent.h"
#include "Weapons/PanChiGuardComponent.h"
#include "Weapons/ZhenmoRuneComponent.h"
#include "Weapons/TimeSandEchoComponent.h"
#include "Windows/AllowWindowsPlatformTypes.h"
#include <Windows.h>
#include "Windows/HideWindowsPlatformTypes.h"
#include "Weapons/HK416WeaponAssets.h"
#include "Weapons/WeaponGripProfile.h"
#include "Weapons/HK416Attachments.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Weapons/LMG201Attachments.h"
#include "Weapons/LMG201WeaponAssets.h"
#include "Items/FPSPotionUseComponent.h"
#include "Characters/FPSPlayerBodyComponent.h"
#include "Multiplayer/ColdSteelPlayerState.h"
#include "Characters/FPSModularOutfitComponent.h"
#include "Characters/FPSArmJointCorrectiveComponent.h"
#include "Weapons/PistolDualWieldComponent.h"
#include "Weapons/PistolAudioAssets.h"
#include "Development/DevelopmentTuningSubsystem.h"
#include "Production/ProductionToolComponent.h"
#include "Fishing/FishingComponent.h"
#include "Weapons/RuneSwordComponent.h"
#include "Weapons/MeleeGuardComponent.h"
#include "Weapons/RuneOrbBladesComponent.h"
#include "Weapons/Bow/BowWeaponComponent.h"
#include "Weapons/Staff/StaffWeaponComponent.h"
#include "Weapons/Kukri/KukriWeaponComponent.h"
#include "Weapons/Spellbook/SpellbookComponent.h"
#include "Weapons/Shield/OffhandShieldComponent.h"
#include "Weapons/Spellbook/SpellbookPistolSupportTuning.h"
#include "Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "Movement/FPSDoorPushComponent.h"
#include "Movement/EntityBodyContact.h"
#include "Weapons/FrostRuneVisualDiagnosis.h"
#include "Weapons/RuneSwordGuardTuning.h"
#include "Weapons/SprintCameraMotion.h"
#include "Skills/ColdSteelSkillRules.h"
#include "Skills/FPSFireballComponent.h"
#include "Skills/FPSFireTornadoComponent.h"
#include "Skills/FPSIceSpikeComponent.h"
#include "Skills/FPSIceWallComponent.h"
#include "Skills/FPSBlizzardComponent.h"
#include "Skills/FPSAbsoluteZeroComponent.h"
#include "Skills/FPSThunderJudgmentComponent.h"
#include "Skills/FPSLightningComponent.h"
#include "Skills/FPSElectricMagicComponent.h"
#include "Weapons/FPSMeleeLightningComponent.h"
#include "Weapons/FPSRiftBladeComponent.h"
#include "Skills/FPSHolyLightComponent.h"
#include "Skills/FPSSanctuaryDomainComponent.h"
#include "Weapons/Shield/OffhandShieldPistolBrace.h"
#include "Skills/FPSFireMagicComponent.h"
#include "Skills/FPSQuickCombatComponent.h"
#include "WorldGeneration/GrassDeform/GrassFootstepFeedbackComponent.h"
#include "Weapons/QuickCombatRecovery.h"
#include "Weapons/RifleReloadRecovery.h"
#include "Weapons/RifleReloadHandoff.h"
#include "Skills/FPSCastingMeshComponent.h"
#include "Perception/AISense_Hearing.h"
#include "Weapons/AKMSovietCalibration.h"
#include "Weapons/AKMRedRidge.h"
#include "Weapons/A762EMRail.h"
#include "Weapons/A762Amethyst.h"
#include "Weapons/A762AmethystComponent.h"
#include "Weapons/AKMGunShieldComponent.h"
#include "Weapons/WeaponTracerStyle.h"
#include "Weapons/A762WeaponAssets.h"
#include "Weapons/PKMLowpolyWeaponAssets.h"
#include "Weapons/PKMAttachments.h"
#include "Weapons/A762Attachments.h"
#include "Weapons/AKMAttachmentVisual.h"
#include "Movement/FPSTraversalComponent.h"
#include "Movement/FPSFootstepAudioComponent.h"
#include "Movement/FPSCharacterMovementComponent.h"
#include "Movement/FPSStairAudit.h"
#include "UI/ColdSteelStatusModel.h"
#include "UI/TransitLoadingSubsystem.h"
#include "Building/VoxelBuildComponent.h"
#include "Engine/GameInstance.h"
#include "Monsters/FPSCombatHealthComponent.h"
#include "Monsters/BoundCongregateCaptureComponent.h"
#include "Survival/FPSSurvivalComponent.h"
#include "Weapons/FPSGunplayAnimInstance.h"
#include "Weapons/M4DrumReloadTiming.h"
#include "Weapons/M4A1MW19Assets.h"
#include "Weapons/AKMMW19Assets.h"
#include "Weapons/M4A1MW19Camera.inl"
#include "Weapons/AKMMW19Camera.inl"
#include "Weapons/M4EnergyAccelerator.h"
#include "Weapons/M249SideMagazine.h"
#include "Weapons/M1911WeaponAssets.h"
#include "Weapons/NightjarAssets.h"
#include "Weapons/DesertEagleAssets.h"
#include "Weapons/G18WeaponAssets.h"
#include "Weapons/PitViper2011WeaponAssets.h"
#include "Weapons/DanWesson715WeaponAssets.h"
#include "Weapons/RSH12WeaponAssets.h"
#include "Weapons/ASH12WeaponAssets.h"
#include "Weapons/SVDWeaponAssets.h"
#include "Weapons/SVCHWeaponAssets.h"
#include "Weapons/SniperSuppressorAssets.h"
#include "Weapons/SVDAttachments.h"
#include "Weapons/M16WeaponAssets.h"
#include "Weapons/M16Attachments.h"
#include "Weapons/GunsmithSystem.h"
#include "Weapons/FPSWeaponFXComponent.h"
#include "Weapons/FPSBallisticsComponent.h"
#include "Weapons/WeaponDamageFalloff.h"
#include "Weapons/ColdSteelEnchantmentCombat.h"

#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "HAL/PlatformMisc.h"
#include "HighResScreenshot.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"
#include "Weapons/FPSVisualRecoil.h"
#include "Weapons/RifleAxialRecoil.h"
#include "Weapons/WeaponBipodDeploymentComponent.h"
#include "Weapons/PistolLocomotionAssets.h"
#include "Weapons/M4TacticalSprintComponent.h"
#include "Weapons/WeaponActionCameraComponent.h"
#include "TimerManager.h"
#include "HAL/IConsoleManager.h"

// Voxel build mode snaps to a 20 cm lattice, so full FPS look sensitivity overshoots the wanted
// cell. Tune live with `fps.Building.LookSensitivity` (1 = unchanged).
static TAutoConsoleVariable<float> BuildLookSensitivity(TEXT("fps.Building.LookSensitivity"),0.45f,
    TEXT("Mouse look multiplier while the voxel build mode is active."));

// Single live dial for the strength of the shot camera layer. The authored
// bases inside AKMSource already carry the wanted default punch; this only
// scales presentation (camera offsets and FOV punch), never aim, traces,
// cadence or the viewmodel springs. Reload/equip camera strength is separate
// (fps.Camera.ActionShake in WeaponActionCameraComponent).
static TAutoConsoleVariable<float> CameraShakeScale(TEXT("fps.Camera.Shake"),1.f,
    TEXT("Multiplier on the per-shot camera shake: kick, jitter, trauma and FOV punch. 1 = authored base."));

// The M4 fire clip carries the gun kick inside the animation; the AKM and QBZ
// clips do not (see Docs/Weapons/rifle-fire-clip-recoil-20260917.md). This dial
// scales the compensation layer that fills that gap. 0 disables it.
static TAutoConsoleVariable<float> ClipRecoilScale(TEXT("fps.Weapon.ClipRecoil"),1.f,
    TEXT("Multiplier on the fire clip recoil compensation for weapons whose fire animation carries no gun motion. 0 disables it, a negative value flips its direction."));
// 排查用：每次汇聚射击打一行（未附魔的枪不打）。它回答"附魔到底有没有生效"这个问题：
// 有这行说明 ConvergenceParams 是活的，没有就说明那枪没带汇聚附魔。
static TAutoConsoleVariable<int32> ConvergenceDiag(TEXT("fps.Weapon.ConvergenceDiag"),1,
    TEXT("Log one line per convergence shot (rounds aggregated, damage) to verify the enchant is live."));

namespace AKMSource
{
    constexpr float FireVolume = 0.562341f;
    constexpr float ActionVolume = 0.630957f;
    // Retrigger fades. Long enough to remove the click from cutting a live voice,
    // short enough that fast fire still reads as a fresh transient per shot.
    constexpr float FireVoiceFadeSeconds = 0.015f;
    constexpr float MechanicalVoiceFadeSeconds = 0.012f;
    constexpr float KickStiffness = 210.0f;
    constexpr float KickDamping = 16.0f;
    constexpr float JitterStiffness = 7000.0f;
    constexpr float JitterDamping = 48.0f;
    constexpr float FlipStiffness = 260.0f;
    constexpr float FlipDamping = 16.0f;
    constexpr float CameraKickStiffness = FWeaponHandling::CameraStiffness;
    constexpr float CameraKickDamping = FWeaponHandling::CameraDamping;
    constexpr float CameraADSExtraDamping = FWeaponHandling::CameraADSDamping;
    // Amplitude base of the whole shot camera layer (kick, jitter, trauma). It
    // was 0.5, which left the per-shot camera motion around 0.2 degrees - the
    // viewmodel shook while the view behind the crosshair barely moved.
    constexpr float FeedbackScale = 1.0f;
    constexpr float ViewmodelGain = 0.35f;
    constexpr float ADSCameraImpulse = 34.0f;
    constexpr float ADSAxialScale = 3.2f;
    constexpr float HipAxialScale = 2.2f;
    constexpr float ADSHorizontalScale = 0.30f;
    // Trauma is squared when rendered, so the gain sets how many shots it takes
    // for the sustained burst shake to become visible. 0.11 reaches full trauma
    // inside one magazine; 3.0 keeps it alive across the gaps of a burst.
    constexpr float ShakeDecay = 3.0f;
    constexpr float FOVPunchDecay = 6.5f;
    constexpr float FOVSmooth = 10.0f;
    constexpr float RecoveryDelay = 0.30f;
    constexpr float RecoveryInterval = 0.05f;
}

namespace M1911Source
{
    constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny.SK_N9_Manny");
    constexpr float MagazineOut = 38.f / 120.f;
    constexpr float MagazineInsert = 126.f / 120.f;
    constexpr float MagazineSeat = 128.f / 120.f;
    constexpr float SlideRelease = 192.f / 120.f;
}

USoundBase* AFPSGAMECharacter::GetCachedMechanicalSound(const FString& Path)
{
    if (Path.IsEmpty()) return nullptr;
    const FName Key(*Path);
    if (const TObjectPtr<USoundBase>* Cached = PreloadedMechanicalSounds.Find(Key))
        return Cached->Get();
    USoundBase* Loaded = LoadObject<USoundBase>(nullptr, *Path);
    if (Loaded) PreloadedMechanicalSounds.Add(Key, Loaded);
    return Loaded;
}

namespace PKMReloadAudio
{
    USoundBase* LoadContact(const TCHAR* Name)
    {
        // Both weapons reference the installed PKM SoundWaves directly. The
        // cover assets contain the delivered tail repair; never load the old
        // source WAVs or substitute an AKM contact when a PKM asset is missing.
        const FString Path = FString(Name).StartsWith(TEXT("Charge"))
            ? PKMLowpolyWeaponAssets::ChargeSoundPath(Name)
            : PKMLowpolyWeaponAssets::ReloadSoundPath(Name);
        USoundBase* Sound = LoadObject<USoundBase>(nullptr, *Path);
        if (!Sound) UE_LOG(LogTemp, Warning, TEXT("PKM reload contact missing: %s"), *Path);
        return Sound;
    }
}

namespace FPSComfortLighting
{
    void Apply(UCameraComponent* Camera)
    {
        // Camera overrides apply consistently in Home and generated worlds.
        // Exposure remains owned by the map/weather, preserving night brightness.
        FPostProcessSettings& Settings = Camera->PostProcessSettings;
        Camera->PostProcessBlendWeight = 1.0f;
        Settings.bOverride_LensFlareIntensity = true;
        Settings.LensFlareIntensity = 0.0f;
        Settings.bOverride_BloomDirtMaskIntensity = true;
        Settings.BloomDirtMaskIntensity = 0.0f;
        Settings.bOverride_BloomMethod = true;
        Settings.BloomMethod = BM_SOG;
        Settings.bOverride_BloomIntensity = true;
        Settings.BloomIntensity = 0.15f;
        Settings.bOverride_BloomGaussianIntensity = true;
        Settings.BloomGaussianIntensity = 1.0f;
        Settings.bOverride_BloomThreshold = true;
        Settings.BloomThreshold = 2.0f;
    }
}

AFPSGAMECharacter::AFPSGAMECharacter(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UFPSCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    CreateDefaultSubobject<UFPSPlayerBodyComponent>(TEXT("PlayerBody"));
    CreateDefaultSubobject<UFPSFurnitureRestComponent>(TEXT("FurnitureRest"));
    CreateDefaultSubobject<UFPSModularOutfitComponent>(TEXT("ModularOutfit"));
    CreateDefaultSubobject<UFPSArmJointCorrectiveComponent>(TEXT("ArmJointCorrective"));
    Traversal = CreateDefaultSubobject<UFPSTraversalComponent>(TEXT("Traversal"));
    CreateDefaultSubobject<UProductionToolComponent>(TEXT("ProductionTools"));
    CreateDefaultSubobject<UFishingComponent>(TEXT("FishingSystem"));
    CreateDefaultSubobject<UM4TacticalSprintComponent>(TEXT("M4TacticalSprint"));
    CreateDefaultSubobject<UWeaponActionCameraComponent>(TEXT("WeaponActionCamera"));
    BipodDeployment=CreateDefaultSubobject<UWeaponBipodDeploymentComponent>(TEXT("BipodDeployment"));
    RuneSword=CreateDefaultSubobject<URuneSwordComponent>(TEXT("RuneSword"));
    // Shared weapon-agnostic melee guard & parry controller (swords, warhammers, single/dual kukri & hatchet).
    CreateDefaultSubobject<UMeleeGuardComponent>(TEXT("MeleeGuard"));
    CreateDefaultSubobject<UStarMarrowComponent>(TEXT("StarMarrow"));
    CreateDefaultSubobject<UTangDaoGuardComponent>(TEXT("TangDaoGuardEffects"));
    CreateDefaultSubobject<UPanChiGuardComponent>(TEXT("PanChiGuardEffects"));
    CreateDefaultSubobject<UZhenmoRuneComponent>(TEXT("ZhenmoRuneEffects"));
    CreateDefaultSubobject<UTimeSandEchoComponent>(TEXT("TimeSandEcho"));
    CreateDefaultSubobject<UJingangRuneComponent>(TEXT("JingangRuneEffects"));
    CreateDefaultSubobject<UA762AmethystComponent>(TEXT("A762AmethystEffects"));
    CreateDefaultSubobject<UASH12EclipseComponent>(TEXT("EclipseSolar"));
    CreateDefaultSubobject<UHK416HeavyHydraulicComponent>(TEXT("HK416HeavyHydraulic"));
    CreateDefaultSubobject<UHK416SilentHunterPulseComponent>(TEXT("HK416SilentHunterPulse"));
    CreateDefaultSubobject<UQBZ191HeatComponent>(TEXT("SpiralHeat"));
    CreateDefaultSubobject<UQBZ191VentComponent>(TEXT("ArgentVents"));
    CreateDefaultSubobject<UAKMGunShieldComponent>(TEXT("AKMGunShield"));
    CreateDefaultSubobject<UAKMFireLanceRotorComponent>(TEXT("AKMFireLanceRotor"));
    CreateDefaultSubobject<UAKMFireLanceKineticComponent>(TEXT("AKMFireLanceKinetic"));
    RuneOrbBlades=CreateDefaultSubobject<URuneOrbBladesComponent>(TEXT("RuneOrbBlades"));
    Bow=CreateDefaultSubobject<UBowWeaponComponent>(TEXT("Bow"));
    Staff=CreateDefaultSubobject<UStaffWeaponComponent>(TEXT("Staff"));
    // 尼泊尔弯刀（单手近战）：按组件类查找，不新增角色成员。
    CreateDefaultSubobject<UKukriWeaponComponent>(TEXT("Kukri"));
    UnarmedIdle=CreateDefaultSubobject<UFPSUnarmedIdleComponent>(TEXT("UnarmedIdle"));
    Spellbook=CreateDefaultSubobject<USpellbookComponent>(TEXT("OffhandSpellbook"));
    // 副手盾牌：按组件类查找，不新增角色成员，避免改变 AFPSGAMECharacter 内存布局。
    CreateDefaultSubobject<UOffhandShieldComponent>(TEXT("OffhandShield"));
    DoorPush=CreateDefaultSubobject<UFPSDoorPushComponent>(TEXT("SprintDoorPush"));
    CreateDefaultSubobject<UFPSCombatHealthComponent>(TEXT("CombatHealth"));
    CreateDefaultSubobject<UFPSSurvivalComponent>(TEXT("SurvivalResources"));
    CreateDefaultSubobject<UFPSFireballComponent>(TEXT("FireballSkill"));
    CreateDefaultSubobject<UFPSFireTornadoComponent>(TEXT("FireTornadoSkill"));
    CreateDefaultSubobject<UFPSPotionUseComponent>(TEXT("PotionUse"));
    CreateDefaultSubobject<UFPSIceSpikeComponent>(TEXT("IceSpikeSkill"));
    CreateDefaultSubobject<UFPSIceWallComponent>(TEXT("IceWallSkill"));
    CreateDefaultSubobject<UFPSBlizzardComponent>(TEXT("BlizzardSkill"));
    CreateDefaultSubobject<UFPSAbsoluteZeroComponent>(TEXT("AbsoluteZeroSkill"));
    CreateDefaultSubobject<UFPSThunderJudgmentComponent>(TEXT("ThunderJudgmentSkill"));
    CreateDefaultSubobject<UFPSLightningComponent>(TEXT("LightningSkill"));
    CreateDefaultSubobject<UFPSElectricMagicComponent>(TEXT("ElectricMagicSkills"));
    CreateDefaultSubobject<UFPSMeleeLightningComponent>(TEXT("MeleeLightningEnchantment"));
    CreateDefaultSubobject<UFPSRiftBladeComponent>(TEXT("RiftBladeEnchantment"));
    CreateDefaultSubobject<UFPSHolyLightComponent>(TEXT("HolyLightSkill"));
    CreateDefaultSubobject<UFPSSanctuaryDomainComponent>(TEXT("SanctuaryDomainSkill"));
    CreateDefaultSubobject<UFPSFireMagicComponent>(TEXT("FireMagicSkills"));
    QuickCombatPistol=CreateDefaultSubobject<UFPSQuickCombatComponent>(TEXT("QuickCombatPistol"));
    // Grass interaction feedback (grass-deform M3): footstep puff + decal trail + trample stamp.
    // Stays inert by design until its config asset (DA_GrassFootstepFeedback, authored by
    // Tools/GrassDeform/setup_assets_m3.py) exists; see GrassFootstepFeedbackComponent.h.
    CreateDefaultSubobject<UGrassFootstepFeedbackComponent>(TEXT("GrassFootstepFeedback"));
    GetCapsuleComponent()->InitCapsuleSize(42.0f, 96.0f);
    GetCapsuleComponent()->SetCollisionProfileName(TEXT("Pawn"));
    GetCapsuleComponent()->CanCharacterStepUpOn = ECB_No;
    // ACharacter restores the class-default mesh offset after crouching, not the
    // offset assigned later by PlayerBody::BeginPlay. Keep both at the capsule feet.
    GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()));
    GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

    USceneComponent* StairVisualRoot = CreateDefaultSubobject<USceneComponent>(TEXT("StairVisualRoot"));
    StairVisualRoot->SetupAttachment(GetCapsuleComponent());
    CastChecked<UFPSCharacterMovementComponent>(GetCharacterMovement())->SetStairVisualRoot(StairVisualRoot);
    FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
    FirstPersonCamera->SetupAttachment(StairVisualRoot);
    FirstPersonCamera->SetRelativeLocation(FVector(0.0f, 0.0f, StandingCameraHeight));
    // UpdateCamera composes control aim and presentation once. GetCameraView must not overwrite it.
    FirstPersonCamera->bUsePawnControlRotation = false;
    FirstPersonCamera->AspectRatio = 16.0f / 9.0f;
    FirstPersonCamera->bOverrideAspectRatioAxisConstraint = true;
    FirstPersonCamera->AspectRatioAxisConstraint = EAspectRatioAxisConstraint::AspectRatio_MaintainYFOV;
    // Preserve sight and hand readability during quick turns and reload contacts.
    FirstPersonCamera->PostProcessSettings.bOverride_MotionBlurAmount = true;
    FirstPersonCamera->PostProcessSettings.MotionBlurAmount = 0.0f;
    FPSComfortLighting::Apply(FirstPersonCamera);

    AKMViewmodel = CreateDefaultSubobject<UFPSCastingMeshComponent>(TEXT("AKMViewmodel"));
    AKMViewmodel->SetupAttachment(FirstPersonCamera);
    AKMViewmodel->SetRelativeLocation(HipViewmodelLocation);
    AKMViewmodel->SetRelativeRotation(GetViewmodelBaseRotation());
    AKMViewmodel->SetRelativeScale3D(ViewmodelScale);
    AKMViewmodel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    AKMViewmodel->SetCastShadow(false);
    AKMViewmodel->bVisibleInRayTracing = false;
    AKMViewmodel->bAffectDynamicIndirectLighting = false;
    AKMViewmodel->bAffectDistanceFieldLighting = false;
    AKMViewmodel->SetOnlyOwnerSee(false);
    AKMViewmodel->SetOwnerNoSee(false);
    AKMViewmodel->bReceivesDecals = false;
    AKMViewmodel->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    AKMViewmodel->PrimaryComponentTick.AddPrerequisite(this, PrimaryActorTick);
    WeaponFX = CreateDefaultSubobject<UFPSWeaponFXComponent>(TEXT("WeaponFX"));
    DualPistols = CreateDefaultSubobject<UPistolDualWieldComponent>(TEXT("DualPistols"));
    Ballistics = CreateDefaultSubobject<UFPSBallisticsComponent>(TEXT("Ballistics"));
    CreateDefaultSubobject<UFPSFootstepAudioComponent>(TEXT("FootstepAudio"));
    M4FireVoice = CreateDefaultSubobject<UAudioComponent>(TEXT("M4FireVoice"));
    M4FireVoice->SetupAttachment(FirstPersonCamera);
    M4FireVoice->bAutoActivate = false;
    M4FireVoice->bAllowSpatialization = false;
    M4FireVoice->bIsUISound = true;
    M4FireVoice->bStopWhenOwnerDestroyed = true;
    // Three rotating voices carry every weapon that is not the M4. A shot holds
    // its slot for the sample length (about 0.13 s) and the shortest interval is
    // 0.0923 s, so three slots cover it with room to spare; the M4 keeps slot 0.
    FireVoices.Add(M4FireVoice);
    for (int32 Index = 1; Index < 6; ++Index)
    {
        UAudioComponent* Voice = CreateDefaultSubobject<UAudioComponent>(*FString::Printf(TEXT("FireVoice%d"), Index));
        Voice->SetupAttachment(FirstPersonCamera);
        Voice->bAutoActivate = false;
        Voice->bAllowSpatialization = false;
        Voice->bIsUISound = true;
        Voice->bStopWhenOwnerDestroyed = true;
        FireVoices.Add(Voice);
    }

    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = true;
    bUseControllerRotationRoll = false;
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->bOrientRotationToMovement = false;
    Movement->GetNavAgentPropertiesRef().bCanCrouch = true;
    Movement->MaxWalkSpeed = WalkSpeed;
    Movement->MaxWalkSpeedCrouched = CrouchSpeed;
    Movement->JumpZVelocity = 650.0f;
    Movement->GravityScale = 2.04f;
    Movement->MaxAcceleration = 4550.0f;
    Movement->AirControl = 0.05f;
    Movement->GroundFriction = 6.0f;
    Movement->BrakingFrictionFactor = 1.0f;
    Movement->BrakingDecelerationWalking = 5400.0f;
    Movement->MaxStepHeight = 40.0f;
    Movement->SetWalkableFloorAngle(45.0f);
    Movement->bCanWalkOffLedgesWhenCrouching = true;
    Movement->bEnablePhysicsInteraction = false;
    Movement->SetCrouchedHalfHeight(72.0f);
}

void AFPSGAMECharacter::BeginPlay()
{
    Super::BeginPlay();
    // Actor spawn inherits the global BeginPlay call depth, even in a separate
    // FPreviewScene. Visual rigs must never attach to the player profile or equip.
    if (GetWorld()->WorldType == EWorldType::GamePreview ||
        GetWorld()->WorldType == EWorldType::EditorPreview || !GetGameInstance())
    {
        SetActorTickEnabled(false);
        UE_LOG(LogTemp, Display, TEXT("WeaponPreview: skipped gameplay BeginPlay world=%s"), *GetWorld()->GetName());
        return;
    }
    CameraRestLocation = FirstPersonCamera->GetRelativeLocation();
    if (UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
    {
        ContactSub->RegisterEntity(this, UEntityContactSubsystem::BuildDefaultProfile(this));
    }
    FPSComfortLighting::Apply(FirstPersonCamera);
    InitializeScopeOptics();
    ConfirmedMonsterHitSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/PlayerHitFeedback20260914/S_Player_MonsterHit.S_Player_MonsterHit"));
    if(auto* Eclipse=FindComponentByClass<UASH12EclipseComponent>())
        Eclipse->OnConfirmedBlast.BindUObject(this,&AFPSGAMECharacter::PlayMeleeHitConfirmation);
    if (FParse::Param(FCommandLine::Get(), TEXT("WeaponVolumeAudit")))
    {
        RunWeaponVolumeAudit();
        return;
    }
    if (FParse::Param(FCommandLine::Get(), TEXT("StairMovementAudit")))
    {
        auto* StairAudit = NewObject<UFPSStairAudit>(this);
        AddInstanceComponent(StairAudit); StairAudit->RegisterComponent();
    }
    FirstPersonCamera->SetFieldOfView(VerticalToHorizontalFOV(BaseVerticalFieldOfView));
    // 联机：禁用网络网格平滑——移动确认断流期间模拟代理的 Mesh 平滑偏移会外推失控
    // （脚印/特效留在真实位置、模型带动画滑出场景即此症），LAN 高频更新下直接吸附即可。
    GetCharacterMovement()->NetworkSmoothingMode = ENetworkSmoothingMode::Disabled;
    SavedGroundFriction = GetCharacterMovement()->GroundFriction;
    SavedBrakingDeceleration = GetCharacterMovement()->BrakingDecelerationWalking;

    InitializeWeaponVisuals();
    MagazineAmmo = MagazineCapacity;
    ReserveAmmo = 90;
    // Restore equipment only after components and the base viewmodel are ready.
    // Early possession must not install a dual main hand that startup then
    // replaces with a single-pistol mesh and a different animation instance.
    if (NetShadowProfile) ApplyColdSteelProfile(NetShadowProfile);
    else TryAttachLocalProfile();
    // Attaching a profile already starts draw (or resumes a pending reload).
    // Only bootstrap an idle rig; a second call would consume draw_first twice.
    if(WeaponState==EAKMWeaponState::Idle)StartEquipCharge();
    bRunWeaponAudit = FParse::Param(FCommandLine::Get(), TEXT("AKMWeaponAudit"));
    bRunGunplayAcceptance = FParse::Param(FCommandLine::Get(), TEXT("GunplayAudit"));
    bRunInfiniteAmmoAudit = FParse::Param(FCommandLine::Get(), TEXT("InfiniteAmmoAudit"));
    bRunDrumGripAudit = FParse::Param(FCommandLine::Get(), TEXT("DrumGripAudit"));
    bRunAKMIntegrationAudit = FParse::Param(FCommandLine::Get(), TEXT("AKMIntegrationAudit"));
    bRunWeaponHandlingAudit = FParse::Param(FCommandLine::Get(), TEXT("WeaponHandlingAudit"));
    bRunMuzzleMigrationAudit = FParse::Param(FCommandLine::Get(), TEXT("MuzzleMigrationAudit"));
    bRunSlideCombatAudit = FParse::Param(FCommandLine::Get(), TEXT("SlideCombatAudit"));
    if (APlayerController* PC = Cast<APlayerController>(Controller))
    {
        // 启动方式菜单／加载遮罩是模态的且先于本函数取得光标与输入模式（Pawn 的
        // BeginPlay 晚于 PlayerController 的），此时抢占第一人称默认会让初始界面看不见鼠标。
        // 菜单与遮罩自行拆除时都会还原 GameOnly + 隐藏光标，跳过这里不会留下错误状态。
        auto* Loading = GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
        if (!Loading || !Loading->OwnsPlayerCursor())
        {
            PC->SetShowMouseCursor(false);
            PC->SetInputMode(FInputModeGameOnly());
        }
    }
}

void AFPSGAMECharacter::InitializeWeaponVisuals(bool bPresentationOnly)
{
    RifleHipFraming = FRifleHipFraming();
    bWeaponVisualPartsApplied=false;
    // Reset per-weapon trigger semantics here, not inside a weapon branch: the branches only
    // assign their own weapon, so a flag set by the SVD would otherwise stick to every weapon
    // equipped afterwards and turn the rifles semiautomatic.
    bSingleShotTrigger=false;
    LMG201FeedVisibility=INDEX_NONE;
    PKMLowpolyWeaponAssets::RemoveBipod(this);PKMAttachments::RemoveRail(this);
    M249SideMagazine::RemovePort(this);
    M4EnergyAccelerator::ConfigureRearGripExtension(this,AKMViewmodel,RearGripAttachment,FString(),false);
    SetGunsmithTactical(FString(),FString());
    if(Super90LoaderGuide){Super90LoaderGuide->DestroyComponent();Super90LoaderGuide=nullptr;}
    if(KnockoutDrum){KnockoutDrum->DestroyComponent();KnockoutDrum=nullptr;}
    if(RearGripAttachment)RearGripAttachment->DestroyComponent();
    RearGripAttachment=nullptr;
    if(GripBodyAttachment)GripBodyAttachment->DestroyComponent();
    GripBodyAttachment=nullptr;
    if(StockAttachment)StockAttachment->DestroyComponent();
    StockAttachment=nullptr;bSkeletonStock=false;
    // Mounts and meshes belong to a weapon definition; rebuild them on a weapon swap.
    for(auto* Part:{LPVORing.Get(),AKMOpticBridge.Get(),HolographicOptic.Get(),LargeDrum.Get(),MuzzleAttachment.Get(),PrismHandstop.Get(),AngledForegrip.Get(),VerticalForegrip.Get(),CantedForegrip.Get()})if(Part)Part->DestroyComponent();
    AKMOpticBridge=nullptr;
    LPVORing=nullptr;LPVOMagnification=1.f;DisplayedLPVOMagnification=1.f;PresentedScopeVariant.Reset();ScopeEyeOffset=FVector2D::ZeroVector;HolographicOptic=nullptr;LargeDrum=nullptr;MuzzleAttachment=nullptr;PrismHandstop=nullptr;AngledForegrip=nullptr;VerticalForegrip=nullptr;CantedForegrip=nullptr;
    bHolographicOptic=false;OpticVariant.Reset();bDrumVisual=false;MuzzleVariant.Reset();
    bSightCalibrated = false;
    bUsingM4Infima = false;
    // Each weapon starts from its own framing, never the previous rifle's ADS.
    HipViewmodelLocation=M4HipViewmodelLocation;
    ADSRearEyeDistance=18.f;
    EquipAnimation=nullptr;
    // Quick-combat clips belong to the weapon that authored them; leaving the
    // previous pistol's clip alive would let a clip-less pistol play it.
    QuickCombatAnimation=nullptr;
    MW19DrawFirstAnimation=nullptr; MW19DrawAnimation=nullptr; MW19HolsterAnimation=nullptr;
    MW19IdleEmptyAnimation=nullptr; MW19FireLastAnimation=nullptr;
    MW19AdsInAnimation=nullptr; MW19AdsOutAnimation=nullptr;
    MW19WalkLoopAnimation=nullptr; MW19JogLoopAnimation=nullptr; MW19JogOutAnimation=nullptr;
    MW19JumpAnimation=nullptr; MW19FreefallLoopAnimation=nullptr; MW19JumpLandAnimation=nullptr;
    MW19SemiOnAnimation=nullptr; MW19SemiOffAnimation=nullptr;
    MW19MeleeMissAnimation=nullptr; MW19MeleeHitAnimation=nullptr;
    MW19FireLanceMissAnimation=nullptr; MW19FireLanceHitAnimation=nullptr;
    MW19GripRefAngled=nullptr; MW19GripRefVertical=nullptr; MW19GripRefCanted=nullptr; MW19GripRefPrism=nullptr;
    MW19FireLastVariants.Reset();
    MW19FireFirstSound=nullptr; MW19FireLastMechSound=nullptr; MW19FireDisconnectorSound=nullptr;
    MechanicalCueGains.Reset();
    MW19WalkPhase=MW19JogPhase=MW19JogWeight=MW19WalkWeight=0.f;
    MW19JogOutTimer=-1.f; MW19AdsTransitionAge=-1.f; bMW19AdsTransitionIn=false;
    MW19AirPhase=0; MW19AirAge=0.f; MW19LandAge=-1.f; bMW19WasAirborne=false;
    bMW19MeleeHitSwitched=false; bMW19ActiveSemiClip=false; MW19SemiClipElapsed=0.f;
    USkeletalMesh* ViewmodelMesh = nullptr;
    if (!bPresentationOnly || ActiveInventoryWeaponDefinition == TEXT("ue_akm"))
    {
    ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/SovietFab/StockV2/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/SovietFab/Attachments/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/SovietFab/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/WalnutFab/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (ViewmodelMesh && ViewmodelMesh->GetPathName().Contains(TEXT("/AKMIntegration/SovietFab/")))
        HipViewmodelLocation = UsesMW19AKMMotion() ? FVector::ZeroVector : (M4HipViewmodelLocation + FVector(6.f, 0.f, 0.f));
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/SourceMatched/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/Materials/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMIntegration/Native/SK_AKM_MannyNative.SK_AKM_MannyNative"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMReplacement/Rendering/SK_AKM_Replacement_Game.SK_AKM_Replacement_Game"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKMReplacement/SK_AKM_Replacement.SK_AKM_Replacement"), nullptr, LOAD_NoWarn);
    if (!ViewmodelMesh || ViewmodelMesh->GetName()!=TEXT("SK_AKM_MannyNative"))
    {
        HipViewmodelLocation=FVector(10.f,31.f,-3.f);
        ADSRearEyeDistance=42.f;
    }
    }
    if ((bUseM4Infima || bUseQBZ191) && (!bPresentationOnly || !bUseQBZ191))
    {
        if (USkeletalMesh* M4Mesh = LoadObject<USkeletalMesh>(nullptr, IsHK416Weapon() ? HK416WeaponAssets::MeshPath : TEXT("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416.SK_M4_FoldingSights_HK416"), nullptr, LOAD_NoWarn))
        {
            ViewmodelMesh = M4Mesh;
            bUsingM4Infima = true;
            HipViewmodelLocation = UsesMW19RifleMotion() ? FVector::ZeroVector : M4HipViewmodelLocation;
            ADSRearEyeDistance = 12.0f;
            UE_LOG(LogTemp, Display, TEXT("M4_INFIMA_ACTIVE mesh=%s mw19=%d"), *M4Mesh->GetPathName(), UsesMW19RifleMotion() ? 1 : 0);
        }
    }
    if (bUseQBZ191)
    {
        ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny.SK_QBZ191_Manny"));
        if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/QBZ191/Attachments20260913/SK_QBZ191_Manny.SK_QBZ191_Manny"));
        bUsingM4Infima = ViewmodelMesh != nullptr;
        HipViewmodelLocation = UsesMW19RifleMotion() ? FVector::ZeroVector : M4HipViewmodelLocation;
        ADSRearEyeDistance = 12.f;
        UE_LOG(LogTemp, Display, TEXT("QBZ191_ACTIVE mesh=%s mw19=%d"), *GetPathNameSafe(ViewmodelMesh), UsesMW19RifleMotion() ? 1 : 0);
    }
    if (bUseASH12)
    {
        ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, ASH12WeaponAssets::MeshPath, nullptr, LOAD_NoWarn);
        bUsingM4Infima = ViewmodelMesh != nullptr; // Shared Manny pose/cue clock.
        // Move the complete bullpup rig forward from the M4/QBZ hip anchor.
        // The larger rear receiver needs slightly more room than the AKM's 6 cm.
        HipViewmodelLocation = M4HipViewmodelLocation + FVector(8.f, 0.f, 0.f);
        ADSRearEyeDistance = ASH12WeaponAssets::ADSRearEyeDistance;
        UE_LOG(LogTemp, Display, TEXT("ASH12_ACTIVE mesh=%s eye=%.2f"), *GetPathNameSafe(ViewmodelMesh), ADSRearEyeDistance);
    }
    if (bUseM16)
    {
        ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, M16WeaponAssets::MeshPath);
        bUsingM4Infima = ViewmodelMesh != nullptr;
        HipViewmodelLocation = M4HipViewmodelLocation + FVector(5.f, 0.f, 0.f);
        ADSRearEyeDistance = 18.f;
        if (!bPresentationOnly) QuickCombatAnimation = LoadObject<UAnimSequence>(nullptr, *M16WeaponAssets::AnimationPath(TEXT("quick_melee")));
    }
    if (bUseM1911)
    {
        ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, IsNightjarWeapon() ? NightjarAssets::MeshPath : IsDesertEagleWeapon() ? DesertEagleAssets::MeshPath : IsPitViperWeapon() ? PitViper2011WeaponAssets::MeshPath : IsG18Weapon() ? G18WeaponAssets::MeshPath : M1911Source::MeshPath);
        bUsingM4Infima = ViewmodelMesh != nullptr; // Common Manny pose/cue clock.
        HipViewmodelLocation = PistolHipViewmodelLocation;
        ADSRearEyeDistance = 38.f;
        bPistolShotPending = false;
        if (!bPresentationOnly) QuickCombatAnimation = LoadObject<UAnimSequence>(nullptr, IsNightjarWeapon() ? *NightjarAssets::AnimationPath(TEXT("quickcombat")) : IsDesertEagleWeapon() ? *DesertEagleAssets::AnimationPath(TEXT("quickcombat")) : IsPitViperWeapon() ? *PitViper2011WeaponAssets::AnimationPath(TEXT("quickcombat")) : IsG18Weapon() ? *G18WeaponAssets::AnimationPath(TEXT("quickcombat")) : M1911WeaponAssets::QuickCombatAnimationPath);
    }
    if (bUseDanWesson715)
    {
        ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, IsRSH12Weapon() ? RSH12WeaponAssets::MeshPath : DanWesson715WeaponAssets::MeshPath);
        bUsingM4Infima = ViewmodelMesh != nullptr;
        HipViewmodelLocation = RevolverHipViewmodelLocation;
        ADSRearEyeDistance = 38.f;
        bPistolShotPending = false;
        if (!bPresentationOnly) QuickCombatAnimation = LoadObject<UAnimSequence>(nullptr, DanWesson715WeaponAssets::QuickCombatAnimationPath);
    }
    // Both LMG assemblies use the same camera-relative hip anchor.
    const FVector LMGHipViewmodelLocation=M4HipViewmodelLocation+FVector(9.f,2.f,-4.f);
    if (ActiveInventoryWeaponDefinition == LMG201WeaponAssets::Definition)
    {
        ViewmodelMesh=LoadObject<USkeletalMesh>(nullptr,LMG201WeaponAssets::MeshPath);
        bUsingM4Infima=false;
        HipViewmodelLocation=LMGHipViewmodelLocation;
        ADSRearEyeDistance=20.f;
        if (!bPresentationOnly) QuickCombatAnimation=LoadObject<UAnimSequence>(nullptr,*LMG201WeaponAssets::AnimationPath(TEXT("quick_melee")));
    }
    if (ActiveInventoryWeaponDefinition == A762WeaponAssets::Definition)
    {
        ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr,A762WeaponAssets::MeshPath);
        bUsingM4Infima = false;
        HipViewmodelLocation = UsesMW19AKMMotion() ? FVector::ZeroVector : (M4HipViewmodelLocation + FVector(6.f,0.f,0.f));
        ADSRearEyeDistance = 18.f;
        if (!bPresentationOnly) SuppressedFireSound = LoadObject<USoundBase>(nullptr,TEXT("/Game/Weapons/M4MuzzlesV1/S_M4_Suppressed"));
    }
    if (ActiveInventoryWeaponDefinition == SVCHWeaponAssets::Definition)
    {
        ViewmodelMesh=LoadObject<USkeletalMesh>(nullptr,SVCHWeaponAssets::MeshPath,nullptr,LOAD_NoWarn);
        // The SVCh shares the Manny skeleton and the SVD's source-time cue clock,
        // and it is semiautomatic like SVD, so it reuses the accepted rifle clips.
        bUsingM4Infima=ViewmodelMesh!=nullptr;
        bSingleShotTrigger=SVCHWeaponAssets::bSingleShotTrigger;
        bPistolShotPending=false;
        HipViewmodelLocation=M4HipViewmodelLocation+FVector(6.f,0.f,0.f);
        if (!bPresentationOnly) QuickCombatAnimation=LoadObject<UAnimSequence>(nullptr,*SVDWeaponAssets::AnimationPath(TEXT("quick_melee")));
        // Measured eye relief behind the baked iron-sight pair.
        ADSRearEyeDistance=SVCHWeaponAssets::ADSRearEyeDistance;
        UE_LOG(LogTemp, Display, TEXT("SVCH_ACTIVE mesh=%s eye=%.2f single_shot=%d"),
            *GetPathNameSafe(ViewmodelMesh), ADSRearEyeDistance, bSingleShotTrigger ? 1 : 0);
    }
    if (ActiveInventoryWeaponDefinition == SVDWeaponAssets::Definition)
    {
        ViewmodelMesh=LoadObject<USkeletalMesh>(nullptr,SVDWeaponAssets::MeshPath,nullptr,LOAD_NoWarn);
        // Dedicated SVD clips share the Manny skeleton and source-time cue clock.
        bUsingM4Infima=ViewmodelMesh!=nullptr;
        bSingleShotTrigger=SVDWeaponAssets::bSingleShotTrigger;
        bPistolShotPending=false;
        HipViewmodelLocation=M4HipViewmodelLocation+FVector(6.f,0.f,0.f);
        if (!bPresentationOnly) QuickCombatAnimation=LoadObject<UAnimSequence>(nullptr,*SVDWeaponAssets::AnimationPath(TEXT("quick_melee")));
        // Measured eye relief behind the baked PSO-1 rear sight marker.
        ADSRearEyeDistance=SVDWeaponAssets::ADSRearEyeDistance;
        UE_LOG(LogTemp, Display, TEXT("SVD_ACTIVE mesh=%s eye=%.2f single_shot=%d"),
            *GetPathNameSafe(ViewmodelMesh), ADSRearEyeDistance, bSingleShotTrigger ? 1 : 0);
    }
    if (ActiveInventoryWeaponDefinition == PKMLowpolyWeaponAssets::Definition)
    {
        ViewmodelMesh=LoadObject<USkeletalMesh>(nullptr,PKMLowpolyWeaponAssets::MeshPath);
        bUsingM4Infima=ViewmodelMesh!=nullptr;
        // Clear the central view of the raised carry handle as a complete
        // weapon/arms assembly. Reload framing and calibrated ADS stay separate.
        HipViewmodelLocation=LMGHipViewmodelLocation;
        ADSRearEyeDistance=20.f;
        if (!bPresentationOnly) QuickCombatAnimation=LoadObject<UAnimSequence>(nullptr,*PKMLowpolyWeaponAssets::AnimationPath(TEXT("quick_melee")));
    }
    if (IsTubeShotgunWeapon())
    {
        ViewmodelMesh=LoadObject<USkeletalMesh>(nullptr,IsM870Weapon()?M870WeaponAssets::MeshPath:Super90WeaponAssets::MeshPath);
        bUsingM4Infima=ViewmodelMesh!=nullptr;
        bSingleShotTrigger=true;
        bPistolShotPending=false;
        HipViewmodelLocation=M4HipViewmodelLocation;
        ADSRearEyeDistance=18.f;
        if(!bPresentationOnly)QuickCombatAnimation=LoadObject<UAnimSequence>(nullptr,*(IsM870Weapon()?M870WeaponAssets::AnimationPath(TEXT("quick_melee")):Super90WeaponAssets::AnimationPath(TEXT("quick_melee"))));
    }
    bUsingReplacement = ViewmodelMesh != nullptr;
    if (!ViewmodelMesh) ViewmodelMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Weapons/AKM/SK_AKM_Viewmodel.SK_AKM_Viewmodel"));
    if (ViewmodelMesh)
    {
        // Restore the family baseline on swaps; a pistol's reference-pose bounds
        // otherwise cull the live receiver while its static attachments survive.
        AKMViewmodel->SetBoundsScale(ActiveInventoryWeaponDefinition==PKMLowpolyWeaponAssets::Definition ? 2.f : bUseDanWesson715 ? DanWesson715WeaponAssets::ViewmodelBoundsScale : UsesMW19RifleMotion() ? 5.f : IsPitViperWeapon() ? PitViper2011WeaponAssets::ViewmodelBoundsScale : bUseM1911 ? M1911WeaponAssets::ViewmodelBoundsScale : 1.f);
        AKMViewmodel->EmptyOverrideMaterials();
        if(ASH12Eclipse::CustomOn(AKMViewmodel))AKMViewmodel->ClearMorphTargets();
        AKMViewmodel->SetSkeletalMeshAsset(ViewmodelMesh);
        AKMViewmodel->SetRelativeLocation(HipViewmodelLocation);
        AKMViewmodel->SetRelativeRotation(GetViewmodelBaseRotation());
        // Component LOD visibility survives a mesh swap when the LOD count is
        // unchanged. M4 suppressor/drum section indices are unrelated to AKM.
        for(int32 L=0;L<ViewmodelMesh->GetLODNum();++L)AKMViewmodel->ShowAllMaterialSections(L);
        // Also applies to icon/pickup rigs, which return before combat setup.
        if(IsTubeShotgunWeapon())Super90WeaponAssets::SetLooseShellVisible(AKMViewmodel,false);
        InitializeFoldingSights();
        PKMLowpolyWeaponAssets::SetSections(AKMViewmodel,false,false,0.f,100);
        LMG201WeaponAssets::SetMagazineSections(AKMViewmodel,LMG201FeedVisibility);
    }
    IdleAnimation = LoadAKMAnimation(TEXT("A_AKM_idle"));
    RifleHipFraming.Initialize(ActiveInventoryWeaponDefinition, IdleAnimation,
        M4HipViewmodelLocation, GetViewmodelBaseRotation(), ViewmodelScale, AKMSoviet::Matches(AKMViewmodel));
    AKMViewmodel->SetRelativeLocation(RifleHipFraming.Location(HipViewmodelLocation));
    AKMViewmodel->SetRelativeRotation(RifleHipFraming.Rotation(GetViewmodelBaseRotation().Quaternion()));
    if (bPresentationOnly)
    {
        // RSH's mesh keeps the shared 715 bind pose. Its private base layer is
        // part of the mechanical assembly, including in icons and pickups.
        WeaponGripProfiles.Reset();
        if (IsRSH12Weapon())
        {
            TMap<TObjectPtr<UAnimSequence>, TObjectPtr<UAnimSequence>> BaseSupport;
            InitializeWeaponGripFamily(TEXT("base"), BaseSupport);
            AimAnimation = IdleAnimation;
        }
        // Callers pose the preview explicitly; combat, audio and FX stay unloaded.
        AKMViewmodel->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        return;
    }
    InitializeSuper90Speedloader();
    Super90WalkAnimation=IsTubeShotgunWeapon()?LoadAKMAnimation(TEXT("A_AKM_walk")):nullptr;
    Super90RunAnimation=IsTubeShotgunWeapon()?LoadAKMAnimation(TEXT("A_AKM_run")):nullptr;
    AimAnimation = LoadAKMAnimation(TEXT("A_AKM_aim"));
    FireAnimation = LoadAKMAnimation(TEXT("A_AKM_fire"));
    AimFireAnimation = LoadAKMAnimation(TEXT("A_AKM_aim_fire"));
    if (IsRSH12Weapon())
    {
        // ADS moves this complete viewmodel to its calibrated sight line. Keep
        // both hands on the same grip instead of blending separate arm chains.
        AimAnimation = IdleAnimation;
        AimFireAnimation = FireAnimation;
    }
    ReloadAnimation = LoadAKMAnimation(TEXT("A_AKM_reload"));
    ReloadEmptyAnimation = LoadAKMAnimation(TEXT("A_AKM_reload_empty"));
    DrumReloadAnimation=IsHK416Weapon()?LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(TEXT("drum_reload"))):(IsTubeShotgunWeapon()||SVDWeaponAssets::Matches(AKMViewmodel)||SVCHWeaponAssets::Matches(AKMViewmodel))?nullptr:LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload.A_M4_DrumContact_reload"));
    DrumReloadEmptyAnimation=IsHK416Weapon()?LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(TEXT("drum_reload_empty"))):(IsTubeShotgunWeapon()||SVDWeaponAssets::Matches(AKMViewmodel)||SVCHWeaponAssets::Matches(AKMViewmodel))?nullptr:LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty.A_M4_DrumContact_reload_empty"));
    if(AKMSoviet::Matches(AKMViewmodel) && !UsesMW19RifleMotion()){
        ReloadAnimation=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Weapons/AKMIntegration/SovietFab/ReloadPolish/base/A_AKM_reload"));
        ReloadEmptyAnimation=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Weapons/AKMIntegration/SovietFab/ReloadPolish/base/A_AKM_reload_empty"));
        DrumReloadAnimation=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Weapons/AKMDrumFreeDrop20260920/base/A_AKM_drum_reload"));
        DrumReloadEmptyAnimation=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Weapons/AKMDrumFreeDrop20260920/base/A_AKM_drum_reload_empty"));
    }
    if (bUseQBZ191) {
        DrumReloadAnimation=LoadAKMAnimation(TEXT("A_AKM_drum_reload"));
        DrumReloadEmptyAnimation=LoadAKMAnimation(TEXT("A_AKM_drum_reload_empty"));
    }
    if (bUseM16)
    {
        DrumReloadAnimation=LoadObject<UAnimSequence>(nullptr,*M16Attachments::AnimationPath(TEXT("base"),TEXT("drum_reload")));
        DrumReloadEmptyAnimation=LoadObject<UAnimSequence>(nullptr,*M16Attachments::AnimationPath(TEXT("base"),TEXT("drum_reload_empty")));
    }
    // DW715 retains its original inspect; M1911 uses that clip's native-grip adaptation.
    InspectAnimation = IsTubeShotgunWeapon() || IsHK416Weapon() || IsPistolWeapon() || SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel) || bUseM16 || PKMLowpolyWeaponAssets::Matches(AKMViewmodel) ? LoadAKMAnimation(TEXT("A_AKM_inspect")) : bUsingM4Infima ? nullptr : LoadAKMAnimation(TEXT("A_AKM_inspect"));
    if(bUseM1911 && DualPistols)DualPistols->PrepareSingleInspect();
    if (bUsingReplacement) EquipAnimation = LoadAKMAnimation(TEXT("A_AKM_equip"));
    DrumSupportAnimations.Reset();
    WeaponGripProfiles.Reset();
    if (LMG201WeaponAssets::Matches(AKMViewmodel) || IsRSH12Weapon() || SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        TMap<TObjectPtr<UAnimSequence>, TObjectPtr<UAnimSequence>> BaseSupport;
        InitializeWeaponGripFamily(TEXT("base"), BaseSupport);
    }
    const bool bSharedDrum=(!IsPistolWeapon()||IsG18Weapon()) && InitializeWeaponGripFamily(TEXT("drum"),DrumSupportAnimations);
    if(!bSharedDrum && IsHK416Weapon())
    {
        const TPair<UAnimSequence*,const TCHAR*> Support[]={{IdleAnimation,TEXT("idle")},{AimAnimation,TEXT("aim")},{FireAnimation,TEXT("fire")},{AimFireAnimation,TEXT("aim_fire")},{EquipAnimation,TEXT("equip_charge")},{InspectAnimation,TEXT("inspect")}};
        for(const auto& Pair:Support)if(Pair.Key)
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(Pair.Value,TEXT("drum"))))DrumSupportAnimations.Add(Pair.Key,Clip);
    }

    if (!bSharedDrum && !UsesMW19RifleMotion() && bUsingM4Infima && !IsTubeShotgunWeapon() && !IsHK416Weapon() && !bUseQBZ191 && !bUseM16 && !IsPistolWeapon() && !SVDWeaponAssets::Matches(AKMViewmodel) && !SVCHWeaponAssets::Matches(AKMViewmodel) && !PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
        for (UAnimSequence* Base : {IdleAnimation.Get(), AimAnimation.Get(), FireAnimation.Get(), AimFireAnimation.Get(), EquipAnimation.Get()})
            if (Base)
            {
                const FString Path=FString::Printf(TEXT("/Game/Weapons/M4DrumGripRebuilt/Support/%s.%s"),*Base->GetName(),*Base->GetName());
                if (auto* Support=LoadObject<UAnimSequence>(nullptr,*Path))DrumSupportAnimations.Add(Base,Support);
            }

    if (A762WeaponAssets::Matches(AKMViewmodel) && !UsesMW19RifleMotion())
    {
        DrumReloadAnimation=LoadObject<UAnimSequence>(nullptr,*A762Attachments::AnimationPath(TEXT("base"),TEXT("drum_reload")));
        DrumReloadEmptyAnimation=LoadObject<UAnimSequence>(nullptr,*A762Attachments::AnimationPath(TEXT("base"),TEXT("drum_reload_empty")));
    }
    ForegripAnimations.Reset(); PrismGripAnimations.Reset(); VerticalGripAnimations.Reset(); CantedGripAnimations.Reset();
    if (!bSharedDrum && bUseM16)
    {
        const TPair<UAnimSequence*,const TCHAR*> Support[]={{IdleAnimation,TEXT("idle")},{AimAnimation,TEXT("aim")},
            {FireAnimation,TEXT("fire")},{AimFireAnimation,TEXT("aim_fire")},{EquipAnimation,TEXT("equip")},{InspectAnimation,TEXT("inspect")}};
        for(const auto& Pair:Support)
            if(Pair.Key)
                if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*M16Attachments::AnimationPath(TEXT("drum"),Pair.Value)))
                    DrumSupportAnimations.Add(Pair.Key,Clip);
    }
    if (!IsPistolWeapon() || IsRSH12Weapon())
    {
        InitializeForegripAnimations();
        InitializePrismGripAnimations();
        InitializeCantedGripAnimations();
        InitializeVerticalGripAnimations();
    }
    PistolIdleEmptyAnimation = bUseM1911 ? LoadAKMAnimation(TEXT("A_AKM_idle_empty")) : nullptr;
    PistolSprintAnimation = IsPistolWeapon()
        ? LoadObject<UAnimSequence>(nullptr, *(IsNightjarWeapon() ? NightjarAssets::AnimationPath(TEXT("sprint")) : IsDesertEagleWeapon() ? DesertEagleAssets::AnimationPath(TEXT("sprint")) : IsPitViperWeapon() ? PitViper2011WeaponAssets::AnimationPath(TEXT("sprint")) : IsG18Weapon() ? G18WeaponAssets::AnimationPath(TEXT("sprint")) : PistolLocomotionAssets::AnimationPath(bUseDanWesson715))) : nullptr;
    PistolSprintEmptyAnimation = bUseM1911
        ? LoadObject<UAnimSequence>(nullptr, *(IsNightjarWeapon() ? NightjarAssets::AnimationPath(TEXT("sprint_empty")) : IsDesertEagleWeapon() ? DesertEagleAssets::AnimationPath(TEXT("sprint_empty")) : IsPitViperWeapon() ? PitViper2011WeaponAssets::AnimationPath(TEXT("sprint_empty")) : IsG18Weapon() ? G18WeaponAssets::AnimationPath(TEXT("sprint_empty")) : PistolLocomotionAssets::AnimationPath(false, true))) : nullptr;
    PistolAimEmptyAnimation = bUseM1911 ? LoadAKMAnimation(TEXT("A_AKM_aim_empty")) : nullptr;
    PistolFireLastAnimation = (bUseM1911 || IsTubeShotgunWeapon()) ? LoadAKMAnimation(TEXT("A_AKM_fire_last")) : nullptr;
    PistolAimFireLastAnimation = bUseM1911 ? LoadAKMAnimation(TEXT("A_AKM_aim_fire_last")) : nullptr;
    if (IsPistolWeapon()) { DrumReloadAnimation = nullptr; DrumReloadEmptyAnimation = nullptr; }
    LMG201ClothReloadAnimation=nullptr;LMG201ClothReloadEmptyAnimation=nullptr;
    if (LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        DrumReloadAnimation=LoadObject<UAnimSequence>(nullptr,*LMG201WeaponAssets::DrumAnimationPath(TEXT("base"),TEXT("reload")));
        DrumReloadEmptyAnimation=LoadObject<UAnimSequence>(nullptr,*LMG201WeaponAssets::DrumAnimationPath(TEXT("base"),TEXT("reload_empty")));
        LMG201ClothReloadAnimation=LoadObject<UAnimSequence>(nullptr,*LMG201WeaponAssets::ClothAnimationPath(TEXT("base"),TEXT("reload")));
        LMG201ClothReloadEmptyAnimation=LoadObject<UAnimSequence>(nullptr,*LMG201WeaponAssets::ClothAnimationPath(TEXT("base"),TEXT("reload_empty")));
    }
    if (UsesMW19RifleMotion())
    {
        const bool bMW19AKM = UsesMW19AKMMotion();
        auto LoadMW19 = [this, bMW19AKM](const TCHAR* Clip) -> UAnimSequence*
        {
            const FString Path = bMW19AKM
                ? AKMMW19Assets::AnimationPath(ActiveInventoryWeaponDefinition, Clip)
                : M4A1MW19Assets::AnimationPath(ActiveInventoryWeaponDefinition, Clip,
                    M4A1MW19Assets::IsExtendedBoxMagazineId(AppliedWeaponVisualParts.FindRef(TEXT("magazine"))));
            return LoadObject<UAnimSequence>(nullptr, *Path);
        };
        auto LoadMW19Grip = [this, bMW19AKM](const TCHAR* Family) -> UAnimSequence*
        {
            const FString Path = bMW19AKM
                ? AKMMW19Assets::GripRefPath(ActiveInventoryWeaponDefinition, Family)
                : M4A1MW19Assets::GripRefPath(ActiveInventoryWeaponDefinition, Family);
            return LoadObject<UAnimSequence>(nullptr, *Path);
        };
        IdleAnimation = LoadMW19(TEXT("idle"));
        AimAnimation = LoadMW19(TEXT("aim_idle"));
        FireAnimation = LoadMW19(TEXT("fire"));
        AimFireAnimation = LoadMW19(TEXT("fire_ads"));
        ReloadAnimation = LoadMW19(TEXT("reload"));
        ReloadEmptyAnimation = LoadMW19(TEXT("reload_empty"));
        DrumReloadAnimation = LoadMW19(TEXT("reload_drum"));
        DrumReloadEmptyAnimation = LoadMW19(TEXT("reload_empty_drum"));
        InspectAnimation = LoadMW19(TEXT("inspect"));
        EquipAnimation = LoadMW19(TEXT("draw"));
        MW19DrawFirstAnimation = LoadMW19(TEXT("draw_first"));
        MW19DrawAnimation = EquipAnimation;
        MW19HolsterAnimation = LoadMW19(TEXT("holster"));
        MW19IdleEmptyAnimation = bMW19AKM ? nullptr : LoadMW19(TEXT("idle_empty"));
        MW19FireLastAnimation = bMW19AKM ? nullptr : LoadMW19(TEXT("fire_last"));
        MW19AdsInAnimation = LoadMW19(TEXT("ads_in"));
        MW19AdsOutAnimation = LoadMW19(TEXT("ads_out"));
        MW19WalkLoopAnimation = LoadMW19(TEXT("walk_loop"));
        MW19JogLoopAnimation = LoadMW19(TEXT("jog_loop"));
        MW19JogOutAnimation = LoadMW19(TEXT("jog_out"));
        MW19JumpAnimation = LoadMW19(TEXT("jump"));
        MW19FreefallLoopAnimation = LoadMW19(TEXT("freefall_loop"));
        MW19JumpLandAnimation = LoadMW19(TEXT("jump_land"));
        MW19SemiOnAnimation = LoadMW19(TEXT("semi_on"));
        MW19SemiOffAnimation = LoadMW19(TEXT("semi_off"));
        MW19MeleeMissAnimation = LoadMW19(TEXT("melee_miss_01"));
        MW19MeleeHitAnimation = LoadMW19(TEXT("melee_hit_01"));
        if (bMW19AKM && ActiveInventoryWeaponDefinition == TEXT("ue_akm"))
        {
            MW19FireLanceMissAnimation = LoadObject<UAnimSequence>(nullptr, *AKMMW19Assets::FireLanceMissPath());
            MW19FireLanceHitAnimation = LoadObject<UAnimSequence>(nullptr, *AKMMW19Assets::FireLanceHitPath());
        }
        QuickCombatAnimation = MW19MeleeMissAnimation;
        MW19GripRefAngled = LoadMW19Grip(TEXT("angled"));
        MW19GripRefVertical = LoadMW19Grip(TEXT("vertical"));
        MW19GripRefCanted = LoadMW19Grip(TEXT("canted"));
        MW19GripRefPrism = LoadMW19Grip(TEXT("prism"));
        // Never fall back into legacy Infima/Soviet drum or foregrip replacement clips; FGripPoseLayer handles all 4 foregrips.
        DrumSupportAnimations.Reset();
        ForegripAnimations.Reset();
        VerticalGripAnimations.Reset();
        CantedGripAnimations.Reset();
        PrismGripAnimations.Reset();
        bForegripAnimsInitialized = bPrismGripAnimsInitialized = bCantedGripAnimsInitialized = bVerticalGripAnimsInitialized = true;
    }
    ActiveActionAnimation = nullptr;
    AKMViewmodel->SetAnimInstanceClass(UFPSGunplayAnimInstance::StaticClass());
    if (auto* Sprint = FindComponentByClass<UM4TacticalSprintComponent>())
        Sprint->Configure(IsPistolWeapon() ? ERifleSprintWeapon::None
            : IsM870Weapon() ? ERifleSprintWeapon::M870
            : IsSuper90Weapon() ? ERifleSprintWeapon::Super90
            : SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel) ? ERifleSprintWeapon::SVD
            : PKMLowpolyWeaponAssets::Matches(AKMViewmodel) ? ERifleSprintWeapon::PKM
            : bUseM16 ? ERifleSprintWeapon::M16
            : bUseASH12 ? ERifleSprintWeapon::ASH12
            : bUseQBZ191 ? ERifleSprintWeapon::QBZ191
            : bUsingM4Infima && bUseM4Infima ? ERifleSprintWeapon::M4
            : AKMSoviet::Matches(AKMViewmodel) || A762WeaponAssets::Matches(AKMViewmodel) || LMG201WeaponAssets::Matches(AKMViewmodel) ? ERifleSprintWeapon::AKM : ERifleSprintWeapon::None);
    GunplayAnimation = Cast<UFPSGunplayAnimInstance>(AKMViewmodel->GetAnimInstance());
    if (GunplayAnimation)
    {
        if(IsRSH12Weapon())GunplayAnimation->GripProfile=WeaponGripProfileFor(EM4SprintGrip::Base);
        GunplayAnimation->IdleClip = IdleAnimation;
        GunplayAnimation->AimClip = AimAnimation;
    }
    WeaponFX->Initialize(AKMViewmodel, FirstPersonCamera);
    FireSound = LoadAKMSound(TEXT("S_AKM_Fire"));
    if(IsRSH12Weapon())FireSound=LoadObject<USoundBase>(nullptr,*RSH12WeaponAssets::SoundPath(TEXT("Fire")));
    // PKM owns its fire one-shot; the AKM family fallback above stays untouched
    // for every other rifle and remains the fallback if this asset is absent.
    if (PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
        if (USoundBase* PKMFire = LoadObject<USoundBase>(nullptr, PKMLowpolyWeaponAssets::FireSoundPath))
            FireSound = PKMFire;
    RevolverSpeedloaderSounds.Reset();
    if (bUseDanWesson715)
        for (const auto& Cue : DanWesson715WeaponAssets::SpeedloaderSoundCues)
            RevolverSpeedloaderSounds.Add(LoadObject<USoundBase>(nullptr, *DanWesson715WeaponAssets::SpeedloaderSoundPath(Cue.Name)));
    RifleFireVariants.Reset();
    RifleSuppressedVariants.Reset();
    LastRifleFireVariant = INDEX_NONE;
    if(IsTubeShotgunWeapon())
    {
        // The user-selected gamedev one-shot replaces the previous Mossberg variants.
        if(FireSound)RifleFireVariants.Add(FireSound);
        RifleFireConcurrency=NewObject<USoundConcurrency>(this);
        RifleFireConcurrency->Concurrency.MaxCount=4;
        RifleFireConcurrency->Concurrency.bLimitToOwner=true;
        RifleFireConcurrency->Concurrency.ResolutionRule=EMaxConcurrentResolutionRule::StopOldest;
        RifleFireConcurrency->Concurrency.VoiceStealReleaseTime=.02f;
    }
    if (IsG18Weapon())
    {
        for (int32 Index=1;Index<=4;++Index)
        {
            if(auto* Sound=LoadObject<USoundBase>(nullptr,*G18WeaponAssets::SoundPath(FString::Printf(TEXT("Fire_%02d"),Index))))RifleFireVariants.Add(Sound);
        }
        SuppressedFireSound=LoadObject<USoundBase>(nullptr,PistolAudioAssets::Suppressed);
        if(SuppressedFireSound)RifleSuppressedVariants.Add(SuppressedFireSound);
        RifleFireConcurrency=NewObject<USoundConcurrency>(this);
        RifleFireConcurrency->Concurrency.MaxCount=6;
        RifleFireConcurrency->Concurrency.bLimitToOwner=true;
        RifleFireConcurrency->Concurrency.ResolutionRule=EMaxConcurrentResolutionRule::StopOldest;
        RifleFireConcurrency->Concurrency.VoiceStealReleaseTime=.02f;
    }
    else if (bUseM1911 || IsRSH12Weapon())
    {
        // Supported pistols, including RSH, share the selected suppressor cue.
        // Dual-wield main-hand audio reads this binding as well.
        SuppressedFireSound=LoadObject<USoundBase>(nullptr,PistolAudioAssets::Suppressed);
    }
    if (bUsingM4Infima && !IsTubeShotgunWeapon() && !IsPistolWeapon() && !PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
    {
        const TCHAR* AudioWeapon = bUseQBZ191 ? TEXT("QBZ191") : TEXT("M4");
        for (int32 Index = 1; Index <= 4; ++Index)
        {
            const FString Base = FString::Printf(TEXT("/Game/Weapons/FreeFirearmAudio20260913/S_%s_"), AudioWeapon);
            const FString FirePath = bUseQBZ191
                ? Base + FString::Printf(TEXT("Fire_%02d"), Index)
                : FString::Printf(TEXT("/Game/Weapons/M4OriginalAudio20260913/S_M4_Original_%02d"), Index);
            if (!bUseASH12 && !bUseM16 && !SVDWeaponAssets::Matches(AKMViewmodel) && !SVCHWeaponAssets::Matches(AKMViewmodel))
                if (USoundBase* Sound = LoadObject<USoundBase>(nullptr, *FirePath))
                    RifleFireVariants.Add(Sound);
            const FString SuppressedPath = bUseASH12
                ? FString::Printf(TEXT("/Game/Weapons/ASH12/SuppressedAudio20260920/S_ASH12_Suppressed_%02d"), Index)
                : !bUseQBZ191 && !bUseM16
                    ? FString::Printf(TEXT("/Game/Weapons/M4SuppressedAudio20260921/S_M4_Suppressed_%02d"), Index)
                    : Base + FString::Printf(TEXT("Suppressed_%02d"), Index);
            if (USoundBase* Sound = LoadObject<USoundBase>(nullptr, *SuppressedPath))
                RifleSuppressedVariants.Add(Sound);
        }
        // ASH-12 uses the supplied one-shot in the overlapping-tail player;
        // the generic M4 variant bank must not replace it on equip.
        if (bUseASH12 && FireSound) RifleFireVariants.Add(FireSound);
        if (bUseM16 && FireSound) RifleFireVariants.Add(FireSound);
        if (SVDWeaponAssets::Matches(AKMViewmodel))
            for(int32 Index=1;Index<=SVDWeaponAssets::FireVariantCount;++Index)
                if(auto* Sound=LoadObject<USoundBase>(nullptr,*SVDWeaponAssets::FireSoundPath(Index)))RifleFireVariants.Add(Sound);
        if (!RifleFireVariants.IsEmpty()) FireSound = RifleFireVariants[0];
        if (!RifleSuppressedVariants.IsEmpty()) SuppressedFireSound = RifleSuppressedVariants[0];
        RifleFireConcurrency = NewObject<USoundConcurrency>(this);
        RifleFireConcurrency->Concurrency.MaxCount = 6;
        RifleFireConcurrency->Concurrency.bLimitToOwner = true;
        RifleFireConcurrency->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopOldest;
        RifleFireConcurrency->Concurrency.VoiceStealReleaseTime = 0.02f;
    }
    if (LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        for (int32 Index = 1; Index <= LMG201WeaponAssets::FireVariantCount; ++Index)
            if (auto* Sound = LoadObject<USoundBase>(nullptr, *LMG201WeaponAssets::FireSoundPath(Index)))
                RifleFireVariants.Add(Sound);
        if (!RifleFireVariants.IsEmpty()) FireSound = RifleFireVariants[0];
        // Preserve short recording tails under automatic fire with the existing
        // no-adjacent-repeat player. Suppressor routing retains its own sound.
        RifleFireConcurrency = NewObject<USoundConcurrency>(this);
        RifleFireConcurrency->Concurrency.MaxCount = 6;
        RifleFireConcurrency->Concurrency.bLimitToOwner = true;
        RifleFireConcurrency->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopOldest;
        RifleFireConcurrency->Concurrency.VoiceStealReleaseTime = 0.02f;
    }
    if (AKMSoviet::Matches(AKMViewmodel))
        if (!bPresentationOnly) SuppressedFireSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Weapons/AKM/SuppressedAudio20260921/S_AKM_Suppressed"));
    EquipSound = LoadAKMSound(TEXT("S_AKM_Equip"));
    MagOutSound = LoadAKMSound(TEXT("S_AKM_MagOut"));
    MagInsertSound = LoadAKMSound(TEXT("S_AKM_MagInsert"));
    MagSeatSound = LoadAKMSound(TEXT("S_AKM_MagSeat"));
    ChargePullSound = LoadAKMSound(TEXT("S_AKM_ChargePull"));
    ChargeReleaseSound = LoadAKMSound(TEXT("S_AKM_ChargeRelease"));
    DryClickSound = LoadAKMSound(TEXT("S_AKM_DryClick"));
    CriticalHitSound = LoadAKMSound(TEXT("S_AKM_CriticalHit"));
    BoltReleaseSound = IsTubeShotgunWeapon() ? ChargeReleaseSound.Get() : bUsingM4Infima ? LoadObject<USoundBase>(nullptr, TEXT("/Game/Weapons/M4AnimationAuditFinal/S_HK416_BoltRelease.S_HK416_BoltRelease")) : nullptr;

    // Preload reload/bipod/ADS mechanical cues for the equipped weapon so starting
    // a reload or seating a bipod never triggers synchronous LoadObject/FlushAsyncLoading.
    PreloadedMechanicalSounds.Reset();
    if (UsesMW19AKMMotion())
    {
        // Preserve built-in project AKM/A762 gunfire (S_AKM_Fire), suppressed banks
        // (RifleSuppressedAudio20261015/{AKM,A762}), dry-click and crit SFX; replace and
        // fill all mechanical/handling/reload/inspect/selector/ADS/melee slots from AKM MW19.
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *AKMMW19Assets::SoundPath(TEXT("wfoly_plr_ar_akilo47_raise_01")))) EquipSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *AKMMW19Assets::SoundPath(TEXT("wfoly_plr_ar_akilo47_reload_02")))) MagOutSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *AKMMW19Assets::SoundPath(TEXT("wfoly_plr_ar_akilo47_reload_035")))) MagInsertSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *AKMMW19Assets::SoundPath(TEXT("wfoly_plr_ar_akilo47_reload_04")))) MagSeatSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *AKMMW19Assets::SoundPath(TEXT("wfoly_plr_ar_akilo47_reload_empty_05")))) ChargePullSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *AKMMW19Assets::SoundPath(TEXT("wfoly_plr_ar_akilo47_reload_empty_06"))))
        {
            ChargeReleaseSound = S;
            BoltReleaseSound = S;
        }
        if (!IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer)
        {
            for (const TCHAR* Key : AKMMW19Assets::AllPreloadSoundKeys())
                GetCachedMechanicalSound(AKMMW19Assets::SoundPath(Key));
        }
    }
    else if (UsesMW19RifleMotion())
    {
        RifleFireVariants.Reset();
        RifleSuppressedVariants.Reset();
        MW19FireLastVariants.Reset();
        for (int32 Index = 1; Index <= M4A1MW19Assets::FireVariantCount; ++Index)
            if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::FireSoundPath(Index)))
                RifleFireVariants.Add(S);
        for (int32 Index = 1; Index <= M4A1MW19Assets::SuppressedVariantCount; ++Index)
            if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SuppressedFireSoundPath(Index)))
                RifleSuppressedVariants.Add(S);
        for (int32 Index = 1; Index <= M4A1MW19Assets::FireLastVariantCount; ++Index)
            if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::FireLastSoundPath(Index)))
                MW19FireLastVariants.Add(S);
        if (!RifleFireVariants.IsEmpty()) FireSound = RifleFireVariants[0];
        if (!RifleSuppressedVariants.IsEmpty()) SuppressedFireSound = RifleSuppressedVariants[0];
        MW19FireFirstSound = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("mw19_mike4_fire_first")));
        MW19FireLastMechSound = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("mw19_mike4_fire_last")));
        MW19FireDisconnectorSound = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("mw19_mike4_fire_disconnector")));
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("weap_mike4_raise_plr")))) EquipSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("weap_mike4_reload_empty_magout_plr")))) MagOutSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("weap_mike4_reload_magin_plr")))) MagInsertSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("weap_mike4_reload_magin_plr_02")))) MagSeatSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("weap_mike4_raise_first_02")))) ChargePullSound = S;
        if (USoundBase* S = LoadObject<USoundBase>(nullptr, *M4A1MW19Assets::SoundPath(TEXT("weap_mike4_reload_empty_chamber_plr"))))
        {
            ChargeReleaseSound = S;
            BoltReleaseSound = S;
        }
        RifleFireConcurrency = NewObject<USoundConcurrency>(this);
        RifleFireConcurrency->Concurrency.MaxCount = 4;
        RifleFireConcurrency->Concurrency.bLimitToOwner = true;
        RifleFireConcurrency->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopOldest;
        RifleFireConcurrency->Concurrency.VoiceStealReleaseTime = 0.025f;
        if (!IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer)
        {
            for (const TCHAR* Key : M4A1MW19Assets::AllPreloadSoundKeys())
                GetCachedMechanicalSound(M4A1MW19Assets::SoundPath(Key));
        }
    }
    if (LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        for (const TCHAR* Contact : {TEXT("CoverOpen"), TEXT("BoxOut"), TEXT("BoxInsert"), TEXT("BeltSeat"), TEXT("CoverClose"), TEXT("BeltLift")})
            GetCachedMechanicalSound(PKMReloadAudio::ContactPath(Contact));
        GetCachedMechanicalSound(TEXT("/Game/Weapons/AKM/VideoAudio20260921/S_AKM_ChargePull.S_AKM_ChargePull"));
        GetCachedMechanicalSound(TEXT("/Game/Weapons/AKM/VideoAudio20260921/S_AKM_ChargeRelease.S_AKM_ChargeRelease"));
    }
    if (PKMLowpolyWeaponAssets::SharesFeedMotion(AKMViewmodel))
    {
        for (const TCHAR* Contact : {TEXT("CoverOpen"), TEXT("BeltLift"), TEXT("BoxOut"), TEXT("BoxInsert"), TEXT("BeltSeat"), TEXT("CoverClose"),
            TEXT("ChargePullMove"), TEXT("ChargeRearStop"), TEXT("ChargePushMove"), TEXT("ChargeFrontStop")})
        {
            GetCachedMechanicalSound(PKMReloadAudio::ContactPath(Contact));
            if (bM249Audio) GetCachedMechanicalSound(M249WeaponAssets::ReloadSoundPath(Contact));
        }
        if (bM249Audio)
        {
            for (const TCHAR* Contact : {TEXT("SideMagOut"), TEXT("SideMagInsert"), TEXT("SideMagSeat")})
                GetCachedMechanicalSound(M249WeaponAssets::ReloadSoundPath(Contact));
            GetCachedMechanicalSound(TEXT("/Game/Weapons/M4HK416Audio/S_HK416_MagOut"));
            GetCachedMechanicalSound(TEXT("/Game/Weapons/M4HK416Audio/S_HK416_MagInsert"));
            GetCachedMechanicalSound(TEXT("/Game/Weapons/M4HK416Audio/S_HK416_MagSeat"));
            GetCachedMechanicalSound(M249WeaponAssets::ADSSoundPath(true));
            GetCachedMechanicalSound(M249WeaponAssets::ADSSoundPath(false));
        }
    }
}

void AFPSGAMECharacter::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis(TEXT("MoveForward"), this, &AFPSGAMECharacter::MoveForward);
    Input->BindAxis(TEXT("MoveRight"), this, &AFPSGAMECharacter::MoveRight);
    Input->BindAxis(TEXT("Turn"), this, &AFPSGAMECharacter::Turn);
    Input->BindAxis(TEXT("LookUp"), this, &AFPSGAMECharacter::LookUp);
    Input->BindAction(TEXT("Jump"), IE_Pressed, this, &AFPSGAMECharacter::JumpPressed);
    Input->BindAction(TEXT("Jump"), IE_Released, this, &AFPSGAMECharacter::JumpReleased);
    Input->BindAction(TEXT("Sprint"), IE_Pressed, this, &AFPSGAMECharacter::SprintPressed);
    Input->BindAction(TEXT("Sprint"), IE_Released, this, &AFPSGAMECharacter::SprintReleased);
    Input->BindAction(TEXT("Slide"), IE_Pressed, this, &AFPSGAMECharacter::SlidePressed);
    Input->BindAction(TEXT("Fire"), IE_Pressed, this, &AFPSGAMECharacter::FirePressed);
    Input->BindAction(TEXT("Fire"), IE_Released, this, &AFPSGAMECharacter::FireInputReleased);
    Input->BindAction(TEXT("Aim"), IE_Pressed, this, &AFPSGAMECharacter::AimPressed);
    Input->BindAction(TEXT("Aim"), IE_Released, this, &AFPSGAMECharacter::AimReleased);
    Input->BindAction(TEXT("Reload"), IE_Pressed, this, &AFPSGAMECharacter::ReloadInputPressed);
    Input->BindAction(TEXT("Reload"), IE_Released, this, &AFPSGAMECharacter::ReloadInputReleased);
    Input->BindAction(TEXT("InspectWeapon"), IE_Pressed, this, &AFPSGAMECharacter::InspectPressed);
    Input->BindAction(TEXT("QuickCombat"), IE_Pressed, this, &AFPSGAMECharacter::QuickCombatPressed);
    Input->BindAction(TEXT("RuneBlades"), IE_Pressed, this, &AFPSGAMECharacter::RuneBladesPressed);
}

void AFPSGAMECharacter::Tick(float DeltaSeconds)
{
    if(auto* Potion=FindComponentByClass<UFPSPotionUseComponent>())Potion->BeginEquipmentFrame();
    Super::Tick(DeltaSeconds);
    // 联机断流冻结：模拟代理超过 0.5s 无移动更新则停本地模拟，防止按旧速度自走出图；
    // OnRep_ReplicatedMovement 到达时解冻（纠正照常应用）。
    if (GetLocalRole() == ROLE_SimulatedProxy && LastNetMovementAt > 0.f)
    {
        if (UCharacterMovementComponent* Movement = GetCharacterMovement())
        {
            const float SinceUpdate = GetWorld()->GetTimeSeconds() - LastNetMovementAt;
            if (SinceUpdate > 0.5f && Movement->IsComponentTickEnabled())
            {
                Movement->SetComponentTickEnabled(false);
                Movement->Velocity = FVector::ZeroVector; // 冻结时清空速度——身体动画读 GetVelocity，旧值会呈原地跑步
                UE_LOG(LogTemp, Warning, TEXT("MPTEST sim frozen (no move update %.1fs): %s"), SinceUpdate, *GetName());
            }
        }
    }
    UpdateAmmoSelection();
    Traversal->Advance(DeltaSeconds);
    // 联机护栏：窗口失焦时输入绑定收不到 KeyUp（PIE 多窗口/Alt+Tab），按住的移动键变"僵尸"
    // 导致弃管玩家永续冲刺跑出场。IsInputKeyDown 读同一份失焦事件流同样瞎——改用 Win32
    // 物理键态（GetAsyncKeyState）轮询，单向清零，不覆盖正常按下路径。
    UHorseRiderComponent* StaleRideCheck = IsLocallyControlled() ? FindComponentByClass<UHorseRiderComponent>() : nullptr;
    if (IsLocallyControlled() && !bMPAutoInputActive) // 合成输入豁免（-MPClientWalk）
    {
        auto PhysKey=[](int32 Vk){ return (GetAsyncKeyState(Vk)&0x8000)!=0; };
        const bool ShiftDown = PhysKey(0x10);
        const bool ForwardDown = PhysKey(0x57)||PhysKey(VK_UP);
        const bool BackDown = PhysKey(0x53)||PhysKey(VK_DOWN);
        const bool RightDown = PhysKey(0x44)||PhysKey(VK_RIGHT);
        const bool LeftDown = PhysKey(0x41)||PhysKey(VK_LEFT);
        bool bClearedStale=false;
        if (!ShiftDown && bSprintHeld) { bSprintHeld = false; bClearedStale=true; }
        if (!ShiftDown && StaleRideCheck && StaleRideCheck->IsCanterInputHeld()) { StaleRideCheck->SetCanter(false); bClearedStale=true; }
        if (!ForwardDown && MoveInput.Y > 0.5f) { MoveInput.Y = 0.f; bClearedStale=true; }
        if (!BackDown && MoveInput.Y < -0.5f) { MoveInput.Y = 0.f; bClearedStale=true; }
        if (!RightDown && MoveInput.X > 0.5f) { MoveInput.X = 0.f; bClearedStale=true; }
        if (!LeftDown && MoveInput.X < -0.5f) { MoveInput.X = 0.f; bClearedStale=true; }
        if (bClearedStale)
        {
            UE_LOG(LogTemp, Warning, TEXT("MPTEST stale input cleared: %s sprint=%d move=(%.1f,%.1f)"),
                *GetName(), bIsSprinting?1:0, MoveInput.X, MoveInput.Y);
        }
    }
    // 联机：档案 TickRuntime 只由本机玩家的 pawn 驱动——否则 N 人局里单例档案每帧被 tick N 遍（体力/回血 N 倍速）。
    if (IsLocallyControlled())
        if (auto* Profile = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>()) Profile->TickRuntime(DeltaSeconds, this);
    SprintToFireLeft = static_cast<float>(FMath::Max(0.0, SprintFireUnlockTime - GetWorld()->GetTimeSeconds()));
    SlideBoostCooldownRemaining = FMath::Max(0.0f, SlideBoostCooldownRemaining - DeltaSeconds);
    JumpBufferRemaining = FMath::Max(0.0f, JumpBufferRemaining - DeltaSeconds);
    // Slide physics advances in CharacterMovement::PerformMovement on both peers.
    TryBufferedJump();
    RefreshMovementState();
    UpdateWeaponState(DeltaSeconds);
    ServicePendingReloadCycle();
    ServiceReloadAfterCasting();
    UpdateM870PumpAudio();
    ServiceRevolverReloadAfterFire();
    // Also recover an empty magazine loaded from a saved profile after equipping.
    const UAKMFireLanceKineticComponent* FireLanceAutoReloadGuard = (IsLocallyControlled() && bInventoryWeaponReady)
        ? FindComponentByClass<UAKMFireLanceKineticComponent>() : nullptr;
    const bool bFireLanceDeferAutoReload = FireLanceAutoReloadGuard
        && (FireLanceAutoReloadGuard->IsJetChargeActive() || FireLanceAutoReloadGuard->IsLanceThrustPresenting());
    if (!IsDualWieldingPistols() && (HasInfiniteReserveAmmo() || (bUseM16 && ReserveAmmo > 0))
        && bInventoryWeaponReady && MagazineAmmo == 0 && !bFireLanceDeferAutoReload && !IsWeaponBusy() && !IsChoosingAmmo()) ReloadPressed();
    if(BipodDeployment)BipodDeployment->Advance(DeltaSeconds);
    if (IsLocallyControlled()) UpdateWeaponFeedback(DeltaSeconds); // M4: 纯表现，远端副本不跑
    // Camera, ground sway and held rigs consume the same takeoff state this frame.
    if (IsLocallyControlled()) UpdateWeaponJumpPose(DeltaSeconds); // M4: 纯表现
    if(DoorPush)DoorPush->Advance(DeltaSeconds);
    if (IsLocallyControlled()) UpdateCamera(DeltaSeconds); // M4: 第一人称相机
    if (IsLocallyControlled()) UpdateViewmodel(DeltaSeconds); // M4: 第一人称视模
    if(DoorPush)DoorPush->UpdatePresentation();
    if (IsLocallyControlled()) UpdateScopePresentation(); // M4: 瞄准镜表现
    if (IsLocallyControlled()) Traversal->UpdatePresentation(DeltaSeconds); // M4: 越野表现
    if (IsLocallyControlled()) if(BipodDeployment)BipodDeployment->ApplyPresentation(); // M4: 支架表现
    if (IsLocallyControlled()) UpdateTurboRamp(DeltaSeconds); // M4: 表现
    ServiceHeldFire();
    UpdateActionPose(DeltaSeconds);
    if (IsLocallyControlled()) UpdateDrumDropVisual(); // M4: 表现
    if (IsLocallyControlled()) UpdateFoldingSights(DeltaSeconds); // M4: 表现
    static const bool bSVDFirstReloadCapture = FParse::Param(FCommandLine::Get(), TEXT("SVDFirstReloadAudit"));
    if (bSVDFirstReloadCapture) RunSVDFirstReloadCapture(DeltaSeconds);
    if (bRunWeaponAudit) RunWeaponAudit(DeltaSeconds);
    if (bRunInfiniteAmmoAudit) RunInfiniteAmmoAudit();
    if (bRunDrumGripAudit) RunDrumGripAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("SkeletonStockAudit"))) RunStockAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("ReloadTimingAudit"))) RunReloadTimingAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("ForegripAudit")) || FParse::Param(FCommandLine::Get(), TEXT("PrismGripAudit")) || FParse::Param(FCommandLine::Get(), TEXT("VerticalGripAudit")) || FParse::Param(FCommandLine::Get(), TEXT("CantedGripAudit"))) RunForegripAudit();
    if (bRunAKMIntegrationAudit) RunAKMIntegrationAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("QBZ191IntegrationAudit"))) RunQBZ191IntegrationAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("ASH12SightCapture"))) RunASH12IntegrationAudit();
    if (bRunSlideCombatAudit) RunSlideCombatAcceptance(DeltaSeconds);
    else if (bRunGunplayAcceptance) RunGunplayAcceptance(DeltaSeconds);
    if (bRunWeaponHandlingAudit) RunWeaponHandlingAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("M1911Audit"))) RunM1911DevelopmentAudit();
    if (FParse::Param(FCommandLine::Get(), TEXT("FrostRuneVisualAudit"))) TickFrostRuneVisualDiagnosis(this);
    if (FParse::Param(FCommandLine::Get(), TEXT("BallisticPresentationAudit"))) RunBallisticPresentationAudit();
    if (bRunMuzzleMigrationAudit) RunMuzzleMigrationAudit();
    LookInput = FVector2D::ZeroVector;
}

bool AFPSGAMECharacter::IsMeleeSkillMovementLocked() const
{
    const auto* Electric=FindComponentByClass<UFPSElectricMagicComponent>();
    const auto* AbsoluteZero=FindComponentByClass<UFPSAbsoluteZeroComponent>();
    const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();
    return UBoundCongregateCaptureComponent::IsCaptured(this)||(Electric&&Electric->IsLanceMovementLocked())||(AbsoluteZero&&AbsoluteZero->IsChanneling())||
        (RuneSword && (RuneSword->IsWhirlwindActive() || RuneSword->IsDashAttackActive()))||
        (Kukri && (Kukri->IsDashAttackActive() || Kukri->IsWhirlwindActive()));
}

void AFPSGAMECharacter::StopMovementForMeleeSkill()
{
    ExitSprintForWeapon();
    SprintPressedAt = -1.0;
    MoveInput = FVector2D::ZeroVector;
    ConsumeMovementInputVector();
    JumpBufferRemaining = 0.f;
    StopJumping();
    Traversal->SetJumpHeld(false);
    auto* Movement = GetCharacterMovement();
    // Stop locomotion without suspending gravity if the cast starts in the air.
    const double FallingSpeed = Movement->IsFalling() ? Movement->Velocity.Z : 0.0;
    Movement->StopMovementImmediately();
    Movement->Velocity.Z = FallingSpeed;
    Movement->UpdateComponentVelocity();
}

void AFPSGAMECharacter::MoveForward(float Value)
{
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsMovementLockedByFishing()){Fish->HandleForwardMoveInput(Value);MoveInput.Y=0.f;return;}
    if(BipodDeployment&&BipodDeployment->BlocksMovement())return; // 架枪锁定：移动输入被忽略，退出后恢复
    if (IsMeleeSkillMovementLocked()) { MoveInput.Y = 0.f; return; }
    // 失焦窗口的轴绑定以最后键值逐帧重发（KeyUp 事件从未到达该窗口）——Tick 里清
    // MoveInput 记账挡不住 AddMovementInput 的逐帧注入，必须在回调源头按物理键态归零。
    if (IsLocallyControlled() && !bMPAutoInputActive && !FMath::IsNearlyZero(Value))
    {
        auto PhysKey=[](int32 Vk){ return (GetAsyncKeyState(Vk)&0x8000)!=0; };
        const bool bPhysDown = Value > 0.f ? (PhysKey(0x57)||PhysKey(VK_UP)) : (PhysKey(0x53)||PhysKey(VK_DOWN));
        if (!bPhysDown) Value = 0.f;
    }
    MoveInput.Y = Value;
    if (!bIsSliding && !IsDodging() && !FMath::IsNearlyZero(Value) && Controller)
        AddMovementInput(FRotationMatrix(FRotator(0.0f, Controller->GetControlRotation().Yaw, 0.0f)).GetUnitAxis(EAxis::X), Value);
}

void AFPSGAMECharacter::MoveRight(float Value)
{
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsMovementLockedByFishing()){Fish->HandleLateralMoveInput(Value);MoveInput.X=0.f;return;}
    if(BipodDeployment&&BipodDeployment->BlocksMovement())return; // 架枪锁定：移动输入被忽略，退出后恢复
    if (IsMeleeSkillMovementLocked()) { MoveInput.X = 0.f; return; }
    if (IsLocallyControlled() && !bMPAutoInputActive && !FMath::IsNearlyZero(Value))
    {
        auto PhysKey=[](int32 Vk){ return (GetAsyncKeyState(Vk)&0x8000)!=0; };
        const bool bPhysDown = Value > 0.f ? (PhysKey(0x44)||PhysKey(VK_RIGHT)) : (PhysKey(0x41)||PhysKey(VK_LEFT));
        if (!bPhysDown) Value = 0.f;
    }
    MoveInput.X = Value;
    if (!bIsSliding && !IsDodging() && !FMath::IsNearlyZero(Value) && Controller)
        AddMovementInput(FRotationMatrix(FRotator(0.0f, Controller->GetControlRotation().Yaw, 0.0f)).GetUnitAxis(EAxis::Y), Value);
}

void AFPSGAMECharacter::Turn(float Value)
{
    if(IsAmmoWheelOpen()){MoveAmmoPointer(FVector2D(Value,0));return;}
    if(RuneSword&&(RuneSword->IsWhirlwindActive()||RuneSword->IsDashAttackActive()))return;
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsWhirlwindActive())return;
    if (const auto* PC=Cast<APlayerController>(Controller); PC && PC->bShowMouseCursor) return;
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandleMouseYawInput(Value)){AddControllerYawInput(Value * LookSensitivityScale() * 0.14f);return;}
    LookInput.X += Value; AddControllerYawInput(Value * LookSensitivityScale());
}
void AFPSGAMECharacter::LookUp(float Value)
{
    if(IsAmmoWheelOpen()){MoveAmmoPointer(FVector2D(0,Value));return;}
    if(RuneSword&&(RuneSword->IsWhirlwindActive()||RuneSword->IsDashAttackActive()))return;
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsWhirlwindActive())return;
    if (const auto* PC=Cast<APlayerController>(Controller); PC && PC->bShowMouseCursor) return;
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandleMousePitchInput(Value)){AddControllerPitchInput(Value * LookSensitivityScale() * 0.14f);return;}
    LookInput.Y += Value; AddControllerPitchInput(Value * LookSensitivityScale());
}
void AFPSGAMECharacter::SprintPressed()
{
    if(BipodDeployment&&BipodDeployment->BlocksMovement())return; // 架枪锁定：冲刺/疾避键无效
    if (const auto* Fish = FindComponentByClass<UFishingComponent>(); Fish && Fish->IsMovementLockedByFishing()) return;
    if (IsMeleeSkillMovementLocked()) return;
    if (bSprintHeld) return;
    SprintPressedAt=(!IsDodging() && !IsTraversing() && Controller && !Controller->IsMoveInputIgnored())
        ? GetWorld()->GetTimeSeconds() : -1.0;
    bSprintHeld = true;
    if (IsDodging()) return;
    if (bIsSliding && CanStand()) StopSlide(true);
    else if (bIsCrouched && CanStand()) UnCrouch();
}
void AFPSGAMECharacter::SprintReleased()
{
    if(auto* Ride=FindComponentByClass<UHorseRiderComponent>();Ride&&(Ride->Active()||Ride->IsCanterInputHeld()))
    {
        Ride->SetCanter(false);
        if(Ride->Active())return;
    }
    const bool bTap=bSprintHeld && SprintPressedAt>=0.0 &&
        GetWorld()->GetTimeSeconds()-SprintPressedAt<=DodgeTapMaximumHold;
    bSprintHeld=false;
    if(RuneSword)RuneSword->ResetDashReadiness();
    if(auto* Kukri=FindComponentByClass<UKukriWeaponComponent>())Kukri->ResetDashReadiness();
    SprintPressedAt=-1.0;
    if (bTap && !IsDoorPushActive()) TryDodge();
}

void AFPSGAMECharacter::SlidePressed()
{
    if(BipodDeployment&&BipodDeployment->BlocksMovement())return; // 架枪锁定：蹲/滑铲键无效
    if (const auto* Fish = FindComponentByClass<UFishingComponent>(); Fish && Fish->IsMovementLockedByFishing()) return;
    if (IsMeleeSkillMovementLocked() || IsTraversing() || IsDodging()) return;
    if (bIsSliding) { StopSlide(false); return; }
    if (bIsCrouched) { if (CanStand()) UnCrouch(); return; }
    // 门槛跟持械移速乘区走：满速要求仍是 600，持机枪降到 402（即 600×0.67），
    // 否则机枪的疾跑上限 469 永远跨不过固定的 600，滑铲静默失效。
    if (GetCharacterMovement()->IsMovingOnGround() && HorizontalSpeed() >= SlideEntrySpeed()) StartSlide(); else Crouch();
}

void AFPSGAMECharacter::JumpPressed()
{
    if(UHandBrainGripLease::Restrains(this))return;
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandleJumpPressed())return;
    if(BipodDeployment&&BipodDeployment->BlocksMovement())return; // 架枪锁定：跳跃/翻越键无效
    if (IsMeleeSkillMovementLocked() || IsDodging()) return;
    Traversal->SetJumpHeld(true);
    if (IsTraversing()) return;
    if (Traversal->TryStart(!bIsSliding && !IsWeaponBusy(true))) { JumpBufferRemaining=0.f; StopJumping(); return; }
    JumpBufferRemaining = JumpInputBufferTime;
    TryBufferedJump();
}
void AFPSGAMECharacter::JumpReleased()
{
    Traversal->SetJumpHeld(false);
    StopJumping();
}

void AFPSGAMECharacter::FirePressed()
{
    if(auto* Use=FindComponentByClass<UFPSPotionUseComponent>();Use&&Use->HandlePrimaryPress())return;
    InterruptWeaponInspection();
    if(IsAmmoWheelOpen() || IsSwitchingWeapon())return;
    if(IsDualWieldingPistols()){DualPistols->Trigger(0,true);return;}
    // 手枪砸击进行中不接开火（枪已离姿态，动作结束才恢复）。
    if(QuickCombatPistol && QuickCombatPistol->IsOccupyingLeftHand())return;
    if(IsCastBlockingLeftHandAction())
    {
        if(RuneSword && RuneSword->IsEquipped())return;
        if(Bow && Bow->IsEquipped())return;
        if(auto* Tools=FindComponentByClass<UProductionToolComponent>();Tools&&Tools->IsEquipped())return;
    }
    // 冲刺攻击是连续奔跑就绪后的被动；未就绪沿用轻／重攻击。
    if(RuneSword && RuneSword->IsEquipped())
    {
        // 就绪检测须在退出奔跑前完成；未就绪沿用普通左键轻／重攻击。
        // The earned charge survives slide-jump and can be released in the air.
        // Use the same readiness gate as the held pose and skill component.
        if(RuneSword->DashReadyFraction()>=1.f-UE_SMALL_NUMBER)
        {RuneSword->TryBeginDashAttack();return;}
        ExitSprintForWeapon();
        RuneSword->BeginPrimaryAttack();
        return;
    }
    // 尼泊尔弯刀：左键三连击（水平横劈 → 左上向右下斜劈 → 双手前刺），连段输入由组件缓冲。
    if(auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsEquipped())
    {
        // 冲刺攻击：连续奔跑就绪后左键双手跳劈（被动 dashAttack，与剑同一准备、体力、伤害与扇区规则）。
        // 就绪检测须在退出奔跑前完成；未就绪沿用普通三连击。
        if(Kukri->DashReadyFraction()>=1.f-UE_SMALL_NUMBER)
        {
            // Capture the real horizontal speed (or a slide jump still queued in LaunchCharacter) before the cast
            // stops locomotion; the player then slides on into the chop and brakes natively (~1 m from a sprint).
            auto* Move=Cast<UFPSCharacterMovementComponent>(GetCharacterMovement());
            const bool bPendingJump=Move&&!Move->PendingLaunchVelocity.IsZero();
            const FVector Carry=Move?(bPendingJump?Move->PendingLaunchVelocity:Move->Velocity):FVector::ZeroVector;
            if(Kukri->TryBeginDashAttack())
            {
                if(IsSliding())StopSlide(true);
                StopMovementForMeleeSkill();
                if(Move&&!Move->BeginMeleeDashMomentum(Carry))
                {
                    Move->PendingLaunchVelocity.X=0.;
                    Move->PendingLaunchVelocity.Y=0.;
                }
            }
            return;
        }
        ExitSprintForWeapon();
        Kukri->BeginPrimaryAttack();
        return;
    }
    // 弓：左键一次按下＝弦上空先搭箭、已搭箭开始拉开；只有真实松手才结算发射。
    if(Staff&&Staff->IsEquipped())
    {
        ExitSprintForWeapon();
        auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        if(Model&&(!Model->PreparedStaffMagicSkill().IsNone()||!Model->SelectedMagicSkill().IsNone()))
            Model->PressStaffMagic();
        else Staff->BeginPrimaryAttack();
        return;
    }
    if(Bow&&Bow->IsEquipped()){ExitSprintForWeapon();Bow->SetTriggerHeld(true);Bow->BeginPrimaryAttack();return;}
    if(auto* Tools=FindComponentByClass<UProductionToolComponent>();Tools&&Tools->IsEquipped())
    {
        if(Tools->IsFishingRodEquipped())
        {
            if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandlePrimaryPressed())ExitSprintForWeapon();
            return;
        }
        if(auto* TJ=FindComponentByClass<UFPSThunderJudgmentComponent>();TJ&&TJ->IsPrepared()){TJ->SetAimPreview(true);return;}
        ExitSprintForWeapon();Tools->BeginUse();return;
    }
    if(UnarmedIdle&&UnarmedIdle->IsEquipped()){UnarmedIdle->SetTriggerHeld(true);return;}
    if(IsTubeShotgunWeapon() && IsReloading())
    {
        if(IsSuper90Weapon() && !bSuper90SpeedReload && !bReloadCycleOnly)
        {
            // Presses already queued in the input batch that started the reload
            // belong to the previous firing action. Only a fresh down edge can stop feeding.
            if(bFireHeld || GetWorld()->GetTimeSeconds() <= WeaponActionStartedAt)
            {
                bFireHeld=true;
                return;
            }
        }
        bSuper90CancelReload=true;
    }
    if (bUseM16)
    {
        if (bBurstTriggerHeld) return;
        bBurstTriggerHeld = true;
        // A click during an existing group is not queued as another group.
        if (BurstShotsRemaining > 0 || !bInventoryWeaponReady || IsWeaponBusy()
            || IsCastBlockingLeftHandAction() || GetWorld()->GetTimeSeconds() < NextAllowedShotTime) return;
        BurstShotsRemaining = BurstShotCount;
    }
    if (!bFireHeld)
    {
        NextAllowedShotTime = FMath::Max(NextAllowedShotTime, static_cast<double>(GetWorld()->GetTimeSeconds()));
        TriggerFirstShotWorldTime = -1.0;
    }
    if (UsesSingleShotTrigger() && !bFireHeld) bPistolShotPending = true;
    bFireHeld = true;
    ExitSprintForWeapon();
    ServiceHeldFire();
}

void AFPSGAMECharacter::FireInputReleased()
{
    if(auto* Use=FindComponentByClass<UFPSPotionUseComponent>();Use&&Use->HandlePrimaryRelease())return;
    // Releasing a tap completes its punch; only priority interruption cancels it.
    if(UnarmedIdle&&UnarmedIdle->IsEquipped()){UnarmedIdle->SetTriggerHeld(false);return;}
    if(Staff&&Staff->IsEquipped())
    {
        if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())Model->ReleaseStaffMagic();
        return;
    }
    // 弯刀挥砍不受松键影响：真实松手不能落到 FireReleased 的取消路径。
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsEquipped())return;
    // Only the physical input release may commit a charged sword attack.
    // Menu/traversal/equipment callers still use FireReleased to stop actions.
    if(RuneSword && RuneSword->IsEquipped()){RuneSword->ReleasePrimaryAttack();return;}
    // 松手是弓唯一的发射入口；菜单／翻越等打断走 FireReleased，不放箭。
    if(Bow&&Bow->IsEquipped()){Bow->SetTriggerHeld(false);Bow->ReleasePrimaryAttack();return;}
    if(auto* Tools=FindComponentByClass<UProductionToolComponent>();Tools&&Tools->IsEquipped())
    {
        if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandlePrimaryReleased())return;
        if(auto* TJ=FindComponentByClass<UFPSThunderJudgmentComponent>();TJ&&TJ->IsAimPreviewActive()){TJ->ReleaseAimPreview();return;}
    }
    if (bUseM16) { bBurstTriggerHeld = false; return; }
    FireReleased();
}

void AFPSGAMECharacter::FireReleased()
{
    if(IsLocallyControlled())if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())Model->CancelStaffMagic();
    if(auto* TJ=FindComponentByClass<UFPSThunderJudgmentComponent>();TJ&&TJ->IsAimPreviewActive())TJ->SuspendPreview();
    if(UnarmedIdle)UnarmedIdle->CancelAttack();
    if(Spellbook)Spellbook->CancelFocus();
    if(Staff)Staff->CancelAction();
    bFireHeld=false;bPistolShotPending=false;GetWorldTimerManager().ClearTimer(FireTimerHandle);
    bBurstTriggerHeld=false;BurstShotsRemaining=0;
    if(IsDualWieldingPistols()){DualPistols->Trigger(0,false);return;}
    if(RuneSword && RuneSword->IsEquipped())RuneSword->CancelAction();
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsActivelyFishing())Fish->CancelFishing();
    // 切枪／菜单这类"非真实松手"只收弓，箭留在弦上，不结算发射。
    if(Bow&&Bow->IsEquipped()){Bow->SetTriggerHeld(false);Bow->CancelAction();}
    const double Now=GetWorld()->GetTimeSeconds();
    AdvanceVisualWeaponRecoil(Now);
    // Preserve the initial kick even when a tap is released in the shot frame.
    VisualRecoverAt=FMath::Min(VisualRecoverAt,FMath::Max(Now,LastVisualShotAt+.055));
}

void AFPSGAMECharacter::AimPressed()
{
    if(UFPSPotionUseComponent::BlocksWeaponAttack(this))return;
    InterruptWeaponInspection();
    if(IsAmmoWheelOpen() || IsSwitchingWeapon())return;
    // Right-click while holding shieldThrow hotkey cancels the red trajectory preview cleanly without throwing.
    if(auto* Shield=UOffhandShieldComponent::Find(this);Shield&&Shield->IsThrowAimPreviewActive())
    {
        if(IsLocallyControlled())
            if(auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
                Model->CancelSpellAimPreview();
        Shield->SetThrowAimPreview(false);
        return;
    }
    if(HasOffhandPistol()){DualPistols->Trigger(1,true);return;}
    if(Staff&&Staff->IsEquipped())
    {
        if(Spellbook&&Spellbook->IsEquipped()){Spellbook->ToggleFocus();return;}
        if(!HasOffhandShield())return;
    }
    // Pressing RMB defense (shield/melee guard) or pistol+shield braced ADS immediately interrupts sustained/pending spell casts.
    auto* Guard=UMeleeGuardComponent::Find(this);
    const bool bWillPistolShieldBrace=Guard&&Guard->IsPistolShieldGuard();
    const bool bWillPureGuard=Guard&&Guard->IsGuardWeaponEquipped()&&!bWillPistolShieldBrace;
    const bool bWillShieldPistolADS=bWillPistolShieldBrace||(HasOffhandShield()&&HasInventoryWeapon()&&IsPistolWeapon()&&!HasOffhandPistol());
    if((bWillPureGuard||bWillShieldPistolADS)&&HasInterruptibleSpellCast())InterruptActiveSpellCasts();
    if(IsCastBlockingLeftHandAction())return;
    if(bWillPureGuard)
    {
        if(IsShieldThrowBlockingLeftHand())return;
        bAimHeld=false;ExitSprintForWeapon();Guard->BeginGuard();return;
    }
    // 单手弯刀没有机瞄与格挡：右键不进入枪械开镜状态机。
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsEquipped()){bAimHeld=false;return;}
    if(RuneSword && RuneSword->IsEquipped()){ExitSprintForWeapon();RuneSword->BeginGuard();return;}
    // 弓的右键＝稳持（压住满拉呼吸抖动），不进枪械机瞄状态机。
    if(Bow&&Bow->IsEquipped()){ExitSprintForWeapon();Bow->SetSteadyHeld(true);return;}
    // Right-click with a production tool out is the fishing rod's strike/QTE/cancel or shovel refill, never ADS.
    if(auto* Tools=FindComponentByClass<UProductionToolComponent>();Tools&&Tools->IsEquipped())
    {
        if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandleSecondaryPressed())return;
        Tools->BeginRefill();return;
    }
    // During Super90 hand loading, remember ADS for the return to grip without cutting the feed short.
    if(IsTubeShotgunWeapon() && IsReloading() && (!IsSuper90Weapon() || bSuper90SpeedReload || bReloadCycleOnly))
        bSuper90CancelReload=true;
    bAimHeld = true;
    ExitSprintForWeapon();
    if (!IsWeaponBusyForAim())
    {
        SetAimingState(true);
        if (bWillPistolShieldBrace && !IsShieldThrowBlockingLeftHand()) Guard->BeginGuard();
        // Entering ADS during a shot must not restart its pump/casing clock.
        if (!IsWeaponBusy()) ResumeWeaponPose();
    }
}

void AFPSGAMECharacter::AimReleased()
{
    if(HasOffhandPistol()){DualPistols->Trigger(1,false);bAimHeld=false;return;}
    if(Staff&&Staff->IsEquipped()&&!HasOffhandShield()){bAimHeld=false;return;}
    bAimHeld=false;
    if(auto* Guard=UMeleeGuardComponent::Find(this);Guard&&Guard->IsGuardWeaponEquipped())
    {
        Guard->ReleaseGuard();
        if(!Guard->IsPistolShieldGuard())return;
    }
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsEquipped()){return;}
    if(Bow&&Bow->IsEquipped()){Bow->SetSteadyHeld(false);return;}
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->HandleSecondaryReleased()){bAimHeld=false;return;}
    SetAimingState(false);if(!IsWeaponBusy())ResumeWeaponPose();
}

void AFPSGAMECharacter::InterruptAimForGuardBreak()
{
    bAimHeld=false;
    SetAimingState(false);
    if(!IsWeaponBusy())ResumeWeaponPose();
}

void AFPSGAMECharacter::ResumeAimAfterGuardBreak()
{
    AimPressed();
}

void AFPSGAMECharacter::ReloadPressed()
{
    if(GetNetMode()==NM_Client)
    {
        const auto* AmmoPS=GetPlayerState<AColdSteelPlayerState>();
        if(!AmmoPS || (AmmoPS->UsesMagazineAuthority(ActiveInventoryWeapon) &&
           (!AmmoPS->IsPistolServerReady(ActiveInventoryWeapon)||AmmoPS->IsPistolReloadPending(ActiveInventoryWeapon))))return;
    }

    if(UFPSPotionUseComponent::BlocksWeaponAttack(this))return;
    if(IsOffhandReloadTransition())return;
    InterruptWeaponInspection();
    if(IsChoosingAmmo())return;
    if(HasOffhandPistol()){DualPistols->Reload();return;}
    if(Staff&&Staff->IsEquipped())return;
    // 弓的 R＝从箭袋取箭上弦；已上弦时不重复消耗。
    if(Bow&&Bow->IsEquipped()){Bow->BeginNock();return;}
    if(IsShieldThrowBlockingLeftHand())
    {
        if(IsLocallyControlled() && bInventoryWeaponReady)
            if(auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
                Model->PostNotice(TEXT("盾牌未归手"), TEXT("飞盾归手前暂不可换弹"));
        return;
    }
    if(IsCastBlockingLeftHandAction())
    {
        if(bInventoryWeaponReady && (MagazineAmmo==0 || NeedsReloadCycle()))bReloadAfterCasting=true;
        return;
    }
    if(IsTubeShotgunWeapon()){BeginSuper90Reload();return;}
    const bool ResumeCycle=PendingAmmoType.IsEmpty() && NeedsReloadCycle();
    if (!bInventoryWeaponReady || (IsWeaponBusy() && !IsRevolverFireActionPlaying()) || (!ResumeCycle && PendingAmmoType.IsEmpty() && (MagazineAmmo >= MagazineCapacity || (!HasInfiniteReserveAmmo() && ReserveAmmo <= 0)))) return;
    if(BipodDeployment&&BipodDeployment->DeferReload())return;
    if (IsRevolverFireActionPlaying())
    {
        // A fired round makes the magazine empty while the recoil clip is
        // still playing. Retain both automatic and manual reload requests.
        bRevolverReloadAfterFire = true;
        return;
    }
    if (bUseM16) FireReleased();
    if(TryBeginOffhandReload())return;
    bRevolverReloadAfterFire = false;
    bReloadAfterCasting=false;
    bRevolverSingleReload = bUseDanWesson715 && !bRevolverSpeedloaderInstalled;
    UAnimSequence* RevolverClip = nullptr;
    if (bUseDanWesson715)
    {
        const bool Switching=!PendingAmmoType.IsEmpty();
        RevolverReloadStartLive = Switching||ResumeCycle?0:MagazineAmmo;
        const int32 RetainedRounds = bRevolverSingleReload && !Switching ? MagazineAmmo : 0;
        const int32 Available=Switching&&HasInfiniteReserveAmmoFor(PendingAmmoType)?MagazineCapacity:Switching?int32(FMath::Min<int64>(MagazineCapacity,GetGameInstance()->GetSubsystem<UColdSteelStatusModel>()->PouchCount(PendingAmmoType))):HasInfiniteReserveAmmo()?MagazineCapacity:ReserveAmmo;
        RevolverReloadCount = ResumeCycle?1:FMath::Min(MagazineCapacity - RetainedRounds, Available);
        RevolverReloadCommitted = 0;
        bRevolverCasesCleared = Switching||ResumeCycle;
        const FString ClipPath = bRevolverSingleReload
            ? DanWesson715WeaponAssets::SingleAnimationPath(RevolverReloadStartLive, RevolverReloadCount)
            : DanWesson715WeaponAssets::SpeedAnimationPath();
        RevolverClip = LoadObject<UAnimSequence>(nullptr, *ClipPath);
        if (!RevolverClip) return;
    }
    StopMechanicalAudio();
    GetWorldTimerManager().ClearTimer(FireTimerHandle);
    SetAimingState(false);
    // Speedloaders use the full extraction action even with unfired rounds.
    // Keep those rounds until the extraction contact commits their loss.
    bPendingEmptyReload = ResumeCycle || !PendingAmmoType.IsEmpty() || MagazineAmmo == 0 || (bUseDanWesson715 && !bRevolverSingleReload);
    if(ResumeCycle)
        if(const auto* Item=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>()->FindItem(ActiveInventoryWeapon))
            bPendingEmptyReload=WeaponReloadStages::UsesEmptyCycle(*Item);
    WeaponState = bPendingEmptyReload ? EAKMWeaponState::ReloadingEmpty : EAKMWeaponState::Reloading;
    WeaponActionStartedAt = GetWorld()->GetTimeSeconds();
    WeaponStateElapsed = 0.0f;
    WeaponStateDuration = FMath::Max(0.01f, bPendingEmptyReload ? EmptyReloadDuration : ReloadDuration);
    UAnimSequence* Animation = bPendingEmptyReload ? ReloadEmptyAnimation : ReloadAnimation;
    if (bUseDanWesson715) Animation = RevolverClip;
    if(bDrumInstalled)Animation=bPendingEmptyReload?DrumReloadEmptyAnimation:DrumReloadAnimation;
    if(HasLMG201ClothBox())Animation=bPendingEmptyReload?LMG201ClothReloadEmptyAnimation:LMG201ClothReloadAnimation;
    if (bUsingM4Infima && bUseM4Infima && !UsesMW19RifleMotion() && !bUseQBZ191 && !bUseASH12
        && !IsPistolWeapon() && !bDrumInstalled
        && (MagazineAttachmentId.IsEmpty() || MagazineAttachmentId == TEXT("ext_mag")))
    {
        // bUsingM4Infima also marks QBZ/pistol shared timing. This contact
        // animation belongs only to the actual M4 mesh and skeleton. Standard
        // and extended magazines share the unchanged upper contact surface;
        // both use the same wrapped grasp. Drums keep their separate action.
        const TCHAR* ExtMagClip = bPendingEmptyReload
            ? TEXT("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty")
            : TEXT("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload");
        if (UAnimSequence* ExtMagAnimation = LoadObject<UAnimSequence>(nullptr, ExtMagClip))
            if (ExtMagAnimation->GetSkeleton() == AKMViewmodel->GetSkeletalMeshAsset()->GetSkeleton())
                Animation = ExtMagAnimation;
    }
    else if (!UsesMW19RifleMotion() && MagazineAttachmentId == TEXT("ext_mag") && AKMSoviet::Matches(AKMViewmodel))
    {
        // Keep each attachment's approach/return, with local finger clearance
        // during the magazine contact. Never route QBZ through this branch.
        const TCHAR* Grip = HasAngledForegrip() ? TEXT("angled_")
            : HasCantedForegrip() ? TEXT("canted_")
            : HasVerticalForegrip() ? TEXT("vertical_")
            : HasPrismHandstop() ? TEXT("prism_") : TEXT("");
        const FString ExtMagClip = FString::Printf(
            TEXT("/Game/Weapons/ExtMagContact20260919/A_AKM_ExtContact_%s%s"),
            Grip, bPendingEmptyReload ? TEXT("reload_empty") : TEXT("reload"));
        if (UAnimSequence* ExtMagAnimation = LoadObject<UAnimSequence>(nullptr, *ExtMagClip))
            if (ExtMagAnimation->GetSkeleton() == AKMViewmodel->GetSkeletalMeshAsset()->GetSkeleton())
                Animation = ExtMagAnimation;
    }
    const float ClipLength = Animation ? Animation->GetPlayLength() : WeaponStateDuration;
    if (IsPistolWeapon() && Animation)
    {
        float DurationScale = 1.f;
        if (const auto* Gunsmith = GetGameInstance()->GetSubsystem<UGunsmithSystem>())
            if (const auto* Weapon = Gunsmith->Weapon(ActiveInventoryWeaponDefinition))
            {
                const float BaseDuration = bUseDanWesson715 && !bRevolverSingleReload
                    ? (bPendingEmptyReload ? DanWesson715WeaponAssets::EmptyReload : DanWesson715WeaponAssets::NormalReload)
                    : static_cast<float>(bPendingEmptyReload ? Weapon->Base.EmptyReload : Weapon->Base.Reload);
                DurationScale = WeaponStateDuration / FMath::Max(.01f, BaseDuration);
            }
        WeaponStateDuration = FMath::Max(.01f, ClipLength * DurationScale);
    }
    if(!Animation){InterruptReload();return;}
    PlayWeaponAnimation(Animation, false, ClipLength / WeaponStateDuration);
    // The state owns completion. Animation and all contact events consume this
    // same duration; changing a reload stat scales the complete action.
    ActionDuration = WeaponStateDuration;

    const float SourceLength = bPendingEmptyReload ? 4.291667f : 3.333333f;
    const float Scale = WeaponStateDuration / SourceLength;
    MechanicalCueTimes = bPendingEmptyReload
        ? TArray<float>{0.416667f * Scale, 1.15f * Scale, 1.466667f * Scale, 2.133333f * Scale, 2.333333f * Scale}
        : TArray<float>{0.433333f * Scale, 1.233333f * Scale, 1.483333f * Scale};
    MechanicalCueSounds.Reset();
    MechanicalCueGains.Reset();
    if (bPendingEmptyReload)
    {
        MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound, ChargePullSound, ChargeReleaseSound};
    }
    else
    {
        MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound};
    }
    NextMechanicalCue = 0;
    // AKM base/extended/drum share the insertion contact. Delay the new short
    // sample in source time so reload-speed modifiers keep audio and pose aligned.
    if (AKMSoviet::Matches(AKMViewmodel) || A762WeaponAssets::Matches(AKMViewmodel) || LMG201WeaponAssets::Matches(AKMViewmodel)) MechanicalCueTimes[1] += .18f * Scale;
    // The AKM drum releases directly from the well at source frame 36 / 120 Hz.
    if((AKMSoviet::Matches(AKMViewmodel)||A762WeaponAssets::Matches(AKMViewmodel))&&bDrumInstalled)MechanicalCueTimes[0]=.3f*Scale;
    if(LMG201WeaponAssets::Matches(AKMViewmodel))
        MechanicalCueTimes=bPendingEmptyReload
            ?TArray<float>{52.f/120.f*Scale,195.f/120.f*Scale,220.f/120.f*Scale,270.f/120.f*Scale,350.f/120.f*Scale}
            :TArray<float>{52.f/120.f*Scale,195.f/120.f*Scale,220.f/120.f*Scale};
    if(LMG201WeaponAssets::Matches(AKMViewmodel)&&bDrumInstalled)MechanicalCueTimes[0]=.3f*Scale;
    if(LMG201WeaponAssets::Matches(AKMViewmodel)&&bPendingEmptyReload&&MechanicalCueSounds.Num()>=5)
    {
        // 弹夹/弹鼓空仓换弹的拉栓两接触（后拉/归位）换已验收的 AKM 视频拉栓声——
        // 191 家族没有拉栓录音，按真实机械动作选源；装备上膛仍播 PKM，本轮只动换弹。
        if(auto* Pull=LoadObject<USoundBase>(nullptr,TEXT("/Game/Weapons/AKM/VideoAudio20260921/S_AKM_ChargePull.S_AKM_ChargePull")))MechanicalCueSounds[3]=Pull;
        if(auto* Release=LoadObject<USoundBase>(nullptr,TEXT("/Game/Weapons/AKM/VideoAudio20260921/S_AKM_ChargeRelease.S_AKM_ChargeRelease")))MechanicalCueSounds[4]=Release;
    }
    for (float& Cue : MechanicalCueTimes) Cue = ReloadRuntimeTime(Cue / Scale);
    if(HasLMG201ClothBox())
    {
        // Source-time contacts from ClothReload44. Reuse the installed PKM cuts,
        // including its saved tail repair; no historical full-length WAV tail.
        MechanicalCueTimes.Reset();
        for(const float Contact:{LMG201WeaponAssets::ClothCoverOpen,LMG201WeaponAssets::ClothBoxOut,LMG201WeaponAssets::ClothBoxSeat,
            LMG201WeaponAssets::ClothBeltSeat,LMG201WeaponAssets::ClothCoverClose})
            MechanicalCueTimes.Add(LMG201WeaponAssets::ClothEventTime(Contact,bPendingEmptyReload));
        MechanicalCueSounds={PKMReloadAudio::LoadContact(TEXT("CoverOpen")),PKMReloadAudio::LoadContact(TEXT("BoxOut")),
            PKMReloadAudio::LoadContact(TEXT("BoxInsert")),PKMReloadAudio::LoadContact(TEXT("BeltSeat")),
            PKMReloadAudio::LoadContact(TEXT("CoverClose"))};
    }
    if (bUsingM4Infima)
    {
        // Source animation seconds, evaluated by the very same clock as the pose.
        if (PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
        {
            // Dedicated reference cuts, scheduled on the pose's source clock.
            // The queue holds the loaded objects for the entire reload action.
            const auto PKMContact = PKMReloadAudio::LoadContact;
            MechanicalCueTimes={.65f};
            MechanicalCueSounds={PKMContact(TEXT("CoverOpen"))};
            if (!bPendingEmptyReload)
            {
                MechanicalCueTimes.Add(1.65f);
                MechanicalCueSounds.Add(PKMContact(TEXT("BeltLift")));
            }
            for (const float Contact : {2.6f,4.35f,5.1f,5.72f})
                MechanicalCueTimes.Add(PKMLowpolyWeaponAssets::ReloadEventTime(Contact,bPendingEmptyReload));
            MechanicalCueSounds.Append({PKMContact(TEXT("BoxOut")),
                PKMContact(TEXT("BoxInsert")),PKMContact(TEXT("BeltSeat")),
                PKMContact(TEXT("CoverClose"))});
            if (bPendingEmptyReload)
            {
                // Charge34/Audio35: travel and stop are separate reference cuts.
                // Both metal attacks stay on their exact pose-clock contacts.
                MechanicalCueTimes.Append({5.13f, 5.36f, 5.48f, 5.82f});
                MechanicalCueSounds.Append({PKMContact(TEXT("ChargePullMove")),
                    PKMContact(TEXT("ChargeRearStop")),
                    PKMContact(TEXT("ChargePushMove")),
                    PKMContact(TEXT("ChargeFrontStop"))});
            }
        }
        else if (SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel))
        {
            MechanicalCueTimes={SVDWeaponAssets::MagazineOut,SVDWeaponAssets::MagazineInsert,SVDWeaponAssets::MagazineSeat};
            MechanicalCueSounds={MagOutSound,MagInsertSound,MagSeatSound};
            if(bPendingEmptyReload)
            {
                MechanicalCueTimes.Append({SVDWeaponAssets::ChargePull,SVDWeaponAssets::ChargeRelease});
                MechanicalCueSounds.Append({ChargePullSound,ChargeReleaseSound});
            }
        }
        else if (bUseASH12)
        {
            // Reference remake: drop, retrieve, insert, seat, then (empty only)
            // overhand pull and release. The two charging contacts are distinct.
            MechanicalCueTimes = {ASH12WeaponAssets::MagazineOut,
                ASH12WeaponAssets::MagazineInsert, ASH12WeaponAssets::MagazineSeat};
            MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound};
            if (bPendingEmptyReload)
            {
                MechanicalCueTimes.Add(ASH12WeaponAssets::ChargePull);
                MechanicalCueTimes.Add(ASH12WeaponAssets::ChargeRelease);
                MechanicalCueSounds.Add(ChargePullSound);
                MechanicalCueSounds.Add(ChargeReleaseSound);
            }
        }
        else if (bUseM16 && bPendingEmptyReload)
        {
            MechanicalCueTimes = {M16WeaponAssets::MagazineOut, M16WeaponAssets::MagazineInsert,
                M16WeaponAssets::MagazineSeat, M16WeaponAssets::ChargePull, M16WeaponAssets::ChargeRelease};
            MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound, ChargePullSound, ChargeReleaseSound};
        }
        else
        {
        MechanicalCueTimes = bPendingEmptyReload
            ? TArray<float>{21.0f / 60.0f, 54.0f / 60.0f, 80.0f / 60.0f}
            : TArray<float>{29.0f / 60.0f, 76.0f / 60.0f, 95.0f / 60.0f};
        MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound};
        if (bPendingEmptyReload)
        {
            MechanicalCueTimes.Add(130.0f / 60.0f);
            MechanicalCueSounds.Add(BoltReleaseSound);
        }
        }
        if(bDrumInstalled)
        {
            MechanicalCueTimes=bUseM16&&bPendingEmptyReload
                ? TArray<float>{14.f/60.f,54.f/60.f,80.f/60.f,M16WeaponAssets::ChargePull,M16WeaponAssets::ChargeRelease}
                : bPendingEmptyReload
                ? TArray<float>{14.0f/60.0f,54.0f/60.0f,80.0f/60.0f,116.0f/60.0f}
                : TArray<float>{18.0f/60.0f,76.0f/60.0f,95.0f/60.0f};
        }
        if (bUseM1911)
        {
            MechanicalCueTimes = {M1911Source::MagazineOut, M1911Source::MagazineInsert, M1911Source::MagazineSeat};
            MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound};
            if (bPendingEmptyReload)
            {
                MechanicalCueTimes.Add(M1911Source::SlideRelease);
                MechanicalCueSounds.Add(ChargeReleaseSound);
            }
        }
        if (bUseDanWesson715)
        {
            if (bRevolverSingleReload)
            {
                // The three phases single-round loading shares with the speedloader
                // route -- swinging the cylinder out, clearing spent cases and
                // closing it -- use the recorded 715 one-shots, which are the same
                // mechanism. The four loader-only recordings (Retrieve/Insert/
                // Release/Withdraw) have no single-round equivalent and are
                // deliberately not used here.
                // Index into SpeedloaderSoundCues: 0 Open, 2 Eject, 6 Close.
                // Explicit USoundBase* throughout: the recorded sounds are held as
                // TObjectPtr and must not meet a raw pointer inside a conditional.
                auto RecordedCue = [this](int32 CueIndex, float& OutLead) -> USoundBase*
                {
                    const float Lead = DanWesson715WeaponAssets::SpeedloaderSoundCues[CueIndex].LeadSeconds;
                    OutLead = Lead;
                    TObjectPtr<USoundBase> Recorded = RevolverSpeedloaderSounds.IsValidIndex(CueIndex)
                        ? RevolverSpeedloaderSounds[CueIndex] : nullptr;
                    // Missing asset, or a clip too short to hold its own pre-roll:
                    // fall back to the revolver's own contact with no advance.
                    if (!Recorded || Recorded->GetDuration() <= Lead) { OutLead = 0.f; return MagOutSound; }
                    return Recorded.Get();
                };
                // Eject uses EmptyCaseClear for the same reason AdvanceReloadStages
                // does: on an empty cylinder the authored clip clears cases there,
                // not at the speedloader-bound .Eject constant.
                const float OpenContact = DanWesson715WeaponAssets::Open;
                const float EjectContact = DanWesson715WeaponAssets::EmptyCaseClear;
                const float CloseContact = DanWesson715WeaponAssets::SingleLoopBegin(bPendingEmptyReload)
                    + RevolverReloadCount * DanWesson715WeaponAssets::SingleStep
                    + DanWesson715WeaponAssets::SingleCloseContact;
                float OpenLead = 0.f, EjectLead = 0.f, CloseLead = 0.f;
                USoundBase* OpenCue = RecordedCue(0, OpenLead);
                USoundBase* EjectCue = RecordedCue(IsRSH12Weapon() ? 1 : 2, EjectLead);
                USoundBase* CloseCue = RecordedCue(6, CloseLead);
                // Each recording carries unpitched pre-roll before its impact, so
                // the trigger advances by that lead and the impact -- not the file
                // start -- meets the contact. Same rule as the speedloader route.
                MechanicalCueTimes = {OpenContact - OpenLead};
                MechanicalCueSounds = {OpenCue};
                if (bPendingEmptyReload)
                {
                    MechanicalCueTimes.Add(EjectContact - EjectLead);
                    MechanicalCueSounds.Add(EjectCue);
                }
                for (int32 Index = 0; Index < RevolverReloadCount; ++Index)
                {
                    // Seating one cartridge. MagSeat is the sample named for this
                    // mechanism but it is soft and mid-weighted (79% of its energy in
                    // the first 30 ms, only 27% above 1.5 kHz), so six in a row read
                    // as mushy. DryClick is the tightest sample the revolver has --
                    // 98.9% of its energy inside 30 ms and 81% above 1.5 kHz, with a
                    // 0.33 ms attack -- which gives each cartridge an audible click.
                    // Swap back to MagSeatSound if the sharper sound reads as too dry.
                    MechanicalCueTimes.Add(DanWesson715WeaponAssets::SingleSeatTime(Index, bPendingEmptyReload));
                    MechanicalCueSounds.Add(DryClickSound ? DryClickSound.Get() : MagSeatSound.Get());
                }
                MechanicalCueTimes.Add(CloseContact - CloseLead);
                MechanicalCueSounds.Add(CloseCue);
            }
            else
            {
                const float CueScale = bPendingEmptyReload ? DanWesson715WeaponAssets::EmptyReload / DanWesson715WeaponAssets::NormalReload : 1.f;
                const float SourcePerSecond = ClipLength / WeaponStateDuration;
                struct FScheduledCue { float Time; USoundBase* Sound; };
                TArray<FScheduledCue> Cues;
                int32 SoundIndex = 0;
                for (const auto& Cue : DanWesson715WeaponAssets::SpeedloaderSoundCues)
                {
                    USoundBase* Sound = RevolverSpeedloaderSounds.IsValidIndex(SoundIndex) ? RevolverSpeedloaderSounds[SoundIndex].Get() : nullptr;
                    ++SoundIndex;
                    if (Cue.bEmptyOnly && !bPendingEmptyReload) continue;
                    // Advance the trigger so the recorded impact, not the file
                    // start, meets the contact. Stat changes scale the pose,
                    // while the recording retains its natural pitch and length.
                    Cues.Add({FMath::Max(0.f, Cue.Contact * CueScale - Cue.LeadSeconds * SourcePerSecond), Sound});
                }
                Cues.Sort([](const FScheduledCue& A, const FScheduledCue& B) { return A.Time < B.Time; });
                MechanicalCueTimes.Reset();
                MechanicalCueSounds.Reset();
    MechanicalCueGains.Reset();
                for (const auto& Cue : Cues)
                {
                    MechanicalCueTimes.Add(Cue.Time);
                    MechanicalCueSounds.Add(Cue.Sound);
                }
            }
        }
        if (bUseQBZ191)
        {
            // QBZ uses the normal magazine exchange followed by its dedicated
            // charging-handle action, not the M4 bolt-release slap.
            MechanicalCueTimes = {29.f/60.f, 76.f/60.f, 95.f/60.f};
            MechanicalCueSounds = {MagOutSound, MagInsertSound, MagSeatSound};
            if(bPendingEmptyReload){
                MechanicalCueTimes.Append({142.f/60.f,151.f/60.f});
                MechanicalCueSounds.Append({ChargePullSound,ChargeReleaseSound});
            }
        }
    }
    if (UsesMW19RifleMotion())
        SetMW19Cues(bDrumInstalled ? (bPendingEmptyReload ? TEXT("reload_empty_drum") : TEXT("reload_drum"))
            : (bPendingEmptyReload ? TEXT("reload_empty") : TEXT("reload")));
    InitializeReloadStages(ResumeCycle);
}

void AFPSGAMECharacter::InspectPressed()
{
    // Repeated inspection is a new action with a fresh clip/state clock.
    InterruptWeaponInspection();
    // Dual inspect is disabled by user choice. Its clocks do not advance the
    // single-weapon Inspecting state.
    if(IsDualWieldingPistols())return;
    if(RuneSword && RuneSword->IsEquipped())
    {
        if(IsCastBlockingLeftHandAction() || IsWeaponBusy())return;
        ExitSprintForWeapon();RuneSword->BeginInspect();return;
    }
    if (IsCastBlockingLeftHandAction() || IsShieldThrowBlockingLeftHand() || IsWeaponBusy() || IsChoosingAmmo()) return;
    UAnimSequence* Clip=bUseM1911 && DualPistols && (MagazineAmmo==0 || NeedsReloadCycle())
        ?DualPistols->SingleEmptyInspect():InspectAnimation.Get();
    if(!Clip || !bInventoryWeaponReady)return;
    FireReleased();
    ExitSprintForWeapon();
    StopMechanicalAudio();
    SetAimingState(false);
    WeaponState = EAKMWeaponState::Inspecting;
    WeaponActionStartedAt = GetWorld()->GetTimeSeconds();
    WeaponStateElapsed = 0.0f;
    WeaponStateDuration = Clip->GetPlayLength();
    PlayWeaponAnimation(Clip, false);
    if (UsesMW19RifleMotion()) SetMW19Cues(TEXT("inspect"), 1.f);
    if(!GunplayAnimation)AKMViewmodel->SetPosition(0.f,false);
}

// 「快速进战」F 键入口：转交状态模型，由其按当前武器路由（剑 → 配重锤 / 手枪 → 握把砸击 /
// 其余枪械 → 步枪枪托砸击）。武器类型锁已于 2026-09-18 按用户要求取消。
void AFPSGAMECharacter::QuickCombatPressed()
{
    InterruptWeaponInspection();
    if(auto* Profile=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
        Profile->TriggerQuickCombat();
}

// 符文长剑·环绕飞剑（G）：未激活时开剑阵，激活中每次按发射一把，口径对齐 2D 项目。
// 2D 合同"攻击动画未播完不触发"：剑在做任何动作（挥砍/格挡/旋刃/收刀）期间不响应。
void AFPSGAMECharacter::RuneBladesPressed()
{
    InterruptWeaponInspection();
    // G is the equipped weapon's fixed special-function key.
    if(Staff&&Staff->IsEquipped()){Staff->ToggleIllumination();return;}
    if(RuneSword && RuneSword->IsInspecting())RuneSword->CancelAction();
    if(RuneSword && RuneSword->IsBusy())return;
    if(auto* FireLance=FindComponentByClass<UAKMFireLanceKineticComponent>();FireLance&&FireLance->IsWeaponActiveForG()){FireLance->Trigger();return;}
    if(auto* Core=FindComponentByClass<UStarMarrowComponent>();Core&&Core->IsEquipped()){Core->Trigger();return;}
    if(RuneOrbBlades)RuneOrbBlades->Trigger();
}

// 手枪版快速进战：单持时松开左手、右手持枪以握把前砸。这里只做武装与动作仲裁，
// 时钟、接触结算与技能提交在动作组件里。
bool AFPSGAMECharacter::TriggerPistolQuickCombat()
{
    auto Gate=[&](const TCHAR* Reason)
    {
        UE_LOG(LogTemp,Log,TEXT("[QuickCombat] 手枪砸击被拒绝：%s"),Reason);
        return false;
    };
    if(!IsPistolWeapon())return Gate(TEXT("当前不是手枪"));
    if(!CanStartQuickCombatPriority())return Gate(TEXT("切换武器或输入不可用"));
    if(const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return Gate(TEXT("已死亡"));
    if(IsDualWieldingPistols())return DualPistols->BeginQuickCombat();
    if(!AKMViewmodel||!AKMViewmodel->GetSkeletalMeshAsset())return Gate(TEXT("视模不可用"));
    // 没有作者源 clip 的手枪不要"提交冷却但什么都不播"，宁可明确拒绝。
    if(!QuickCombatAnimation)return Gate(TEXT("该枪没有快速进战 clip"));
    InterruptActionsForPriority(false);
    FireReleased();
    SetAimingState(false);
    ExitSprintForWeapon();
    bFireHeld=false;bPistolShotPending=false;
    // 组件的时间轴按实际 clip 长度换算（作者源改节奏不需要同步改代码）。
    if (QuickCombatPistol && QuickCombatAnimation)
        QuickCombatPistol->ConfigureForClipLength(QuickCombatAnimation->GetPlayLength());
    const bool bStarted=QuickCombatPistol&&QuickCombatPistol->BeginAction();
    if (bStarted && QuickCombatAnimation)
    {
        // 动作本体是作者源 clip（WPN_root 驱动右手、左手松握下垂回握），
        // 组件只负责命中射线、冷却与修炼；两者共用 0.60s / 接触 0.30s 的时钟。
        WeaponState = EAKMWeaponState::QuickCombat;
        WeaponActionStartedAt = GetWorld()->GetTimeSeconds();
        WeaponStateElapsed = 0.0f;
        WeaponStateDuration = QuickCombatAnimation->GetPlayLength();
        PlayWeaponAnimation(QuickCombatAnimation, false);
    }
    // R0 诊断：动作入口带枪型，和入场快照那行日志一起用于对齐实机反馈。
    const TCHAR* WeaponName=bUseDanWesson715?TEXT("DanWesson715"):(bUseM1911?TEXT("M1911"):TEXT("OtherPistol"));
    UE_LOG(LogTemp,Log,TEXT("[QuickCombat] 手枪砸击%s 枪型=%s"),bStarted?TEXT("开始"):TEXT("启动失败"),WeaponName);
    return bStarted;
}

// 步枪版快速进战：M4 的枪托砸击。双手全程持枪，动作本体是作者源 clip
// （整枪刚体搬运写在 WPN_ 骨上，双手由握把关系带动），与手枪版共用同一个
// 动作组件（时钟/命中射线/冷却/修炼/镜头）与同一套 skill 数值合同。
EM4SprintGrip AFPSGAMECharacter::ResolveRifleGripProfile() const
{
    // 与战术冲刺同源：握把配置由当前配件解析，六个配置各有自己的 clip。
    return HasAngledForegrip() ? EM4SprintGrip::Angled
        : HasCantedForegrip() ? EM4SprintGrip::Canted
        : HasVerticalForegrip() ? EM4SprintGrip::Vertical
        : HasPrismHandstop() ? EM4SprintGrip::Prism
        : bDrumInstalled ? EM4SprintGrip::Drum : EM4SprintGrip::Base;
}

UAnimSequence* AFPSGAMECharacter::RifleQuickCombatClip(EM4SprintGrip Grip)
{
    if(UsesMW19RifleMotion())
    {
        if (UsesMW19AKMMotion() && AKMRedRidge::InstalledOn(AKMViewmodel) && MW19FireLanceMissAnimation)
            return MW19FireLanceMissAnimation.Get();
        return MW19MeleeMissAnimation.Get();
    }
    if(IsTubeShotgunWeapon())return QuickCombatAnimation;
    if(const auto* Profile=WeaponGripProfileFor(Grip))
        if(const auto* Layer=Profile->FindAction(TEXT("quick_melee")))return Layer->Playback();
    if (IsHK416Weapon())
    {
        const TCHAR* Family=Grip==EM4SprintGrip::Vertical?TEXT("vertical"):Grip==EM4SprintGrip::Angled?TEXT("angled"):Grip==EM4SprintGrip::Canted?TEXT("canted"):Grip==EM4SprintGrip::Prism?TEXT("prism"):Grip==EM4SprintGrip::Drum?TEXT("drum"):TEXT("base");
        return LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(TEXT("quick_melee"),Family));
    }
    if(LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        const TCHAR* Families[]={TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")};
        const int32 Index=static_cast<int32>(Grip);
        return Index>1&&Index<UE_ARRAY_COUNT(Families)?LoadObject<UAnimSequence>(nullptr,*LMG201Attachments::AnimationPath(Families[Index],TEXT("quick_melee"))):QuickCombatAnimation.Get();
    }
    if(SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        if(const auto* Profile=WeaponGripProfileFor(Grip);Profile&&Profile->Find(QuickCombatAnimation))return QuickCombatAnimation.Get();
        const TCHAR* Families[]={TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")};
        const int32 Index=static_cast<int32>(Grip);
        return Index>1&&Index<UE_ARRAY_COUNT(Families)?LoadObject<UAnimSequence>(nullptr,*SVDAttachments::AnimationPath(Families[Index],TEXT("quick_melee"))):QuickCombatAnimation.Get();
    }
    if (PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
    {
        const TCHAR* Families[]={TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")};
        const int32 Index=static_cast<int32>(Grip);
        return Index>1&&Index<UE_ARRAY_COUNT(Families)?LoadObject<UAnimSequence>(nullptr,*PKMAttachments::AnimationPath(Families[Index],TEXT("quick_melee"))):QuickCombatAnimation.Get();
    }
    if (bUseM16)
    {
        const TCHAR* Families[]={TEXT("base"),TEXT("drum"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")};
        const int32 Index=static_cast<int32>(Grip);
        return Index>0&&Index<UE_ARRAY_COUNT(Families)
            ?LoadObject<UAnimSequence>(nullptr,*M16Attachments::AnimationPath(Families[Index],TEXT("QuickCombat")))
            :QuickCombatAnimation.Get();
    }
    // Each rifle starts and returns to its own fitted idle. All four families
    // share the reference rhythm; QBZ191 keeps its O grip-locked correction.
    if (RifleQuickCombatClips.Num() != 24)
    {
        RifleQuickCombatClips.Reset();
        const TCHAR* Weapons[] = {TEXT("AKM"), TEXT("M4"), TEXT("QBZ191"), TEXT("ASH12")};
        for (int32 Family = 0; Family < 4; ++Family)
        {
            const FString Folder = Family == 1 ? TEXT("M4QuickMeleeReplica20260919")
                : FString::Printf(TEXT("RifleQuickMelee20260919/%s"), Weapons[Family]);
            for (const TCHAR* Name : {TEXT("Base"), TEXT("Drum"), TEXT("Angled"),
                                      TEXT("Vertical"), TEXT("Canted"), TEXT("Prism")})
            {
                // Each ASH foregrip keeps its fitted support hand during the strike.
                if (Family == 3 && FCString::Strcmp(Name, TEXT("Base")) != 0 && FCString::Strcmp(Name, TEXT("Drum")) != 0)
                {
                    RifleQuickCombatClips.Add(LoadObject<UAnimSequence>(nullptr,
                        *ASH12WeaponAssets::GripAnimationPath(*FString(Name).ToLower(), TEXT("QuickCombat"))));
                    continue;
                }
                // AKM/QBZ drums retain the base support hand, as in their idle and sprint layers.
                const TCHAR* Profile = (Family != 1 && FCString::Strcmp(Name, TEXT("Drum")) == 0)
                    ? TEXT("Base") : Name;
                RifleQuickCombatClips.Add(LoadObject<UAnimSequence>(nullptr,
                    *FString::Printf(TEXT("/Game/Weapons/%s/%s/A_%s_QuickCombat_%s.A_%s_QuickCombat_%s"),
                        *Folder, Profile, Weapons[Family], Profile, Weapons[Family], Profile)));
            }
        }
    }
    const int32 Family = bUseASH12 ? 3 : bUseQBZ191 ? 2 : bUsingM4Infima ? 1 : 0;
    const int32 Index = static_cast<int32>(Grip) + Family * 6;
    return RifleQuickCombatClips.IsValidIndex(Index) ? RifleQuickCombatClips[Index].Get() : nullptr;
}

bool AFPSGAMECharacter::TriggerRifleStockMelee()
{
    auto Gate=[&](const TCHAR* Reason)
    {
        UE_LOG(LogTemp,Log,TEXT("[QuickCombat] 步枪砸击被拒绝：%s"),Reason);
        return false;
    };
    // 用户 2026-09-18：取消武器类型锁——任何非手枪的枪械都可以用这记枪托砸击。
    // AKM、QBZ191、ASH-12 均使用自己的抓握源和 N 版腕臂适配 clip。
    if(IsPistolWeapon())return Gate(TEXT("当前是手枪"));
    if(!CanStartQuickCombatPriority())return Gate(TEXT("切换武器或输入不可用"));
    if(const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return Gate(TEXT("已死亡"));
    if(!AKMViewmodel||!AKMViewmodel->GetSkeletalMeshAsset())return Gate(TEXT("视模不可用"));
    const EM4SprintGrip Grip=ResolveRifleGripProfile();
    UAnimSequence* Clip=RifleQuickCombatClip(Grip);
    if(!Clip)return Gate(TEXT("枪托砸击 clip 未加载"));
    InterruptActionsForPriority(false);
    FireReleased();
    SetAimingState(false);
    ExitSprintForWeapon();
    bFireHeld=false;bPistolShotPending=false;
    // The M4's 0.9 s source has a long recovery. Retain every authored pose,
    // but use the same shortened playback clock for contact, busy time and blending.
    // bUsingM4Infima is shared by other weapons, so identify this clip family.
    const float PlayRate=Clip->GetName().StartsWith(TEXT("A_M4_QuickCombat_"))?1.5f:1.f;
    const float PlaybackDuration=Clip->GetPlayLength()/PlayRate;
    if(QuickCombatPistol)QuickCombatPistol->ConfigureForRifle(PlaybackDuration,true);
    const bool bStarted=QuickCombatPistol&&QuickCombatPistol->BeginAction();
    if(bStarted)
    {
        WeaponState=EAKMWeaponState::QuickCombat;
        WeaponActionStartedAt=GetWorld()->GetTimeSeconds();
        WeaponStateElapsed=0.0f;
        WeaponStateDuration=PlaybackDuration;
        bMW19MeleeHitSwitched=false;
        PlayWeaponAnimation(Clip,false,PlayRate);
        if(UsesMW19RifleMotion())
            SetMW19Cues((UsesMW19AKMMotion() && AKMRedRidge::InstalledOn(AKMViewmodel) && MW19FireLanceMissAnimation) ? TEXT("firelance_miss") : TEXT("melee_miss_01"),PlayRate);
        if((bUseASH12||IsM870Weapon()||SVCHWeaponAssets::Matches(AKMViewmodel))&&GunplayAnimation)
        {
            // The contact sampler can run on the first update after a hitch.
            // Publish this action now so it cannot evaluate an earlier fire clip.
            GunplayAnimation->ActionClip=Clip;
            GunplayAnimation->ActionTime=0.f;
            GunplayAnimation->ActionAlpha=0.f;
        }
    }
    static const TCHAR* const GripNames[]={TEXT("Base"),TEXT("Drum"),TEXT("Angled"),TEXT("Vertical"),TEXT("Canted"),TEXT("Prism")};
    const TCHAR* WeaponName=bUseASH12?TEXT("ASH12"):bUseQBZ191?TEXT("QBZ191"):bUsingM4Infima?TEXT("M4"):TEXT("AKM");
    UE_LOG(LogTemp,Log,TEXT("[QuickCombat] 步枪砸击%s 枪型=%s（clip=%s）握把=%s 总长=%.3f 播放倍率=%.2f"),
        bStarted?TEXT("开始"):TEXT("启动失败"),WeaponName,*Clip->GetName(),
        GripNames[static_cast<int32>(Grip)],PlaybackDuration,PlayRate);
    if(bStarted&&bUseASH12)
    {
        const float Contact=Clip->GetPlayLength()*QuickCombatRifleMotion::M4ReferenceContactFraction;
        UE_LOG(LogTemp,Log,TEXT("[QuickCombat] ASH12 节奏 接触=%.3f 空挥=%.3f 命中停顿=%.3f"),
            Contact/QuickCombatRifleMotion::ASH12EntryRate,
            Contact/QuickCombatRifleMotion::ASH12EntryRate+(Clip->GetPlayLength()-Contact)/QuickCombatRifleMotion::ASH12RecoveryRate,
            QuickCombatRifleMotion::ASH12HitStopSeconds);
    }
    return bStarted;
}

void AFPSGAMECharacter::NotifyMW19MeleeContact(bool bHit)
{
    if (!UsesMW19RifleMotion() || WeaponState != EAKMWeaponState::QuickCombat) return;
    UAnimSequence* ResolvedHitAnim = MW19MeleeHitAnimation.Get();
    if (UsesMW19AKMMotion() && AKMRedRidge::InstalledOn(AKMViewmodel) && MW19FireLanceHitAnimation)
        ResolvedHitAnim = MW19FireLanceHitAnimation.Get();
    if (bHit && !bMW19MeleeHitSwitched && ResolvedHitAnim)
    {
        bMW19MeleeHitSwitched = true;
        ActiveActionAnimation = ResolvedHitAnim;
        ActionDuration = FMath::Max(WeaponStateElapsed + 0.05f, ResolvedHitAnim->GetPlayLength() / FMath::Max(0.01f, ActionPlayRate));
        WeaponStateDuration = ActionDuration;
        if (UsesMW19AKMMotion() && AKMRedRidge::InstalledOn(AKMViewmodel))
        {
            if (auto* FLKinetic = FindComponentByClass<UAKMFireLanceKineticComponent>(); FLKinetic && FirstPersonCamera)
            {
                const FVector Fwd = FirstPersonCamera->GetForwardVector();
                FLKinetic->SpawnBayonetContactSparkBurst(FirstPersonCamera->GetComponentLocation() + Fwd * 105.f - FVector(0.f, 0.f, 8.f), -Fwd);
            }
        }
        const FString HitPath = UsesMW19AKMMotion()
            ? AKMMW19Assets::SoundPath(TEXT("MW_Melee_Flesh_Medium"))
            : M4A1MW19Assets::SoundPath(TEXT("MW_Melee_Flesh_Medium"));
        if (USoundBase* HitSfx = GetCachedMechanicalSound(HitPath))
            PlayMechanicalSound(HitSfx, AKMSource::ActionVolume * 0.92f);
    }
}

void AFPSGAMECharacter::RefreshMovementState()
{
    const bool bForwardIntent = MoveInput.Y > 0.5f && MoveInput.Size() > 0.7f;
    const bool bPreviouslySprinting = bIsSprinting;
    const auto* StaminaProfile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const bool Guarding=RuneSword && RuneSword->IsGuarding();
    const auto* MovementStatus=FindComponentByClass<UCombatStatusFormula>();
    const bool Exhausted=MovementStatus&&MovementStatus->ExhaustionRemaining()>0.f;
    SetAimingState(bAimHeld && !IsWeaponBusyForAim());
    const auto* FishingMoveLock=FindComponentByClass<UFishingComponent>();
    const bool bFishingLocked=FishingMoveLock&&FishingMoveLock->IsMovementLockedByFishing();
    const bool bMovementAiming = bIsAiming || (Bow && Bow->IsAimHeld());
    bIsSprinting = !IsMeleeSkillMovementLocked() && !bFishingLocked && !Guarding && bSprintHeld && (!StaminaProfile||StaminaProfile->CanSprint()) && !IsDodging() && GetCharacterMovement()->IsMovingOnGround() && !bIsSliding && !bIsCrouched && !bMovementAiming && (!IsWeaponFireHeld() || IsReloading()) && bForwardIntent;
    if (!bIsSprinting && bMPAutoInputActive && bSprintHeld) bIsSprinting = true; // 测试钩子：自驾强制冲刺（绕过无法复现的输入门组合）
    if (!bPreviouslySprinting && bIsSprinting) SprintStartedAt = GetWorld()->GetTimeSeconds();
    if (bPreviouslySprinting && !bIsSprinting) StartSprintToFireLock(GetWorld()->GetTimeSeconds());
    // SprintSpeed already carries the held-weapon movement multiplier, and
    // SlideEntrySpeed() scales the slide gate by that same ratio - changing one
    // without the other silently disables sliding for the affected weapons.
    // 联机（重构）：冲刺/瞄准意图写入 CMC 的 bWantsTo*，随 SavedMove 压缩标志与移动包
    // 同帧到达服务端（UpdateFromCompressedFlags），两端共用同一份速度档依据。
    auto* Move = Cast<UFPSCharacterMovementComponent>(GetCharacterMovement());
    if (IsLocallyControlled() && Move)
    {
        Move->bWantsToSprint = bIsSprinting;
        Move->bWantsToAim = bMovementAiming;
        Move->bWantsToSlide = bIsSliding;
    }
    const bool bEffectiveSprinting = Move ? Move->bWantsToSprint : bIsSprinting;
    const bool bEffectiveMovementAiming = Move ? Move->bWantsToAim : bMovementAiming;
    GetCharacterMovement()->MaxWalkSpeed = bEffectiveSprinting ? SprintSpeed : (bEffectiveMovementAiming ? ADSWalkSpeed : WalkSpeed);
    GetCharacterMovement()->MaxWalkSpeedCrouched = bEffectiveMovementAiming ? 220.0f * PistolMoveSpeedMultiplier : CrouchSpeed;
    // CrouchSpeed already carries the multiplier; only the aiming crouch above
    // reads the raw ratio, so keep the reason explicit for the next reader.
    if(Guarding)
    {
        GetCharacterMovement()->MaxWalkSpeed*=RuneSwordGuardTuning::MoveMultiplier;
        GetCharacterMovement()->MaxWalkSpeedCrouched*=RuneSwordGuardTuning::MoveMultiplier;
    }
}

void AFPSGAMECharacter::StartSlide()
{
    // Sliding changes locomotion only; weapon actions keep their own state/clock.
    ExitSprintForWeapon();
    bIsSliding = true;
    bSlideDownhill = false;
    SlideAge = 0.0f;
    SlideTimeRemaining = SlideMaximumTime;
    Crouch();
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->GroundFriction = 0.0f;
    Movement->BrakingDecelerationWalking = 0.0f;
    FVector HorizontalVelocity = Movement->Velocity; HorizontalVelocity.Z = 0.0f;
    const float MaxSlideSpeed = EffectiveSlideMaxSpeed();
    if (SlideBoostCooldownRemaining <= 0.0f)
    {
        HorizontalVelocity = HorizontalVelocity.GetClampedToMaxSize(SprintSpeed) * SlideSpeedMultiplier;
        HorizontalVelocity = HorizontalVelocity.GetClampedToMaxSize(FMath::Min(SprintSpeed * SlideSpeedMultiplier, MaxSlideSpeed));
        SlideBoostCooldownRemaining = SlideBoostCooldown;
    }
    else
    {
        HorizontalVelocity = HorizontalVelocity.GetClampedToMaxSize(MaxSlideSpeed);
    }
    Movement->Velocity.X = HorizontalVelocity.X; Movement->Velocity.Y = HorizontalVelocity.Y;
}

void AFPSGAMECharacter::StopSlide(bool bTryToStand)
{
    bIsSliding = false;
    bSlideDownhill = false;
    GetCharacterMovement()->GroundFriction = SavedGroundFriction;
    GetCharacterMovement()->BrakingDecelerationWalking = SavedBrakingDeceleration;
    if (bTryToStand && CanStand()) UnCrouch();
}

void AFPSGAMECharacter::TryBufferedJump()
{
    if (IsMeleeSkillMovementLocked() || IsDodging()) return;
    if (JumpBufferRemaining <= 0.0f || !GetCharacterMovement()->IsMovingOnGround() || !CanStand()) return;
    if (bIsSliding)
    {
        if (SlideAge < SlideJumpLockTime && HorizontalSpeed() > SprintSpeed * 1.75f) return;
        const FVector HorizontalVelocity = FVector(GetVelocity().X, GetVelocity().Y, 0.0f).GetClampedToMaxSize(EffectiveSlideMaxSpeed());
        LastSlideJumpAt = GetWorld()->GetTimeSeconds();
        StopSlide(true); JumpBufferRemaining = 0.0f;
        LaunchCharacter(HorizontalVelocity + FVector(0.0f, 0.0f, 650.0f), true, true);
        if(auto* Movement=Cast<UFPSCharacterMovementComponent>(GetCharacterMovement()))Movement->QueueSlideJumpRequest();
        return;
    }
    if (bIsCrouched) UnCrouch();
    JumpBufferRemaining = 0.0f; Jump();
}

void AFPSGAMECharacter::UpdateWeaponState(float DeltaSeconds)
{
    AdvanceOffhandReload();
    if(HasOffhandPistol())
    {
        // BeginPlay used to start a single-gun equip after AttachPawn had
        // already restored the dual/offhand controller. This branch never
        // advances that single-gun clock, so it blocked both mouse buttons
        // forever through IsSwitchingWeapon. Recover existing instances too.
        if(WeaponState==EAKMWeaponState::Equipping || WeaponState==EAKMWeaponState::Inspecting)
        {
            StopMechanicalAudio();
            WeaponState=EAKMWeaponState::Idle;
            WeaponStateElapsed=WeaponStateDuration=0.f;
            ActiveActionAnimation=nullptr;
        }
        return;
    }
    // These rifles share the executor's source clock with their pose. SVCH
    // must also follow action haste; a separate wall clock cuts recovery short.
    // Cached gun flags must not take ownership of a later tool/hand action.
    const bool bDrivenRifleQuickCombat=(bUseASH12||SVCHWeaponAssets::Matches(AKMViewmodel))&&QuickCombatPistol&&
        (QuickCombatPistol->GetStyle()==EQuickCombatStyle::Rifle||
         QuickCombatPistol->GetStyle()==EQuickCombatStyle::M4ReferenceRifle);
    if(bDrivenRifleQuickCombat&&WeaponState!=EAKMWeaponState::QuickCombat)
        QuickCombatPistol->Cancel();
    if (WeaponState == EAKMWeaponState::Idle) return;
    if(WeaponState==EAKMWeaponState::QuickCombat&&QuickCombatPistol&&!QuickCombatPistol->IsOccupyingLeftHand())
    {
        // A server rejection/cancel ends the action component before the clip
        // duration expires. Release the firearm pose and its input lock too.
        WeaponStateDuration=FMath::Min(WeaponStateDuration,
            static_cast<float>(FMath::Max(0.0,GetWorld()->GetTimeSeconds()-WeaponActionStartedAt)));
        FinishWeaponAction();return;
    }
    if(IsReloading())
    {
        const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();
        if(IsTraversing() || IsCastBlockingLeftHandAction() || (Health && Health->IsDead())){InterruptReload();return;}
    }
    if (WeaponState == EAKMWeaponState::QuickCombat && bDrivenRifleQuickCombat)
    {
        // Pose, recovery, contact and action ownership share the source clock.
        // Real time continues during impact freeze for camera kick and movement.
        const float SinceStart=static_cast<float>(FMath::Max(0.0,GetWorld()->GetTimeSeconds()-WeaponActionStartedAt));
        QuickCombatPistol->AdvanceAction(FMath::Min(DeltaSeconds,SinceStart));
        WeaponStateElapsed=QuickCombatPistol->IsOccupyingLeftHand()
            ?QuickCombatPistol->GetActionAge():WeaponStateDuration;
        if(!QuickCombatPistol->IsOccupyingLeftHand())FinishWeaponAction();
        return;
    }
    // Input can start an action immediately before Tick. Do not charge that new
    // action for the elapsed interval which preceded the input event.
    const float PrevStateElapsed = WeaponStateElapsed;
    float RawStateElapsed = static_cast<float>(FMath::Max(0.0, GetWorld()->GetTimeSeconds() - WeaponActionStartedAt));
    // Protect local equip presentation (especially fast foregrip/quickdraw raises) from the swap frame's
    // synchronous setup/outfit/ADS-calibration hitch (often 150-300 ms) that would otherwise advance
    // Frame 1 straight past the raise arc into Idle (visible as instant pop-in). Normal 30-240 fps ticks
    // (<= 35 ms first frame / <= 50 ms subsequent) and dedicated server authority stay untouched.
    if (IsLocallyControlled() && WeaponState == EAKMWeaponState::Equipping)
    {
        if (bEquipFirstFramePending && RawStateElapsed > UE_SMALL_NUMBER)
        {
            bEquipFirstFramePending = false;
            constexpr float FirstFrameHitchThreshold = 0.035f;
            constexpr float FirstFrameTargetStep = 1.0f / 60.0f;
            if (RawStateElapsed > FirstFrameHitchThreshold)
            {
                const float SwapHitchExcess = RawStateElapsed - FirstFrameTargetStep;
                WeaponActionStartedAt += static_cast<double>(SwapHitchExcess);
                RawStateElapsed = FirstFrameTargetStep;
            }
        }
        else if (PrevStateElapsed > 0.0f)
        {
            constexpr float MaxLocalEquipStepSeconds = 0.05f;
            constexpr float MaxEquipMidHitchCredit = 0.30f;
            const float Step = RawStateElapsed - PrevStateElapsed;
            if (Step > MaxLocalEquipStepSeconds && EquipHitchCreditSeconds < MaxEquipMidHitchCredit)
            {
                const float Absorb = FMath::Min(Step - MaxLocalEquipStepSeconds, MaxEquipMidHitchCredit - EquipHitchCreditSeconds);
                WeaponActionStartedAt += static_cast<double>(Absorb);
                EquipHitchCreditSeconds += Absorb;
                RawStateElapsed -= Absorb;
            }
        }
    }
    WeaponStateElapsed = RawStateElapsed;
    if(IsReloading() && !AdvanceReloadStages())return;
    const bool TubeFeedCues=IsTubeShotgunWeapon()&&IsReloading()&&!bSuper90SpeedReload&&!bReloadCycleOnly;
    const float CueClock=TubeFeedCues?WeaponStateElapsed*Super90ReloadRate:
        (bUsingM4Infima||UsesMW19RifleMotion()||HasLMG201ClothBox()||IsTubeShotgunWeapon())&&IsReloading()?ReloadSourceTime(WeaponStateElapsed):WeaponStateElapsed;
    while (NextMechanicalCue < MechanicalCueTimes.Num() && CueClock + 0.000001f >= MechanicalCueTimes[NextMechanicalCue])
    {
        EmitMechanicalCue(NextMechanicalCue);
        ++NextMechanicalCue;
    }
    if (GetWorld()->GetTimeSeconds() < WeaponActionStartedAt + WeaponStateDuration) return;
    if (WeaponState == EAKMWeaponState::Reloading || WeaponState == EAKMWeaponState::ReloadingEmpty) FinishReload(); else FinishWeaponAction();
}

void AFPSGAMECharacter::UpdateWeaponFeedback(float DeltaSeconds)
{
    FeedbackTime += DeltaSeconds;
    TimeSinceLastShot += DeltaSeconds;
    if (TimeSinceLastShot > AKMSource::RecoveryDelay && RecoilPatternIndex > 0)
    {
        PatternRecoveryAccumulator += DeltaSeconds;
        while (PatternRecoveryAccumulator >= AKMSource::RecoveryInterval && RecoilPatternIndex > 0)
        {
            --RecoilPatternIndex;
            PatternRecoveryAccumulator -= AKMSource::RecoveryInterval;
        }
    }
    // Scale spring time, not frame-dependent interpolation or damping alone.
    // Peak impulse response retains its amplitude; higher stability settles sooner.
    const auto BuffHandling=ColdSteelCombat::ComposureHandling(this,WeaponHandling);
    const FWeaponHandling FeedbackHandling=BipodDeployment?BipodDeployment->ApplyStability(BuffHandling):BuffHandling;
    const float FeedbackDelta = DeltaSeconds * FeedbackHandling.RecoveryRate();
    AdvanceVisualWeaponRecoil(GetWorld()->GetTimeSeconds());
    if(ClipRecoilSeconds>=0.f)ClipRecoilSeconds+=DeltaSeconds;
    AdvanceSpring(CameraKickPitch, CameraKickPitchVelocity, AKMSource::CameraKickStiffness, AKMSource::CameraKickDamping + AKMSource::CameraADSExtraDamping * CameraADSFactor, FeedbackDelta);
    AdvanceSpring(CameraKickYaw, CameraKickYawVelocity, AKMSource::CameraKickStiffness, AKMSource::CameraKickDamping + AKMSource::CameraADSExtraDamping * CameraADSFactor, FeedbackDelta);
    AdvanceSpring(CameraJitterPosition, CameraJitterPositionVelocity, AKMSource::JitterStiffness, AKMSource::JitterDamping, FeedbackDelta);
    AdvanceSpring(CameraJitterRotation, CameraJitterRotationVelocity, AKMSource::JitterStiffness, AKMSource::JitterDamping, FeedbackDelta);
    FireTrauma *= FMath::Exp(-AKMSource::ShakeDecay * FeedbackDelta);
    FOVPunch *= FMath::Exp(-AKMSource::FOVPunchDecay * DeltaSeconds);
    // Hold bloom across automatic shots, then recover continuously after release.
    const float SpreadRecoveryDelta=FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds()-LastShotWorldTime-.18),0.f,DeltaSeconds);
    CurrentSpread = FMath::Max(0.0f, CurrentSpread - SpreadRecoveryDelta * 0.018f);
    const float TargetMoveSpread = FMath::Clamp((HorizontalSpeed() / 100.0f) * 0.004f, 0.0f, 0.020f);
    MoveSpread = FMath::Lerp(MoveSpread, TargetMoveSpread, 1.0f - FMath::Exp(-6.0f * DeltaSeconds));
    const float TargetAirSpread = (!GetCharacterMovement()->IsMovingOnGround() && !bIsAiming) ? 0.025f : 0.0f;
    AirSpread = FMath::Lerp(AirSpread, TargetAirSpread, 1.0f - FMath::Exp(-10.0f * DeltaSeconds));
}

void AFPSGAMECharacter::UpdateADSProgress()
{
    const double Elapsed = FMath::Max(0.0, GetWorld()->GetTimeSeconds() - ADSStartedAt);
    const float Duration = FMath::Max(0.05f, bIsAiming ? ADSInDuration : ADSOutDuration);
    ADSProgress = FMath::Clamp(ADSStartProgress + (bIsAiming ? 1.0f : -1.0f) * static_cast<float>(Elapsed) / Duration, 0.0f, 1.0f);
}

void AFPSGAMECharacter::SetAimingState(bool bNewAiming)
{
    if(HasOffhandPistol() || (Staff&&Staff->IsEquipped()))bNewAiming=false;
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri&&Kukri->IsEquipped())bNewAiming=false;
    // A waiting cast leaves existing ADS untouched until the player releases it.
    // An active cast cannot enter ADS through input or an action-completion callback.
    if(bNewAiming && (IsCastingWithLeftHand()||IsOffhandReloadTransition()))bNewAiming=false;
    if (bIsAiming == bNewAiming) return;
    // Finish the old direction at the input/state-change time. A new transition
    // cannot consume time from before that event, including on a hitch frame.
    UpdateADSProgress();
    ADSStartProgress = ADSProgress;
    ADSStartedAt = GetWorld()->GetTimeSeconds();
    bIsAiming = bNewAiming;
    if (IsLocallyControlled() && bInventoryWeaponReady && UsesMW19RifleMotion()
        && WeaponState != EAKMWeaponState::Equipping && !bResolvingActionInterrupt
        && !(BipodDeployment && BipodDeployment->KeepsMountDuringReload())
        && (bIsAiming || ADSStartProgress > 0.15f))
    {
        MW19AdsTransitionAge = 0.f;
        bMW19AdsTransitionIn = bIsAiming;
        const FString AdsPath = UsesMW19AKMMotion()
            ? AKMMW19Assets::SoundPath(bIsAiming ? TEXT("weap_ar_akilo47_ads_up") : TEXT("weap_ar_akilo47_ads_down"))
            : M4A1MW19Assets::SoundPath(bIsAiming ? TEXT("weap_ar_mike4_ads_up") : TEXT("weap_ar_mike4_ads_down"));
        if (USoundBase* ADSSound = GetCachedMechanicalSound(AdsPath))
            PlaySound2D(ADSSound, 0.72f);
    }
    if(BipodDeployment)
    {
        if(bIsAiming)BipodDeployment->TryDeployFromADS();
        else BipodDeployment->Release();
    }
}

namespace
{
struct FMW19CameraCache
{
    TWeakObjectPtr<const AFPSGAMECharacter> Owner;
    TWeakObjectPtr<UAKMFireLanceKineticComponent> FireLanceKinetic;
    mutable bool bFireLancePostProcessActive = false;
    M4A1MW19Camera::FPlayback MW19View;
    AKMMW19Camera::FPlayback AKMMW19View;
};
static FMW19CameraCache& GetMW19CameraCache(const AFPSGAMECharacter* Char)
{
    static FMW19CameraCache Slots[16];
    static int32 NextEvict = 0;
    for (FMW19CameraCache& Slot : Slots)
    {
        if (Slot.Owner.Get() == Char)
        {
            if (!Slot.FireLanceKinetic.IsValid() && Char)
                Slot.FireLanceKinetic = const_cast<AFPSGAMECharacter*>(Char)->FindComponentByClass<UAKMFireLanceKineticComponent>();
            return Slot;
        }
    }
    FMW19CameraCache& Target = Slots[NextEvict];
    NextEvict = (NextEvict + 1) % 16;
    Target.Owner = Char;
    Target.FireLanceKinetic = Char ? const_cast<AFPSGAMECharacter*>(Char)->FindComponentByClass<UAKMFireLanceKineticComponent>() : nullptr;
    Target.bFireLancePostProcessActive = false;
    Target.MW19View = {};
    Target.AKMMW19View = {};
    return Target;
}

static const UFPSPlayerBodyComponent* GetCachedPlayerBody(const AFPSGAMECharacter* Char)
{
    struct FBodySlot
    {
        TWeakObjectPtr<const AFPSGAMECharacter> Owner;
        int32 CompCount = INDEX_NONE;
        TWeakObjectPtr<const UFPSPlayerBodyComponent> Body;
    };
    static FBodySlot Slots[16];
    static int32 NextEvict = 0;
    if (!Char) return nullptr;
    const int32 CompCount = Char->GetComponents().Num();
    FBodySlot* FreeSlot = nullptr;
    for (FBodySlot& Slot : Slots)
    {
        const AFPSGAMECharacter* Existing = Slot.Owner.Get();
        if (Existing == Char)
        {
            if (Slot.CompCount != CompCount)
            {
                Slot.CompCount = CompCount;
                Slot.Body = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
            }
            return Slot.Body.Get();
        }
        if (!Existing && !FreeSlot) FreeSlot = &Slot;
    }
    FBodySlot& Target = FreeSlot ? *FreeSlot : Slots[NextEvict];
    if (!FreeSlot) NextEvict = (NextEvict + 1) & 15;
    Target.Owner = Char;
    Target.CompCount = CompCount;
    Target.Body = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
    return Target.Body.Get();
}

static const UVoxelBuildComponent* GetCachedVoxelBuilder(const APlayerController* PC)
{
    struct FPCBuilderSlot
    {
        TWeakObjectPtr<const APlayerController> Owner;
        int32 CompCount = INDEX_NONE;
        TWeakObjectPtr<const UVoxelBuildComponent> Builder;
    };
    static FPCBuilderSlot Slots[8];
    static int32 NextEvict = 0;
    if (!PC) return nullptr;
    const int32 CompCount = PC->GetComponents().Num();
    FPCBuilderSlot* FreeSlot = nullptr;
    for (FPCBuilderSlot& Slot : Slots)
    {
        const APlayerController* Existing = Slot.Owner.Get();
        if (Existing == PC)
        {
            if (Slot.CompCount != CompCount)
            {
                Slot.CompCount = CompCount;
                Slot.Builder = PC->FindComponentByClass<UVoxelBuildComponent>();
            }
            return Slot.Builder.Get();
        }
        if (!Existing && !FreeSlot) FreeSlot = &Slot;
    }
    FPCBuilderSlot& Target = FreeSlot ? *FreeSlot : Slots[NextEvict];
    if (!FreeSlot) NextEvict = (NextEvict + 1) & 7;
    Target.Owner = PC;
    Target.CompCount = CompCount;
    Target.Builder = PC->FindComponentByClass<UVoxelBuildComponent>();
    return Target.Builder.Get();
}
}

FTransform AFPSGAMECharacter::GetMeleeAimTransform() const
{
    FVector Eye=CameraRestLocation;
    Eye.Z=(bIsSliding || bIsCrouched)?SlidingCameraHeight:StandingCameraHeight;
    if(const auto* Body=GetCachedPlayerBody(this))Eye+=Body->GetOwnerCameraOffset();
    const auto* Parent=FirstPersonCamera->GetAttachParent();
    const FTransform& ParentWorld=Parent?Parent->GetComponentTransform():GetActorTransform();
    const FQuat Aim=Controller?Controller->GetControlRotation().Quaternion():GetActorQuat();
    return FTransform(Aim,ParentWorld.TransformPosition(Eye));
}

void AFPSGAMECharacter::RefreshQuickCombatCamera()
{
    UpdateCamera(0.f);
}

float AFPSGAMECharacter::GetMountedFirstPersonADSAimWeight() const
{
    if (!IsLocallyControlled()) return 0.f;
    const auto* Ride = FindComponentByClass<UHorseRiderComponent>();
    if (!Ride || !Ride->IsSeatedOnMount()) return 0.f;
    if (const auto* Body = FindComponentByClass<UFPSPlayerBodyComponent>(); Body && Body->IsThirdPersonViewEnabled()) return 0.f;
    if (Bow && Bow->IsEquipped()) return FMath::Clamp(Bow->AimAlpha(), 0.f, 1.f);
    if (bInventoryWeaponReady && (!HasOffhandPistol() || IsLoneLeftHandRig()))
        return FMath::Clamp(CameraADSFactor, 0.f, 1.f);
    return 0.f;
}

void AFPSGAMECharacter::UpdateCamera(float DeltaSeconds)
{
    if (GunplayAnimation) GunplayAnimation->EmptySlapViewInverse = FQuat::Identity;
    auto* GripView=FindComponentByClass<UHandBrainEyeView>();
    if(GripView)GripView->Restore();
    if(BipodDeployment)BipodDeployment->RestoreCameraOffset();
    auto* RideCam = FindComponentByClass<UHorseRiderComponent>();
    if(RideCam)RideCam->RestoreFirstPersonCameraOffset(*FirstPersonCamera);
    auto* ProductionTools=FindComponentByClass<UProductionToolComponent>();
    if(ProductionTools)ProductionTools->AdvanceActionBeforeCamera(DeltaSeconds);
    // 弓的拉距时钟与镜头同帧：先推进动作，再合成相机，抖动与释放冲量读到同一个 age。
    if(Bow)Bow->AdvanceActionBeforeCamera(DeltaSeconds);
    if(Staff)Staff->AdvanceActionBeforeCamera(DeltaSeconds);
    if(UnarmedIdle)UnarmedIdle->AdvanceActionBeforeCamera(DeltaSeconds);
    if(Spellbook)Spellbook->AdvanceActionBeforeCamera(DeltaSeconds);
    UpdateADSProgress();
    CameraADSFactor = FMath::SmoothStep(0.0f, 1.0f, ADSProgress);
    if(BipodDeployment)CameraADSFactor*=BipodDeployment->AimPresentationWeight();
    WeaponADSFactor = CameraADSFactor;
    AdvanceScopeOptics(DeltaSeconds);
    // Bow owns its sight pose/clock; keep rifle pose state independent while
    // sharing the existing camera bob suppression and movement presentation.
    const bool bBowEquipped = Bow && Bow->IsEquipped();
    if (bBowEquipped) CameraADSFactor = Bow->AimAlpha();
    const float MountedADSAim = GetMountedFirstPersonADSAimWeight();
    UpdateLocomotionPresentation(DeltaSeconds);
    auto* ActionCamera = FindComponentByClass<UWeaponActionCameraComponent>();
    const auto* TacticalSprint = FindComponentByClass<UM4TacticalSprintComponent>();
    const bool bRifleSprintCamera = bInventoryWeaponReady && !IsPistolWeapon() && !IsDualWieldingPistols()
        && TacticalSprint && TacticalSprint->OwnsPose() && !bGunsmithInspection
        && !IsTraversing() && !IsCastBlockingLeftHandAction() && !IsDodging() && !bIsSliding;
    const bool bSwordSprintCamera = RuneSword && RuneSword->IsEquipped() && !RuneSword->IsBusy()
        && !IsTraversing() && !IsCastBlockingLeftHandAction() && !IsDodging() && !bIsSliding;
    const float SwordSprintWeight = bSwordSprintCamera ? RuneSword->TacticalSprintPoseWeight() : 0.f;
    FMW19CameraCache& CamCache = GetMW19CameraCache(this);
    const auto* FireLanceFOVComp = CamCache.FireLanceKinetic.Get();
    const bool bFireLanceVyronCam = FireLanceFOVComp && FireLanceFOVComp->IsVyronCameraActive();
    const bool bFireLanceThrustCamActive = FireLanceFOVComp && (FireLanceFOVComp->IsLanceThrustPresenting() || bFireLanceVyronCam);
    const bool bRifleSprintRequested = bIsSprinting && !bWeaponJumpAirborne && !IsWeaponBusy() && !bAimHeld && !bFireHeld && !bFireLanceThrustCamActive && HorizontalSpeed() > 50.f;
    if (ActionCamera)
    {
        const bool bMW19SprintCam = bRifleSprintCamera && UsesMW19RifleMotion() && TacticalSprint;
        const float EffectiveSprintPhase = bMW19SprintCam ? TacticalSprint->GetMW19CameraSprintPhase(M4SprintPhase) : M4SprintPhase;
        const float EffectiveSprintWeight = GroundLocomotionWeight * FMath::Clamp(HorizontalSpeed() / FMath::Max(SprintSpeed, 1.f), 0.f, 1.f)
            * (bSwordSprintCamera ? .65f * SwordSprintWeight : (bMW19SprintCam ? TacticalSprint->GetMW19CameraSprintAmplitudeScale() : 1.f));
        ActionCamera->UpdateSprint(DeltaSeconds, bRifleSprintCamera || bSwordSprintCamera,
            bSwordSprintCamera ? SwordSprintWeight > UE_SMALL_NUMBER && !bWeaponJumpAirborne : bRifleSprintRequested,
            EffectiveSprintPhase, EffectiveSprintWeight);
    }
    // Crossfade from the ordinary walking bob into the stronger rendered view
    // offset, keeping both layers on the same footstep phase.
    const float LegacyBobWeight = ActionCamera ? 1.f - ActionCamera->SprintCameraWeight() : 1.f;
    SprintCameraFactor = FMath::Lerp(SprintCameraFactor, bIsSprinting && !bWeaponJumpAirborne ? 1.0f : 0.0f, 1.0f - FMath::Exp(-9.0f * DeltaSeconds));
    // Shared by rifles, single/dual pistols, melee, bows, staves, books and tools.
    // The sprint layer keeps its original crossfade weight; scale only its output.
    const float SprintBobScale = SprintCameraMotion::LocomotionScale(SprintCameraFactor);
    const bool bGrounded = GetCharacterMovement()->IsMovingOnGround();
    if (bGrounded && !bWasGrounded)
        LandingVelocity -= FMath::Clamp(-PreviousVerticalVelocity / 650.0f, 0.0f, 1.8f) * 36.0f;
    bWasGrounded = bGrounded;
    PreviousVerticalVelocity = GetVelocity().Z;
    AdvanceSpring(LandingOffset, LandingVelocity, 150.0f, 20.0f, DeltaSeconds);
    FVector TargetLocation = CameraRestLocation;
    TargetLocation.Z = (bIsSliding || bIsCrouched) ? SlidingCameraHeight : StandingCameraHeight;
    if(auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>())Body->ApplyOwnerCameraOffset(TargetLocation);
    float MovementRoll = 0.0f;
    float MovementPitch = 0.0f;
    if (GroundLocomotionWeight > 0.001f)
    {
        const float Weight = 1.0f - CameraADSFactor * 0.85f;
        const float Amplitude = FMath::Lerp(1.0f, 2.4f, SprintCameraFactor) * GroundLocomotionWeight * Weight * CameraMotionScale * LegacyBobWeight * SprintBobScale;
        const float Side = FMath::Cos(CameraBobPhase);
        const float Step = FMath::Cos(CameraBobPhase * 2.0f);
        TargetLocation.Y += Side * Amplitude * .65f;
        TargetLocation.Z -= Step * Amplitude * .75f;
        MovementRoll = Side * Amplitude * .14f;
        MovementPitch = -Step * Amplitude * .08f;
    }
    MovementRoll -= LocomotionSideAlpha * .35f * (1.f - CameraADSFactor * .9f) * CameraMotionScale * SprintBobScale;
    const float DodgeWeight=DodgePresentationWeight()*CameraMotionScale;
    TargetLocation.Z-=3.f*DodgeWeight;
    if (IsDodging())
    {
        const auto* Move=CastChecked<UFPSCharacterMovementComponent>(GetCharacterMovement());
        const FVector ViewRight=FRotationMatrix(FRotator(0.f,GetViewRotation().Yaw,0.f)).GetUnitAxis(EAxis::Y);
        MovementRoll+=3.f*DodgeWeight*FVector::DotProduct(Move->GetDodgeDirection(),ViewRight);
    }
    TargetLocation.Z += LandingOffset * (1.0f - CameraADSFactor * 0.8f) * CameraMotionScale;
    const float TraumaStrength = FMath::Square(FireTrauma) * AKMSource::FeedbackScale * CameraShakeScale.GetValueOnGameThread() * CameraMotionScale * (1.0f - 0.8f * CameraADSFactor);
    const float NoiseRight = FMath::PerlinNoise1D(FeedbackTime * 11.0f) * 4.5f * TraumaStrength;
    const float NoiseUp = FMath::PerlinNoise1D(FeedbackTime * 13.0f + 91.3f) * 4.5f * TraumaStrength;
    TargetLocation += FVector(-CameraJitterPosition.Z * 100.0f, CameraJitterPosition.X * 100.0f + NoiseRight, CameraJitterPosition.Y * 100.0f + NoiseUp);
    FVector SwordCameraLocation=FVector::ZeroVector;
    FRotator SwordCameraRotation=FRotator::ZeroRotator;
    RuneSword->GetCameraMotion(SwordCameraLocation,SwordCameraRotation);
    // 手枪砸击的镜头语言（上抬随动/前捅压头/命中下压冲量）与剑版同一叠加口径。
    FVector BashCameraLocation=FVector::ZeroVector;
    FRotator BashCameraRotation=FRotator::ZeroRotator;
    if(QuickCombatPistol)QuickCombatPistol->GetCameraMotion(BashCameraLocation,BashCameraRotation);
    FVector ToolCameraLocation=FVector::ZeroVector;
    FRotator ToolCameraRotation=FRotator::ZeroRotator;
    if(ProductionTools)ProductionTools->GetCameraMotion(ToolCameraLocation,ToolCameraRotation);
    if(const auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsActivelyFishing())
    {
        FVector FishCamLoc=FVector::ZeroVector;
        FRotator FishCamRot=FRotator::ZeroRotator;
        Fish->GetCameraMotion(FishCamLoc,FishCamRot);
        ToolCameraLocation+=FishCamLoc;
        ToolCameraRotation+=FishCamRot;
    }
    // 拉弓的镜头语言（弓身后带、满拉呼吸抖动、撒弦回弹）与工具／剑同一叠加口径。
    FVector BowCameraLocation=FVector::ZeroVector;
    FRotator BowCameraRotation=FRotator::ZeroRotator;
    if(Bow)Bow->GetCameraMotion(BowCameraLocation,BowCameraRotation);
    FVector StaffCameraLocation=FVector::ZeroVector;FRotator StaffCameraRotation=FRotator::ZeroRotator;
    if(Staff)Staff->GetCameraMotion(StaffCameraLocation,StaffCameraRotation);
    // 尼泊尔弯刀：参考视频配准的挥刀镜头曲线（含出刀翻滚冲击、视场放宽）与命中抖动。
    FVector KukriCameraLocation=FVector::ZeroVector;FRotator KukriCameraRotation=FRotator::ZeroRotator;float KukriFOV=0.f;
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>())Kukri->GetCameraMotion(KukriCameraLocation,KukriCameraRotation,KukriFOV);
    FVector FireMagicLocation=FVector::ZeroVector;FRotator FireMagicRotation=FRotator::ZeroRotator;
    if(const auto* FireMagic=FindComponentByClass<UFPSFireMagicComponent>())FireMagic->GetCameraMotion(FireMagicLocation,FireMagicRotation);
    FVector ShieldThrowLocation=FVector::ZeroVector;FRotator ShieldThrowRotation=FRotator::ZeroRotator;float ShieldThrowFOV=0.f;
    const auto* ShieldThrowComp=UOffhandShieldComponent::Find(this);
    const bool bShieldThrowCamera=ShieldThrowComp&&ShieldThrowComp->IsShieldThrowActive();
    if(bShieldThrowCamera)ShieldThrowComp->GetShieldThrowCameraMotion(ShieldThrowLocation,ShieldThrowRotation,ShieldThrowFOV);
    else if(ShieldThrowComp&&ShieldThrowComp->IsEquipped())ShieldThrowComp->GetShieldHandoffCameraMotion(ShieldThrowLocation,ShieldThrowRotation);
    const FQuat ControlAim = Controller ? Controller->GetControlRotation().Quaternion() : GetActorQuat();
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(SwordCameraLocation))*CameraMotionScale;
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(BashCameraLocation))*CameraMotionScale;
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(ToolCameraLocation))*CameraMotionScale;
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(BowCameraLocation))*CameraMotionScale;
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(StaffCameraLocation))*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    RoseLinePresentation::FSample RoseBeat;
    if(bUseASH12 && bPendingEmptyReload && !bGunsmithInspection && bInventoryWeaponReady && IsReloading()
        && ActiveActionAnimation && !HasOffhandPistol() && !IsTraversing() && !IsCastBlockingLeftHandAction()
        && ASH12Eclipse::RoseOn(AKMViewmodel) && ActiveActionAnimation->GetName().EndsWith(TEXT("_reload_empty")))
        RoseLinePresentation::Evaluate(ReloadSourceTime(WeaponStateElapsed),CameraADSFactor,RoseBeat);
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(RoseBeat.EyeShift))*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    FVector DrumCamLoc = FVector::ZeroVector;
    FRotator DrumCamRot = FRotator::ZeroRotator;
    float DrumCamFOV = 0.f;
    if (!bGunsmithInspection && bInventoryWeaponReady && IsReloading() && bDrumInstalled
        && ActiveActionAnimation && !HasOffhandPistol() && !IsTraversing() && !IsCastBlockingLeftHandAction()
        && UsesMW19RifleMotion())
    {
        const bool bEvalDrumCam = UsesMW19AKMMotion()
            ? AKMMW19Assets::EvaluateDrumCamera(
                ReloadSourceTime(WeaponStateElapsed), ReloadSourceTime(WeaponStateDuration),
                bPendingEmptyReload, CameraADSFactor, DrumCamLoc, DrumCamRot, DrumCamFOV,
                WeaponStateDuration, bReloadCycleOnly ? ReloadSourceTime(ReloadResumeElapsed) : 0.f)
            : M4A1MW19Assets::EvaluateDrumCamera(
                ReloadSourceTime(WeaponStateElapsed), ReloadSourceTime(WeaponStateDuration),
                bPendingEmptyReload, CameraADSFactor, DrumCamLoc, DrumCamRot, DrumCamFOV,
                WeaponStateDuration, bReloadCycleOnly ? ReloadSourceTime(ReloadResumeElapsed) : 0.f,
                M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition) || UsesM16Motion());
        if (bEvalDrumCam)
        {
            const float ReloadGain = ActionCamera ? ActionCamera->ReloadStrength : 1.f;
            DrumCamLoc *= ReloadGain;
            DrumCamRot *= ReloadGain;
            DrumCamFOV *= ReloadGain;
            TargetLocation += GetActorQuat().UnrotateVector(ControlAim.RotateVector(DrumCamLoc)) * CameraMotionScale * CameraShakeScale.GetValueOnGameThread();
        }
    }
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(KukriCameraLocation))*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(FireMagicLocation))*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    FVector FireLanceCamLoc = FVector::ZeroVector;
    FRotator FireLanceCamRot = FRotator::ZeroRotator;
    float FireLanceFOV = 0.f;
    const bool bApplyFireLanceVyron = !bGunsmithInspection && bInventoryWeaponReady && AKMRedRidge::InstalledOn(AKMViewmodel)
        && FireLanceFOVComp && FireLanceFOVComp->EvaluateLanceThrustCamera(CameraADSFactor, FireLanceCamLoc, FireLanceCamRot, FireLanceFOV);
    const float FireLanceFeedbackScale = FMath::Clamp(CameraMotionScale / 0.45f, 0.f, 1.5f) * CameraShakeScale.GetValueOnGameThread();
    TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(ShieldThrowLocation))*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    if(bApplyFireLanceVyron && !FireLanceCamLoc.IsNearlyZero())
        TargetLocation+=GetActorQuat().UnrotateVector(ControlAim.RotateVector(FireLanceCamLoc))*FireLanceFeedbackScale;
    // Whirlwind publishes its final action sample in PostPhysics, including
    // contact holds. Do not smooth its camera position against the previous
    // action frame while rotation and attached arms use the current frame.
    const auto* WhirlKukri = FindComponentByClass<UKukriWeaponComponent>();
    FirstPersonCamera->SetRelativeLocation((bShieldThrowCamera || bApplyFireLanceVyron || IsTraversing() || Traversal->IsCameraRecovering() || (RuneSword && (RuneSword->IsWhirlwindActive()||RuneSword->IsStarMarrowChargeMotionPlaying())) || (WhirlKukri && WhirlKukri->IsWhirlwindActive()))?TargetLocation:
        FMath::Lerp(FirstPersonCamera->GetRelativeLocation(), TargetLocation, 1.0f - FMath::Exp(-18.0f * DeltaSeconds)));
    // Apply zero-lag horseback eye stabilization directly on FirstPersonCamera (outside the Exp(-18*Dt) lerp)
    // so rendered view, 1P gun/bow sights, physical scopes, and bullet/arrow traces share the exact same stabilized origin.
    const auto* BodyCam = FindComponentByClass<UFPSPlayerBodyComponent>();
    if (RideCam && RideCam->Active() && (!BodyCam || !BodyCam->IsThirdPersonViewEnabled()))
        RideCam->ApplyFirstPersonCameraOffset(*FirstPersonCamera, MountedADSAim, CameraMotionScale);

    const float NoisePitch = FMath::PerlinNoise1D(FeedbackTime * 9.0f + 17.0f) * 0.03f * TraumaStrength;
    const float NoiseYaw = FMath::PerlinNoise1D(FeedbackTime * 7.0f + 55.0f) * 0.03f * TraumaStrength;
    FRotator CameraFeedback(
        MovementPitch + FMath::RadiansToDegrees(CameraKickPitch + CameraJitterRotation.X + NoisePitch),
        FMath::RadiansToDegrees(CameraKickYaw + CameraJitterRotation.Y + NoiseYaw),
        MovementRoll + FMath::RadiansToDegrees(CameraJitterRotation.Z));
    CameraFeedback+=SwordCameraRotation*CameraMotionScale;
    CameraFeedback+=BashCameraRotation*CameraMotionScale;
    CameraFeedback+=ToolCameraRotation*CameraMotionScale;
    CameraFeedback+=BowCameraRotation*CameraMotionScale;
    CameraFeedback+=StaffCameraRotation*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    CameraFeedback+=RoseBeat.EyeTurn*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    CameraFeedback+=DrumCamRot*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    CameraFeedback+=KukriCameraRotation*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    CameraFeedback+=FireMagicRotation*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    CameraFeedback+=ShieldThrowRotation*CameraMotionScale*CameraShakeScale.GetValueOnGameThread();
    if(bApplyFireLanceVyron && !FireLanceCamRot.IsNearlyZero())
        CameraFeedback+=FireLanceCamRot*FireLanceFeedbackScale;
    if (RideCam && RideCam->Active())
    {
        if (!BodyCam || !BodyCam->IsThirdPersonViewEnabled())
            CameraFeedback += RideCam->MountedCameraRotation(MountedADSAim) * CameraMotionScale;
        else
        {
            const float AimWeight = bBowEquipped ? Bow->AimZoomAlpha() : CameraADSFactor;
            CameraFeedback += RideCam->CanterCameraRotation() * (CameraMotionScale * (1.f - .8f * AimWeight));
        }
    }
    FQuat AuthoredView = FQuat::Identity;
    if (bInventoryWeaponReady && UsesMW19RifleMotion() && !HasOffhandPistol() && !bGunsmithInspection
        && !IsTraversing() && !IsCastBlockingLeftHandAction())
    {
        int32 MW19Role = 0;
        bool bFireLanceThrustCam = false;
        float FireLanceCamTime = 0.f;
        const auto* FLThrustCam = FindComponentByClass<UAKMFireLanceKineticComponent>();
        if (WeaponState == EAKMWeaponState::Equipping)
            MW19Role = (ActiveActionAnimation == MW19DrawFirstAnimation) ? 1 : (ActiveActionAnimation == MW19HolsterAnimation ? 3 : 2);
        else if (WeaponState == EAKMWeaponState::Inspecting)
            MW19Role = 8;
        else if (IsReloading())
            MW19Role = bDrumInstalled ? (bPendingEmptyReload ? 7 : 6) : (bPendingEmptyReload ? 5 : 4);
        else if (WeaponState == EAKMWeaponState::QuickCombat)
            MW19Role = (UsesMW19AKMMotion() && AKMRedRidge::InstalledOn(AKMViewmodel)) ? (bMW19MeleeHitSwitched ? 14 : 13) : (bMW19MeleeHitSwitched ? 12 : 11);
        else if (bMW19ActiveSemiClip)
            MW19Role = (ActiveActionAnimation == MW19SemiOnAnimation) ? 9 : (ActiveActionAnimation == MW19SemiOffAnimation ? 10 : 0);
        else if (!ActiveActionAnimation && UsesMW19AKMMotion() && AKMRedRidge::InstalledOn(AKMViewmodel)
            && FLThrustCam && FLThrustCam->GetLanceThrustCameraState(MW19Role, FireLanceCamTime))
            bFireLanceThrustCam = true;
        const float At = IsReloading() ? ReloadSourceTime(WeaponStateElapsed)
            : bFireLanceThrustCam ? FireLanceCamTime
            : bMW19ActiveSemiClip ? MW19SemiClipElapsed
            : (ActionStartPosition + WeaponStateElapsed * ActionPlayRate);
        const float Gain = IsReloading() && ActionCamera ? ActionCamera->ReloadStrength : 1.f;
        if (UsesMW19AKMMotion())
        {
            AuthoredView = CamCache.AKMMW19View.Advance(MW19Role, At, DeltaSeconds,
                CameraMotionScale * CameraShakeScale.GetValueOnGameThread() * Gain * (1.f - CameraADSFactor));
            if (CamCache.MW19View.PreviousRole || CamCache.MW19View.Age < .1f)
                CamCache.MW19View = {};
        }
        else
        {
            const float TrackGain = CameraMotionScale * CameraShakeScale.GetValueOnGameThread()
                * Gain * (1.f - CameraADSFactor);
            AuthoredView = CamCache.MW19View.Advance(MW19Role, At, DeltaSeconds, TrackGain);
            if ((MW19Role == 5 || MW19Role == 7) && bPendingEmptyReload && IsReloading()
                && (M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition) || UsesM16Motion()))
            {
                const auto Strike = M4A1MW19Assets::EmptySlap(At, bDrumInstalled);
                if (Strike.Weight > 0.f)
                {
                    // Restore the authored eye at the default 0.45 setting.
                    // The player's shake setting and ADS still scale it to zero.
                    const FQuat Eye = M4A1MW19Camera::Sample(M4A1MW19Camera::ReloadEmpty, Strike.Seconds);
                    const FQuat Scaled = FQuat::Slerp(FQuat::Identity, Eye, FMath::Clamp(TrackGain / .45f, 0.f, 1.f));
                    AuthoredView = FQuat::Slerp(AuthoredView, Scaled, Strike.Weight).GetNormalized();
                    if (GunplayAnimation)
                        GunplayAnimation->EmptySlapViewInverse = FQuat::Slerp(FQuat::Identity, Scaled.Inverse(), Strike.Weight);
                }
            }
            if (CamCache.AKMMW19View.PreviousRole || CamCache.AKMMW19View.Age < .1f)
                CamCache.AKMMW19View = {};
        }
    }
    else
    {
        if (CamCache.MW19View.PreviousRole || CamCache.MW19View.Age < .1f)
            CamCache.MW19View = {};
        if (CamCache.AKMMW19View.PreviousRole || CamCache.AKMMW19View.Age < .1f)
            CamCache.AKMMW19View = {};
    }
    FirstPersonCamera->SetWorldRotation(ControlAim * CameraFeedback.Quaternion() * AuthoredView);

    const float AimVerticalFOV = Bow && Bow->IsEquipped()
        ? Bow->AimVerticalFOV(BaseVerticalFieldOfView) : EffectiveADSVerticalFOV();
    float TargetHorizontalFOV = VerticalToHorizontalFOV(FMath::Lerp(BaseVerticalFieldOfView, AimVerticalFOV, CameraADSFactor) + FOVPunch
        + (KukriFOV+RoseBeat.FOV+DrumCamFOV)*CameraMotionScale*CameraShakeScale.GetValueOnGameThread()
        + (bApplyFireLanceVyron ? FireLanceFOV * FireLanceFeedbackScale : 0.f));
    TargetHorizontalFOV = FMath::Lerp(TargetHorizontalFOV, SprintFieldOfView, SprintCameraFactor * (1.0f - CameraADSFactor));
    FirstPersonCamera->SetFieldOfView(TargetHorizontalFOV);
    // AKM 火长矛威龙式高速喷气边缘后处理（瞬态色散 / 聚焦暗角 / 极短瞬态动态模糊，结束完整归零）
    if (FirstPersonCamera)
    {
        float VyronFringe = 0.f, VyronVig = 0.f, VyronBlur = 0.f;
        const bool bUseVyronPP = !bGunsmithInspection && bInventoryWeaponReady && AKMRedRidge::InstalledOn(AKMViewmodel)
            && FireLanceFOVComp && FireLanceFOVComp->EvaluateLancePostProcess(CameraADSFactor, VyronFringe, VyronVig, VyronBlur);
        auto& PP = FirstPersonCamera->PostProcessSettings;
        if (bUseVyronPP)
        {
            const float PpScale = FMath::Clamp(CameraShakeScale.GetValueOnGameThread(), 0.f, 1.25f);
            if (VyronFringe * PpScale > 0.005f)
            {
                PP.bOverride_SceneFringeIntensity = true;
                PP.SceneFringeIntensity = VyronFringe * PpScale;
            }
            if (VyronVig * PpScale > 0.005f)
            {
                PP.bOverride_VignetteIntensity = true;
                PP.VignetteIntensity = FMath::Lerp(0.40f, VyronVig, PpScale);
            }
            PP.bOverride_MotionBlurAmount = true;
            PP.MotionBlurAmount = FMath::Clamp(VyronBlur * PpScale, 0.f, 0.55f);
            CamCache.bFireLancePostProcessActive = true;
        }
        else if (CamCache.bFireLancePostProcessActive)
        {
            PP.bOverride_SceneFringeIntensity = false;
            PP.SceneFringeIntensity = 0.f;
            PP.bOverride_VignetteIntensity = false;
            PP.bOverride_MotionBlurAmount = true;
            PP.MotionBlurAmount = 0.0f;
            CamCache.bFireLancePostProcessActive = false;
        }
    }
    if (ActionCamera)
    {
        EM4CameraAction CameraAction = EM4CameraAction::None;
        float SourceTime = 0.f;
        float SourceEnd = 0.f;
        // Each family selects its own contact order and source-clock profile.
        const bool bPKMActionCamera = PKMLowpolyWeaponAssets::Matches(AKMViewmodel);
        // The 201 cloth box reload shares PKM's belt-box camera; its other actions stay unchanged.
        const bool b201ClothCamera = HasLMG201ClothBox() && IsReloading();
        const bool bRSHReloadCamera = IsRSH12Weapon() && IsReloading();
        const bool bSuper90LoaderCamera = IsTubeShotgunWeapon() && bSuper90SpeedReload && IsReloading();
        const bool bActionCamera = bInventoryWeaponReady
            && (((bUsingM4Infima || bPKMActionCamera) && (bUseM4Infima || bUseASH12 || bUseM16 || bPKMActionCamera)) || b201ClothCamera || bRSHReloadCamera || bSuper90LoaderCamera)
            && !UsesMW19RifleMotion() && !bUseQBZ191 && (!IsPistolWeapon() || bRSHReloadCamera) && !IsDualWieldingPistols()
            && !bGunsmithInspection && !IsTraversing() && !IsCastBlockingLeftHandAction();
        TArray<float, TInlineAllocator<8>> ClothCameraContacts;
        TConstArrayView<float> CameraContacts = MechanicalCueTimes;
        if (bActionCamera && ActiveActionAnimation)
        {
            if (IsReloading())
            {
                if (bSuper90LoaderCamera)
                {
                    CameraAction = Super90ReloadCount == 0 ? EM4CameraAction::Super90LoaderCycle
                        : bPendingEmptyReload ? EM4CameraAction::Super90LoaderEmpty : EM4CameraAction::Super90Loader;
                    ClothCameraContacts = {Super90SpeedloaderAssets::Dock, Super90SpeedloaderAssets::LastContact(Super90ReloadCount),
                        Super90SpeedloaderAssets::Release(Super90ReloadCount, IsM870Weapon())};
                    CameraContacts = ClothCameraContacts;
                }
                else if (bRSHReloadCamera)
                {
                    CameraAction = bPendingEmptyReload ? EM4CameraAction::RSH12ReloadEmpty : EM4CameraAction::RSH12Reload;
                    // Contact seconds, not the audio's advanced pre-roll. The
                    // original 715 action and reload interruption own this clock.
                    const float ContactScale=bRevolverSingleReload?1.f:
                        DanWesson715WeaponAssets::EmptyReload/DanWesson715WeaponAssets::NormalReload;
                    ClothCameraContacts = {DanWesson715WeaponAssets::Open*ContactScale,
                        (bRevolverSingleReload?DanWesson715WeaponAssets::EmptyCaseClear:DanWesson715WeaponAssets::Eject)*ContactScale, ReloadStages.Ready};
                    CameraContacts = ClothCameraContacts;
                }
                else if (b201ClothCamera)
                {
                    CameraAction = bPendingEmptyReload ? EM4CameraAction::LMG201ClothReloadEmpty : EM4CameraAction::LMG201ClothReload;
                    // Normal reload also pulls the spent belt from the tray (PKM's belt-lift pulse).
                    if (!bPendingEmptyReload && MechanicalCueTimes.Num() == 5)
                    {
                        ClothCameraContacts = {MechanicalCueTimes[0], LMG201WeaponAssets::ClothTrayPull, MechanicalCueTimes[1],
                            MechanicalCueTimes[2], MechanicalCueTimes[3], MechanicalCueTimes[4]};
                        CameraContacts = ClothCameraContacts;
                    }
                }
                else if (bPKMActionCamera)
                    CameraAction = bPendingEmptyReload ? EM4CameraAction::PKMReloadEmpty : EM4CameraAction::PKMReload;
                else if (bUseASH12 || (bUseM16 && bPendingEmptyReload))
                    CameraAction = bPendingEmptyReload ? EM4CameraAction::Ash12ReloadEmpty : EM4CameraAction::Ash12Reload;
                else
                    CameraAction = bDrumInstalled
                    ? (bPendingEmptyReload ? EM4CameraAction::DrumReloadEmpty : EM4CameraAction::DrumReload)
                    : (bPendingEmptyReload ? EM4CameraAction::ReloadEmpty : EM4CameraAction::Reload);
                SourceTime = ReloadSourceTime(WeaponStateElapsed);
                SourceEnd = ReloadSourceTime(WeaponStateDuration);
            }
            else if (WeaponState == EAKMWeaponState::Equipping && ActiveActionAnimation == EquipAnimation)
            {
                CameraAction = bPKMActionCamera ? EM4CameraAction::PKMEquip : EM4CameraAction::EquipCharge;
                SourceTime = ActionStartPosition + WeaponStateElapsed * ActionPlayRate;
                SourceEnd = ActiveActionAnimation->GetPlayLength();
            }
        }
        FWeaponReloadCameraTracks ReloadTracks;
        if (!UsesMW19RifleMotion() || HasOffhandPistol()) BuildReloadCameraTracks(ReloadTracks);
        if(!ReloadTracks.IsEmpty()&&!HasOffhandPistol())
        {
            // The old family selector only retains authored broad follow curves.
            // Every reload now gets standardized contact feedback independently.
            ReloadTracks[0].FollowAction=CameraAction;
            ReloadTracks[0].FollowContacts.Append(CameraContacts.GetData(),CameraContacts.Num());
        }
        const float ActionCameraWeight = CameraMotionScale * (1.f - CameraADSFactor);
        ActionCamera->Apply(*FirstPersonCamera, CameraAction, SourceTime, SourceEnd,
            CameraContacts, ActionCameraWeight, ReloadTracks, DeltaSeconds);
    }
    if(GripView)
    {
        const float ZoomAlpha = Bow && Bow->IsEquipped() ? Bow->AimZoomAlpha() : CameraADSFactor;
        GripView->Mount(*FirstPersonCamera,CameraMotionScale*CameraShakeScale.GetValueOnGameThread(),ZoomAlpha);
    }
}

FRotator AFPSGAMECharacter::GetViewmodelBaseRotation() const
{
    // P9 is authored toward Blender -Y and imports toward UE +Y.
    // Its camera basis is the opposite of the existing rifle assets (-Y).
    return IsPistolWeapon() ? FRotator(0.f, -90.f, 0.f) : ViewmodelRotation;
}

void AFPSGAMECharacter::UpdateViewmodel(float DeltaSeconds)
{
    UpdateWeaponCrouchPose(DeltaSeconds);
    if(HasOffhandPistol()){DualPistols->Advance(DeltaSeconds);return;}
    const float BipodMotion=BipodDeployment?BipodDeployment->MotionMultiplier():1.f;
    const float BipodRecoil=(BipodDeployment?BipodDeployment->RecoilMultiplier():1.f)*ColdSteelCombat::ComposureRecoilMultiplier(this);
    UpdateADSPose();
    // Reload/inspection need room for the support hand. Equip is performed at
    // this weapon's hip anchor and must not visit the centered action framing.
    const bool bPKMReloadFraming = PKMLowpolyWeaponAssets::Matches(AKMViewmodel);
    const bool bClothReloadFraming=HasLMG201ClothBox()&&IsReloading();
    const bool bUseActionFraming = !UsesMW19RifleMotion() && !IsTubeShotgunWeapon() && (bUsingM4Infima||bClothReloadFraming||RifleHipFraming.IsReady())
        && !IsPistolWeapon() && !IsTraversing() && !Traversal->IsWeaponRecovering()
        && !IsDoorPushActive() && IsWeaponBusy() && WeaponState != EAKMWeaponState::Equipping;
    float ActionFramingTarget = bUseActionFraming ? 1.0f : 0.0f;
    if(!QuickCombatPistol||!QuickCombatPistol->IsImpactPaused())
        M4ActionFramingAlpha = FMath::Lerp(M4ActionFramingAlpha, ActionFramingTarget,
            1.0f - FMath::Exp(-16.0f * DeltaSeconds));
    if (WeaponState == EAKMWeaponState::QuickCombat)
    {
        // Reach the hip anchor inside the clip's recovery. Filtering this tail
        // would leave a second component-space correction after the pose ends.
        M4ActionFramingAlpha = FMath::Min(M4ActionFramingAlpha,
            QuickCombatRecovery::RemainingWeight(WeaponStateElapsed, WeaponStateDuration,
                QuickCombatRecovery::FramingReturnStart));
    }
    else if(bClothReloadFraming&&ActiveActionAnimation)
    {
        M4ActionFramingAlpha=FMath::Min(M4ActionFramingAlpha,FMath::Clamp(
            (LMG201WeaponAssets::ClothDuration-ReloadSourceTime(WeaponStateElapsed))
            /(LMG201WeaponAssets::ClothDuration-LMG201WeaponAssets::ClothEventTime(
                LMG201WeaponAssets::ClothReturnStart,bPendingEmptyReload)),0.f,1.f));
    }
    else if (RifleReloadHandoff::Supports(ActiveInventoryWeaponDefinition)
        && IsReloading() && ActiveActionAnimation)
    {
        // The calibrated hip location AND rotation must be reached before the
        // state ends. Use the mapped end, not clip length: M4/HK416 drums keep
        // their nonlinear source clock. Do not filter this recovery weight.
        const auto Handoff = RifleReloadHandoff::ForWeapon(ActiveInventoryWeaponDefinition,
            bPendingEmptyReload, bDrumInstalled, ReloadSourceTime(WeaponStateDuration));
        M4ActionFramingAlpha = FMath::Min(M4ActionFramingAlpha,
            Handoff.FramingWeight(ReloadSourceTime(WeaponStateElapsed)));
    }
    else if (bPKMReloadFraming
        && IsReloading() && ActiveActionAnimation)
    {
        // Recover the gun and both hands' component anchor during the existing
        // authored return. Keep the SVD grasp and PKM held push on their source
        // clock; ease framing without retiming either mechanical contact.
        const float ReturnSeconds = RifleReloadRecovery::ReturnSeconds(
            bPKMReloadFraming, WeaponState == EAKMWeaponState::ReloadingEmpty);
        M4ActionFramingAlpha = FMath::Min(M4ActionFramingAlpha,
            RifleReloadRecovery::RemainingWeight(ReloadSourceTime(WeaponStateElapsed),
                ActiveActionAnimation->GetPlayLength(), ReturnSeconds));
    }
    else if (QuickCombatPistol && QuickCombatPistol->IsOccupyingLeftHand())
    {
        // The component can finish its tick after the weapon state. Its final
        // busy frame must not restart action framing after the handoff.
        M4ActionFramingAlpha = 0.f;
    }
    const float SpeedM = HorizontalSpeed() / 100.0f;
    const bool bPistol = IsPistolWeapon();
    WeaponBobTime += DeltaSeconds * (5.0f + SpeedM * 0.85f);
    const float SprintSpeedAlpha = FMath::Clamp((HorizontalSpeed() - 50.0f) / FMath::Max(SprintSpeed - 50.0f, 1.0f), 0.0f, 1.0f);
    const bool bPistolActionTransition = IsWeaponBusy() || bIsAiming || bFireHeld
        || IsTraversing() || IsDodging() || (bPistol && IsCastBlockingLeftHandAction());
    const float SprintTarget = bIsSprinting && !bWeaponJumpAirborne && !IsWeaponBusy() && !(bPistol && bPistolActionTransition)
        ? ((bUsingM4Infima || bPistol) ? SprintSpeedAlpha : 1.0f) : 0.0f;
    const float SprintBlendRate = bPistol
        ? (bPistolActionTransition ? 28.f : (SprintTarget < SprintPoseFactor ? 12.f : 8.f))
        : (bUsingM4Infima && SprintTarget < SprintPoseFactor ? 24.0f : 12.0f);
    SprintPoseFactor = FMath::Lerp(SprintPoseFactor, SprintTarget, 1.0f - FMath::Exp(-SprintBlendRate * DeltaSeconds));
    UpdatePistolLocomotion(DeltaSeconds);
    const auto* FireLanceVM = FindComponentByClass<UAKMFireLanceKineticComponent>();
    const bool bFireLanceThrust = FireLanceVM && FireLanceVM->IsLanceThrustPresenting();
    auto* TacticalSprint = FindComponentByClass<UM4TacticalSprintComponent>();
    if (TacticalSprint)
    {
        // 与枪托砸击共用同一解析口径，避免两处各写一份判定。
        // GripLayer56 模式 2：PKM / 201 冲刺播放基础 clip，握把由动画图层处理（砸击仍用各握把 clip）。
        const EM4SprintGrip Grip = GripLayerMode() >= 2 ? (bDrumInstalled ? EM4SprintGrip::Drum : EM4SprintGrip::Base)
            : ResolveRifleGripProfile();
        const bool bReady = bInventoryWeaponReady && !bPistol;
        const bool bRequest = bIsSprinting && !bWeaponJumpAirborne && !IsWeaponBusy() && !bAimHeld && !bFireHeld
            && !bFireLanceThrust
            && !IsTraversing() && !IsDodging() && !bIsSliding && !IsCastBlockingLeftHandAction()
            && !bGunsmithInspection && HorizontalSpeed() > 50.f;
        if (UsesMW19RifleMotion() && bReady && bRequest && TacticalSprint->PoseProgress() <= UE_SMALL_NUMBER)
        {
            const float TotalMove = FMath::Clamp(MW19WalkWeight + MW19JogWeight, 0.f, 1.f);
            UAnimSequence* PrevLoco = (MW19JogWeight >= MW19WalkWeight && MW19JogLoopAnimation)
                ? MW19JogLoopAnimation.Get() : MW19WalkLoopAnimation.Get();
            const float PrevLen = PrevLoco ? FMath::Max(0.05f, PrevLoco->GetPlayLength()) : 1.f;
            TacticalSprint->PrepareMW19EntryFromLocomotion(PrevLoco, FMath::Fmod(MW19WalkPhase, 1.f) * PrevLen, TotalMove);
        }
        TacticalSprint->Advance(DeltaSeconds, bReady, bRequest, Grip, M4SprintPhase, GroundLocomotionWeight,
            bAimHeld || bFireHeld || IsWeaponBusy() || bFireLanceThrust);
    }
    const bool bAuthoredRifleSprint = TacticalSprint && TacticalSprint->OwnsPose();
    FVector BobTarget = FVector::ZeroVector;
    FVector BobRotationTarget = FVector::ZeroVector;
    if (bPistol || UsesMW19RifleMotion())
    {
        // Authored stride and pistol breathing replace the unrelated legacy bob clock.
    }
    else
    {
        const float Amplitude = ((bUsingM4Infima || bAuthoredRifleSprint) ? .7f * (1.f - (bAuthoredRifleSprint ? TacticalSprint->PoseProgress() : SprintPoseFactor))
            : FMath::Lerp(.7f, 1.15f, SprintPoseFactor)) * GroundLocomotionWeight
            * RifleLocomotionWeight * RifleLocomotionScale;
        const float Side = FMath::Cos(CameraBobPhase);
        const float Step = FMath::Cos(2.f * CameraBobPhase);
        BobTarget = FVector(Side * .010f, -Step * .008f, FMath::Sin(2.f * CameraBobPhase) * .002f) * Amplitude;
        BobRotationTarget = FVector(FMath::Sin(2.f * CameraBobPhase) * .004f, 0.f, Side * .007f) * Amplitude;
        BobTarget.Y += FMath::Sin(WeaponBobTime * .5f) * .0015f * (1.f - GroundLocomotionWeight)
            * RifleLocomotionWeight * RifleLocomotionScale;
    }
    WeaponBobPosition = FMath::Lerp(WeaponBobPosition, BobTarget, 1.0f - FMath::Exp(-14.0f * DeltaSeconds));
    WeaponBobRotation = FMath::Lerp(WeaponBobRotation, BobRotationTarget, 1.0f - FMath::Exp(-14.0f * DeltaSeconds));
    const FVector2D LookRate = (LookInput / FMath::Max(DeltaSeconds, 0.001f) / 60.0f).GetClampedToMaxSize(8.0f);
    WeaponSwayPosition = FMath::Lerp(WeaponSwayPosition, FVector(LookRate.X * 0.0006f, LookRate.Y * 0.0006f, 0.0f), 1.0f - FMath::Exp(-10.0f * DeltaSeconds));
    WeaponSwayRotation = FMath::Lerp(WeaponSwayRotation, FVector(LookRate.Y * 0.002f, LookRate.X * 0.003f, 0.0f), 1.0f - FMath::Exp(-10.0f * DeltaSeconds));

    // Fire clip compensation. A weapon whose fire animation carries no gun
    // motion reads the reference punch here instead, so both present the same
    // recoil. It is added after the spring clamps: it stands in for authored
    // animation motion and must not be flattened by a spring limit.
    const auto RecoilProfile=FPSVisualRecoil::ForWeapon(IsPistolWeapon(),bUseDanWesson715,bUseQBZ191,bUseM4Infima || bUseM16);
    // A negative multiplier flips the whole compensation, which is how the
    // direction of the added motion is checked in game without a rebuild.
    const auto AxialProfile=RifleAxialRecoil::ForWeapon(ActiveInventoryWeaponDefinition);
    const bool bReferenceAxialRecoil=AxialProfile!=RifleAxialRecoil::EProfile::None;
    // The compensated pulse and authored fire clip must start at the actual
    // shot, not at the beginning of the frame in which it happened.
    const float ClipAge=bReferenceAxialRecoil&&ClipRecoilSeconds>=0.f
        ?static_cast<float>(FMath::Max(0.0,GetWorld()->GetTimeSeconds()-LastShotWorldTime)):ClipRecoilSeconds;
    // ASH-12 already carries the full reference motion in its fire sequences.
    // Remove only the duplicate clip layer; keep its heavier spring profile.
    const float ClipGain=(bUseASH12||UsesMW19RifleMotion())?0.f:ClipRecoilScale.GetValueOnGameThread()*BipodRecoil;
    const float ClipWave=FPSVisualRecoil::ClipWave(ClipAge)*ClipGain;
    FVector ClipPosition=RecoilProfile.ClipPosition*ClipWave;
    const FVector ClipRotation=RecoilProfile.ClipRotation*ClipWave;
    FVector ClipADSPosition=RecoilProfile.ClipADSPosition*ClipWave;
    const FVector ClipADSRotation=RecoilProfile.ClipADSRotation*ClipWave;
    if(bReferenceAxialRecoil)
    {
        // Preserve the reference's short rearward punch and forward rebound.
        // QBZ and PKM carry their own pulses; remove those contributions by
        // time rather than subtracting a peak from a different waveform.
        const bool bNativeFireActive=ActiveActionAnimation &&
            (ActiveActionAnimation==FireAnimation || ActiveActionAnimation==AimFireAnimation);
        const FVector2D Axial=RifleAxialRecoil::Compensation(ClipAge,AxialProfile,bNativeFireActive);
        ClipPosition.Z=Axial.X*ClipGain;
        ClipADSPosition.Z=Axial.Y*ClipGain;
    }
    FVector HipOffset(GunKickPosition.X, GunKickPosition.Y * 0.4f, GunKickPosition.Z * AKMSource::HipAxialScale);
    HipOffset += GunJitterPosition * 0.35f;
    HipOffset.X = 0.018f * FMath::Tanh(HipOffset.X / 0.018f);
    HipOffset.Y = 0.008f * FMath::Tanh(HipOffset.Y / 0.008f);
    HipOffset.Z = 0.065f * FMath::Tanh(HipOffset.Z / 0.065f);
    FVector HipAngles(GunKickRotation.X * 0.45f + GunFlip * 0.18f, GunKickRotation.Y, GunKickRotation.Z * 0.6f);
    HipAngles += GunJitterRotation * 0.35f;
    HipAngles.X = 0.045f * FMath::Tanh(HipAngles.X / 0.045f);
    HipAngles.Y = 0.030f * FMath::Tanh(HipAngles.Y / 0.030f);
    HipAngles.Z = 0.025f * FMath::Tanh(HipAngles.Z / 0.025f);

    const float Suppress = 1.0f - WeaponADSFactor;
    const float LegacySprint = (bUsingM4Infima || bPistol || bAuthoredRifleSprint) ? 0.0f : SprintPoseFactor;
    const float SprintSide = FMath::Cos(M4SprintPhase);
    const float SprintStep = FMath::Cos(2.0f * M4SprintPhase);
    const float RifleSprintAlpha = FMath::SmoothStep(0.f, 1.f, SprintPoseFactor);
    const FVector SprintOffset = bPistol ? PistolLocomotionOffset : bUsingM4Infima && !bAuthoredRifleSprint
        ? (M4SprintOffset + FVector(0.25f * SprintStep, M4SprintSwayCM * SprintSide, -0.45f * SprintStep) * GroundLocomotionWeight) * RifleSprintAlpha
            + M4SprintMidpointOffset * (4.f * RifleSprintAlpha * (1.f - RifleSprintAlpha))
        : FVector::ZeroVector;
    const FVector GodotPose = HipOffset + (WeaponBobPosition + WeaponSwayPosition + FVector(0.0f, -0.10f * LegacySprint, 0.0f)) * Suppress * BipodMotion + ClipPosition;
    const FVector UEHipPose(-GodotPose.Z * 100.0f, GodotPose.X * 100.0f, GodotPose.Y * 100.0f);
    const float ScopeWeight=GetScopePresentationAlpha();
    const float ScopeConvergence=FMath::Lerp(1.f,FMath::Clamp(
        FMath::Tan(FMath::DegreesToRadians(EffectiveADSVerticalFOV()*.5f)) /
        FMath::Max(.01f,FMath::Tan(FMath::DegreesToRadians(ADSVerticalFieldOfView*.5f))),.22f,1.f),ScopeWeight);
    // The clip compensation is added at its measured scale, not through the
    // spring conversions: it stands in for authored animation motion, and a
    // matched rearward push is what keeps the sights on the eye line.
    const float RecoilDistance = FMath::Clamp(GunKickPosition.Z * AKMSource::ADSAxialScale + ClipADSPosition.Z, -0.01f, 0.055f);
    FVector2D Lateral(GunKickPosition.X * AKMSource::ADSHorizontalScale + GunJitterPosition.X + ClipADSPosition.X, GunKickPosition.Y + GunJitterPosition.Y + ClipADSPosition.Y);
    Lateral = Lateral.GetClampedToMaxSize(0.012f) * ScopeConvergence;
    const FVector UEADSRecoil(-RecoilDistance * 100.0f, Lateral.X * 18.0f, Lateral.Y * 18.0f);
    FHitResult WallHit;
    const FVector Eye = FirstPersonCamera->GetComponentLocation();
    FCollisionQueryParams WallParams(SCENE_QUERY_STAT(GunplayNearWall), false, this);
    const bool bNearWall = GetWorld()->LineTraceSingleByChannel(WallHit, Eye, Eye + FirstPersonCamera->GetForwardVector() * 80.0f, ECC_Visibility, WallParams);
    const float WallTarget = bNearWall ? (1.0f - FMath::Clamp((WallHit.Distance - 25.0f) / 55.0f, 0.0f, 1.0f))
        * (1.f-(BipodDeployment?BipodDeployment->GetDeploymentBlend():0.f)) : 0.0f;
    NearWallAlpha = FMath::Lerp(NearWallAlpha, WallTarget, 1.0f - FMath::Exp(-12.0f * DeltaSeconds));
    const FVector ADSTarget = bSightCalibrated ? CalibratedADSLocation : ADSViewmodelLocation;
    // Standard magazine and drum share the same camera-space framing.
    const FVector HipLocation = RifleHipFraming.Location(HipViewmodelLocation);
    // Keep each existing action's working space; AKM/A762 previously used their hip anchor.
    const FVector ActionLocation = (bUsingM4Infima||bClothReloadFraming) ? M4ActionViewmodelLocation : HipViewmodelLocation;
    const FVector HipFraming = (bUsingM4Infima||bClothReloadFraming||RifleHipFraming.IsReady())
        ? FMath::Lerp(HipLocation, ActionLocation, M4ActionFramingAlpha)
        : HipLocation;
    FVector TargetLocation = FMath::Lerp(HipFraming + UEHipPose + SprintOffset, ADSTarget + UEADSRecoil, WeaponADSFactor);
    const float RifleMotionWeight = bPistol ? 0.f : RifleLocomotionWeight * Suppress * Suppress * BipodMotion;
    TargetLocation += RifleInertiaOffset * RifleMotionWeight;
    TargetLocation += FVector(-NearWallAlpha * 12.0f, 0.0f, 0.0f);

    FVector ADSKickAngles = GunKickRotation + GunJitterRotation + FVector(GunFlip, 0.0f, 0.0f);
    ADSKickAngles.Y = GunKickRotation.Y * AKMSource::ADSHorizontalScale + GunJitterRotation.Y;
    // The clip compensation rides outside the spring clamp: it stands in for
    // authored animation motion, so it must not be flattened by a spring limit.
    // Unlike the springs it keeps its measured scale (no VisualRecoilScale): the
    // reference aimed clip is nearly rotation free, and scaling it down here
    // would break the sight line it is meant to preserve. ADSRotationScale keeps
    // long iron sight radii (AKM: 38.7 cm) from swinging the post out of the notch.
    ADSKickAngles = ADSKickAngles.GetClampedToMaxSize(0.025f) * VisualRecoilScale * RecoilProfile.ADSRotationScale * ScopeConvergence
        + ClipADSRotation * ScopeConvergence;
    const FVector GodotAngles = HipAngles + (WeaponBobRotation + WeaponSwayRotation + FVector(0.39f * LegacySprint, 0.0f, 0.0f)) * Suppress * BipodMotion + ClipRotation;
    const FRotator BaseRotation = RifleHipFraming.IsReady() ? FQuat::Slerp(
        RifleHipFraming.Rotation(GetViewmodelBaseRotation().Quaternion()),
        GetViewmodelBaseRotation().Quaternion(), M4ActionFramingAlpha).Rotator() : GetViewmodelBaseRotation();
    const FRotator HipRotation(BaseRotation.Pitch + FMath::RadiansToDegrees(GodotAngles.X), BaseRotation.Yaw - FMath::RadiansToDegrees(GodotAngles.Y), BaseRotation.Roll - FMath::RadiansToDegrees(GodotAngles.Z));
    // Premultiply in camera space: adding pitch to a mesh already yawed 90 degrees
    // rotates about the wrong axis and fails to raise the muzzle.
    const FRotator SprintAngles = M4SprintRotation + FRotator(-0.8f * SprintStep, 2.3f * SprintSide, 1.6f * FMath::Sin(M4SprintPhase)) * GroundLocomotionWeight;
    const FQuat SprintRotation = bPistol ? PistolLocomotionRotation.Quaternion() : bUsingM4Infima && !bAuthoredRifleSprint
        ? FQuat::Slerp(FQuat::Identity, SprintAngles.Quaternion(), RifleSprintAlpha)
        : FQuat::Identity;
    const FQuat ADSBase = bSightCalibrated ? CalibratedADSRotation : (IsPistolWeapon() ? BaseRotation : ADSViewmodelRotation).Quaternion();
    const FQuat ADSRotation = FRotator(FMath::RadiansToDegrees(ADSKickAngles.X), -FMath::RadiansToDegrees(ADSKickAngles.Y), -FMath::RadiansToDegrees(ADSKickAngles.Z)).Quaternion() * ADSBase;
    TargetLocation+=FVector(-2.f,0.f,-6.f)*DodgePresentationWeight();
    const FQuat InertiaRotation = FRotator(RifleInertiaAngles.X, RifleInertiaAngles.Y, RifleInertiaAngles.Z).Quaternion();
    FQuat TargetRotation = FQuat::Slerp(FQuat::Identity, InertiaRotation, RifleMotionWeight)
        * FQuat::Slerp(SprintRotation * HipRotation.Quaternion(), ADSRotation, WeaponADSFactor);
    if(bUseASH12 && bPendingEmptyReload && !bGunsmithInspection && bInventoryWeaponReady && IsReloading()
        && ActiveActionAnimation && !HasOffhandPistol() && !IsTraversing() && !IsCastBlockingLeftHandAction()
        && ASH12Eclipse::RoseOn(AKMViewmodel) && ActiveActionAnimation->GetName().EndsWith(TEXT("_reload_empty")))
    {
        RoseLinePresentation::FSample RoseBeat;
        if(RoseLinePresentation::Evaluate(ReloadSourceTime(WeaponStateElapsed),WeaponADSFactor,RoseBeat))
            RoseLinePresentation::ApplyModel(RoseBeat,TargetLocation,TargetRotation);
    }
    ApplyWeaponCrouchPose(TargetLocation, TargetRotation, bPistol);
    const FTransform JumpPose = UsesMW19RifleMotion() ? FTransform::Identity : GetWeaponJumpTransform(bPistol ? EFirstPersonJumpRig::Pistol : EFirstPersonJumpRig::Rifle);
    TargetLocation = JumpPose.TransformPosition(TargetLocation);
    TargetRotation = JumpPose.GetRotation() * TargetRotation;
    if(bPistol&&Spellbook&&Spellbook->IsEquipped())
    {
        // Low carry opens the hip silhouette. ADS uses the native calibrated
        // sight distance; the book reads this frame's final wrist afterward.
        TargetLocation+=FMath::Lerp(SpellbookPistolSupport::HipFraming,
            SpellbookPistolSupport::AimFraming,WeaponADSFactor)*Spellbook->PistolSupportFramingWeight();
    }
    if(bPistol)if(const auto* Shield=UOffhandShieldComponent::Find(this);Shield&&Shield->IsEquipped())
    {
        const float FrameW=Shield->PistolFramingWeight();
        if(FrameW>UE_SMALL_NUMBER)
        {
            const FVector AimFraming(OffhandShieldPistolBrace::AimPullXForDefinition(ActiveInventoryWeaponDefinition),0.f,0.f);
            TargetLocation+=FMath::Lerp(OffhandShieldPistolBrace::PistolHipFraming,AimFraming,WeaponADSFactor)*FrameW;
        }
        FVector ReloadAccentOff;
        FRotator ReloadAccentRot;
        if(Shield->EvaluatePistolReloadAccent(ReloadAccentOff,ReloadAccentRot))
        {
            const FQuat AccentQ=ReloadAccentRot.Quaternion();
            const FVector PistolPivot(21.894f,8.746f,-10.291f);
            TargetLocation=PistolPivot+AccentQ.RotateVector(TargetLocation-PistolPivot)+ReloadAccentOff;
            TargetRotation=(AccentQ*TargetRotation).GetNormalized();
        }
        if(Shield->HasMainHandBashClearance())
            Shield->EvaluatePistolBashClearance(WeaponADSFactor,TargetLocation,TargetRotation);
    }
    if(bPistol&&HasOffhandShield()&&!HasOffhandPistol()&&WeaponADSFactor>UE_SMALL_NUMBER&&WeaponADSFactor<1.f-UE_SMALL_NUMBER)
    {
        const float MidArc=4.f*WeaponADSFactor*(1.f-WeaponADSFactor);
        TargetLocation.Z-=0.35f*MidArc;
        TargetRotation=(FRotator(0.f,0.f,0.6f*MidArc).Quaternion()*TargetRotation).GetNormalized();
    }
    // In the source the eye and rifle are siblings. Here the entire rig is
    // parented to the eye. Cancel only the slap's inherited turn around the
    // optical centre, keeping hands, attachments and receiver rigidly together.
    if (IsReloading() && bPendingEmptyReload && !bGunsmithInspection && GunplayAnimation)
    {
        const FQuat& Counter = GunplayAnimation->EmptySlapViewInverse;
        TargetLocation = Counter.RotateVector(TargetLocation);
        TargetRotation = (Counter * TargetRotation).GetNormalized();
    }
    // AKM 火长矛 V3：混合流体突刺（101 骨 MW19 前刺骨架 + 威龙式低姿侧倾压枪、转向离心倾角、推进器微振与撞停弹性回弹）
    if (!bGunsmithInspection && bInventoryWeaponReady && !HasOffhandPistol() && !IsTraversing() && !IsCastBlockingLeftHandAction()
        && AKMRedRidge::InstalledOn(AKMViewmodel) && FireLanceVM)
    {
        FVector LanceVMLoc = FVector::ZeroVector;
        FQuat LanceVMRot = FQuat::Identity;
        if (FireLanceVM->EvaluateLanceThrustViewmodel(WeaponADSFactor, LanceVMLoc, LanceVMRot, bAimHeld))
        {
            const FVector Pivot(19.0f, 3.5f, -11.5f);
            TargetLocation = Pivot + LanceVMRot.RotateVector(TargetLocation - Pivot) + LanceVMLoc;
            TargetRotation = (LanceVMRot * TargetRotation).GetNormalized();
        }
    }
    AKMViewmodel->SetRelativeLocation(TargetLocation);
    AKMViewmodel->SetRelativeRotation(TargetRotation);
    // The gunsmith side view uses the actual equipped assembly and its attachments.
    if(bGunsmithInspection)
    {
        AKMViewmodel->SetRelativeLocation(FVector(42.f,-2.f,6.f));
        AKMViewmodel->SetRelativeRotation(FRotator(0.f,20.f,0.f));
    }
}

double AFPSGAMECharacter::EffectiveFireInterval() const
{
    const double Base = FMath::Max(0.001, static_cast<double>(FireInterval));
    const double Interval = Base * ColdSteelCombat::TurboIntervalMultiplier(TurboRampParams, TurboRampSeconds);
    if(IsHK416Weapon() && UHK416HeavyHydraulicComponent::IsHeavyPierceActiveFor(this))
        return HK416HeavyHydraulic::HeavyPierceFireInterval;
    if(bUseQBZ191)
    {
        const auto* Heat=FindComponentByClass<UQBZ191HeatComponent>();
        const auto* Vents=FindComponentByClass<UQBZ191VentComponent>();
        return Interval*(Heat?Heat->IntervalScale(ActiveInventoryWeapon):1.)*(Vents?Vents->IntervalScale(ActiveInventoryWeapon):1.);
    }
    return IsTubeShotgunWeapon()?FMath::Max(TubeShotgunAssets::MinimumInterval(ActiveInventoryWeaponDefinition),Interval):Interval;
}

void AFPSGAMECharacter::UpdateTurboRamp(float DeltaSeconds)
{
    // 与原版能量轻机枪同口径：只有真正在持续开火时才累积，停火立即回落到初始射速。
    const bool bSustained = TurboRampParams.Enabled && bFireHeld && bInventoryWeaponReady
        && !IsWeaponBusy() && !bIsSprinting && MagazineAmmo > 0
        && GetWorld()->GetTimeSeconds() + 1.e-6 >= SprintFireUnlockTime;
    if (!bSustained) { TurboRampSeconds = 0.0; return; }
    TurboRampSeconds = FMath::Min(TurboRampParams.Seconds, TurboRampSeconds + DeltaSeconds);
}

void AFPSGAMECharacter::ServiceHeldFire()
{
    if(IsDualWieldingPistols())return;
    if (!bFireHeld || (UsesSingleShotTrigger() && !bPistolShotPending)) return;
    const double Now = GetWorld()->GetTimeSeconds();
    if (IsWeaponBusy() || bIsSprinting || (bUseM16 && IsCastBlockingLeftHandAction()))
    {
        if (bUseM16) FireReleased();
        NextAllowedShotTime = FMath::Max(NextAllowedShotTime, Now);
        return;
    }
    NextAllowedShotTime = FMath::Max(NextAllowedShotTime, SprintFireUnlockTime);
    if (Now < SprintFireUnlockTime) return;
    if (bUseQBZ191)
        if (const auto* LockHeat = FindComponentByClass<UQBZ191HeatComponent>(); LockHeat && LockHeat->IsFiringBlocked(ActiveInventoryWeapon))
            return;

    // At 500 RPM, the world's default 0.4 s maximum delta has at most four due
    // shots. Process every eligible event, keeping the fractional cadence phase.
    for (int32 I = 0; I < MaxFireCatchUpShots && bFireHeld && Now + 1.e-6 >= NextAllowedShotTime; ++I)
    {
        const double PreviousDeadline = NextAllowedShotTime;
        FireShot();
        if (UsesSingleShotTrigger()) break;
        if (IsWeaponBusy() || bIsSprinting || !bFireHeld
            || NextAllowedShotTime <= PreviousDeadline) break;
    }
    if (bFireHeld && !IsWeaponBusy() && !bIsSprinting && Now + 1.e-6 >= NextAllowedShotTime)
    {
        // A custom world limit may allow a much longer hitch. Discard excess
        // beyond the bounded batch, preserving cadence without future debt.
        const double Interval = EffectiveFireInterval();
        const double Remainder = FMath::Fmod(FMath::Max(0.0, Now - NextAllowedShotTime), Interval);
        NextAllowedShotTime = Now + Interval - Remainder;
    }
}

void AFPSGAMECharacter::FireShot()
{
    if (bAttachmentLocksSemiAuto && !bPistolShotPending) return;
    if(IsDualWieldingPistols())return;
    if(BipodDeployment && BipodDeployment->BlocksFire())return;
    if (!bInventoryWeaponReady) return;
    if(GetNetMode()==NM_Client)
    {
        const auto* AmmoPS=GetPlayerState<AColdSteelPlayerState>();
        if(!AmmoPS || (AmmoPS->UsesMagazineAuthority(ActiveInventoryWeapon) &&
           (!AmmoPS->IsPistolServerReady(ActiveInventoryWeapon)||AmmoPS->IsPistolReloadPending(ActiveInventoryWeapon))))return;
    }
    auto* Super90PS=IsTubeShotgunWeapon()?GetPlayerState<AColdSteelPlayerState>():nullptr;
    const bool PredictSuper90=IsTubeShotgunWeapon()&&GetNetMode()==NM_Client;
    if(PredictSuper90&&(!Super90PS||!Super90PS->IsSuper90ServerReady(ActiveInventoryWeapon)||Super90PS->IsSuper90ReloadPending()))return;
    if (bUseM16 && BurstShotsRemaining <= 0) return;
    const float WeaponAudioGain = UsesMW19AKMMotion() ? 2.0f : (UsesMW19RifleMotion() ? 1.15f : (bUseQBZ191 || IsRSH12Weapon() ? 1.0f : 2.0f));
    const double Now = GetWorld()->GetTimeSeconds();
    if (IsWeaponBusy() || bIsSprinting || Now < SprintFireUnlockTime || Now + 1.e-6 < NextAllowedShotTime) return;
    if(NeedsReloadCycle()){ReloadPressed();return;}
    if (MagazineAmmo <= 0)
    {
        if (IsShieldThrowBlockingLeftHand())
        {
            FireReleased();
            PlaySound2D(DryClickSound, 0.501187f * WeaponAudioGain);
            if (IsLocallyControlled())
                if (auto* M = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
                    M->PostNotice(TEXT("盾牌未归手"), TEXT("飞盾归手前暂不可换弹"));
            return;
        }
        if (HasInfiniteReserveAmmo() || ReserveAmmo > 0) ReloadPressed();
        else { FireReleased(); PlaySound2D(DryClickSound, 0.501187f * WeaponAudioGain); }
        return;
    }
    // 汇聚（附魔）：一次射击打空弹匣，本发按消耗发数聚合结算；未附魔固定消耗 1 发。
    auto* Solar=bUseASH12?FindComponentByClass<UASH12EclipseComponent>():nullptr;
    const bool bEclipseBlast=Solar && Solar->Explosive();
    const int32 ConvergenceRounds = !bEclipseBlast && ConvergenceParams.Enabled ? MagazineAmmo : 1;
    const float ConvergenceScale = static_cast<float>(ColdSteelCombat::ConvergenceShotScale(ConvergenceParams, ConvergenceRounds));
    if(auto* Hunter=FindComponentByClass<UHK416SilentHunterPulseComponent>()) Hunter->NotifyOffensiveAction();
    auto* Hydraulic=IsHK416Weapon()&&bHK416HeavyHydraulicInstalled?FindComponentByClass<UHK416HeavyHydraulicComponent>():nullptr;
    const bool HeavyShot=Hydraulic&&Hydraulic->IsHeavyPierceActive();
    auto* Heat=bUseQBZ191?FindComponentByClass<UQBZ191HeatComponent>():nullptr;
    bool bSpiralOverlimit=false;
    const uint8 SpiralPoints=Heat?Heat->Commit(ActiveInventoryWeapon,uint32(ShotsFired)+1u,&bSpiralOverlimit):0;
    auto* FireLanceComp=AKMRedRidge::InstalledOn(AKMViewmodel)?FindComponentByClass<UAKMFireLanceKineticComponent>():nullptr;
    if(FireLanceComp)FireLanceComp->CommitShot(ActiveInventoryWeapon,uint32(ShotsFired)+1u);
    MagazineAmmo -= ConvergenceRounds;
    LastShotConvergenceRounds = ConvergenceRounds; // 命中上报复核包络用（见 AColdSteelPlayerState::ForwardHit）
    if(ConvergenceParams.Enabled&&ConvergenceDiag.GetValueOnGameThread()!=0)
        UE_LOG(LogTemp,Display,TEXT("CONVERGENCE_SHOT rounds=%d scale=%.3f damage=%.1f mag_left=%d"),
            ConvergenceRounds,ConvergenceScale,DamagePerShot*ConvergenceScale,MagazineAmmo);
    if(MagazineAmmo==0 && IsCastBlockingLeftHandAction())bReloadAfterCasting=true;
    if (UsesSingleShotTrigger()) bPistolShotPending = false;
    ++ShotsFired;
    const bool bSuppressedNoise = IsMuzzleSuppressed();
    const bool bSilentLethalShot=SniperSuppressorAssets::Supports(ActiveInventoryWeaponDefinition)&&MuzzleVariant==SniperSuppressorAssets::Part;
    // As with bows, keep audible presentation but let surviving victims raise the group alarm.
    if(!PredictSuper90&&!bSilentLethalShot)UAISense_Hearing::ReportNoiseEvent(this,GetActorLocation(),1.f,this,bSuppressedNoise?1000.f:3600.f,
        bSuppressedNoise?TEXT("GunshotSuppressed"):TEXT("Gunshot"));
    LastShotWorldTime = Now; // Actual execution time, not a backdated cadence deadline.
    if (TriggerFirstShotWorldTime < 0.0) TriggerFirstShotWorldTime = Now;
    // Remote body recoil uses this stamp; gun audio/flash/casing use the per-hand event below.
    if(!HasAuthority()&&!PredictSuper90)
        if(auto* PS=GetPlayerState<AColdSteelPlayerState>())
        {
            if(PS->UsesMagazineAuthority(ActiveInventoryWeapon))
                PS->RequestGenericShot(this,ActiveInventoryWeapon,uint32(ShotsFired),ConvergenceRounds);
            else PS->ServerReportShotStamp();
        }
    if(Hydraulic)
    {
        if(HasAuthority())Hydraulic->NotifyShotAuthority();
        Hydraulic->NotifyShotVisual(HeavyShot);
    }
    const double ShotInterval = EffectiveFireInterval();
    NextAllowedShotTime += ShotInterval;
    // Super90's minimum is an actual inter-shot gap, including after a hitch.
    if(IsSuper90Weapon() || bAttachmentLocksSemiAuto)NextAllowedShotTime=FMath::Max(NextAllowedShotTime,Now+ShotInterval);
    if (bUseM16 && (--BurstShotsRemaining == 0 || MagazineAmmo == 0))
    {
        BurstShotsRemaining=0;
        bFireHeld=false;
        NextAllowedShotTime=FMath::Max(NextAllowedShotTime,Now+BurstRecoverySeconds);
    }
    // Snapshot visible aim before restarting the mechanical action or adding recoil.
    const FVector TraceStart = FirstPersonCamera->GetComponentLocation();
    FVector TraceDirection = ComputeShotDirection();
    const FTransform ShotMuzzle=GetEffectiveMuzzleTransform();
    const bool bSpiralMoltenShot = bUseQBZ191 && bSpiralOverlimit;
    const EWeaponTracerStyle BeamStyle=HeavyShot?EWeaponTracerStyle::EMRail:(bSpiralMoltenShot?EWeaponTracerStyle::RedRidge:WeaponTracerStyle::FromMesh(FName(*ActiveInventoryWeaponDefinition),AKMViewmodel));
    const bool bRedRidgeShot=!bSpiralMoltenShot && BeamStyle==EWeaponTracerStyle::RedRidge;
    const bool bBeamShot=WeaponTracerStyle::IsBeam(BeamStyle);
    if (BeamStyle==EWeaponTracerStyle::Amethyst)
        if (auto* Am = FindComponentByClass<UA762AmethystComponent>()) Am->NotifyShot();
    const FTransform ShotVisualMuzzle=(bRedRidgeShot||bSpiralMoltenShot||HeavyShot)?GetEffectiveMuzzleTransform(true):ShotMuzzle;
    const FVector Muzzle=ShotMuzzle.GetLocation()+ShotMuzzle.GetRotation().GetAxisX()*2.f; // 2 cm clearance beyond the visible exit, before animation.
    FRandomStream Super90Random;
    const bool PreciseSuper90Aim=bIsAiming||WeaponADSFactor>.98f;
    if(PredictSuper90)
    {
        const FVector Aim=PreciseSuper90Aim?TraceDirection:FirstPersonCamera->GetForwardVector();
        const uint32 Sequence=Super90PS->RequestSuper90Shot(ActiveInventoryWeapon,TraceStart,Muzzle,Aim,PreciseSuper90Aim,ConvergenceRounds);
        if(IsM870Weapon())M870ShotSequence=Sequence;
        Super90Random.Initialize(Super90Spread::Seed(Sequence));
        const FRotationMatrix Basis(Aim.Rotation());
        const float Spread=PreciseSuper90Aim?0.f:GetHipSpread();
        const float X=Super90Random.FRandRange(-Spread,Spread),Y=Super90Random.FRandRange(-Spread,Spread);
        TraceDirection=(Aim+Basis.GetUnitAxis(EAxis::Y)*X+Basis.GetUnitAxis(EAxis::Z)*Y).GetSafeNormal();
    }
    UAnimSequence* Animation = bIsAiming ? AimFireAnimation : FireAnimation;
    if (bUseM1911 && MagazineAmmo == 0)
        Animation = bIsAiming ? PistolAimFireLastAnimation : PistolFireLastAnimation;
    if(IsTubeShotgunWeapon()&&MagazineAmmo==0)Animation=PistolFireLastAnimation;
    if(UsesMW19RifleMotion()&&MagazineAmmo==0&&MW19FireLastAnimation)Animation=MW19FireLastAnimation;
    // PKM advances one belt pitch per shot. Complete the authored cycle before
    // the next shot even when the effective fire interval is shortened.
    float ShotAnimationRate = 1.0f;
    if (Animation && ActiveInventoryWeaponDefinition == PKMLowpolyWeaponAssets::Definition)
        ShotAnimationRate = FMath::Max(1.0f, Animation->GetPlayLength() / FMath::Max(0.01f, static_cast<float>(ShotInterval)));
    if(Animation && IsRSH12Weapon())
        ShotAnimationRate=Animation->GetPlayLength()/FMath::Max(.01f,float(ShotInterval));
    if(Animation && IsTubeShotgunWeapon())
    {
        // Fit recoil/bolt cycling to the new 60 ms cadence. The last-round
        // source appends an inspection, which is not part of a shot cycle.
        const float ShotLength=!IsM870Weapon()&&Animation==PistolFireLastAnimation
            ?FMath::Min(Animation->GetPlayLength(),22.f/60.f):Animation->GetPlayLength();
        ShotAnimationRate=FMath::Max(1.f,ShotLength/FMath::Max(.01f,float(ShotInterval)));
    }
    PlayWeaponAnimation(Animation, false, ShotAnimationRate);
    if(IsM870Weapon()){M870PumpCueMask=0;M870PendingCasingWeapons.Remove(ActiveInventoryWeapon);}
    if(IsRSH12Weapon())
    {
        // The double-action trigger cycle fits the effective cadence; no thumb latch.
        NextAllowedShotTime=Now+FMath::Max(ShotInterval,double(ActionDuration));
        NextMechanicalCue=0;
    }
    GetWorldTimerManager().ClearTimer(WeaponPoseTimerHandle);
    USoundBase* ShotSound=IsMuzzleSuppressed()&&SuppressedFireSound?SuppressedFireSound.Get():FireSound.Get();
    const auto& RifleVariants = IsMuzzleSuppressed() ? RifleSuppressedVariants : RifleFireVariants;
    float ShotPitch=1.f;
    // PKM raises bUsingM4Infima too, but it must not inherit the M4's
    // stop-and-restart voice: a 650 RPM machine gun needs its previous one-shot
    // to keep ringing under the next one. Only the M4 keeps that dedicated
    // component (the muzzle-migration audit reads it by name).
    const bool bUsesDedicatedM4Voice = bUsingM4Infima
        && ActiveInventoryWeaponDefinition != PKMLowpolyWeaponAssets::Definition;
    if (!RifleVariants.IsEmpty())
    {
        const bool bMW19LastUnSuppressed = UsesMW19RifleMotion() && !IsMuzzleSuppressed() && MagazineAmmo == 0 && !MW19FireLastVariants.IsEmpty();
        const auto& ActiveVariants = bMW19LastUnSuppressed ? MW19FireLastVariants : RifleVariants;
        int32 Variant = FMath::RandRange(0, ActiveVariants.Num() - 1);
        if (ActiveVariants.Num() > 1 && Variant == LastRifleFireVariant)
            Variant = (Variant + FMath::RandRange(1, ActiveVariants.Num() - 1)) % ActiveVariants.Num();
        LastRifleFireVariant = Variant;
        // Overlapping short recording tails survive the next shot; concurrency bounds burst buildup.
        ShotSound=ActiveVariants[Variant];
        ShotPitch=(bUseQBZ191 || UsesMW19RifleMotion())?FMath::FRandRange(.992f,1.008f):1.f;
        UGameplayStatics::PlaySound2D(this, ShotSound, AKMSource::FireVolume * WeaponAudioGain,
            ShotPitch, 0.0f, RifleFireConcurrency, this);
        // Each MW19 Fire / FireSup / FireLast asset is mastered as a single cohesive stereo one-shot;
        // do NOT layer extra dry-fire / last-mech voices on top (prevents multi-track audio mashup).
    }
    else if (bUsesDedicatedM4Voice && M4FireVoice && ShotSound)
    {
        // Match Godot's single AudioStreamPlayer: restart each shot at original pitch.
        M4FireVoice->Stop();
        M4FireVoice->SetSound(ShotSound);
        M4FireVoice->SetVolumeMultiplier(AKMSource::FireVolume * (IsPistolWeapon() ? 1.5f : 1.0f) * WeaponAudioGain);
        M4FireVoice->SetPitchMultiplier(1.0f);
        M4FireVoice->Play();
    }
    else PlayFireVoice(ShotSound, AKMSource::FireVolume * (IsPistolWeapon() ? 1.5f : 1.0f) * WeaponAudioGain);
    FVector RedRidgeEnd=FVector::ZeroVector;
    const FVector* BeamEnd=bBeamShot?&RedRidgeEnd:nullptr;

    // 汇聚把整匣伤害聚合到这一发；伤害类型仍由 Shot.DamagePanel 的比例决定，不因缩放改变。
    const auto* ShotProfile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto* ShotItem=ShotProfile?ShotProfile->FindItem(ActiveInventoryWeapon):nullptr;
    const int32 NativePelletCount=IsTubeShotgunWeapon()?Super90WeaponAssets::PelletCount:1;
    const int32 PelletCount=ShotItem?ShotProfile->AmmoProjectileCount(*ShotItem,NativePelletCount):NativePelletCount;
    const float PelletCone=Super90Spread::ConeRadians(PelletCount,PreciseSuper90Aim,GetShotgunPelletSpreadMultiplier());
    const bool Duckbill=PelletCount>1&&HasShotgunDuckbill();
    // 暴击每发只掷一次（2026-10-19）：霰弹多弹丸、穿透多目标共用同一个样本，
    // 面板暴击率就是这一发的真实概率；没有预掷的路径（近战/快捷进战）仍按接触点同各掷。
    ShotCriticalRoll=FMath::FRand();
    auto Training=ColdSteelSkills::Snapshot(this,ShotItem,true);
    Training.bHK416HeavyPierce=HeavyShot;
    Training.QBZ191Heat=SpiralPoints;
    Training.bQBZ191Overlimit=bSpiralOverlimit;
    Training.AKMFireLanceTier=0;
    Training.bAKMFireLanceCrit=false;
    const float ShotDamage=(bHK416SilentHunterInstalled && ShotItem && Training.DamagePanel.Total()>0. ?
        float(Training.DamagePanel.Total())*ShotProfile->AmmoDamageMultiplier(*ShotItem) : DamagePerShot)*ConvergenceScale/PelletCount;
    Training.CriticalRoll=ShotCriticalRoll;
    if(HasAuthority() && Solar && Solar->Selected())Solar->Launch(uint32(ShotsFired),Training,DamagePerShot);
    Training.FireSequence=uint32(ShotsFired);
    Training.FiredRounds=ConvergenceRounds;
    const int32 ExtraPierce=HeavyShot?HK416HeavyHydraulic::HeavyPiercePenetrationTargets:UQBZ191HeatComponent::ExtraTargets(SpiralPoints);
    const auto Effects=ColdSteelCombat::Snapshot(this);
    if(Training.bRoseLine)Training.RoseLinePoisonStacks=Effects.Poison;
    TArray<FVector_NetQuantizeNormal> ShotDirections;
    for(int32 Pellet=0;Pellet<PelletCount;++Pellet)
    {
    const FVector PelletDirection=Duckbill?
        Super90Spread::HorizontalFan(TraceDirection,PelletCone,Pellet,PelletCount,PredictSuper90?Super90Random.FRand():FMath::FRand()):
        PelletCount>1?(PredictSuper90?Super90Random.VRandCone(TraceDirection,PelletCone):FMath::VRandCone(TraceDirection,PelletCone)):TraceDirection;
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(AKMFire), true, this);
    Params.bReturnPhysicalMaterial = true;
    Params.bReturnFaceIndex = true; // Reuse the hit triangle for cosmetic surface selection; no extra trace.
    FHitResult AimHit;
    const bool bAimHit = GetWorld()->LineTraceSingleByChannel(AimHit, TraceStart, TraceStart + PelletDirection * TraceDistance, ECC_Visibility, Params);
    const FVector AimTarget = bAimHit ? AimHit.ImpactPoint : TraceStart + PelletDirection * TraceDistance;
    // A muzzle beyond a wall must not damage targets through it, even if the camera can see them.
    bool bHit = DNWard::Trace(GetWorld(),this,Hit, TraceStart, Muzzle, ECC_Visibility, Params);
    bLastShotMuzzleBlocked = bHit;
    if (!bHit)
    {
        if(ProjectileSpeedCM>0)
        {
            const FVector Flight=(AimTarget-Muzzle).GetSafeNormal();
            if(IsTubeShotgunWeapon())ShotDirections.Add(Flight);
            Ballistics->Launch(Muzzle,Flight,ProjectileSpeedCM,TraceDistance,ShotDamage,WeaponFX,CriticalHitSound,EffectiveWeaponRangeCM,ShotItem,ConvergenceParams.Enabled,PredictSuper90,uint32(ShotsFired),ConvergenceRounds,ExtraPierce,1.f,!bBeamShot,&Training,&Effects);
        }
        else
        {
            bHit=DNWard::Trace(GetWorld(),this,Hit,Muzzle,AimTarget+PelletDirection*2.f,ECC_Visibility,Params);
            const FVector HitEnd=bHit?Hit.ImpactPoint:AimTarget;
            if(auto* RiverFX=GetWorld()?GetWorld()->GetSubsystem<URiverPilotFXSubsystem>():nullptr)
                RiverFX->TryBulletCrossing(Muzzle,HitEnd,35000.f);
            if(!bBeamShot)WeaponFX->OnTracerSegment(Muzzle,HitEnd,ConvergenceParams.Enabled);
        }
    }
    if(Pellet==0)
    {
        if(bBeamShot)
        {
            RedRidgeEnd=bHit?Hit.ImpactPoint:AimTarget;
            FHitResult Cover;
            if(!bHit && ProjectileSpeedCM>0 && GetWorld()->LineTraceSingleByChannel(Cover,Muzzle,AimTarget,ECC_Visibility,Params))
                RedRidgeEnd=Cover.ImpactPoint;
        }
        if(auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>())
            Body->ReportGunShot(0,ShotSound,AKMSource::FireVolume*(RifleVariants.IsEmpty()&&IsPistolWeapon()?1.5f:1.f)*WeaponAudioGain,ShotPitch,bIsAiming,BeamEnd);
    }
    if (bHit && Hit.GetActor()&&!PredictSuper90)
    {
        const float HitDamage=ShotDamage*WeaponDamageFalloff::Multiplier(FVector::Distance(Muzzle,Hit.ImpactPoint),EffectiveWeaponRangeCM);
        FWeaponDamageResult DamageResult;
        // Obstructed muzzles and instant rounds do not visit the flight component.
        // Use this exact segment for the plate normal, not the camera aim ray.
        const FVector ImpactDir=(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(UE_SMALL_NUMBER,PelletDirection);
        if(DNWard::Stop(Hit,this,HitDamage,ImpactDir,Training))continue;
        if(ShadowPlate::Intercept(Hit,this,ImpactDir,HitDamage,ShadowPlate::EKind::Bullet,ProjectileSpeedCM))continue;
        const float Applied=ColdSteelSkills::ApplyHit(this,Hit,HitDamage,PelletDirection,Training,&DamageResult);
        DNWard::Landed(Hit,this,Applied,Training);
        if(!HasAuthority()&&ShadowPlate::PredictStop(Hit))continue;
        NotifyConfirmedWeaponHit(Hit.GetActor(),Applied,&DamageResult,true);
        ColdSteelCombat::OnHit(Hit,this,Effects.Poison);
        if(!bLastShotMuzzleBlocked&&ProjectileSpeedCM<=0){
            FHitResult NextHit=Hit;int32 Remaining=Effects.Piercing+ExtraPierce;
            while(Remaining-->0&&Cast<APawn>(NextHit.GetActor())){
                Params.AddIgnoredActor(NextHit.GetActor());
                if(!DNWard::Trace(GetWorld(),this,NextHit,Muzzle,TraceStart+PelletDirection*TraceDistance,ECC_Visibility,Params))break;
                const float NextDamage=ShotDamage*WeaponDamageFalloff::Multiplier(FVector::Distance(Muzzle,NextHit.ImpactPoint),EffectiveWeaponRangeCM);
                if(NextHit.GetActor())
                {
                    FWeaponDamageResult NextResult;
                    if(DNWard::Stop(NextHit,this,NextDamage,PelletDirection,Training))break;
                    if(ShadowPlate::Intercept(NextHit,this,PelletDirection,NextDamage,ShadowPlate::EKind::Bullet,ProjectileSpeedCM))break;
                    const float NextApplied=ColdSteelSkills::ApplyHit(this,NextHit,NextDamage,PelletDirection,Training,&NextResult);
                    DNWard::Landed(NextHit,this,NextApplied,Training);
                    if(!HasAuthority()&&ShadowPlate::PredictStop(NextHit))break;
                    NotifyConfirmedWeaponHit(NextHit.GetActor(),NextApplied,&NextResult,true);
                }
                ColdSteelCombat::OnHit(NextHit,this,Effects.Poison);WeaponFX->OnImpact(NextHit);
            }
        }
        if (ColdSteelSkills::IsCriticalHit(Hit))
            PlaySound2D(CriticalHitSound, AKMSource::ActionVolume);
    }
    if(bHit && !Hit.GetActor() && Solar && !PredictSuper90)
    {
        Training.FiredRounds=ConvergenceRounds;
        if(HasAuthority())Solar->Contact(Training.FireSequence,Training.ItemInstance,Hit,false);
        else AColdSteelPlayerState::ForwardHit(this,Hit,ShotDamage,PelletDirection,Training);
    }
    if (bHit) WeaponFX->OnImpact(Hit);
    }
    if(Super90PS&&HasAuthority()&&GetNetMode()!=NM_Standalone)
        Super90PS->MulticastSuper90Shot(this,Muzzle,ShotDirections,ProjectileSpeedCM,TraceDistance,PreciseSuper90Aim,bSuppressedNoise,ActiveInventoryWeapon,GetWorld()->GetTimeSeconds(),M870PumpPlayRate());
    if(HeavyShot && Hydraulic && !RedRidgeEnd.IsNearlyZero())
        Hydraulic->SpawnHeavyPierceBeam(ShotVisualMuzzle.GetLocation(),RedRidgeEnd,0.f,true);
    WeaponFX->OnShotAtMuzzle(bIsAiming,ShotVisualMuzzle,0.f,0.f,BeamEnd,BeamStyle);
    ApplyShotFeedback();
    // 连点扩散按武器系数缩放（1 = 参考枪），上限同步缩放：耐用型武器连打不劣化。
    if(!bIsAiming){const float Growth=WeaponHandling.SpreadGrowthScale;CurrentSpread = FMath::Min(0.018f*Growth, CurrentSpread + 0.003f*Growth);}
}

void AFPSGAMECharacter::ApplyShotFeedback()
{
    const float BipodRecoil=BipodDeployment?BipodDeployment->RecoilMultiplier():1.f;
    const auto BuffHandling=ColdSteelCombat::ComposureHandling(this,WeaponHandling);
    const FWeaponHandling FeedbackHandling=BipodDeployment?BipodDeployment->ApplyStability(BuffHandling):BuffHandling;
    const float ComposureRecoil=ColdSteelCombat::ComposureRecoilMultiplier(this)
        * UQBZ191HeatComponent::RecoilMultiplierFor(this);
    const float EffectiveBallisticRecoilScale=BallisticRecoilScale*ComposureRecoil;
    const double VisualNow=GetWorld()->GetTimeSeconds();
    AdvanceVisualWeaponRecoil(VisualNow);
    const double BurstReset=FMath::Clamp(static_cast<double>(FireInterval)*2.5,.25,.45);
    VisualBurstIndex=VisualNow-LastVisualShotAt>BurstReset?0:FMath::Min(VisualBurstIndex+1,8);
    LastVisualShotAt=VisualNow;
    ClipRecoilSeconds=0.f;
    VisualRecoverAt=VisualNow+FMath::Clamp(static_cast<double>(FireInterval)*.8,.065,.12);
    const auto VisualProfile=FPSVisualRecoil::ForWeapon(IsPistolWeapon(),bUseDanWesson715,bUseQBZ191,bUseM4Infima || bUseM16);
    const float CameraShake=FMath::Max(0.f,CameraShakeScale.GetValueOnGameThread())*(IsRSH12Weapon()?1.12f:1.f);
    // A defined first pulse followed by smaller settled pulses, rather than
    // increasing random tumbling as the automatic burst continues.
    const float BurstGain=VisualBurstIndex==0?1.12f:FMath::Lerp(1.f,.86f,VisualBurstIndex/8.f);
    const int32 PatternCount = FWeaponHandling::PatternCount;
    const FVector2D Pattern = FWeaponHandling::Pattern(RecoilPatternIndex);
    if(RecoilPatternIndex==0)ADSHorizontalRecoilIndex=0;
    const float HorizontalDegrees=bIsAiming?FeedbackHandling.ADSHorizontalDegrees(ADSHorizontalRecoilIndex)
        :FMath::RadiansToDegrees(Pattern.Y)*EffectiveBallisticRecoilScale;
    if (Controller)
    {
        FRotator Aim = Controller->GetControlRotation();
        Aim.Pitch = FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + FMath::RadiansToDegrees(Pattern.X) * EffectiveBallisticRecoilScale * BipodRecoil, -85.0f, 85.0f);
        Aim.Yaw += HorizontalDegrees * BipodRecoil;
        Controller->SetControlRotation(Aim);
    }
    RecoilPatternIndex = FMath::Min(RecoilPatternIndex + 1, PatternCount - 1);
    if(bIsAiming)ADSHorizontalRecoilIndex=(ADSHorizontalRecoilIndex+1)%FWeaponHandling::PatternCount;
    TimeSinceLastShot = 0.0f;
    PatternRecoveryAccumulator = 0.0f;
    const float Horizontal = FMath::Clamp(Pattern.Y / 0.003f + FMath::FRandRange(-0.35f, 0.35f), -1.0f, 1.0f);
    // 只有"扩散/移动/滞空带来的额外部分"受武器系数缩放，静止的基础项固定 1.0。
    const float RecoilLoadExtra = FMath::Clamp((CurrentSpread + MoveSpread + AirSpread) / 0.024f, 0.0f, 2.0f) * 0.7f;
    const float RecoilLoad = (1.0f + RecoilLoadExtra * FeedbackHandling.RecoilLoadScale) * BipodRecoil;
    GunKickPositionVelocity += FVector(-Horizontal * 0.24f, FMath::FRandRange(0.04f, 0.10f), FMath::FRandRange(0.55f, 0.85f)) * VisualProfile.Position * AKMSource::ViewmodelGain * RecoilLoad * FeedbackHandling.RecoilScale * BurstGain;
    GunKickRotationVelocity += FVector(FMath::FRandRange(0.55f, 1.0f), Horizontal * 0.50f, FMath::FRandRange(-0.7f, 0.7f)) * VisualProfile.Rotation * AKMSource::ViewmodelGain * RecoilLoad * FeedbackHandling.RecoilScale * BurstGain;
    // Godot's ADS convergence is applied once to the common gun/camera pulse.
    // Aim progress already eases continuously through both ADS transitions.
    const float JitterScale = RecoilLoad * FeedbackHandling.ShakeScale
        * FMath::Lerp(1.f, FWeaponHandling::ADSJitterMultiplier, WeaponADSFactor);
    const FVector PositionImpulse = FVector(FMath::FRandRange(-0.7f, 0.7f), FMath::FRandRange(-0.7f, 0.7f), FMath::FRandRange(-0.7f, 0.7f)) * JitterScale;
    const FVector RotationImpulse = FVector(FMath::FRandRange(-2.2f, 2.2f), FMath::FRandRange(-2.2f, 2.2f), FMath::FRandRange(-2.2f, 2.2f)) * JitterScale;
    GunJitterPositionVelocity += PositionImpulse * VisualProfile.Jitter;
    GunJitterRotationVelocity += RotationImpulse * VisualProfile.Jitter;
    GunFlipVelocity += 1.5f * RecoilLoad * FeedbackHandling.RecoilScale * VisualProfile.Flip * BurstGain;
    CameraJitterPositionVelocity += PositionImpulse * 0.11f * AKMSource::FeedbackScale * CameraShake;
    CameraJitterRotationVelocity += RotationImpulse * 0.34f * AKMSource::FeedbackScale * CameraShake;
    const float ImpulseScale = FMath::Lerp(13.0f, 19.0f, WeaponADSFactor) * VisualRecoilScale * FeedbackHandling.ShakeScale * CameraShake * BipodRecoil * ComposureRecoil;
    CameraKickPitchVelocity += (Pattern.X + FMath::FRandRange(-0.0012f, 0.0012f)) * ImpulseScale * AKMSource::FeedbackScale;
    CameraKickYawVelocity += (Pattern.Y + FMath::FRandRange(-0.0008f, 0.0008f)) * ImpulseScale * AKMSource::FeedbackScale;
    FOVPunch = (IsRSH12Weapon()?FMath::Lerp(.75f,.32f,WeaponADSFactor):FMath::Lerp(1.2f, 0.4f, WeaponADSFactor)) * CameraShake * BipodRecoil * ComposureRecoil;
    // Trauma is squared when rendered: sqrt keeps a single-shot amplitude linear,
    // and the gain below is what makes a burst build up before the crosshair.
    FireTrauma = FMath::Min(1.0f, FireTrauma + 0.11f * RecoilLoad * FMath::Sqrt(FeedbackHandling.ShakeScale));
}

// Dual wield fires two independent triggers into one camera. The per-hand
// control-rotation pattern already lives in UPistolDualWieldComponent, so this
// adds the layers the single-weapon path receives from ApplyShotFeedback(): one
// viewmodel spring set per hand plus the shared camera kick, jitter, trauma and
// FOV punch. Presentation only - ballistics, cadence and damage are untouched.
void AFPSGAMECharacter::ApplyDualWieldShotFeedback(int32 HandIndex, bool bRevolver, const FWeaponHandling& Handling,
    int32 ShotIndex, float Interval, float RecoilLoad)
{
    const float ComposureRecoil=ColdSteelCombat::ComposureRecoilMultiplier(this);
    auto& R=DualRecoil[FMath::Clamp(HandIndex,0,1)];
    const double Now=GetWorld()->GetTimeSeconds();
    const auto Profile=FPSVisualRecoil::ForWeapon(true,bRevolver,false,false);
    const auto Dual=FPSVisualRecoil::ForDualWield(bRevolver);
    const float CameraShake=FMath::Max(0.f,CameraShakeScale.GetValueOnGameThread());
    // A defined first pulse then smaller settled pulses, exactly like the single
    // rig; the dual hand keeps its own burst clock instead of the rifle's.
    const float BurstGain=ShotIndex<=0?1.12f:FMath::Lerp(1.f,.86f,FMath::Min(ShotIndex,8)/8.f);
    R.RecoverAt=Now+static_cast<double>(FMath::Clamp(Interval*.8f,.065f,.12f));
    R.UpdatedAt=Now;
    const FVector2D Pattern=FWeaponHandling::Pattern(ShotIndex);
    const float Horizontal=FMath::Clamp(Pattern.Y/0.003f+FMath::FRandRange(-0.35f,0.35f),-1.0f,1.0f);
    const float HandGain=Dual.HandGain*RecoilLoad*Handling.RecoilScale*BurstGain;
    R.PositionVelocity+=FVector(-Horizontal*0.24f,FMath::FRandRange(0.04f,0.10f),FMath::FRandRange(0.55f,0.85f))
        *Profile.Position*AKMSource::ViewmodelGain*HandGain;
    R.RotationVelocity+=FVector(FMath::FRandRange(0.55f,1.0f),Horizontal*0.50f,FMath::FRandRange(-0.7f,0.7f))
        *Profile.Rotation*AKMSource::ViewmodelGain*HandGain;
    R.FlipVelocity+=1.5f*HandGain*Profile.Flip;
    const float JitterScale=RecoilLoad*Handling.ShakeScale*Dual.HandGain;
    const FVector PositionImpulse=FVector(FMath::FRandRange(-0.7f,0.7f),FMath::FRandRange(-0.7f,0.7f),FMath::FRandRange(-0.7f,0.7f))*JitterScale;
    const FVector RotationImpulse=FVector(FMath::FRandRange(-2.2f,2.2f),FMath::FRandRange(-2.2f,2.2f),FMath::FRandRange(-2.2f,2.2f))*JitterScale;
    R.JitterPositionVelocity+=PositionImpulse*Profile.Jitter;
    R.JitterRotationVelocity+=RotationImpulse*Profile.Jitter;
    // Shared camera layers. Dual pistols never aim down sights, so only the hip
    // weighting of the single rig applies.
    CameraJitterPositionVelocity+=PositionImpulse*0.11f*AKMSource::FeedbackScale*CameraShake;
    CameraJitterRotationVelocity+=RotationImpulse*0.34f*AKMSource::FeedbackScale*CameraShake;
    const float CameraGain=Dual.CameraGain*Handling.ShakeScale*ComposureRecoil;
    const float ImpulseScale=FMath::Lerp(13.0f,19.0f,0.0f)*VisualRecoilScale*CameraGain*CameraShake;
    CameraKickPitchVelocity+=(Pattern.X+FMath::FRandRange(-0.0012f,0.0012f))*ImpulseScale*AKMSource::FeedbackScale;
    CameraKickYawVelocity+=(Pattern.Y+FMath::FRandRange(-0.0008f,0.0008f))*ImpulseScale*AKMSource::FeedbackScale;
    FOVPunch=FMath::Max(FOVPunch,1.2f*Dual.CameraGain*CameraShake*ComposureRecoil);
    FireTrauma=FMath::Min(1.0f,FireTrauma+0.11f*RecoilLoad*FMath::Sqrt(Handling.ShakeScale)*Dual.CameraGain);
}

void AFPSGAMECharacter::AdvanceDualWieldHandRecoil(int32 HandIndex, bool bRevolver, const FWeaponHandling& Handling, float DeltaSeconds)
{
    auto& R=DualRecoil[FMath::Clamp(HandIndex,0,1)];
    const double Now=GetWorld()->GetTimeSeconds();
    const double Previous=R.UpdatedAt<0.?Now:R.UpdatedAt;
    R.UpdatedAt=Now;
    const float Elapsed=FMath::Max(0.f,static_cast<float>(Now-Previous));
    if(Elapsed<=0.f)return;
    const auto Profile=FPSVisualRecoil::ForWeapon(true,bRevolver,false,false);
    // Same event-boundary split as the single rig: the impulse shares use the
    // attack damping, the remainder recovers. No frame integrates twice.
    const float Attack=FMath::Clamp(static_cast<float>(R.RecoverAt-Previous),0.f,Elapsed);
    auto Integrate=[&](float Seconds,bool Recovering)
    {
        if(Seconds<=0.f)return;
        const float Dt=Seconds*Handling.RecoveryRate();
        const float PositionDamping=Recovering?1.94f*FMath::Sqrt(Profile.PositionStiffness):Profile.PositionDamping;
        const float RotationDamping=Recovering?1.94f*FMath::Sqrt(Profile.RotationStiffness):Profile.RotationDamping;
        AdvanceSpring(R.Position,R.PositionVelocity,Profile.PositionStiffness,PositionDamping,Dt);
        AdvanceSpring(R.Rotation,R.RotationVelocity,Profile.RotationStiffness,RotationDamping,Dt);
        AdvanceSpring(R.Flip,R.FlipVelocity,Profile.RotationStiffness,RotationDamping,Dt);
        AdvanceSpring(R.JitterPosition,R.JitterPositionVelocity,7000.f,Recovering?70.f:54.f,Dt);
        AdvanceSpring(R.JitterRotation,R.JitterRotationVelocity,7000.f,Recovering?70.f:54.f,Dt);
    };
    Integrate(Attack,false);
    Integrate(Elapsed-Attack,true);
}

void AFPSGAMECharacter::GetDualWieldHandRecoil(int32 HandIndex, FVector& OutOffset, FVector& OutAngles) const
{
    const auto& R=DualRecoil[FMath::Clamp(HandIndex,0,1)];
    // Identical camera-space conversion and clamps to the single-pistol hip rig
    // below, so a dual hand and a lone pistol share one recoil language.
    FVector Offset(R.Position.X,R.Position.Y*0.4f,R.Position.Z*AKMSource::HipAxialScale);
    Offset+=R.JitterPosition*0.35f;
    Offset.X=0.018f*FMath::Tanh(Offset.X/0.018f);
    Offset.Y=0.008f*FMath::Tanh(Offset.Y/0.008f);
    Offset.Z=0.065f*FMath::Tanh(Offset.Z/0.065f);
    FVector Angles(R.Rotation.X*0.45f+R.Flip*0.18f,R.Rotation.Y,R.Rotation.Z*0.6f);
    Angles+=R.JitterRotation*0.35f;
    Angles.X=0.045f*FMath::Tanh(Angles.X/0.045f);
    Angles.Y=0.030f*FMath::Tanh(Angles.Y/0.030f);
    Angles.Z=0.025f*FMath::Tanh(Angles.Z/0.025f);
    OutOffset=Offset;OutAngles=Angles;
}

float AFPSGAMECharacter::GetHipSpread() const
{
    if (Bow && Bow->IsEquipped()) return Bow->ShotSpread();
    // Dual pistols never aim down sights, so there is no ADS tightening to fall
    // back on: the reticle carries the whole cone, including each hand's own
    // bloom, averaged across both guns. Ballistics stay where they were - the dual
    // component still owns the shot direction and pattern.
    if(HasOffhandPistol())return DualPistols->SharedConeSpread();
    return 2.f*(0.0175f+CurrentSpread+MoveSpread+AirSpread)*HipSpreadMultiplier
        *(BipodDeployment?BipodDeployment->SpreadMultiplier():1.f);
}

FVector2D AFPSGAMECharacter::GetCrosshairHalfExtent(FVector2D LocalSize) const
{
    const auto* PC=Cast<APlayerController>(Controller);
    if(!PC)return FVector2D::ZeroVector;
    int32 Width=0,Height=0;PC->GetViewportSize(Width,Height);
    if(Width<=0||Height<=0)return FVector2D::ZeroVector;
    const FVector Center=FirstPersonCamera->GetComponentLocation()+FirstPersonCamera->GetForwardVector()*1000.f;
    FVector2D SpreadTangents(GetHipSpread());
    if(IsTubeShotgunWeapon())
    {
        const auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        const auto* Item=Model?Model->FindItem(ActiveInventoryWeapon):nullptr;
        const int32 Pellets=Item?Model->AmmoProjectileCount(*Item,Super90WeaponAssets::PelletCount):Super90WeaponAssets::PelletCount;
        SpreadTangents=HasShotgunDuckbill()?Super90Spread::FanRingTangents(SpreadTangents.X,Pellets,GetShotgunPelletSpreadMultiplier()):
            FVector2D(Super90Spread::RingTangent(SpreadTangents.X,Pellets,GetShotgunPelletSpreadMultiplier()));
    }
    const FVector2D Spread=SpreadTangents*1000.f;
    FVector2D ScreenCenter,Right,Up;
    if(!PC->ProjectWorldLocationToScreen(Center,ScreenCenter,true)
        ||!PC->ProjectWorldLocationToScreen(Center+FirstPersonCamera->GetRightVector()*Spread.X,Right,true)
        ||!PC->ProjectWorldLocationToScreen(Center+FirstPersonCamera->GetUpVector()*Spread.Y,Up,true))return FVector2D::ZeroVector;
    return FVector2D(FMath::Abs(Right.X-ScreenCenter.X)*LocalSize.X/Width,
        FMath::Abs(Up.Y-ScreenCenter.Y)*LocalSize.Y/Height);
}

namespace
{
FVector VisibleAKMFront(const USkeletalMeshComponent* Host)
{
    FVector Rear=AKMSoviet::Rear, Front=AKMSoviet::Front;
    AKMBodyExterior::RaisedIronPoints(Host,Rear,Front);
    return Host->GetSocketTransform(TEXT("WPN_root")).TransformPosition(Front);
}
}

FVector AFPSGAMECharacter::ComputeWeaponAimDirection() const
{
    // Both akimbo and staff/offhand pistols use the visible hip reticle.
    if(HasOffhandPistol())return FirstPersonCamera->GetForwardVector();
    const bool bPreciseAim = bIsAiming || WeaponADSFactor > 0.98f;
    // The optical overlay is camera-centered, including recoil feedback.
    if (bPreciseAim && HasPhysicalScopeOptic())
        return FirstPersonCamera->GetForwardVector();
    if (bHolographicOptic && bPreciseAim)
        return (HolographicAimPoint() - FirstPersonCamera->GetComponentLocation()).GetSafeNormal();
    const FVector Forward = FirstPersonCamera->GetForwardVector();
    if (bPreciseAim && AKMSoviet::Matches(AKMViewmodel))
        return (VisibleAKMFront(AKMViewmodel) - FirstPersonCamera->GetComponentLocation()).GetSafeNormal();
    // SVCH's visible iron sights use measured root-local points in UpdateADSPose.
    // The shared skeleton's WPN_FrontSight still belongs to the donor weapon.
    if (bPreciseAim && SVCHWeaponAssets::Matches(AKMViewmodel))
        return (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(SVCHWeaponAssets::FrontSight) - FirstPersonCamera->GetComponentLocation()).GetSafeNormal();
    if (bPreciseAim && A762WeaponAssets::Matches(AKMViewmodel))
        return (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(A762WeaponAssets::IronFrontSight) - FirstPersonCamera->GetComponentLocation()).GetSafeNormal();
    if (bPreciseAim)
    {
        FVector LegRear, LegFront;
        if (LegendaryIronSights::ResolveADSPoints(AKMViewmodel, LegRear, LegFront))
            return (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(LegFront) - FirstPersonCamera->GetComponentLocation()).GetSafeNormal();
    }
    if (bPreciseAim && AKMViewmodel->DoesSocketExist(TEXT("WPN_FrontSight")))
        return (AKMViewmodel->GetSocketLocation(TEXT("WPN_FrontSight")) - FirstPersonCamera->GetComponentLocation()).GetSafeNormal();
    return Forward;
}

FVector AFPSGAMECharacter::ComputeLaserAimDirection() const
{
    const FVector Forward = FirstPersonCamera->GetForwardVector();
    if (HasOffhandPistol() && !IsLoneLeftHandRig()) return Forward;
    if (HasPhysicalScopeOptic()) return Forward;
    // Drive laser sight convergence strictly from the ADS pose clock, never the
    // raw bIsAiming input flag: on ADS entry the sight mesh still sits near the
    // hip anchor (e.g. PKM's optic is ~28 deg off-center at hip), so reading
    // bIsAiming immediately whips the laser downward/sideways.
    const float BlendStart = IsPistolWeapon() ? 0.65f : 0.92f;
    const float SightWeight = FMath::SmoothStep(BlendStart, 1.0f, WeaponADSFactor)
        * (1.0f - GetScopePresentationAlpha());
    if (SightWeight <= UE_SMALL_NUMBER) return Forward;
    const FVector Eye = FirstPersonCamera->GetComponentLocation();
    FVector ADSSight = Forward;
    if (IsLoneLeftHandRig())
        ADSSight = DualPistols->LoneAimDirection();
    else if (bHolographicOptic)
        ADSSight = (HolographicAimPoint() - Eye).GetSafeNormal();
    else if (IsSaiga12KWeapon())
        ADSSight = (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(Saiga12KWeaponAssets::Front) - Eye).GetSafeNormal();
    else if (AKMSoviet::Matches(AKMViewmodel))
        ADSSight = (VisibleAKMFront(AKMViewmodel) - Eye).GetSafeNormal();
    else if (SVCHWeaponAssets::Matches(AKMViewmodel))
        ADSSight = (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(SVCHWeaponAssets::FrontSight) - Eye).GetSafeNormal();
    else if (A762WeaponAssets::Matches(AKMViewmodel))
        ADSSight = (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(A762WeaponAssets::IronFrontSight) - Eye).GetSafeNormal();
    else
    {
        FVector LegRear, LegFront;
        if (LegendaryIronSights::ResolveADSPoints(AKMViewmodel, LegRear, LegFront))
            ADSSight = (AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(LegFront) - Eye).GetSafeNormal();
        else if (AKMViewmodel->DoesSocketExist(TEXT("WPN_FrontSight")))
            ADSSight = (AKMViewmodel->GetSocketLocation(TEXT("WPN_FrontSight")) - Eye).GetSafeNormal();
    }
    return FMath::Lerp(Forward, ADSSight, SightWeight).GetSafeNormal();
}

FVector AFPSGAMECharacter::ComputeShotDirection() const
{
    const FVector Forward=ComputeWeaponAimDirection();
    if(bIsAiming||WeaponADSFactor>.98f)return Forward;
    // Godot gun.gd: independent uniform offsets in camera right/up, in angular space.
    const float Spread = GetHipSpread();
    return (Forward
        + FirstPersonCamera->GetRightVector() * FMath::FRandRange(-Spread, Spread)
        + FirstPersonCamera->GetUpVector() * FMath::FRandRange(-Spread, Spread)).GetSafeNormal();
}

void AFPSGAMECharacter::RunWeaponAudit(float DeltaSeconds)
{
    WeaponAuditTime += DeltaSeconds;
    auto Capture = [this](const TCHAR* Name)
    {
        const FString File = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots/Windows"), Name);
        FScreenshotRequest::RequestScreenshot(File, false, false);
        UE_LOG(LogTemp, Display, TEXT("AKM_AUDIT stage=%s state=%d ads=%.4f camera_ads=%.4f fov=%.3f ammo=%d reserve=%d view_loc=%s view_rot=%s"),
            Name, static_cast<int32>(WeaponState), WeaponADSFactor, CameraADSFactor, FirstPersonCamera->FieldOfView,
            MagazineAmmo, ReserveAmmo, *AKMViewmodel->GetRelativeLocation().ToCompactString(), *AKMViewmodel->GetRelativeRotation().ToCompactString());
    };

    if (WeaponAuditStage == 0 && WeaponAuditTime >= 3.10f)
    {
        Capture(TEXT("AKM_00_Hip.png"));
        WeaponAuditStage = 1;
    }
    else if (WeaponAuditStage == 1 && WeaponAuditTime >= 3.35f)
    {
        AimPressed();
        ResumeWeaponPose();
        WeaponAuditStage = 2;
    }
    else if (WeaponAuditStage == 2 && WeaponAuditTime >= 4.05f)
    {
        Capture(TEXT("AKM_01_ADS.png"));
        FireShot();
        WeaponAuditStage = 3;
    }
    else if (WeaponAuditStage == 3 && WeaponAuditTime >= 4.12f)
    {
        Capture(TEXT("AKM_02_ADS_Fire.png"));
        WeaponAuditStage = 4;
    }
    else if (WeaponAuditStage == 4 && WeaponAuditTime >= 4.80f)
    {
        AimReleased();
        MagazineAmmo = 5;
        ReloadPressed();
        WeaponAuditStage = 5;
    }
    else if (WeaponAuditStage == 5 && WeaponAuditTime >= 5.50f)
    {
        Capture(TEXT("AKM_03_Reload.png"));
        WeaponAuditStage = 6;
    }
    else if (WeaponAuditStage == 6 && WeaponAuditTime >= 7.65f)
    {
        MagazineAmmo = 0;
        ReloadPressed();
        WeaponAuditStage = 7;
    }
    else if (WeaponAuditStage == 7 && WeaponAuditTime >= 8.55f)
    {
        Capture(TEXT("AKM_04_EmptyReload.png"));
        WeaponAuditStage = 8;
    }
    else if (WeaponAuditStage == 8 && WeaponAuditTime >= 11.35f)
    {
        Capture(TEXT("AKM_05_Final.png"));
        UE_LOG(LogTemp, Display, TEXT("AKM_AUDIT_COMPLETE"));
        WeaponAuditStage = 9;
        FGenericPlatformMisc::RequestExit(false);
    }
}

void AFPSGAMECharacter::StartEquipCharge()
{
    // The restored loadout owns its equip action. In particular, a staff with
    // an offhand pistol must not enter the inactive main-gun state machine.
    if(!bInventoryWeaponReady || HasOffhandPistol())return;
    if (UsesMW19RifleMotion())
    {
        const bool bFirstEquip = !ActiveInventoryWeapon.IsEmpty() && !MW19FirstEquippedInstances.Contains(ActiveInventoryWeapon);
        if (bFirstEquip && MW19DrawFirstAnimation)
        {
            EquipAnimation = MW19DrawFirstAnimation;
            MW19FirstEquippedInstances.Add(ActiveInventoryWeapon);
        }
        else if (MW19DrawAnimation)
        {
            EquipAnimation = MW19DrawAnimation;
        }
    }
    if (bUseM1911)
    {
        const auto* Profile = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
        const auto* Item = Profile ? Profile->Equipped() : nullptr;
        EquipAnimation = LoadAKMAnimation(Item && Item->Magazine == 0 ? TEXT("A_AKM_equip_charge_empty") : TEXT("A_AKM_equip_charge"));
    }
    StopMechanicalAudio();
    // Switching can interrupt ADS, reload or sprint. Their cached presentation
    // offsets belong to the previous weapon, not the new equip animation.
    SetAimingState(false);
    FirstPersonCamera->ClearAdditiveOffset();
    if (auto* ActionCamera = FindComponentByClass<UWeaponActionCameraComponent>()) ActionCamera->ResetSprint();
    ADSProgress = ADSStartProgress = CameraADSFactor = WeaponADSFactor = 0.0f;
    ADSStartedAt = GetWorld()->GetTimeSeconds();
    M4ActionFramingAlpha = SprintPoseFactor = 0.0f;
    if (auto* Sprint = FindComponentByClass<UM4TacticalSprintComponent>()) Sprint->Reset();
    ResetPistolLocomotion();
    ResetRifleLocomotion();
    MW19AdsTransitionAge = -1.f;
    MW19JogOutTimer = -1.f;
    MW19WalkWeight = MW19JogWeight = MW19JogOutStartWeight = 0.f;
    MW19AirPhase = 0;
    MW19LandAge = -1.f;
    WeaponBobPosition = WeaponBobRotation = FVector::ZeroVector;
    AKMViewmodel->SetRelativeLocation(RifleHipFraming.Location(HipViewmodelLocation));
    AKMViewmodel->SetRelativeRotation(RifleHipFraming.Rotation(GetViewmodelBaseRotation().Quaternion()));
    if (GunplayAnimation)
    {
        GunplayAnimation->AimAlpha = 0.0f;
        GunplayAnimation->ActionAlpha = 0.0f;
        GunplayAnimation->SprintAlpha = 0.0f;
    }
    WeaponState = EAKMWeaponState::Equipping;
    WeaponActionStartedAt = GetWorld()->GetTimeSeconds();
    bEquipFirstFramePending = true;
    EquipHitchCreditSeconds = 0.0f;
    if (IsPistolWeapon()) NextAllowedShotTime = WeaponActionStartedAt;
    WeaponStateElapsed = 0.0f;
    bMW19MeleeHitSwitched = false;
    MechanicalCueTimes.Reset(); MechanicalCueSounds.Reset(); MechanicalCueGains.Reset(); NextMechanicalCue = 0;
    const bool bAKMChargeOnly = !bUsingM4Infima && !UsesMW19RifleMotion() && EquipAnimation && (EquipAnimation->GetPathName().Contains(TEXT("/AKMIntegration/EquipCharge/")) || A762WeaponAssets::Matches(AKMViewmodel) || LMG201WeaponAssets::Matches(AKMViewmodel));
    if (bAKMChargeOnly)
    {
        MechanicalCueTimes = {0.55f, 0.80f};
        MechanicalCueSounds = {ChargePullSound, ChargeReleaseSound};
        UE_LOG(LogTemp, Display, TEXT("AKM_EQUIP_CHARGE: clip=%s magazine=attached left=idle duration=%.3f"), *EquipAnimation->GetPathName(), EquipAnimation->GetPlayLength());
    }
    else if (SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        MechanicalCueTimes={SVDWeaponAssets::EquipPull,SVDWeaponAssets::EquipRelease};
        MechanicalCueSounds={ChargePullSound,ChargeReleaseSound};
    }
    else if (IsTubeShotgunWeapon())
    {
        // Gamedev's selected equip cue is one complete sound, not two contacts.
        PlayMechanicalSound(EquipSound, AKMSource::ActionVolume);
    }
    else if (IsPistolWeapon())
    {
        // Raising these rigs has no charging-handle contact. Original P9 Unholster: no slide pull occurs in the equip donor.
        MechanicalCueTimes.Reset();
        MechanicalCueSounds.Reset();
    MechanicalCueGains.Reset();
    }
    else if (UsesMW19RifleMotion())
    {
        SetMW19Cues(EquipAnimation == MW19DrawFirstAnimation ? TEXT("draw_first") : TEXT("draw"), 1.f);
    }
    else if (bUseQBZ191)
    {
        // Equip audio uses the same 38-frame source mapped to the .72s action.
        MechanicalCueTimes = {16.f / 38.f * .72f, 25.f / 38.f * .72f};
        MechanicalCueSounds = {ChargePullSound, ChargeReleaseSound};
    }
    else if (PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
    {
        // PKM's own equip clip carries no charging-handle travel (EquipCharge31),
        // so this stays one contact at action start. It uses the PKM rear-pull cut
        // instead of the borrowed AKM equip one-shot; that cut is the time-stretched
        // (pitch-preserving) ChargeAudio35 sample, the same asset the empty reload
        // plays at its 5.13 s source contact.
        USoundBase* PKMPull = LoadObject<USoundBase>(nullptr, *PKMLowpolyWeaponAssets::ChargeSoundPath(TEXT("ChargePullMove")));
        if (!PKMPull) UE_LOG(LogTemp, Warning, TEXT("PKM equip pull missing: %s"), *PKMLowpolyWeaponAssets::ChargeSoundPath(TEXT("ChargePullMove")));
        PlayMechanicalSound(PKMPull ? PKMPull : EquipSound.Get(), AKMSource::ActionVolume);
    }
    else PlayMechanicalSound(EquipSound, AKMSource::ActionVolume);
    if (EquipAnimation)
    {
        // PKM's video-authored raise/catch/settle uses its own clip clock.
        WeaponStateDuration = bUsingM4Infima && !UsesMW19RifleMotion() && !IsPistolWeapon() && !SVDWeaponAssets::Matches(AKMViewmodel) && !SVCHWeaponAssets::Matches(AKMViewmodel)
            && !PKMLowpolyWeaponAssets::Matches(AKMViewmodel) ? 0.72f : EquipAnimation->GetPlayLength();
        WeaponStateDuration /= FirearmEquipRate;
        for(float& Cue : MechanicalCueTimes) Cue /= FirearmEquipRate;
        PlayWeaponAnimation(EquipAnimation, false, EquipAnimation->GetPlayLength() / WeaponStateDuration);
        ActionBlendIn /= FirearmEquipRate;
    }
    else if (ReloadEmptyAnimation)
    {
        const float StartAt = 1.75f;
        WeaponStateDuration = 0.18f + FMath::Max(0.1f, ReloadEmptyAnimation->GetPlayLength() - StartAt);
        PlayWeaponAnimation(ReloadEmptyAnimation, false, 1.0f, StartAt);
        ActionBlendIn = 0.18f;
        ActionDuration = WeaponStateDuration;
    }
    else WeaponStateDuration = 0.1f;
}

void AFPSGAMECharacter::FinishWeaponAction()
{
    ClearSuper90SpeedloaderAction();
    PendingAmmoType.Reset();PendingAmmoWeapon.Reset();
    bReloadAmmoCommitted=bReloadCycleOnly=false;ReloadResumeElapsed=0.f;
    const bool bFinishedQuickCombat = WeaponState == EAKMWeaponState::QuickCombat;
    const bool bFinishedRifleReload = (RifleReloadHandoff::Supports(ActiveInventoryWeaponDefinition) || bUseM16
        || (bUseQBZ191 && WeaponState == EAKMWeaponState::Reloading) || SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel)
        || PKMLowpolyWeaponAssets::Matches(AKMViewmodel)||HasLMG201ClothBox()||IsTubeShotgunWeapon()) && IsReloading();
    const double CompletedAt = bFinishedQuickCombat && (bUseASH12||SVCHWeaponAssets::Matches(AKMViewmodel))
        ? GetWorld()->GetTimeSeconds() : WeaponActionStartedAt + WeaponStateDuration;
    // Only the eligible tail after completion can catch up. Keep a newer input
    // deadline or another active blocker rather than rewinding it to completion.
    NextAllowedShotTime = FMath::Max(NextAllowedShotTime, CompletedAt);
    WeaponState = EAKMWeaponState::Idle;
    if (bFireHeld) ExitSprintForWeapon(CompletedAt);
    WeaponStateElapsed = WeaponStateDuration = 0.0f;
    if (IsPistolWeapon() || bFinishedQuickCombat || bFinishedRifleReload)
    {
        ActiveActionAnimation = nullptr;
        ActionElapsed = ActionDuration = 0.f;
        if (GunplayAnimation) GunplayAnimation->ActionAlpha = 0.f;
    }
    if (bFinishedQuickCombat || bFinishedRifleReload) M4ActionFramingAlpha = 0.f;
    bMW19MeleeHitSwitched = false;
    MechanicalCueTimes.Reset(); MechanicalCueSounds.Reset(); MechanicalCueGains.Reset(); NextMechanicalCue = 0;
    SetAimingState(bAimHeld);
    ResumeWeaponPose();
}

void AFPSGAMECharacter::FinishReload()
{
    if(IsTubeShotgunWeapon()){FinishSuper90Reload();return;}
    ReturnOffhandAfterReload();
    // Ammunition was committed at insertion. The tail only returns the pose.
    RecoilPatternIndex = 0;
    bPendingEmptyReload = false;
    FinishWeaponAction();
}

bool AFPSGAMECharacter::HasInfiniteReserveAmmo() const
{
    const auto* Model=NetShadowProfile?NetShadowProfile.Get():GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    return HasInfiniteReserveAmmoFor(Model?Model->AmmoDefinition():FString());
}
bool AFPSGAMECharacter::HasInfiniteReserveAmmoFor(const FString& AmmoType) const
{
    const auto* Model=NetShadowProfile?NetShadowProfile.Get():GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    const auto* Type=Model?Model->AmmoType(AmmoType):nullptr;
    if(!Type||!Type->Enabled)return false;
    const bool GunAmmo=Type->Group.StartsWith(TEXT("ammo_"));
    if(!GunAmmo&&!Type->AllowInfiniteReserve)return false;
    if(GunAmmo && GetNetMode()==NM_Client)
    {
        const auto* PS=GetPlayerState<AColdSteelPlayerState>();
        return PS&&PS->HasUnlimitedGunReserve();
    }
    if (const auto* Tuning = UDevelopmentTuningSubsystem::Find(this))
        return Tuning->InfiniteReserveFor(this);
    // Retain the original range default if no game-instance subsystem exists.
    return GetWorld() && UGameplayStatics::GetCurrentLevelName(this, true) == TEXT("DayNight_Lighting")&&!UDungeonRoomSubsystem::IsDungeonPawn(this);
}

void AFPSGAMECharacter::PlayWeaponAnimation(UAnimSequence* Animation, bool bLoop, float PlayRate, float StartPosition)
{
    if (!Animation || !AKMViewmodel->GetSkeletalMeshAsset()) return;
    if (GunplayAnimation)
    {
        if (bLoop) return; // The idle/aim graph remains running underneath every action.
        ActiveActionAnimation = Animation;
        ActionElapsed = 0.0f;
        ActionStartPosition = StartPosition;
        ActionPlayRate = PlayRate;
        ActionDuration = FMath::Max(0.01f, (Animation->GetPlayLength() - StartPosition) / FMath::Max(0.01f, PlayRate));
        if(IsSuper90Weapon() && Animation == PistolFireLastAnimation)
        {
            // The source joins recoil to a chamber inspection at frame 22/60.
            // End the last-shot action before that inspection, so a queued
            // reload waits only for recoil. Manual Inspect keeps its own clip.
            const float RecoilEnd=FMath::Min(Animation->GetPlayLength(),22.f/60.f);
            ActionDuration=FMath::Max(.01f,(RecoilEnd-StartPosition)/FMath::Max(.01f,PlayRate));
        }
        const bool bIsFireAnim = Animation == FireAnimation || Animation == AimFireAnimation || Animation == MW19FireLastAnimation || Animation == PistolFireLastAnimation || Animation == PistolAimFireLastAnimation;
        ActionBlendIn = bIsFireAnim ? (UsesMW19RifleMotion() ? 0.0f : 0.008f) : 0.035f;
        return;
    }
    AKMViewmodel->PlayAnimation(Animation, bLoop);
    AKMViewmodel->SetPlayRate(PlayRate);
    if (StartPosition > 0.0f) AKMViewmodel->SetPosition(StartPosition, false);
}

void AFPSGAMECharacter::ResumeWeaponPose()
{
    if (WeaponState == EAKMWeaponState::Idle)
        PlayWeaponAnimation(bIsAiming ? AimAnimation : IdleAnimation, true);
}

void AFPSGAMECharacter::PlaySound2D(USoundBase* Sound, float VolumeMultiplier) const
{
    if (Sound && (IsLocallyControlled()||GetNetMode()==NM_Standalone)) UGameplayStatics::PlaySound2D(this, Sound, VolumeMultiplier, 1.0f);
}

void AFPSGAMECharacter::PlayFireVoice(USoundBase* Sound, float Volume, float PitchMultiplier)
{
    if (!Sound || FireVoices.Num() < 2) return;
    // Pick a voice that is not still sounding. With three rotating slots and the
    // shortest catalog fire interval, a reused slot has always finished, so the
    // incoming fade starts from silence and can never chop a live tail.
    int32 Chosen = INDEX_NONE;
    for (int32 Offset = 0; Offset < FireVoices.Num(); ++Offset)
    {
        const int32 Index = 1 + (NextFireVoice - 1 + Offset) % (FireVoices.Num() - 1);
        UAudioComponent* Candidate = FireVoices.IsValidIndex(Index) ? FireVoices[Index].Get() : nullptr;
        if (Candidate && !Candidate->IsPlaying()) { Chosen = Index; break; }
    }
    if (Chosen == INDEX_NONE)
    {
        // Sustained fire faster than the pool: retire the oldest slot gracefully
        // instead of hard-cutting it, then take it.
        Chosen = 1 + (NextFireVoice - 1) % (FireVoices.Num() - 1);
        if (UAudioComponent* Oldest = FireVoices.IsValidIndex(Chosen) ? FireVoices[Chosen].Get() : nullptr)
            Oldest->FadeOut(AKMSource::FireVoiceFadeSeconds, 0.f, EAudioFaderCurve::Sin);
    }
    // Advance past the slot just taken so the next shot starts its search from
    // the following one.
    NextFireVoice = 1 + (Chosen - 1 + 1) % (FireVoices.Num() - 1);
    UAudioComponent* Voice = FireVoices[Chosen];
    if (!Voice) return;
    Voice->SetSound(Sound);
    Voice->SetVolumeMultiplier(Volume);
    Voice->SetPitchMultiplier(PitchMultiplier);
    Voice->FadeIn(AKMSource::FireVoiceFadeSeconds, 1.f, 0.f, EAudioFaderCurve::Logarithmic);
}

void AFPSGAMECharacter::PlayMechanicalSound(USoundBase* Sound, float Volume, float StartTime)
{
    // Remote equipment initialization must not play a second, non-spatial voice on the host.
    if (!Sound || (!IsLocallyControlled()&&GetNetMode()!=NM_Standalone)) return;
    const float MechGain = UsesMW19RifleMotion() ? 1.50f : (bUseQBZ191 ? 1.0f : 2.0f);
    if(auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>())
        Body->ReportGunMechanical(0,Sound,Volume*MechGain,StartTime);
    auto& Voice = MechanicalVoices.FindOrAdd(Sound->GetFName());
    if (!Voice)
    {
        Voice = NewObject<UAudioComponent>(this);
        Voice->bAutoActivate = false;
        Voice->bAutoDestroy = false;
        Voice->bAllowSpatialization = false;
        Voice->bIsUISound = true;
        Voice->bStopWhenOwnerDestroyed = true;
        Voice->SetupAttachment(FirstPersonCamera);
        Voice->RegisterComponent();
    }
    Voice->SetSound(Sound);
    Voice->SetVolumeMultiplier(Volume * MechGain);
    Voice->SetPitchMultiplier(1.0f);
    // Retriggering a mechanical cue (fast tap-fire, re-entry after a stall) used
    // to Stop() at full amplitude, which clicks. FadeIn starts from silence.
    Voice->FadeIn(AKMSource::MechanicalVoiceFadeSeconds, 1.f, StartTime, EAudioFaderCurve::Logarithmic);
}

void AFPSGAMECharacter::StopMechanicalAudio()
{
    if(!MechanicalVoices.IsEmpty()||!MechanicalCueTimes.IsEmpty())
        if(auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>())Body->ReportGunMechanicalStop(0);
    for (const auto& Pair : MechanicalVoices)
        if (Pair.Value) Pair.Value->Stop();
    MechanicalCueTimes.Reset();
    MechanicalCueSounds.Reset();
    MechanicalCueGains.Reset();
    NextMechanicalCue = 0;
}

void AFPSGAMECharacter::SetMW19Cues(const FString& CueRole, float Rate)
{
    MechanicalCueTimes.Reset();
    MechanicalCueSounds.Reset();
    MechanicalCueGains.Reset();
    NextMechanicalCue = 0;
    const float SafeRate = FMath::Max(0.01f, Rate);
    if (UsesMW19AKMMotion())
    {
        for (const AKMMW19Assets::FCueEntry& Entry : AKMMW19Assets::CueEntries(CueRole))
        {
            MechanicalCueTimes.Add(Entry.Seconds / SafeRate);
            MechanicalCueSounds.Add(GetCachedMechanicalSound(AKMMW19Assets::SoundPath(Entry.Key)));
            MechanicalCueGains.Add(Entry.Gain);
        }
        return;
    }
    for (const M4A1MW19Assets::FCueEntry& Entry : M4A1MW19Assets::CueEntries(CueRole))
    {
        MechanicalCueTimes.Add(Entry.Seconds / SafeRate);
        MechanicalCueSounds.Add(GetCachedMechanicalSound(M4A1MW19Assets::SoundPath(Entry.Key)));
        MechanicalCueGains.Add(Entry.Gain);
    }
}

UAnimSequence* AFPSGAMECharacter::LoadAKMAnimation(const TCHAR* AssetName)
{
    if (IsNightjarWeapon()) return LoadObject<UAnimSequence>(nullptr, *NightjarAssets::AnimationPath(AssetName));
    if (IsDesertEagleWeapon()) return LoadObject<UAnimSequence>(nullptr, *DesertEagleAssets::AnimationPath(AssetName));
    if (UsesMW19RifleMotion())
    {
        FString Clip(AssetName);
        Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip == TEXT("aim")) Clip = TEXT("aim_idle");
        else if (Clip == TEXT("aim_fire")) Clip = TEXT("fire_ads");
        else if (Clip == TEXT("drum_reload")) Clip = TEXT("reload_drum");
        else if (Clip == TEXT("drum_reload_empty")) Clip = TEXT("reload_empty_drum");
        else if (Clip.StartsWith(TEXT("equip"))) Clip = TEXT("draw");
        const FString Path = UsesMW19AKMMotion()
            ? AKMMW19Assets::AnimationPath(ActiveInventoryWeaponDefinition, *Clip)
            : M4A1MW19Assets::AnimationPath(ActiveInventoryWeaponDefinition, *Clip,
                M4A1MW19Assets::IsExtendedBoxMagazineId(AppliedWeaponVisualParts.FindRef(TEXT("magazine"))));
        return LoadObject<UAnimSequence>(nullptr, *Path);
    }
    if(IsTubeShotgunWeapon())
    {
        FString Clip(AssetName);Clip.RemoveFromStart(TEXT("A_AKM_"));
        if(Clip==TEXT("aim"))Clip=TEXT("idle");
        else if(Clip==TEXT("aim_fire"))Clip=TEXT("fire");
        else if(Clip==TEXT("reload"))Clip=TEXT("reload_continuous");
        else if(Clip==TEXT("reload_empty"))Clip=TEXT("reload_full");
        else if(Clip.StartsWith(TEXT("equip")))Clip=TEXT("equip");
        if(IsM870Weapon()&&Clip==TEXT("fire_last"))Clip=TEXT("fire");
        return LoadObject<UAnimSequence>(nullptr,*(IsM870Weapon()?M870WeaponAssets::AnimationPath(*Clip):Super90WeaponAssets::AnimationPath(*Clip)));
    }
    if (IsHK416Weapon())
    {
        FString Clip(AssetName); Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip.StartsWith(TEXT("equip"))) Clip=TEXT("equip_charge");
        return LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(*Clip));
    }
    if(ActiveInventoryWeaponDefinition==LMG201WeaponAssets::Definition)
    {
        FString Clip(AssetName);Clip.RemoveFromStart(TEXT("A_AKM_"));
        if(Clip.StartsWith(TEXT("equip")))Clip=TEXT("equip");
        return LoadObject<UAnimSequence>(nullptr,*LMG201WeaponAssets::AnimationPath(*Clip));
    }
    if(ActiveInventoryWeaponDefinition==SVDWeaponAssets::Definition
        || ActiveInventoryWeaponDefinition==SVCHWeaponAssets::Definition)
    {
        // The SVCh is a semiautomatic 7.62x54R rifle on the same rig, so it plays
        // the accepted SVD clip set rather than a second full copy of it.
        FString Clip(AssetName);Clip.RemoveFromStart(TEXT("A_AKM_"));
        if(Clip.StartsWith(TEXT("equip")))Clip=TEXT("equip");
        return LoadObject<UAnimSequence>(nullptr,*SVDWeaponAssets::AnimationPath(*Clip));
    }
    if (ActiveInventoryWeaponDefinition==PKMLowpolyWeaponAssets::Definition)
    {
        FString Clip(AssetName);Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip.StartsWith(TEXT("equip"))) Clip=TEXT("equip");
        return LoadObject<UAnimSequence>(nullptr,*PKMLowpolyWeaponAssets::AnimationPath(*Clip));
    }
    if (ActiveInventoryWeaponDefinition == A762WeaponAssets::Definition)
    {
        FString Clip(AssetName);Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip.StartsWith(TEXT("equip"))) Clip=TEXT("equip");
        return LoadObject<UAnimSequence>(nullptr,*A762WeaponAssets::AnimationPath(*Clip));
    }
    if (bUseM16)
    {
        FString Clip(AssetName); Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip == TEXT("equip")) Clip = TEXT("equip_charge");
        return LoadObject<UAnimSequence>(nullptr, *M16WeaponAssets::AnimationPath(*Clip));
    }
    if (bUseDanWesson715)
    {
        FString Clip(AssetName); Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip == TEXT("equip") || Clip == TEXT("equip_charge_empty")) Clip = TEXT("equip_charge");
        return LoadObject<UAnimSequence>(nullptr, *(IsRSH12Weapon()?RSH12WeaponAssets::AnimationPath(*Clip):DanWesson715WeaponAssets::AnimationPath(*Clip)));
    }
    if (bUseM1911)
    {
        FString Clip(AssetName); Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip == TEXT("equip")) Clip = TEXT("equip_charge");
        return LoadObject<UAnimSequence>(nullptr, *(IsPitViperWeapon() ? PitViper2011WeaponAssets::AnimationPath(*Clip) : IsG18Weapon() ? G18WeaponAssets::AnimationPath(*Clip) : M1911WeaponAssets::AnimationPath(*Clip)));
    }
    if (bUseQBZ191)
    {
        FString Clip(AssetName); Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip == TEXT("equip")) Clip = TEXT("equip_charge");
        const TCHAR* Revision=(Clip.Contains(TEXT("reload")) || Clip==TEXT("equip_charge"))?TEXT("Attachments20260913"):TEXT("Refined20260913");
        return LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Weapons/QBZ191/%s/Animations/base/A_QBZ191_%s.A_QBZ191_%s"), Revision, *Clip, *Clip));
    }
    if (bUseASH12)
    {
        FString Clip(AssetName); Clip.RemoveFromStart(TEXT("A_AKM_"));
        if (Clip == TEXT("equip")) Clip = TEXT("equip_charge");
        return LoadObject<UAnimSequence>(nullptr, *ASH12WeaponAssets::AnimationPath(*Clip));
    }
    if (bUsingM4Infima)
    {
        const TCHAR* Clip = nullptr;
        if (FCString::Strcmp(AssetName, TEXT("A_AKM_reload")) == 0) Clip = TEXT("reload");
        else if (FCString::Strcmp(AssetName, TEXT("A_AKM_reload_empty")) == 0) Clip = TEXT("reload_empty");
        else if (FCString::Strcmp(AssetName, TEXT("A_AKM_equip")) == 0) Clip = TEXT("equip_charge");
        if (Clip)
        {
            const FString Path = FString::Printf(TEXT("/Game/Weapons/%s/A_M4_HK416_%s.A_M4_HK416_%s"),
                FCString::Strcmp(Clip, TEXT("reload_empty")) == 0 ? TEXT("M4SlapImpactFinal")
                : (FCString::Strcmp(Clip, TEXT("reload")) == 0 ? TEXT("M4TacticalTossFinal") : TEXT("M4WrapGripFinal")), Clip, Clip);
            UAnimSequence* Animation = LoadObject<UAnimSequence>(nullptr, *Path);
            UE_LOG(LogTemp, Display, TEXT("M4_ANIMATION_AUDIT_ACTIVE clip=%s loaded=%d duration=%.4f"),
                *Path, Animation != nullptr, Animation ? Animation->GetPlayLength() : 0.0f);
            return Animation;
        }
    }
    FString Folder = bUsingM4Infima ? TEXT("M4ContactImpactFinal") : (AKMViewmodel->GetSkeletalMeshAsset() && AKMViewmodel->GetSkeletalMeshAsset()->GetName()==TEXT("SK_AKM_MannyNative") ? TEXT("AKMIntegration/Native") : (bUsingReplacement ? TEXT("AKMReplacement") : TEXT("AKM")));
    if (!bUsingM4Infima && AKMViewmodel->GetSkeletalMeshAsset() && (AKMViewmodel->GetSkeletalMeshAsset()->GetPathName().Contains(TEXT("/AKMIntegration/SourceMatched/")) || AKMViewmodel->GetSkeletalMeshAsset()->GetPathName().Contains(TEXT("/AKMIntegration/WalnutFab/")) || AKMViewmodel->GetSkeletalMeshAsset()->GetPathName().Contains(TEXT("/AKMIntegration/SovietFab/"))))
        Folder = TEXT("AKMIntegration/SourceMatched");
    const bool bCurledReload = bUsingM4Infima && (FCString::Strcmp(AssetName, TEXT("A_AKM_reload")) == 0
        || FCString::Strcmp(AssetName, TEXT("A_AKM_reload_empty")) == 0);
    if (bCurledReload) Folder += TEXT("/ReloadFinger");
    if (!bUsingM4Infima && Folder == TEXT("AKMIntegration/SourceMatched") && FCString::Strcmp(AssetName, TEXT("A_AKM_equip")) == 0)
        Folder = TEXT("AKMIntegration/EquipCharge");
    const FString Path = FString::Printf(TEXT("/Game/Weapons/%s/%s.%s"), *Folder, AssetName, AssetName);
    UAnimSequence* Animation = LoadObject<UAnimSequence>(nullptr, *Path);
    if (bCurledReload && Animation) UE_LOG(LogTemp, Display, TEXT("M4_RELOAD_FINGER_ACTIVE %s"), *Path);
    return Animation;
}

USoundBase* AFPSGAMECharacter::LoadAKMSound(const TCHAR* AssetName)
{
    if (IsNightjarWeapon()) return LoadObject<USoundBase>(nullptr, *NightjarAssets::SoundPath(AssetName));
    if (IsDesertEagleWeapon()) return LoadObject<USoundBase>(nullptr, *DesertEagleAssets::SoundPath(AssetName));
    if(bUseASH12 && AssetName)
    {
        FString Contact(AssetName);
        if(Contact.RemoveFromStart(TEXT("S_AKM_")))
            for(const TCHAR* Key:ASH12MotionAudio::Contacts)
                if(Contact==Key)
                    if(auto* MotionSound=LoadObject<USoundBase>(nullptr,*ASH12MotionAudio::Path(Key)))return MotionSound;
    }
    if(IsTubeShotgunWeapon())
    {
        const TCHAR* Cue=nullptr;
        if(FCString::Strcmp(AssetName,TEXT("S_AKM_Fire"))==0)Cue=TEXT("Fire");
        else if(FCString::Strcmp(AssetName,TEXT("S_AKM_MagOut"))==0
            || FCString::Strcmp(AssetName,TEXT("S_AKM_MagInsert"))==0
            || FCString::Strcmp(AssetName,TEXT("S_AKM_MagSeat"))==0)Cue=TEXT("Reload");
        else if(FCString::Strcmp(AssetName,TEXT("S_AKM_Equip"))==0
            || FCString::Strcmp(AssetName,TEXT("S_AKM_ChargePull"))==0
            || FCString::Strcmp(AssetName,TEXT("S_AKM_ChargeRelease"))==0)Cue=TEXT("Bolt");
        if(IsM870Weapon())
        {
            if(FCString::Strcmp(AssetName,TEXT("S_AKM_ChargePull"))==0)Cue=TEXT("PumpPull");
            else if(FCString::Strcmp(AssetName,TEXT("S_AKM_ChargeRelease"))==0)Cue=TEXT("PumpPush");
            else if(FCString::Strcmp(AssetName,TEXT("S_AKM_Equip"))==0)Cue=TEXT("Equip");
            if(Cue)return LoadObject<USoundBase>(nullptr,*M870WeaponAssets::SoundPath(Cue));
        }
        if(Cue)return LoadObject<USoundBase>(nullptr,*FString::Printf(
            TEXT("/Game/Weapons/Super90/GameDevAudio20261007/S_Super90_%s.S_Super90_%s"),Cue,Cue));
    }
    if (IsPitViperWeapon())
    {
        FString Cue(AssetName); Cue.RemoveFromStart(TEXT("S_AKM_"));
        return LoadObject<USoundBase>(nullptr, *PitViper2011WeaponAssets::SoundPath(Cue));
    }
    if (IsG18Weapon())
    {
        FString Cue(AssetName); Cue.RemoveFromStart(TEXT("S_AKM_"));
        return LoadObject<USoundBase>(nullptr, *G18WeaponAssets::SoundPath(Cue));
    }
    if (LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        // 2026-10-02 用户指派：弹夹（Magazine24）与弹鼓（Drum46）两条换弹路线改干净音源。
        // 弹匣三接触引用 QBZ-191 弹夹/大弹鼓换弹共用的 HK416 磁条音组；缺失时回退现用
        // PKM 接触音并记录路径。拉栓接触不在装载层重定向——装备上膛仍播 PKM，换弹的
        // 拉栓音在换弹站点替换，接触时刻全部保留 201 自己的，不动 201 动画时钟。
        const TCHAR* Contact = nullptr;
        const TCHAR* MagPath = nullptr;
        if (FCString::Strcmp(AssetName, TEXT("S_AKM_MagOut")) == 0)
        {MagPath = TEXT("/Game/Weapons/M4HK416Audio/S_HK416_MagOut.S_HK416_MagOut");Contact = TEXT("BoxOut");}
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_MagInsert")) == 0)
        {MagPath = TEXT("/Game/Weapons/M4HK416Audio/S_HK416_MagInsert.S_HK416_MagInsert");Contact = TEXT("BoxInsert");}
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_MagSeat")) == 0)
        {MagPath = TEXT("/Game/Weapons/M4HK416Audio/S_HK416_MagSeat.S_HK416_MagSeat");Contact = TEXT("BeltSeat");}
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_ChargePull")) == 0) Contact = TEXT("ChargeRearStop");
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_ChargeRelease")) == 0) Contact = TEXT("ChargeFrontStop");
        if (MagPath)
            if (USoundBase* Mag = LoadObject<USoundBase>(nullptr, MagPath)) return Mag;
        if (Contact) return PKMReloadAudio::LoadContact(Contact);
    }
    if (LMG201WeaponAssets::Matches(AKMViewmodel) && FCString::Strcmp(AssetName, TEXT("S_AKM_Fire")) == 0)
        if (auto* Sound = LoadObject<USoundBase>(nullptr, *LMG201WeaponAssets::FireSoundPath(1)))
            return Sound;
    if(SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        // The SVCh has no recorded audio of its own yet, so it plays the accepted
        // SVD 7.62x54R set; its own set can be dropped in by changing this branch.
        if(FCString::Strcmp(AssetName,TEXT("S_AKM_Fire"))==0)
            return LoadObject<USoundBase>(nullptr,*SVDWeaponAssets::FireSoundPath(1));
        if(FCString::Strcmp(AssetName,TEXT("S_AKM_MagOut"))==0 ||
           FCString::Strcmp(AssetName,TEXT("S_AKM_MagInsert"))==0 ||
           FCString::Strcmp(AssetName,TEXT("S_AKM_MagSeat"))==0 ||
           FCString::Strcmp(AssetName,TEXT("S_AKM_ChargePull"))==0 ||
           FCString::Strcmp(AssetName,TEXT("S_AKM_ChargeRelease"))==0)
        {
            FString Cue(AssetName);
            Cue.RemoveFromStart(TEXT("S_AKM_"));
            return LoadObject<USoundBase>(nullptr,*SVDWeaponAssets::MechanicalSoundPath(*Cue));
        }
        return LoadObject<USoundBase>(nullptr,*FString::Printf(TEXT("/Game/Weapons/AKM/Audio/%s.%s"),AssetName,AssetName));
    }
    if (PKMLowpolyWeaponAssets::Matches(AKMViewmodel))
        return LoadObject<USoundBase>(nullptr,*FString::Printf(TEXT("/Game/Weapons/AKM/Audio/%s.%s"),AssetName,AssetName));
    // These rifles reuse the current AKM video cues and original fallbacks.
    if ((AKMSoviet::Matches(AKMViewmodel) || A762WeaponAssets::Matches(AKMViewmodel) || LMG201WeaponAssets::Matches(AKMViewmodel)) &&
        (FCString::Strcmp(AssetName, TEXT("S_AKM_Fire")) == 0 ||
         FCString::Strcmp(AssetName, TEXT("S_AKM_MagOut")) == 0 ||
         FCString::Strcmp(AssetName, TEXT("S_AKM_MagInsert")) == 0 ||
         FCString::Strcmp(AssetName, TEXT("S_AKM_MagSeat")) == 0 ||
         FCString::Strcmp(AssetName, TEXT("S_AKM_ChargePull")) == 0 ||
         FCString::Strcmp(AssetName, TEXT("S_AKM_ChargeRelease")) == 0))
    {
        const FString VideoPath = FString::Printf(TEXT("/Game/Weapons/AKM/VideoAudio20260921/%s.%s"), AssetName, AssetName);
        if (USoundBase* VideoSound = LoadObject<USoundBase>(nullptr, *VideoPath))
            return VideoSound;
    }
    if (bUseM16 && FCString::Strcmp(AssetName, TEXT("S_AKM_Fire")) == 0)
        return LoadObject<USoundBase>(nullptr, M16WeaponAssets::FireSoundPath);
    if (bUseASH12 && FCString::Strcmp(AssetName, TEXT("S_AKM_Fire")) == 0)
        return LoadObject<USoundBase>(nullptr, ASH12WeaponAssets::FireSoundPath);
    if (bUseDanWesson715 && FCString::Strcmp(AssetName, TEXT("S_AKM_CriticalHit")) != 0)
    {
        FString Cue(AssetName); Cue.RemoveFromStart(TEXT("S_AKM_"));
        return LoadObject<USoundBase>(nullptr, *DanWesson715WeaponAssets::SoundPath(Cue));
    }
    if (bUseM1911 && FCString::Strcmp(AssetName, TEXT("S_AKM_Fire")) == 0)
        return LoadObject<USoundBase>(nullptr, TEXT("/Game/Weapons/M1911/Integrated20260913/Audio/S_M1911_Fire.S_M1911_Fire"));
    if (bUsingM4Infima)
    {
        const TCHAR* HKName = nullptr;
        if (FCString::Strcmp(AssetName, TEXT("S_AKM_Fire")) == 0) HKName = TEXT("S_HK416_Fire");
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_Equip")) == 0)
            return LoadObject<USoundBase>(nullptr, TEXT("/Game/Weapons/M4AnimationAuditFinal/S_HK416_Equip.S_HK416_Equip"));
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_MagOut")) == 0) HKName = TEXT("S_HK416_MagOut");
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_MagInsert")) == 0) HKName = TEXT("S_HK416_MagInsert");
        else if (FCString::Strcmp(AssetName, TEXT("S_AKM_MagSeat")) == 0) HKName = TEXT("S_HK416_MagSeat");
        if (HKName)
            return LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Weapons/M4HK416Audio/%s.%s"), HKName, HKName));
    }
    const FString Path = FString::Printf(TEXT("/Game/Weapons/AKM/Audio/%s.%s"), AssetName, AssetName);
    return LoadObject<USoundBase>(nullptr, *Path);
}

bool AFPSGAMECharacter::CanStand() const
{
    if (!bIsCrouched) return true;
    const UCapsuleComponent* Capsule = GetCapsuleComponent();
    const float Radius = Capsule->GetUnscaledCapsuleRadius();
    const FVector TestLocation = GetActorLocation() + FVector(0.0f, 0.0f, StandingCapsuleHalfHeight - Capsule->GetUnscaledCapsuleHalfHeight());
    FCollisionQueryParams Params(SCENE_QUERY_STAT(FPSCanStand), false, this);
    return !GetWorld()->OverlapBlockingTestByProfile(TestLocation, FQuat::Identity, Capsule->GetCollisionProfileName(), FCollisionShape::MakeCapsule(Radius, StandingCapsuleHalfHeight), Params);
}

bool AFPSGAMECharacter::IsTraversing() const { return Traversal && Traversal->IsTraversing(); }
bool AFPSGAMECharacter::IsSpellHandHeld() const
{
    return !(Staff&&Staff->IsEquipped()) && IsLeftHandHeldForCast();
}
bool AFPSGAMECharacter::IsSpellHandBusy() const
{
    if(UBoundCongregateCaptureComponent::IsCaptured(this))return true;
    if(IsDoorPushActive())return true;
    if(Staff&&Staff->IsEquipped())return IsTraversing()||!Staff->CanBeginCast();
    return IsLeftHandBusyForCast();
}
bool AFPSGAMECharacter::IsLeftHandBusyForCast(bool bIgnoreDoorPush) const
{
    if(IsShieldThrowBlockingLeftHand())return true;
    if(IsOffhandReloadTransition())return true;
    if(UBoundCongregateCaptureComponent::IsCaptured(this))return true;
    if(!bIgnoreDoorPush&&IsDoorPushActive())return true;
    if(Staff&&Staff->IsEquipped()&&!Staff->CanBeginCast())return true;
    if(const auto* Potion=FindComponentByClass<UFPSPotionUseComponent>();Potion&&(Potion->IsActive()||Potion->IsReturningBow()))return true;
    if(HasOffhandPistol() && DualPistols->LeftBusy())return true;
    if(IsTraversing() || Traversal->IsWeaponRecovering() || WeaponState!=EAKMWeaponState::Idle || bAimHeld || bIsAiming || ADSProgress>UE_KINDA_SMALL_NUMBER)return true;
    if(RuneSword && RuneSword->IsBusy())return true;
    if(const auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&(Fish->IsActivelyFishing()||Fish->IsEquipping()))return true;
    const auto* Tools=FindComponentByClass<UProductionToolComponent>();
    return Tools && Tools->IsBusy();
}
FString AFPSGAMECharacter::DescribeLeftHandBusy(bool bIgnoreDoorPush) const
{
    // 与 IsLeftHandBusyForCast 逐项同序展开：服务端对远端 pawn 复核时（撞门/E 交互）
    // 这些字段是副本状态，客户端通过而服务端拒收的歧义要能在日志里直接指认。
    TArray<FString> On;
    if(IsShieldThrowBlockingLeftHand())On.Add(TEXT("ShieldThrow"));
    if(!bIgnoreDoorPush&&IsDoorPushActive())On.Add(TEXT("DoorPush"));
    if(Staff&&Staff->IsEquipped())On.Add(Staff->CanBeginCast()
        ?TEXT("StaffEquipped"):FString::Printf(TEXT("StaffNotReady(busy=%d,staffVis=%d,armsVis=%d)"),
            Staff->IsBusy()?1:0,(Staff->AssemblyRoot()&&Staff->AssemblyRoot()->IsVisible())?1:0,
            (Staff->ArmsMesh()&&Staff->ArmsMesh()->IsVisible())?1:0));
    if(const auto* Potion=FindComponentByClass<UFPSPotionUseComponent>();Potion&&Potion->IsActive())On.Add(TEXT("Potion"));
    if(HasOffhandPistol()&&DualPistols&&DualPistols->LeftBusy())On.Add(TEXT("OffhandPistol"));
    if(IsTraversing())On.Add(TEXT("Traversing"));
    if(WeaponState!=EAKMWeaponState::Idle)On.Add(FString::Printf(TEXT("WeaponState=%d"),int32(WeaponState)));
    if(bAimHeld||bIsAiming||ADSProgress>UE_KINDA_SMALL_NUMBER)
        On.Add(FString::Printf(TEXT("Aim(held=%d,aiming=%d,ads=%.2f)"),bAimHeld?1:0,bIsAiming?1:0,ADSProgress));
    if(RuneSword&&RuneSword->IsBusy())On.Add(TEXT("RuneSwordBusy"));
    if(const auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&(Fish->IsActivelyFishing()||Fish->IsEquipping()))On.Add(TEXT("FishingBusy"));
    if(const auto* Tools=FindComponentByClass<UProductionToolComponent>();Tools&&Tools->IsBusy())On.Add(TEXT("ToolBusy"));
    return FString::Join(On,TEXT(","));
}
bool AFPSGAMECharacter::IsCastingWithLeftHand() const
{
    if(IsDoorPushActive())return true;
    if(const auto* Potion=FindComponentByClass<UFPSPotionUseComponent>();Potion&&Potion->IsActive())return true;
    const auto* Magic=FindComponentByClass<UFPSFireballComponent>();
    const auto* Bash=FindComponentByClass<UFPSQuickCombatComponent>();
    return (Magic && Magic->IsOccupyingLeftHand())||(Bash&&Bash->IsOccupyingLeftHand());
}
bool AFPSGAMECharacter::HasOffhandSpellbook() const {return Spellbook&&Spellbook->IsEquipped();}
bool AFPSGAMECharacter::HasOffhandShield() const {return UOffhandShieldComponent::IsEquippedOn(this);}
bool AFPSGAMECharacter::IsOffhandShieldPresented() const {return UOffhandShieldComponent::PresentsLeftHand(this);}
bool AFPSGAMECharacter::IsShieldThrowBlockingLeftHand() const
{
    if(const auto* Shield=UOffhandShieldComponent::Find(this);Shield&&Shield->IsShieldThrowActive())return true;
    if(const auto* PS=GetPlayerState<AColdSteelPlayerState>();PS&&PS->IsServerShieldThrowActive(this))return true;
    return false;
}
bool AFPSGAMECharacter::IsPistolShieldBracedADS() const
{
    if(!bIsAiming||!HasInventoryWeapon()||!IsPistolWeapon()||HasOffhandPistol()||!HasOffhandShield())return false;
    if(IsReloading()||IsOffhandReloadTransition()||IsShieldThrowBlockingLeftHand())return false;
    if(const auto* Guard=UMeleeGuardComponent::Find(this);Guard&&Guard->IsGuardBreakActive())return false;
    if(const auto* Shield=UOffhandShieldComponent::Find(this);
        Shield&&(Shield->IsShieldSlamActive()||Shield->IsShieldChargeActive()||Shield->IsShieldThrowActive()||Shield->IsQuickCombatActive()))return false;
    return true;
}
float AFPSGAMECharacter::GetPistolShieldRecoilMultiplier() const
{
    return IsPistolShieldBracedADS()?0.85f:1.0f;
}
bool AFPSGAMECharacter::IsOffhandSpellbookPresented() const {return Spellbook&&Spellbook->OwnsLeftHand();}
bool AFPSGAMECharacter::IsLeftHandHeldForCast() const { return HasOffhandPistol()||HasOffhandSpellbook(); }
void AFPSGAMECharacter::PrepareForPanelInput()
{
    // Stop repeated input, not the current animation, contact or reload clock.
    bFireHeld=false;bPistolShotPending=false;bBurstTriggerHeld=false;
    GetWorldTimerManager().ClearTimer(FireTimerHandle);
    if(HasOffhandPistol()){DualPistols->Trigger(0,false);DualPistols->Trigger(1,false);}
    if(UnarmedIdle)UnarmedIdle->SetTriggerHeld(false);
    CancelAmmoSelection();
}
void AFPSGAMECharacter::SuspendWeaponForMenu()
{
    CancelOffhandReload();
    InterruptWeaponInspection();
    if(DoorPush)DoorPush->Cancel();
    if(auto* Potion=FindComponentByClass<UFPSPotionUseComponent>())Potion->Cancel();
    if(BipodDeployment)BipodDeployment->Release(true);
    CancelAmmoSelection();
    InterruptReload();
    if(HasOffhandPistol())DualPistols->InterruptReloads();
    // These manual action clocks must also yield before a menu pauses the world.
    // FireReleased below already settles the sword, staff and bow without firing.
    if(auto* Tool=FindComponentByClass<UProductionToolComponent>())Tool->CancelUse();
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsActivelyFishing())Fish->CancelFishing(true);
    if(QuickCombatPistol)QuickCombatPistol->Cancel();
    FireReleased();AimReleased();
    // A menu owns the keyboard from here on, so the preview's key release will never arrive.
    if(auto* Fireball=FindComponentByClass<UFPSFireballComponent>())Fireball->SetAimPreview(false);
    if(auto* Ice=FindComponentByClass<UFPSIceSpikeComponent>())Ice->SetAimPreview(false);
    if(auto* IceWall=FindComponentByClass<UFPSIceWallComponent>())IceWall->SuspendPreview();
    if(auto* Lightning=FindComponentByClass<UFPSLightningComponent>())Lightning->Cancel();
    if(auto* Electric=FindComponentByClass<UFPSElectricMagicComponent>())Electric->CancelPending();
    if(auto* HolyLight=FindComponentByClass<UFPSHolyLightComponent>())HolyLight->Cancel();
    if(auto* Sanctuary=FindComponentByClass<UFPSSanctuaryDomainComponent>())Sanctuary->Cancel();
    if(auto* FireMagic=FindComponentByClass<UFPSFireMagicComponent>())FireMagic->CancelPending();
    if(auto* Blizzard=FindComponentByClass<UFPSBlizzardComponent>())Blizzard->SuspendPreview();
    if(auto* FireTornado=FindComponentByClass<UFPSFireTornadoComponent>())FireTornado->SuspendPreview();
    if(auto* AbsoluteZero=FindComponentByClass<UFPSAbsoluteZeroComponent>())AbsoluteZero->CancelPending();
    if(auto* ThunderJudgment=FindComponentByClass<UFPSThunderJudgmentComponent>())ThunderJudgment->SuspendPreview();
    if(auto* Shield=UOffhandShieldComponent::Find(this)){Shield->CancelShieldSlam();Shield->CancelShieldCharge();Shield->CancelShieldThrow(true);Shield->SetThrowAimPreview(false);}
    if(IsLocallyControlled())if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())Model->CancelSpellAimPreview();
}
bool AFPSGAMECharacter::IsCastBlockingLeftHandAction(bool bIgnoreDoorPush) const
{
    if(IsOffhandReloadTransition())return true;
    if(!bIgnoreDoorPush&&IsDoorPushActive())return true;
    if(const auto* Potion=FindComponentByClass<UFPSPotionUseComponent>();Potion&&Potion->IsActive())return true;
    if(const auto* Bash=FindComponentByClass<UFPSQuickCombatComponent>();Bash&&Bash->IsOccupyingLeftHand())return true;
    // Staff gestures and their queued requests reserve the right hand. Keep
    // the left pistol's trigger/reload free while that staff is casting.
    if(Staff&&Staff->IsEquipped())
    {
        const auto* Magic=FindComponentByClass<UFPSFireballComponent>();
        return Magic&&Magic->IsOccupyingLeftHand();
    }
    return IsSpellGestureBlocking(bIgnoreDoorPush);
}
bool AFPSGAMECharacter::IsSpellGestureBlocking(bool bIgnoreDoorPush) const
{
    if(!bIgnoreDoorPush&&IsDoorPushActive())return true;
    const auto* Magic=FindComponentByClass<UFPSFireballComponent>();
    const auto* Ice=FindComponentByClass<UFPSIceSpikeComponent>();
    if(const auto* IceWall=FindComponentByClass<UFPSIceWallComponent>();IceWall&&IceWall->HasQueuedAction())return true;
    const auto* Lightning=FindComponentByClass<UFPSLightningComponent>();
    if(const auto* Electric=FindComponentByClass<UFPSElectricMagicComponent>();Electric&&Electric->HasQueuedAction())return true;
    const auto* HolyLight=FindComponentByClass<UFPSHolyLightComponent>();
    const auto* Sanctuary=FindComponentByClass<UFPSSanctuaryDomainComponent>();
    if(const auto* FireMagic=FindComponentByClass<UFPSFireMagicComponent>();FireMagic&&FireMagic->HasQueuedAction())return true;
    if(const auto* Blizzard=FindComponentByClass<UFPSBlizzardComponent>();Blizzard&&Blizzard->HasQueuedAction())return true;
    if(const auto* FireTornado=FindComponentByClass<UFPSFireTornadoComponent>();FireTornado&&FireTornado->HasQueuedAction())return true;
    if(const auto* AbsoluteZero=FindComponentByClass<UFPSAbsoluteZeroComponent>();AbsoluteZero&&AbsoluteZero->HasQueuedAction())return true;
    if(const auto* ThunderJudgment=FindComponentByClass<UFPSThunderJudgmentComponent>();ThunderJudgment&&ThunderJudgment->HasQueuedAction())return true;
    return (Magic && Magic->BlocksNewLeftHandAction())||(Ice&&Ice->HasQueuedAction())||(Lightning&&Lightning->HasQueuedAction())||(HolyLight&&HolyLight->HasQueuedAction())||(Sanctuary&&Sanctuary->HasQueuedAction());
}
bool AFPSGAMECharacter::HasInterruptibleSpellCast() const
{
    if(IsSpellGestureBlocking(true))return true;
    if(const auto* FireMagic=FindComponentByClass<UFPSFireMagicComponent>();FireMagic&&FireMagic->IsDragonBreathActive())return true;
    if(const auto* AbsoluteZero=FindComponentByClass<UFPSAbsoluteZeroComponent>();AbsoluteZero&&AbsoluteZero->IsChanneling())return true;
    if(const auto* Electric=FindComponentByClass<UFPSElectricMagicComponent>();Electric&&(Electric->IsCharging()||Electric->IsThunderLancePending()))return true;
    if(const auto* Magic=FindComponentByClass<UFPSFireballComponent>();Magic&&(Magic->IsGestureActive()||Magic->IsAimPreviewActive()))return true;
    if(const auto* Ice=FindComponentByClass<UFPSIceSpikeComponent>();Ice&&Ice->HasQueuedAction())return true;
    return false;
}
void AFPSGAMECharacter::InterruptActiveSpellCasts()
{
    if(IsLocallyControlled())
        if(auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
            Model->CancelSpellAimPreview();
    if(auto* Magic=FindComponentByClass<UFPSFireballComponent>())Magic->InterruptForPriority();
    else
    {
        if(auto* Electric=FindComponentByClass<UFPSElectricMagicComponent>())Electric->CancelPending();
        if(auto* FireMagic=FindComponentByClass<UFPSFireMagicComponent>())FireMagic->CancelPending();
        if(auto* AbsoluteZero=FindComponentByClass<UFPSAbsoluteZeroComponent>())AbsoluteZero->InterruptPending(true);
    }
    if(auto* Ice=FindComponentByClass<UFPSIceSpikeComponent>())Ice->SetAimPreview(false);
    if(auto* IceWall=FindComponentByClass<UFPSIceWallComponent>())IceWall->SuspendPreview();
    if(auto* Blizzard=FindComponentByClass<UFPSBlizzardComponent>())Blizzard->SuspendPreview();
    if(auto* FireTornado=FindComponentByClass<UFPSFireTornadoComponent>())FireTornado->SuspendPreview();
    if(auto* ThunderJudgment=FindComponentByClass<UFPSThunderJudgmentComponent>())ThunderJudgment->SuspendPreview();
    if(auto* Shield=UOffhandShieldComponent::Find(this))Shield->SetThrowAimPreview(false);
    if(Staff&&Staff->IsEquipped()&&Staff->IsBusy())Staff->CancelAction();
}
void AFPSGAMECharacter::ServiceReloadAfterCasting()
{
    if(!bReloadAfterCasting)return;
    if(!bInventoryWeaponReady || (MagazineAmmo>0 && !NeedsReloadCycle())){bReloadAfterCasting=false;return;}
    if(IsCastBlockingLeftHandAction() || IsShieldThrowBlockingLeftHand() || IsWeaponBusy())return;
    if(const auto* H=FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead()){bReloadAfterCasting=false;return;}
    bReloadAfterCasting=false;
    ReloadPressed();
}
bool AFPSGAMECharacter::IsRevolverFireActionPlaying() const
{
    return (IsM24Weapon() || bUseDanWesson715 || IsTubeShotgunWeapon()) && ActiveActionAnimation
        && (ActiveActionAnimation == FireAnimation || ActiveActionAnimation == AimFireAnimation || (IsTubeShotgunWeapon()&&ActiveActionAnimation==PistolFireLastAnimation))
        && GetWorld()->GetTimeSeconds() < LastShotWorldTime + ActionDuration;
}
void AFPSGAMECharacter::ServiceRevolverReloadAfterFire()
{
    if (!bRevolverReloadAfterFire) return;
    if (!bInventoryWeaponReady || (!bUseDanWesson715&&!IsTubeShotgunWeapon()) || MagazineAmmo >= MagazineCapacity
        || (!HasInfiniteReserveAmmo() && ReserveAmmo <= 0))
    {
        bRevolverReloadAfterFire = false;
        return;
    }
    if (const auto* Health = FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        bRevolverReloadAfterFire = false;
        return;
    }
    if (IsRevolverFireActionPlaying() || IsWeaponBusy() || IsCastBlockingLeftHandAction() || IsShieldThrowBlockingLeftHand()) return;
    bRevolverReloadAfterFire = false;
    ReloadPressed();
}
bool AFPSGAMECharacter::IsDualWieldingPistols() const { return DualPistols && DualPistols->IsPair(); }
bool AFPSGAMECharacter::HasOffhandPistol() const { return DualPistols && DualPistols->IsActive(); }
bool AFPSGAMECharacter::IsWeaponFireHeld() const { return HasOffhandPistol()?DualPistols->HasHeldTrigger():bFireHeld; }
bool AFPSGAMECharacter::IsReloading() const { return HasOffhandPistol()?DualPistols->IsReloading():WeaponState == EAKMWeaponState::Reloading || WeaponState == EAKMWeaponState::ReloadingEmpty; }
bool AFPSGAMECharacter::IsDoorPushActive() const {return DoorPush&&DoorPush->IsActive();}
bool AFPSGAMECharacter::IsWeaponBusy(bool bAllowInspection) const
{
    const bool bPumpBusy=IsM870Weapon()&&IsRevolverFireActionPlaying();
    return bPumpBusy || IsWeaponBusyForAim(bAllowInspection);
}
bool AFPSGAMECharacter::IsWeaponBusyForAim(bool bAllowInspection) const
{
    if(IsOffhandReloadTransition())return true;
    const bool bGunBusy=HasOffhandPistol()?DualPistols->IsReloading():
        (WeaponState!=EAKMWeaponState::Idle && !(bAllowInspection && WeaponState==EAKMWeaponState::Inspecting));
    const auto* Fish=FindComponentByClass<UFishingComponent>();
    return IsDoorPushActive() || IsTraversing() || Traversal->IsWeaponRecovering() || (RuneSword && RuneSword->IsBusy()) ||
        (Fish && (Fish->IsActivelyFishing() || Fish->IsEquipping())) ||
        (Staff && Staff->IsEquipped() && Staff->IsBusy()) || bGunBusy ||
        (QuickCombatPistol && QuickCombatPistol->IsOccupyingLeftHand());
}
float AFPSGAMECharacter::HorizontalSpeed() const { return FVector(GetVelocity().X, GetVelocity().Y, 0.0f).Size(); }

float AFPSGAMECharacter::VerticalToHorizontalFOV(float VerticalFOV) const
{
    return FMath::RadiansToDegrees(2.0f * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(VerticalFOV) * 0.5f) * (16.0f / 9.0f)));
}

float AFPSGAMECharacter::LookSensitivityScale() const
{
    // Match screen-space motion across magnification; mouse deltas stay raw (no aim smoothing).
    const float AimVerticalFOV = Bow && Bow->IsEquipped()
        ? Bow->AimVerticalFOV(BaseVerticalFieldOfView) : EffectiveADSVerticalFOV();
    const float Ratio = FMath::Tan(FMath::DegreesToRadians(FMath::Lerp(BaseVerticalFieldOfView, AimVerticalFOV, CameraADSFactor)) * 0.5f)
        / FMath::Tan(FMath::DegreesToRadians(BaseVerticalFieldOfView) * 0.5f);
    float Scale = FMath::Lerp(1.0f, Ratio * ADSMouseSensitivity, CameraADSFactor);
    // Voxel building snaps to 20 cm cells, so full FPS sensitivity overshoots the cell the player is
    // aiming at. Scale the look down while build mode is active; tune live with the console variable.
    if (const auto* PC = Cast<APlayerController>(Controller))
    {
        if (const auto* Builder = GetCachedVoxelBuilder(PC))
        {
            if (Builder->IsBuilding()) Scale *= FMath::Clamp(BuildLookSensitivity.GetValueOnGameThread(), .05f, 1.f);
        }
    }
    return Scale;
}

void AFPSGAMECharacter::StartSprintToFireLock(double StartTime)
{
    if (UAKMFireLanceKineticComponent::AllowsSprintSlideFire(this))
    {
        SprintToFireLeft = 0.f;
        return;
    }
    SprintFireUnlockTime = FMath::Max(SprintFireUnlockTime, StartTime + FMath::Max(0.0f, SprintToFireDuration));
    NextAllowedShotTime = FMath::Max(NextAllowedShotTime, SprintFireUnlockTime);
    SprintToFireLeft = static_cast<float>(FMath::Max(0.0, SprintFireUnlockTime - GetWorld()->GetTimeSeconds()));
}

void AFPSGAMECharacter::ExitSprintForWeapon(double ExitTime)
{
    if (bIsSprinting)
    {
        // A sprint entered in this Tick cannot exit retroactively at an older
        // reload completion time; its own start is the earliest valid boundary.
        StartSprintToFireLock(FMath::Max(SprintStartedAt, ExitTime >= 0.0 ? ExitTime : GetWorld()->GetTimeSeconds()));
        bIsSprinting = false;
    }
}

void AFPSGAMECharacter::UpdateADSPose()
{
    if (bSightCalibrated || !AimAnimation || !AimAnimation->GetSkeleton()) return;
    const FReferenceSkeleton& Ref = AimAnimation->GetSkeleton()->GetReferenceSkeleton();
    const int32 RearIndex = Ref.FindBoneIndex(TEXT("WPN_RearSight"));
    const int32 FrontIndex = Ref.FindBoneIndex(TEXT("WPN_FrontSight"));
    if (RearIndex == INDEX_NONE || FrontIndex == INDEX_NONE) return;
    const auto* SightProfile=IsRSH12Weapon()?WeaponGripProfileFor(EM4SprintGrip::Base):nullptr;
    const auto* SightLayer=SightProfile?SightProfile->Find(AimAnimation):nullptr;
    const auto PositionAtRestAim = [&](int32 BoneIndex)
    {
        FTransform Transform = FTransform::Identity;
        for (int32 Index = BoneIndex; Index != INDEX_NONE; Index = Ref.GetParentIndex(Index))
        {
            FTransform Local;
            AimAnimation->GetBoneTransform(Local, FSkeletonPoseBoneIndex(Index), FAnimExtractContext(0.0, false), false);
            if(SightLayer)SightLayer->ApplyLocal(Ref.GetBoneName(Index),0.f,Local);
            Transform = Transform * Local;
        }
        // Accumulating the full hierarchy includes the FBX root's unit conversion.
        // The resulting component-space position is already in centimetres.
        return Transform.GetLocation() * ViewmodelScale;
    };
    FVector Rear = PositionAtRestAim(RearIndex);
    FVector Front = PositionAtRestAim(FrontIndex);
    FVector SightUp = FVector::UpVector;
    bool bRaisedAKMIrons=false;
    bool bCustomIronOverride=false;
    if (AKMSoviet::Matches(AKMViewmodel))
    {
        FTransform Root = FTransform::Identity;
        for (int32 Index=Ref.FindBoneIndex(TEXT("WPN_root")); Index!=INDEX_NONE; Index=Ref.GetParentIndex(Index))
        {
            FTransform Local;
            AimAnimation->GetBoneTransform(Local,FSkeletonPoseBoneIndex(Index),FAnimExtractContext(0.0,false),false);
            if(SightLayer)SightLayer->ApplyLocal(Ref.GetBoneName(Index),0.f,Local);
            Root=Root*Local;
        }
        FVector RearLocal=AKMSoviet::Rear, FrontLocal=AKMSoviet::Front;
        bRaisedAKMIrons=!bHolographicOptic && AKMBodyExterior::RaisedIronPoints(AKMViewmodel,RearLocal,FrontLocal);
        Rear=Root.TransformPosition(RearLocal)*ViewmodelScale;
        Front=Root.TransformPosition(FrontLocal)*ViewmodelScale;
        SightUp=Root.GetRotation().RotateVector(FVector::UpVector);
    }
    if (SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        // SVD aims down the PSO-1 tube and SVCh down its own iron sights; neither
        // sits at the shared M4 sight bone positions, so each weapon carries its
        // own baked pair (like AKMSoviet above) and supplies the gun's up axis.
        FTransform Root = FTransform::Identity;
        for (int32 Index=Ref.FindBoneIndex(TEXT("WPN_root")); Index!=INDEX_NONE; Index=Ref.GetParentIndex(Index))
        {
            FTransform Local;
            AimAnimation->GetBoneTransform(Local,FSkeletonPoseBoneIndex(Index),FAnimExtractContext(0.0,false),false);
            Root=Root*Local;
        }
        // SVD clips carry their measured ocular/objective marker positions.
        SightUp=Root.GetRotation().RotateVector(FVector::UpVector);
        if (SVCHWeaponAssets::Matches(AKMViewmodel))
        {
            // The SVCh aims down its own iron sights, 537.7 mm apart and 85.9 mm
            // above the bore. The shared WPN_* bones still carry the SVD's baked
            // points, so take the measured pair from the weapon header instead.
            Rear=Root.TransformPosition(SVCHWeaponAssets::RearSight)*ViewmodelScale;
            Front=Root.TransformPosition(SVCHWeaponAssets::FrontSight)*ViewmodelScale;
            SightUp=Root.TransformVectorNoScale(SVCHWeaponAssets::SightUp);
        }
    }
    if (bHolographicOptic)
    {
        FTransform Root = FTransform::Identity;
        const FName OpticBone=HolographicOptic?HolographicOptic->GetAttachSocketName():FName(TEXT("WPN_root"));
        for (int32 Index=Ref.FindBoneIndex(OpticBone); Index!=INDEX_NONE; Index=Ref.GetParentIndex(Index))
        {
            FTransform Local;
            AimAnimation->GetBoneTransform(Local,FSkeletonPoseBoneIndex(Index),FAnimExtractContext(0.0,false),false);
            Root=Root*Local;
        }
        const FTransform Mount=HolographicMount*Root;
        const bool bRailHolographic=AKMSoviet::Matches(AKMViewmodel) && OpticVariant==TEXT("holographic") && AKMRedRidge::RailExterior(AKMViewmodel);
        Rear=Mount.TransformPosition(OpticLocalAimPoint())*ViewmodelScale;
        const bool bNativeHolo=AKMSoviet::Matches(AKMViewmodel) && OpticVariant==TEXT("holographic") && !bRailHolographic;
        Front=Rear+Mount.GetRotation().RotateVector(bNativeHolo?FVector::RightVector:FVector::ForwardVector)*10.f;
        SightUp=Mount.GetRotation().RotateVector(FVector::UpVector);
        if ((HasPhysicalScopeOptic() || bRailHolographic || IsTubeShotgunWeapon() || IsRSH12Weapon() || IsHK416Weapon() || OpticVariant == TEXT("eoth_holographic") || OpticVariant == TEXT("kv_scope_4x")) && HolographicOptic && HolographicOptic->GetStaticMesh())
        {
            const UStaticMesh* OpticMesh=HolographicOptic->GetStaticMesh();
            const auto* R=OpticMesh->FindSocket(TEXT("SightRear"));
            const auto* F=OpticMesh->FindSocket(TEXT("SightFront"));
            const auto* U=OpticMesh->FindSocket(TEXT("SightUp"));
            if (R&&F&&U)
            {
                Rear=Mount.TransformPosition(R->RelativeLocation)*ViewmodelScale;
                Front=Mount.TransformPosition(F->RelativeLocation)*ViewmodelScale;
                SightUp=(Mount.TransformPosition(U->RelativeLocation)*ViewmodelScale-Rear).GetSafeNormal();
            }
        }

    }
    if (!bHolographicOptic)
    {
        FVector LegRear = FVector::ZeroVector, LegFront = FVector::ZeroVector;
        if (A762WeaponAssets::Matches(AKMViewmodel))
        {
            LegRear = A762WeaponAssets::IronRearSight;
            LegFront = A762WeaponAssets::IronFrontSight;
            bCustomIronOverride = true;
        }
        else if (!AKMSoviet::Matches(AKMViewmodel) && LegendaryIronSights::ResolveADSPoints(AKMViewmodel, LegRear, LegFront))
        {
            bCustomIronOverride = true;
        }
        if (bCustomIronOverride)
        {
            FTransform Root = FTransform::Identity;
            for (int32 Index = Ref.FindBoneIndex(TEXT("WPN_root")); Index != INDEX_NONE; Index = Ref.GetParentIndex(Index))
            {
                FTransform Local;
                AimAnimation->GetBoneTransform(Local, FSkeletonPoseBoneIndex(Index), FAnimExtractContext(0.0, false), false);
                Root = Root * Local;
            }
            Rear = Root.TransformPosition(LegRear) * ViewmodelScale;
            Front = Root.TransformPosition(LegFront) * ViewmodelScale;
            SightUp = Root.GetRotation().RotateVector(FVector::UpVector);
        }
    }
    const FVector Axis = (Front - Rear).GetSafeNormal();
    if (Axis.IsNearlyZero() || Rear.ContainsNaN() || Front.ContainsNaN()) return;
    const FQuat Base = GetViewmodelBaseRotation().Quaternion();
    CalibratedADSRotation = FQuat::FindBetweenNormals(Base.RotateVector(Axis), FVector::ForwardVector) * Base;
    // Mapping a single axis leaves roll unconstrained. Align the complete optic
    // frame with camera forward/up so ADS is level without twisting it off the rail.
    if ((UsesMW19RifleMotion() || IsPistolWeapon() || IsHK416Weapon() || IsTubeShotgunWeapon() || bUseQBZ191) && !bHolographicOptic)
    {
        FTransform Root = FTransform::Identity;
        for (int32 Index=Ref.FindBoneIndex(TEXT("WPN_root")); Index!=INDEX_NONE; Index=Ref.GetParentIndex(Index))
        {
            FTransform Local;
            AimAnimation->GetBoneTransform(Local,FSkeletonPoseBoneIndex(Index),FAnimExtractContext(0.0,false),false);
            Root=Root*Local;
        }
        SightUp=Root.GetRotation().RotateVector(IsTubeShotgunWeapon() ? -FVector::RightVector : FVector::UpVector);
    }
    // QBZ191's aim carries about 4.88 degrees of left roll. Its iron sights need
    // the gun-root up axis, just as hip framing does, while retaining their own
    // sight line and eye distance. The location below uses this corrected frame.
    if(UsesMW19RifleMotion() || bRaisedAKMIrons || bCustomIronOverride || bHolographicOptic || IsTubeShotgunWeapon() || IsPistolWeapon() || IsHK416Weapon() || bUseQBZ191 || SVDWeaponAssets::Matches(AKMViewmodel) || SVCHWeaponAssets::Matches(AKMViewmodel))CalibratedADSRotation=FRotationMatrix::MakeFromXZ(Axis,SightUp).ToQuat().Inverse();
    // Keep the revolver at arm's length; its ocular is not a rifle eye box.
    const float EyeDistance = HasHandgunScope() ? 42.f : bHolographicOptic && !IsPistolWeapon() ? (OpticVariant==TEXT("lpvo_1_6x")?28.f:(GetOpticMagnification()>1.f?20.f:26.f)) : ADSRearEyeDistance;
    CalibratedADSLocation = FVector(EyeDistance, 0.0f, 0.0f) - CalibratedADSRotation.RotateVector(Rear);
    bSightCalibrated = true;
    UE_LOG(LogTemp, Display, TEXT("GUNPLAY_ADS_CALIBRATED rear=%s front=%s offset=%s rotation=%s"), *Rear.ToCompactString(), *Front.ToCompactString(), *CalibratedADSLocation.ToCompactString(), *CalibratedADSRotation.Rotator().ToCompactString());
}

float AFPSGAMECharacter::ReloadSourceTime(float RuntimeTime) const
{
    if(IsTubeShotgunWeapon())return Super90ReloadSourceTime(RuntimeTime);
    // Empty MW19 ARs share this clock for the pose, authored camera and foley.
    // M16 has its own grip-specific clips but uses the same R8 contact marks.
    if (bPendingEmptyReload && ActiveActionAnimation && IsReloading()
        && (M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition) || UsesM16Motion()))
    {
        return M4A1MW19Assets::EmptySlapSourceTime(RuntimeTime, FMath::Max(WeaponStateDuration, .01f),
            ActiveActionAnimation->GetPlayLength(), bDrumInstalled);
    }
    if (bUsingM4Infima)
    {
        const UAnimSequence* Clip = ActiveActionAnimation;
        float Phase=FMath::Clamp(RuntimeTime / FMath::Max(WeaponStateDuration, 0.01f), 0.0f, 1.0f);
        if(UsesMW19RifleMotion())return Phase*(Clip ? Clip->GetPlayLength() : 0.0f);
        if(bDrumInstalled&&!bUseQBZ191&&!bUseM16)return M4DrumReloadTiming::SourceSeconds(Phase,bPendingEmptyReload);
        return Phase*(Clip ? Clip->GetPlayLength() : 0.0f);
    }
    const float Length = ActiveActionAnimation ? ActiveActionAnimation->GetPlayLength()
        : (bPendingEmptyReload ? 4.291667f : 3.333333f);
    // AKM contact shaping is already authored into the clips. Stat changes
    // adjust the speed of the entire clip, including its return to the grip.
    const float Fraction = FMath::Clamp(RuntimeTime / FMath::Max(WeaponStateDuration, 0.01f), 0.0f, 1.0f);
    return Fraction * Length;
}

float AFPSGAMECharacter::ReloadRuntimeTime(float SourceTime) const
{
    float Low = 0.0f, High = WeaponStateDuration;
    for (int32 Iteration = 0; Iteration < 20; ++Iteration)
    {
        const float Mid = (Low + High) * 0.5f;
        if (ReloadSourceTime(Mid) < SourceTime) Low = Mid; else High = Mid;
    }
    return (Low + High) * 0.5f;
}

void AFPSGAMECharacter::EmitMechanicalCue(int32 CueIndex)
{
    USoundBase* Sound = MechanicalCueSounds.IsValidIndex(CueIndex) ? MechanicalCueSounds[CueIndex].Get() : nullptr;
    const bool bSourceCueClock = (bUsingM4Infima||UsesMW19RifleMotion()||HasLMG201ClothBox()) && IsReloading();
    const bool bSuper90CueClock = IsTubeShotgunWeapon() && IsReloading();
    const auto CueRuntimeTime = [this,bSourceCueClock,bSuper90CueClock](float Time)
    {
        if(bSuper90CueClock)
        {
            // Feed cues keep an unwrapped clock even when extra shells reuse
            // the last native gesture. Loader/cycle cues keep their own source.
            if(!bSuper90SpeedReload&&!bReloadCycleOnly)return Time/FMath::Max(.001f,Super90ReloadRate);
            // Invert the same source clock used by both hands and the bolt:
            // it includes skipped shell loops and the paced ordinary tail.
            return ReloadRuntimeTime(Time);
        }
        return bSourceCueClock ? ReloadRuntimeTime(Time) : Time;
    };
    const float ScheduledTime = CueRuntimeTime(MechanicalCueTimes[CueIndex]);
    const float Lateness = FMath::Max(0.0f, WeaponStateElapsed - ScheduledTime);
    const bool bPKMReload = (PKMLowpolyWeaponAssets::Matches(AKMViewmodel)) && IsReloading();
    const int32 BoltReleaseCueIndex = HasLMG201ClothBox()?INDEX_NONE:bPKMReload ? (bPendingEmptyReload ? 8 : INDEX_NONE)
        : bUsingM4Infima && !bUseASH12 && !bUseM16 ? 3 : 4;
    const bool bM16ChargeRelease = bUseM16 && bPendingEmptyReload && IsReloading() && CueIndex == BoltReleaseCueIndex;
    // Do not emit an obsolete burst of old contacts after a long game-thread stall.
    const float MW19Gain = (UsesMW19RifleMotion() && MechanicalCueGains.IsValidIndex(CueIndex)) ? MechanicalCueGains[CueIndex] : 1.0f;
    const float ContactVolume = AKMSource::ActionVolume * (UsesMW19RifleMotion() ? MW19Gain
        : (bM16ChargeRelease ? .90f :
            (((bUsingM4Infima || LMG201WeaponAssets::Matches(AKMViewmodel)) && !bUseDanWesson715 && bPendingEmptyReload && CueIndex == BoltReleaseCueIndex) ? 1.25f : 1.0f)));
    // A short clip is still relevant until the next contact (or action end).
    // Using clip duration here dropped the seat click on a 170 ms render hitch.
    const float ContactValidUntil = MechanicalCueTimes.IsValidIndex(CueIndex + 1)
        ? CueRuntimeTime(MechanicalCueTimes[CueIndex + 1])
        : WeaponStateDuration;
    const bool bPlayContact = Sound && (UsesMW19RifleMotion()
        ? (Lateness < FMath::Max(0.25f, Sound->GetDuration()))
        : (((bUsingM4Infima) && !bDrumInstalled)
            ? WeaponStateElapsed < ContactValidUntil
            : Lateness < Sound->GetDuration()));
    const bool bRecordedLoader = (bUseDanWesson715 && IsReloading() && !bRevolverSingleReload)
        || (bSuper90CueClock && bSuper90SpeedReload);
    if (bPlayContact && (!bRecordedLoader || Lateness < Sound->GetDuration()))
    {
        PlayMechanicalSound(Sound, ContactVolume, bRecordedLoader ? Lateness : 0.f);
        if (IsReloading() && A762Amethyst::InstalledOn(AKMViewmodel))
        {
            if (auto* Am = FindComponentByClass<UA762AmethystComponent>())
            {
                if (CueIndex == 0) Am->NotifyReloadMagOut();
                else if (CueIndex == 1) Am->NotifyReloadMagInsert();
            }
        }
    }
    if (bDrumInstalled && FParse::Param(FCommandLine::Get(),TEXT("DrumGripAudit")))
        UE_LOG(LogTemp,Display,TEXT("DRUM_AUDIO: empty=%d index=%d target=%.6f runtime=%.6f late=%.6f sound=%s played=%d"),bPendingEmptyReload,CueIndex,MechanicalCueTimes[CueIndex],WeaponStateElapsed,Lateness,*GetNameSafe(Sound),bPlayContact);
    if (bRunGunplayAcceptance && bUsingM4Infima && !FParse::Param(FCommandLine::Get(), TEXT("EquipFramingAudit")))
    {
        if (bPendingEmptyReload) ++AuditEmptyMechanicalCues; else ++AuditNormalMechanicalCues;
        if (bPendingEmptyReload && CueIndex == BoltReleaseCueIndex) ++AuditBoltReleaseCues;
        AuditMaxMechanicalLateness = FMath::Max(AuditMaxMechanicalLateness, Lateness);
        UE_LOG(LogTemp, Display, TEXT("M4_AUDIO_CUE empty=%d index=%d source=%.6f target=%.6f runtime=%.6f late=%.6f sound=%s played=%d"),
            bPendingEmptyReload, CueIndex, ReloadSourceTime(WeaponStateElapsed), MechanicalCueTimes[CueIndex], WeaponStateElapsed, Lateness, *GetNameSafe(Sound), bPlayContact);
    }
    // PKM's gun/hand impulses are baked; its camera contacts are sampled by
    // WeaponActionCamera. Do not add the M4 index-based impulse to either layer.
    if (!UsesMW19RifleMotion() && !IsTubeShotgunWeapon() && !bUseDanWesson715 && !bPKMReload && !HasLMG201ClothBox() && (CueIndex == 2 || CueIndex == BoltReleaseCueIndex))
    {
        // A seated magazine and released bolt push the whole supported weapon; wrists retain their source pose.
        const float ContactKickScale = bM16ChargeRelease ? .45f : 1.f;
        GunKickPositionVelocity.Z += (CueIndex == 2 ? 0.10f : 0.16f) * ContactKickScale;
        GunKickRotationVelocity.X += (CueIndex == 2 ? -0.08f : 0.14f) * ContactKickScale;
        // M4 contacts now use a separately sampled camera layer. Keep the gun
        // impulse and other weapon families' existing camera behavior.
        if (!(bUsingM4Infima && (bUseM4Infima || bUseM16) && !bUseQBZ191 && !IsPistolWeapon()))
            CameraKickPitchVelocity += 0.018f;
    }
}

void AFPSGAMECharacter::UpdateActionPose(float DeltaSeconds)
{
    if(IsDualWieldingPistols())return;
    if (!GunplayAnimation) return;
    GunplayAnimation->AdsTransClip = nullptr;
    GunplayAnimation->AdsTransTime = 0.f;
    GunplayAnimation->AdsTransAlpha = 0.f;
    GunplayAnimation->GripProfile=WeaponGripProfileFor(ResolveRifleGripProfile());
    const bool bPKMWeapon = PKMLowpolyWeaponAssets::Matches(AKMViewmodel);
    const bool bPKMFeedAction = bPKMWeapon && ActiveActionAnimation
        && (ActiveActionAnimation == FireAnimation || ActiveActionAnimation == AimFireAnimation);
    const double PKMShotAge = bPKMFeedAction ? FMath::Max(0.0, GetWorld()->GetTimeSeconds() - LastShotWorldTime) : 0.0;
    // Keep the final shot's visible feed until its cycle finishes. Ammo and
    // reload eligibility still use the real magazine count immediately.
    const int32 PKMPresentationRounds = bPKMFeedAction && !IsReloading() && PKMShotAge < ActionDuration
        ? FMath::Max(1, MagazineAmmo) : MagazineAmmo;
    PKMLowpolyWeaponAssets::SetSections(AKMViewmodel,IsReloading(),bPendingEmptyReload,
        IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f,bGunsmithInspection?100:PKMPresentationRounds);
    const bool b201Cloth=HasLMG201ClothBox();
    const bool b201FeedAction=b201Cloth && ActiveActionAnimation
        && (ActiveActionAnimation==FireAnimation || ActiveActionAnimation==AimFireAnimation);
    const double Shot201Age=b201FeedAction?FMath::Max(0.0,GetWorld()->GetTimeSeconds()-LastShotWorldTime):0.0;
    const float Feed201SourceTime=ActionStartPosition+static_cast<float>(Shot201Age)*ActionPlayRate;
    const int32 Presentation201Rounds=b201FeedAction && !IsReloading() && Feed201SourceTime<.10f?FMath::Max(1,MagazineAmmo):MagazineAmmo;
    LMG201WeaponAssets::SetMagazineSections(AKMViewmodel,LMG201FeedVisibility,b201Cloth,
        IsReloading(),bPendingEmptyReload,IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f,bGunsmithInspection?125:Presentation201Rounds,bDrumVisual);
    if (auto* View=Cast<UFPSCastingMeshComponent>(AKMViewmodel))
    {
        View->OutgoingBeltDynamics.Configure(bPKMWeapon,IsReloading(),bPendingEmptyReload,
            IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f,MagazineAmmo,MagazineCapacity,
            bPKMFeedAction,ActionStartPosition+static_cast<float>(PKMShotAge)*ActionPlayRate,bGunsmithInspection);
        View->LMG201BeltDynamics.Configure(b201Cloth,IsReloading(),bPendingEmptyReload,
            IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f,MagazineAmmo,
            b201FeedAction,Feed201SourceTime,LastShotWorldTime,bGunsmithInspection);
    }
    // GripLayer56: clips routed through the grip layer play their base version; the gunplay graph
    // layers each channel with its reference pair (ADS: aim, otherwise idle).
    const int32 GripMode=GripLayerMode();
    // Mode 1: idle / aim / fire / aim_fire (offline identical to the family clips). Mode 2 preview
    // adds equip and reloads (sprint in UpdateMovement); inspect and quick melee stay per grip.
    GunplayAnimation->EmptySlapClip = nullptr;
    GunplayAnimation->EmptySlapWeight = 0.f;
    const auto GripRouted=[this,GripMode](UAnimSequence* Clip)
    {
        return Clip&&GripFamilyClip(Clip)&&((GripMode>=2&&Clip!=InspectAnimation)||(GripMode>=1&&(Clip==IdleAnimation
            ||Clip==AimAnimation||Clip==FireAnimation||Clip==AimFireAnimation)));
    };
    const auto DrumPose=[this,&GripRouted](UAnimSequence* Clip)->UAnimSequence*
    {
        if(!GripRouted(Clip))
        {
            if(HasAngledForegrip())if(const auto* Support=ForegripAnimations.Find(Clip))return Support->Get();
            if(HasCantedForegrip())if(const auto* Support=CantedGripAnimations.Find(Clip))return Support->Get();
            if(HasVerticalForegrip())if(const auto* Support=VerticalGripAnimations.Find(Clip))return Support->Get();
            if(HasPrismHandstop())if(const auto* Support=PrismGripAnimations.Find(Clip))return Support->Get();
        }
        if(bDrumInstalled)if(const auto* Support=DrumSupportAnimations.Find(Clip))return Support->Get();
        return Clip;
    };
    bool bPistolWorkbench = false;
    if (IsPistolWeapon() && GetGameInstance())
    {
        const auto* Gunsmith = GetGameInstance()->GetSubsystem<UGunsmithSystem>();
        const auto* Profile = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        bPistolWorkbench = Gunsmith && Gunsmith->IsOpen() && Profile && Profile->Equipped()
            && Profile->Equipped()->InstanceId == Gunsmith->Instance();
    }
    // The workbench presents an assembled, closed-slide pistol independently of
    // ammunition. Closing it restores the live empty/action pose on the next tick.
    const bool PistolEmpty = bUseM1911 && !bPistolWorkbench && (MagazineAmmo == 0 || NeedsReloadCycle())
        && (!IsReloading() || ReloadSourceTime(WeaponStateElapsed) < M1911Source::SlideRelease);
    const bool bMW19Empty = UsesMW19RifleMotion() && !bGunsmithInspection && MW19IdleEmptyAnimation
        && (MagazineAmmo == 0 || NeedsReloadCycle())
        && (!IsReloading() || ReloadSourceTime(WeaponStateElapsed) < M4A1MW19Assets::BoltClosedTime(bDrumInstalled));
    GunplayAnimation->IdleClip = PistolEmpty ? PistolIdleEmptyAnimation.Get()
        : bMW19Empty ? MW19IdleEmptyAnimation.Get()
        : DrumPose(IdleAnimation);
    // DrumPose lazily initializes foregrip animation profiles on first tick after a swap;
    // ensure GripProfile reflects any profile loaded above before TickAnimation evaluates Frame 0.
    if (!GunplayAnimation->GripProfile)
        GunplayAnimation->GripProfile = WeaponGripProfileFor(ResolveRifleGripProfile());
    RifleHipFraming.SelectIdle(GunplayAnimation->IdleClip,GunplayAnimation->GripProfile);
    GunplayAnimation->AimClip=PistolEmpty ? PistolAimEmptyAnimation.Get() : DrumPose(AimAnimation);
    GunplayAnimation->BaseTime = FeedbackTime;
    GunplayAnimation->AimAlpha = WeaponADSFactor;
    GunplayAnimation->SprintClip = PistolEmpty ? PistolSprintEmptyAnimation : PistolSprintAnimation;
    GunplayAnimation->SprintTime = GunplayAnimation->SprintClip
        ? PistolSprintPhase / (2.f * PI) * GunplayAnimation->SprintClip->GetPlayLength() : 0.f;
    GunplayAnimation->SprintAlpha = IsPistolWeapon() && !bPistolWorkbench && !IsTraversing()
        && !IsCastBlockingLeftHandAction() ? PistolLocomotionAlpha : 0.f;
    GunplayAnimation->SprintLoopClip = nullptr;
    GunplayAnimation->SprintLoopAlpha = 0.f;
    GunplayAnimation->SprintLoopTime = 0.f;
    const auto* Sprint = !IsPistolWeapon() && bInventoryWeaponReady
        ? FindComponentByClass<UM4TacticalSprintComponent>() : nullptr;
    const bool bTacticalSprintActive = Sprint && Sprint->OwnsPose() && Sprint->PoseProgress() > 0.f;
    // Native walk/run is only the non-tactical locomotion channel. Replacing
    // SprintClip after Apply mixed its two-handed run with the one-handed loop
    // and skipped the authored left-arm release/return, including grip layers.
    if(IsTubeShotgunWeapon() && !bTacticalSprintActive)
    {
        GunplayAnimation->SprintClip=bIsSprinting?Super90RunAnimation:Super90WalkAnimation;
        const float Length=GunplayAnimation->SprintClip?GunplayAnimation->SprintClip->GetPlayLength():1.f;
        GunplayAnimation->SprintTime=FMath::Fmod(FeedbackTime,FMath::Max(.01f,Length));
        GunplayAnimation->SprintAlpha=!IsWeaponBusy()&&!IsTraversing()&&!IsCastBlockingLeftHandAction()
            ? FMath::Clamp(HorizontalSpeed()/100.f,0.f,1.f)*(1.f-WeaponADSFactor):0.f;
    }
    // Keep entry and return under the same owner until progress reaches zero,
    // just as on M4/AKM/QBZ191; releasing Shift must not switch back mid-return.
    if(Sprint && (!IsTubeShotgunWeapon() || bTacticalSprintActive))Sprint->Apply(*GunplayAnimation);
    if (UsesMW19RifleMotion() && !bGunsmithInspection && bInventoryWeaponReady)
        UpdateMW19LocomotionAndTransitions(DeltaSeconds);
    if (const auto* FLKinetic = FindComponentByClass<UAKMFireLanceKineticComponent>(); FLKinetic && FLKinetic->IsLanceThrustPresenting())
    {
        GunplayAnimation->SprintAlpha = 0.f;
        GunplayAnimation->SprintLoopAlpha = 0.f;
        GunplayAnimation->AdsTransClip = nullptr;
        GunplayAnimation->AdsTransAlpha = 0.f;
    }
    if (ActiveActionAnimation)
    {
        if (auto* FLKinetic = FindComponentByClass<UAKMFireLanceKineticComponent>(); FLKinetic && FLKinetic->IsLanceThrustPresenting())
        {
            const bool bOldFireTail = !IsWeaponBusy()
                && (ActiveActionAnimation == FireAnimation || ActiveActionAnimation == AimFireAnimation || ActiveActionAnimation == MW19FireLastAnimation)
                && ShotsFired <= FLKinetic->LanceThrustStartedAtShotsFired();
            if (bOldFireTail)
            {
                ActiveActionAnimation = nullptr;
                ActionElapsed = ActionDuration = 0.f;
            }
            else
                FLKinetic->CancelThrustPresentation();
        }
    }
    if (ActiveActionAnimation)
    {
        // A reload can start during input, before this frame's Tick. Adding
        // DeltaSeconds counts time before that input and used to retire the
        // animation early (especially on a hitch) while firing stayed locked.
        const bool bFireAction = ActiveActionAnimation == FireAnimation || ActiveActionAnimation == AimFireAnimation || ActiveActionAnimation == MW19FireLastAnimation || ActiveActionAnimation == PistolFireLastAnimation || ActiveActionAnimation == PistolAimFireLastAnimation;
        const bool bQuickCombatAction = WeaponState == EAKMWeaponState::QuickCombat;
        // Pit Viper's fast slide cycle shares the actual shot clock; input may
        // arrive after the interval covered by this frame's DeltaSeconds.
        if ((bUseDanWesson715 || bPKMWeapon || IsPitViperWeapon() || IsTubeShotgunWeapon()
            || bUseASH12 || UsesMW19RifleMotion()
            || RifleAxialRecoil::ForWeapon(ActiveInventoryWeaponDefinition)!=RifleAxialRecoil::EProfile::None) && bFireAction)
            ActionElapsed = static_cast<float>(FMath::Max(0.0, GetWorld()->GetTimeSeconds() - LastShotWorldTime));
        else if (bQuickCombatAction || IsReloading() || WeaponState == EAKMWeaponState::Inspecting || ((bUsingM4Infima || bUseQBZ191 || IsPistolWeapon() || UsesMW19RifleMotion()) && WeaponState == EAKMWeaponState::Equipping)) ActionElapsed = WeaponStateElapsed;
        else ActionElapsed += DeltaSeconds;
        const float BlendScale = IsReloading() ? 1.f / FMath::Max(0.01f, ActionPlayRate) : 1.f;
        const float EquipBlendRate = WeaponState == EAKMWeaponState::Equipping && IsRSH12Weapon() ? FMath::Max(.01f,ActionPlayRate) : 1.f;
        const float BlendOut = (bFireAction ? 0.028f : (IsPistolWeapon() && IsReloading() ? 0.025f : 0.10f)) * BlendScale / EquipBlendRate;
        // SVCH's authored clip includes the existing entry/recovery result.
        // Blending those local chains a second time separates the palm from
        // the grip. One authored pose owns contact until its exact idle end.
        const bool bAuthoredSVCHQuick = bQuickCombatAction && SVCHWeaponAssets::Matches(AKMViewmodel);
        const bool bInstantFireIn = UsesMW19RifleMotion() && bFireAction;
        const float In = (bAuthoredSVCHQuick || bInstantFireIn || ActionBlendIn <= UE_SMALL_NUMBER) ? 1.f
            : FMath::Clamp((ActionElapsed-(IsReloading()?ReloadResumeElapsed:0.f)) / (ActionBlendIn * BlendScale), 0.0f, 1.0f);
        const float Out = bAuthoredSVCHQuick ? 1.f : bQuickCombatAction
            ? QuickCombatRecovery::RemainingWeight(ActionElapsed, ActionDuration, QuickCombatRecovery::IdleHandoffStart)
            : FMath::Clamp((ActionDuration - ActionElapsed) / BlendOut, 0.0f, 1.0f);
        GunplayAnimation->ActionClip = DrumPose(ActiveActionAnimation);
        // Each SVCH family preserves its native magazine/left-bolt contacts and
        // adds only the attachment release/regrip. Fall back to the factory layer.
        if(SVCHWeaponAssets::Matches(AKMViewmodel)
            && (ActiveActionAnimation==ReloadAnimation || ActiveActionAnimation==ReloadEmptyAnimation))
        {
            auto* ReloadProfile=WeaponGripProfileFor(ResolveRifleGripProfile());
            if(!ReloadProfile || !ReloadProfile->Find(ActiveActionAnimation))
                ReloadProfile=WeaponGripProfileFor(EM4SprintGrip::Base);
            if(ReloadProfile && ReloadProfile->Find(ActiveActionAnimation))
            {
                GunplayAnimation->ActionClip=ActiveActionAnimation;
                GunplayAnimation->ActionGripProfile=ReloadProfile;
            }
        }
        GunplayAnimation->ActionAlpha = FMath::Min(In, Out);
        if (RifleReloadHandoff::Supports(ActiveInventoryWeaponDefinition) && IsReloading())
        {
            // Share the framing's source clock/end without shortening the
            // authored hand-return arc. IdleClip/GripIdle already select the
            // installed grip and magazine; BaseTime keeps breathing continuous.
            const auto Handoff = RifleReloadHandoff::ForWeapon(ActiveInventoryWeaponDefinition,
                bPendingEmptyReload, bDrumInstalled, ReloadSourceTime(WeaponStateDuration));
            GunplayAnimation->ActionAlpha = FMath::Min(In,
                Handoff.PoseWeight(ReloadSourceTime(WeaponStateElapsed)));
        }
        // Both prop sets have different parked poses. Fade only into the reload;
        // its authored grip return hands off to idle without blending props through the gun.
        if ((bPKMWeapon||HasLMG201ClothBox()) && IsReloading()) GunplayAnimation->ActionAlpha=In;
        // Reload11 authors the 201 grip return in the clip. Do not also blend its
        // new box/belt back toward the parked idle props during the last frames.
        // The equip starts below the view and ends at the exact family idle.
        // Blending against visible idle would shorten the authored lifting arc.
        if (bPKMWeapon && WeaponState == EAKMWeaponState::Equipping && ActiveActionAnimation == EquipAnimation)
            GunplayAnimation->ActionAlpha=1.0f;
        // At the end of a feed, identical visible belt units occupy the prior
        // unit's slot. Fading indexed bones back to idle would reverse the feed.
        // The source starts at idle and finishes its recoil before the handoff.
        if (bPKMFeedAction) GunplayAnimation->ActionAlpha=1.0f;
        float SourceTime = ActionStartPosition + ActionElapsed * ActionPlayRate;
        if (IsReloading()) SourceTime = ReloadSourceTime(WeaponStateElapsed);
        else if (WeaponState == EAKMWeaponState::Equipping && !EquipAnimation)
            SourceTime = ActionStartPosition + FMath::Max(0.0f, ActionElapsed - 0.18f);
        GunplayAnimation->ActionTime = FMath::Min(SourceTime, ActiveActionAnimation->GetPlayLength());
        if (IsReloading() && bPendingEmptyReload && bDrumInstalled && !bGunsmithInspection
            && ActiveActionAnimation == DrumReloadEmptyAnimation && ReloadEmptyAnimation
            && (M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition) || UsesM16Motion()))
        {
            // The drum tail is resampled and has different bolt keys. Read the
            // equipped rifle's resident normal take without restarting the action.
            const auto Strike = M4A1MW19Assets::EmptySlap(SourceTime, true);
            UAnimSequence* Reference = ReloadEmptyAnimation.Get();
            if (Strike.Weight > 0.f && GunplayAnimation->ActionClip
                && Reference->GetSkeleton() == GunplayAnimation->ActionClip->GetSkeleton()
                && Reference->GetPlayLength() >= Strike.Seconds)
            {
                GunplayAnimation->EmptySlapClip = Reference;
                GunplayAnimation->EmptySlapTime = Strike.Seconds;
                // M16's fitted hand starts returning to the foregrip at f96.
                // Release it before the two grip paths diverge. The authored
                // camera and the f88-94 impact stay on the common clock.
                GunplayAnimation->EmptySlapWeight = UsesM16Motion()
                    ? Strike.Weight * (1.f - FMath::SmoothStep(94.f / 60.f, 96.f / 60.f, Strike.Seconds))
                    : Strike.Weight;
            }
        }
        if (!IsReloading() && ActionElapsed >= ActionDuration)
        {
            ActiveActionAnimation = nullptr;
            GunplayAnimation->ActionAlpha = 0.0f;
        }
    }
    else
    {
        GunplayAnimation->ActionClip = nullptr;
        GunplayAnimation->ActionAlpha = 0.0f;
        if (!bGunsmithInspection && bInventoryWeaponReady && !HasOffhandPistol() && !IsTraversing() && !IsCastBlockingLeftHandAction()
            && AKMRedRidge::InstalledOn(AKMViewmodel))
        {
            if (const auto* FLKinetic = FindComponentByClass<UAKMFireLanceKineticComponent>(); FLKinetic && FLKinetic->IsLanceThrustPresenting())
            {
                UAnimSequence* LanceClip = nullptr;
                float LanceTime = 0.f;
                float LanceAlpha = 0.f;
                bool bLanceHit = false;
                if (FLKinetic->EvaluateLanceThrustPose(WeaponADSFactor, LanceClip, LanceTime, LanceAlpha, bLanceHit, bIsAiming) && LanceClip)
                {
                    GunplayAnimation->ActionClip = LanceClip;
                    GunplayAnimation->ActionTime = LanceTime;
                    GunplayAnimation->ActionAlpha = LanceAlpha;
                }
            }
        }
    }
    if (bPistolWorkbench) GunplayAnimation->ActionAlpha = 0.0f;
    // GripLayer56 channels: each routed base channel is layered with its reference pair before
    // blending, so per-grip clips still in use (quick melee, mode-1 reloads) blend correctly.
    {
        UAnimSequence* ActionBase = GunplayAnimation->ActionAlpha > 0.f
            ? (ActiveActionAnimation ? ActiveActionAnimation.Get() : GunplayAnimation->ActionClip.Get()) : nullptr;
        UAnimSequence* AimRefBase = UsesMW19RifleMotion() ? IdleAnimation.Get() : AimAnimation.Get();
        GunplayAnimation->GripIdleBase = IdleAnimation;
        GunplayAnimation->GripIdleFamily = GripMode ? GripFamilyClip(IdleAnimation) : nullptr;
        GunplayAnimation->GripAimBase = AimRefBase;
        GunplayAnimation->GripAimFamily = GripMode ? GripFamilyClip(AimRefBase) : nullptr;
        GunplayAnimation->bGripIdle = GripRouted(IdleAnimation) && !PistolEmpty;
        GunplayAnimation->bGripAim = GripRouted(AimAnimation) && !PistolEmpty;
        GunplayAnimation->bGripSprint = GripMode >= 2;
        GunplayAnimation->bGripAction = !GunplayAnimation->ActionGripProfile && ActionBase
            && GunplayAnimation->ActionClip == ActionBase && GripRouted(ActionBase);
        GunplayAnimation->bGripActionAim = !UsesMW19RifleMotion() && ActionBase && (ActionBase == AimAnimation || ActionBase == AimFireAnimation);
        GunplayAnimation->bActionIsAimFire = ActionBase && (ActionBase == AimFireAnimation || ActionBase == PistolAimFireLastAnimation);
    }
    if(BipodDeployment)BipodDeployment->ApplyHandPose(*GunplayAnimation);
    GunplayAnimation->bM24ModularStock = IsM24Weapon() && SniperSkeletonStock::UsesM24DirectStock(StockAttachment);
    GunplayAnimation->bRevolver = bUseDanWesson715;
    GunplayAnimation->RevolverLiveRounds = bPistolWorkbench ? MagazineCapacity : MagazineAmmo;
    GunplayAnimation->RevolverCartridges = bPistolWorkbench ? MagazineCapacity : RevolverCaseCount;
    if (bUseDanWesson715 && IsReloading() && !bPistolWorkbench && !bReloadCycleOnly)
    {
        const float SourceSeconds = ReloadSourceTime(WeaponStateElapsed);
        if (bRevolverSingleReload)
        {
            const float Local = SourceSeconds - DanWesson715WeaponAssets::SingleLoopBegin(bPendingEmptyReload);
            const int32 Index = FMath::FloorToInt(Local / DanWesson715WeaponAssets::SingleStep);
            if (Index >= 0 && Index < RevolverReloadCount && Local - Index * DanWesson715WeaponAssets::SingleStep >= DanWesson715WeaponAssets::SingleVisible)
            {
                // The new cartridge is visible in the hand before it is seated.
                const int32 Visible = RevolverReloadStartLive + Index + 1;
                GunplayAnimation->RevolverLiveRounds = FMath::Max(MagazineAmmo, Visible);
                GunplayAnimation->RevolverCartridges = FMath::Max(RevolverCaseCount, Visible);
            }
        }
        else
        {
            const float NormalSeconds = SourceSeconds * (bPendingEmptyReload ? DanWesson715WeaponAssets::NormalReload / DanWesson715WeaponAssets::EmptyReload : 1.f);
            const bool RoundsShown=NormalSeconds>=DanWesson715WeaponAssets::RoundsVisible;
            if (RoundsShown)
            {
                const int32 Loaded = HasInfiniteReserveAmmo() ? MagazineCapacity : FMath::Min(MagazineCapacity, MagazineAmmo + ReserveAmmo);
                GunplayAnimation->RevolverLiveRounds = Loaded;
                GunplayAnimation->RevolverCartridges = Loaded;
            }
        }
    }
    if (bMW19ActiveSemiClip)
    {
        if (bIsSprinting || ActiveActionAnimation != MW19SemiOnAnimation && ActiveActionAnimation != MW19SemiOffAnimation)
        {
            if (bIsSprinting && (ActiveActionAnimation == MW19SemiOnAnimation || ActiveActionAnimation == MW19SemiOffAnimation))
                ActiveActionAnimation = nullptr;
            bMW19ActiveSemiClip = false;
            MW19SemiClipElapsed = 0.f;
        }
        else
        {
            MW19SemiClipElapsed = ActionElapsed;
        }
    }
}

void AFPSGAMECharacter::UpdateMW19LocomotionAndTransitions(float DeltaSeconds)
{
    if (!GunplayAnimation) return;
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
    // 1. Authored MW19 ADS-in / ADS-out transition overlay (smooth bell weight in grip-space; disabled while firing so fire/fire_ads own aim transitions cleanly).
    const bool bFireOverlayActive = bFireHeld || (ActiveActionAnimation
        && (ActiveActionAnimation == FireAnimation || ActiveActionAnimation == AimFireAnimation || ActiveActionAnimation == MW19FireLastAnimation));
    if (MW19AdsTransitionAge >= 0.f)
    {
        MW19AdsTransitionAge += Dt * FMath::Max(0.1f, ADSActionRate);
        UAnimSequence* AdsClip = bMW19AdsTransitionIn ? MW19AdsInAnimation.Get() : MW19AdsOutAnimation.Get();
        const float TargetDur = FMath::Max(0.08f, bMW19AdsTransitionIn ? ADSInDuration : ADSOutDuration);
        const float U = MW19AdsTransitionAge / TargetDur;
        if (AdsClip && U < 1.f && !IsWeaponBusy() && !bIsSprinting && !IsTraversing() && !bFireOverlayActive)
        {
            const float Bell = FMath::SmoothStep(0.f, 0.22f, U) * (1.f - FMath::SmoothStep(0.76f, 1.f, U));
            GunplayAnimation->AdsTransClip = AdsClip;
            GunplayAnimation->AdsTransTime = FMath::Clamp(U, 0.f, 1.f) * AdsClip->GetPlayLength();
            GunplayAnimation->AdsTransAlpha = 0.55f * Bell;
        }
        else
        {
            MW19AdsTransitionAge = -1.f;
        }
    }

    // 2. Airborne jump / freefall_loop / jump_land state machine.
    const bool bAirborne = GetCharacterMovement() && GetCharacterMovement()->IsFalling()
        && !IsTraversing() && !bIsSliding;
    if (bAirborne && !bMW19WasAirborne)
    {
        MW19AirPhase = 1;
        MW19AirAge = 0.f;
        MW19LandAge = -1.f;
    }
    else if (bAirborne)
    {
        MW19AirAge += Dt;
        if (MW19AirPhase == 1 && MW19JumpAnimation && MW19AirAge >= MW19JumpAnimation->GetPlayLength())
        {
            MW19AirPhase = 2;
            MW19AirAge = 0.f;
        }
    }
    else if (bMW19WasAirborne)
    {
        MW19AirPhase = 3;
        MW19LandAge = 0.f;
    }
    else if (MW19AirPhase == 3)
    {
        MW19LandAge += Dt;
        if (!MW19JumpLandAnimation || MW19LandAge >= MW19JumpLandAnimation->GetPlayLength())
        {
            MW19AirPhase = 0;
            MW19LandAge = -1.f;
        }
    }
    bMW19WasAirborne = bAirborne;

    // 3. Walk / jog / jog_out & jump presentation on the locomotion channel when tactical sprint is inactive.
    const auto* Sprint = FindComponentByClass<UM4TacticalSprintComponent>();
    const bool bTacticalSprintActive = Sprint && Sprint->OwnsPose() && Sprint->PoseProgress() > UE_SMALL_NUMBER;
    if (bTacticalSprintActive)
    {
        // Tactical sprint owns the locomotion channel; clear walk/jog weights so exit eases cleanly out of idle[0].
        MW19WalkWeight = 0.f;
        MW19JogWeight = 0.f;
        MW19JogOutTimer = -1.f;
        return;
    }
    const float Speed = HorizontalSpeed();
    const bool bAllowLoco = !IsWeaponBusy() && !IsTraversing()
        && !IsCastBlockingLeftHandAction() && !bIsSliding && !IsDodging();
    const float HipWeight = FMath::Clamp(1.f - WeaponADSFactor, 0.f, 1.f);
    if (!bAllowLoco || HipWeight <= UE_SMALL_NUMBER)
    {
        MW19WalkWeight = FMath::Lerp(MW19WalkWeight, 0.f, 1.f - FMath::Exp(-14.f * Dt));
        MW19JogWeight = FMath::Lerp(MW19JogWeight, 0.f, 1.f - FMath::Exp(-14.f * Dt));
        MW19JogOutTimer = -1.f;
        return;
    }

    // Priority A: authored jump / freefall / land poses
    if (MW19AirPhase == 1 && MW19JumpAnimation)
    {
        const float Len = FMath::Max(0.05f, MW19JumpAnimation->GetPlayLength());
        GunplayAnimation->SprintClip = MW19JumpAnimation;
        GunplayAnimation->SprintTime = FMath::Min(MW19AirAge, Len);
        GunplayAnimation->SprintAlpha = FMath::SmoothStep(0.f, 0.08f, MW19AirAge) * HipWeight;
        GunplayAnimation->SprintLoopClip = nullptr;
        GunplayAnimation->SprintLoopAlpha = 0.f;
        return;
    }
    if (MW19AirPhase == 2 && MW19FreefallLoopAnimation)
    {
        const float Len = FMath::Max(0.05f, MW19FreefallLoopAnimation->GetPlayLength());
        GunplayAnimation->SprintClip = MW19FreefallLoopAnimation;
        GunplayAnimation->SprintTime = FMath::Fmod(MW19AirAge, Len);
        GunplayAnimation->SprintAlpha = HipWeight;
        GunplayAnimation->SprintLoopClip = nullptr;
        GunplayAnimation->SprintLoopAlpha = 0.f;
        return;
    }
    if (MW19AirPhase == 3 && MW19JumpLandAnimation)
    {
        const float Len = FMath::Max(0.05f, MW19JumpLandAnimation->GetPlayLength());
        const float InW = FMath::SmoothStep(0.f, 0.05f, MW19LandAge);
        const float OutW = 1.f - FMath::SmoothStep(FMath::Max(0.05f, Len - 0.14f), Len, MW19LandAge);
        GunplayAnimation->SprintClip = MW19JumpLandAnimation;
        GunplayAnimation->SprintTime = FMath::Min(MW19LandAge, Len);
        GunplayAnimation->SprintAlpha = InW * OutW * HipWeight;
        GunplayAnimation->SprintLoopClip = nullptr;
        GunplayAnimation->SprintLoopAlpha = 0.f;
        return;
    }

    // Priority B: phase-locked walk_loop / jog_loop / seamless jog_out (suppressed smoothly during fire).
    const bool bMoving = !bFireOverlayActive && Speed > 25.f && GroundLocomotionWeight > 0.05f;
    const float TargetJog = (bMoving && Speed >= 200.f) ? FMath::Clamp((Speed - 185.f) / 130.f, 0.f, 1.f) : 0.f;
    const float TargetWalk = (bMoving && TargetJog < 0.99f) ? FMath::Clamp((Speed - 20.f) / 110.f, 0.f, 1.f) * (1.f - TargetJog) : 0.f;
    const float WalkLen = MW19WalkLoopAnimation ? FMath::Max(0.1f, MW19WalkLoopAnimation->GetPlayLength()) : 3.75f;
    const float JogLen = MW19JogLoopAnimation ? FMath::Max(0.1f, MW19JogLoopAnimation->GetPlayLength()) : 2.42f;
    if (!bFireOverlayActive && MW19JogWeight > 0.45f && Speed < 45.f && MW19JogOutTimer < 0.f && MW19JogOutAnimation && MW19JogLoopAnimation)
    {
        MW19JogOutTimer = 0.f;
        MW19JogOutFromTime = FMath::Fmod(MW19WalkPhase, 1.f) * JogLen;
        MW19JogOutStartWeight = FMath::Clamp(MW19WalkWeight + MW19JogWeight, 0.f, 1.f);
    }
    if (Speed > 65.f || bFireOverlayActive)
        MW19JogOutTimer = -1.f;

    const float SmoothAlpha = 1.f - FMath::Exp(-(bFireOverlayActive ? 18.f : 10.f) * Dt);
    MW19WalkWeight = FMath::Lerp(MW19WalkWeight, TargetWalk, SmoothAlpha);
    MW19JogWeight = FMath::Lerp(MW19JogWeight, TargetJog, SmoothAlpha);

    // Both walk_loop (3.75s) and jog_loop (2.42s) carry 4 full gait cycles:
    // advance one shared normalized cycle phase [0, 1) so blends are 100% in-phase!
    const float TotalMove = FMath::Clamp(MW19WalkWeight + MW19JogWeight, 0.f, 1.f);
    const float JogShare = TotalMove > 0.01f ? FMath::Clamp(MW19JogWeight / TotalMove, 0.f, 1.f) : 0.f;
    const float CycleLen = FMath::Lerp(WalkLen, JogLen, JogShare);
    const float RefSpeed = FMath::Lerp(200.f, 337.5f, JogShare);
    const float RateScale = FMath::Clamp(Speed / FMath::Max(RefSpeed, 1.f), 0.55f, 1.25f);
    MW19WalkPhase = FMath::Fmod(MW19WalkPhase + (Dt * RateScale) / CycleLen, 1.f);
    MW19JogPhase = MW19WalkPhase * JogLen;

    if (MW19JogOutTimer >= 0.f && MW19JogOutAnimation)
    {
        MW19JogOutTimer += Dt;
        const float Len = FMath::Max(0.05f, MW19JogOutAnimation->GetPlayLength());
        if (MW19JogOutTimer >= Len)
        {
            MW19JogOutTimer = -1.f;
            MW19WalkWeight = 0.f;
            MW19JogWeight = 0.f;
        }
        else
        {
            // Keep SprintAlpha continuous (never dropping to 0 on frame 1!) while crossfading jog_loop -> jog_out in grip space.
            const float OutW = 1.f - FMath::SmoothStep(FMath::Max(0.08f, Len - 0.12f), Len, MW19JogOutTimer);
            const float CrossW = FMath::SmoothStep(0.f, 0.10f, MW19JogOutTimer);
            if (MW19JogLoopAnimation && CrossW < 0.999f)
            {
                GunplayAnimation->SprintClip = MW19JogLoopAnimation;
                GunplayAnimation->SprintTime = FMath::Clamp(MW19JogOutFromTime, 0.f, JogLen);
                GunplayAnimation->SprintLoopClip = MW19JogOutAnimation;
                GunplayAnimation->SprintLoopTime = MW19JogOutTimer;
                GunplayAnimation->SprintLoopAlpha = CrossW;
            }
            else
            {
                GunplayAnimation->SprintClip = MW19JogOutAnimation;
                GunplayAnimation->SprintTime = MW19JogOutTimer;
                GunplayAnimation->SprintLoopClip = nullptr;
                GunplayAnimation->SprintLoopAlpha = 0.f;
            }
            GunplayAnimation->SprintAlpha = MW19JogOutStartWeight * OutW * HipWeight;
            return;
        }
    }

    if (TotalMove > 0.01f && (MW19WalkLoopAnimation || MW19JogLoopAnimation))
    {
        const float WalkSample = MW19WalkPhase * WalkLen;
        const float JogSample = MW19WalkPhase * JogLen;
        if (MW19WalkLoopAnimation && MW19JogLoopAnimation && JogShare > 0.005f && JogShare < 0.995f)
        {
            GunplayAnimation->SprintClip = MW19WalkLoopAnimation;
            GunplayAnimation->SprintTime = WalkSample;
            GunplayAnimation->SprintLoopClip = MW19JogLoopAnimation;
            GunplayAnimation->SprintLoopTime = JogSample;
            GunplayAnimation->SprintLoopAlpha = JogShare;
        }
        else if (JogShare >= 0.995f && MW19JogLoopAnimation)
        {
            GunplayAnimation->SprintClip = MW19JogLoopAnimation;
            GunplayAnimation->SprintTime = JogSample;
            GunplayAnimation->SprintLoopClip = nullptr;
            GunplayAnimation->SprintLoopAlpha = 0.f;
        }
        else
        {
            UAnimSequence* ActiveWalk = MW19WalkLoopAnimation ? MW19WalkLoopAnimation.Get() : MW19JogLoopAnimation.Get();
            GunplayAnimation->SprintClip = ActiveWalk;
            GunplayAnimation->SprintTime = (ActiveWalk == MW19WalkLoopAnimation) ? WalkSample : JogSample;
            GunplayAnimation->SprintLoopClip = nullptr;
            GunplayAnimation->SprintLoopAlpha = 0.f;
        }
        GunplayAnimation->SprintAlpha = TotalMove * HipWeight;
    }
}

void AFPSGAMECharacter::AdvanceSpring(FVector& Position, FVector& Velocity, float Stiffness, float Damping, float DeltaSeconds)
{
    const float Half = Damping * 0.5f;
    const float Frequency = FMath::Sqrt(FMath::Max(KINDA_SMALL_NUMBER, Stiffness - Half * Half));
    const float Decay = FMath::Exp(-Half * DeltaSeconds);
    const float Sine = FMath::Sin(Frequency * DeltaSeconds) / Frequency;
    const float Cosine = FMath::Cos(Frequency * DeltaSeconds);
    const float C0 = Decay * (Cosine + Half * Sine), C1 = Decay * Sine;
    const float C2 = -Decay * Stiffness * Sine, C3 = Decay * (Cosine - Half * Sine);
    const FVector OldPosition = Position;
    Position = OldPosition * C0 + Velocity * C1;
    Velocity = OldPosition * C2 + Velocity * C3;
}

void AFPSGAMECharacter::AdvanceSpring(float& Position, float& Velocity, float Stiffness, float Damping, float DeltaSeconds)
{
    const float Half = Damping * 0.5f;
    const float Frequency = FMath::Sqrt(FMath::Max(KINDA_SMALL_NUMBER, Stiffness - Half * Half));
    const float Decay = FMath::Exp(-Half * DeltaSeconds);
    const float Sine = FMath::Sin(Frequency * DeltaSeconds) / Frequency;
    const float Cosine = FMath::Cos(Frequency * DeltaSeconds);
    const float C0 = Decay * (Cosine + Half * Sine), C1 = Decay * Sine;
    const float C2 = -Decay * Stiffness * Sine, C3 = Decay * (Cosine - Half * Sine);
    const float OldPosition = Position;
    Position = OldPosition * C0 + Velocity * C1;
    Velocity = OldPosition * C2 + Velocity * C3;
}
