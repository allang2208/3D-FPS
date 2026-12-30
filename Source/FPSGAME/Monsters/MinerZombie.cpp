#include "MinerZombie.h"
#include "MonsterMeleeFootwork.h"
#include "HammerMinerZombie.h"
#include "ForemanSkillVFX.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "HumanoidRagdollBudget.h"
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
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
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

    // Restrained mine-family movement audio: prevents Chase-bark spam & rapid double-accent footstep overlap!
    ChaseSoundCooldown = 9.0f;
    ChaseSoundVolume = 0.34f;
    ChaseSoundPitchMin = 0.76f;
    ChaseSoundPitchMax = 0.84f;
    StepStrideDistanceCM = 98.f;
    MinStepIntervalSeconds = 0.44f;
    StepSoundVolume = 0.26f;
    StepPitchMin = 0.91f;
    StepPitchMax = 1.05f;
    StepFalloffDistanceCM = 720.f;
    if (BodyVoice)
    {
        BodyVoice->VolumeMultiplier = IdleVoiceVolume;
        BodyVoice->bOverrideAttenuation = true;
        BodyVoice->AttenuationOverrides.bAttenuate = true;
        BodyVoice->AttenuationOverrides.bSpatialize = true;
        BodyVoice->AttenuationOverrides.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
        BodyVoice->AttenuationOverrides.AttenuationShapeExtents = FVector(120.f, 0.f, 0.f);
        BodyVoice->AttenuationOverrides.FalloffDistance = IdleVoiceFalloffCM;
    }
    if (StepVoice)
    {
        StepVoice->AttenuationOverrides.FalloffDistance = StepFalloffDistanceCM;
    }
    // Sync swing SFX with actual downswing inside SetAttackAnimationTime rather than frame-0 windup!
    AttackSound = nullptr;

    if (GetMesh())
    {
        GetMesh()->bEnableUpdateRateOptimizations = true;
    }

    MinerHelmet = CreateDefaultSubobject<USecurityHatComponent>(TEXT("MinerHelmet"));
    // Equipment registers before AlignVisual assigns the skeleton. Bind only in AttachEquipment.
    MinerHelmet->SetupAttachment(GetMesh());
    MinerHelmet->HeadBone = TEXT("Head");
    MinerHelmet->bEnableHelmetHitbox = true;
    MinerHelmet->bOwnerHandlesDetach = true;
    MinerHelmet->bReceivesDecals = false;
    MinerHelmet->SetVisibleInRayTracing(false);
    MinerHelmet->bAffectDistanceFieldLighting = false;
    MinerHelmet->SetCullDistance(5000.f);

    HeadlampLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadlampLight"));
    HeadlampLight->SetupAttachment(MinerHelmet);
    HeadlampLight->SetRelativeLocation(FVector(16.2f, 0.f, 4.2f));
    HeadlampLight->SetRelativeRotation(FRotator(-12.f, 0.f, 0.f));

    PrimaryWeaponMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryWeaponMesh"));
    PrimaryWeaponMesh->SetupAttachment(GetMesh());
    PrimaryWeaponMesh->SetMobility(EComponentMobility::Movable);
    PrimaryWeaponMesh->BodyInstance.bAutoWeld = false;
    PrimaryWeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PrimaryWeaponMesh->SetGenerateOverlapEvents(false);
    PrimaryWeaponMesh->SetCanEverAffectNavigation(false);
    PrimaryWeaponMesh->bReceivesDecals = false;
    PrimaryWeaponMesh->SetVisibleInRayTracing(false);
    PrimaryWeaponMesh->bAffectDistanceFieldLighting = false;
    PrimaryWeaponMesh->SetCullDistance(5000.f);

    ConfigureEquipmentLights();
}

void AMinerZombie::GatherSharedBasePaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base.SK_MinerZombie_Base")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Death.A_MinerZombie_Death")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Death_B.A_MinerZombie_Death_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Hit.A_MinerZombie_Hit")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Hit_B.A_MinerZombie_Hit_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Stagger.A_MinerZombie_Stagger")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Stagger_B.A_MinerZombie_Stagger_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerHelmet.SM_MinerHelmet")));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MineZombie_Idle.S_MineZombie_Idle")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/FreeGameSoundsVol1/SFX/Pickaxe_Strike_Metal_Vein/Pickaxe_Strike_Metal_Vein_01.Pickaxe_Strike_Metal_Vein_01")));
    }
}

void AMinerZombie::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    GatherSharedBasePaths(Out, bIncludeVisuals);
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle.A_MinerZombie_Idle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_B.A_MinerZombie_Idle_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_C.A_MinerZombie_Idle_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk.A_MinerZombie_Walk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_B.A_MinerZombie_Walk_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_C.A_MinerZombie_Walk_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack.A_MinerZombie_Attack")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack_B.A_MinerZombie_Attack_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack_C.A_MinerZombie_Attack_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Emerge.A_MinerZombie_Emerge")));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerPickaxe.SM_MinerPickaxe")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body.M_MinerZombie_Body")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head.M_MinerZombie_Head")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand.M_MinerZombie_Hand")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Slam.S_MinerZombie_Slam")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Death.S_MinerZombie_Death")));
    }
}

void AMinerZombie::EnsureCommonMinerAudioAndAI()
{
    // ANurseZombie sets AIControllerClass = AMonsterAIController::StaticClass() (whose Behavior is nullptr).
    // Always upgrade base AAIController / AMonsterAIController to BP_MonsterAIController_C so BT_Monster runs!
    if (!AIControllerClass || AIControllerClass == AAIController::StaticClass() || AIControllerClass == AMonsterAIController::StaticClass())
    {
        if (UClass* AIClass = LoadClass<AAIController>(nullptr, TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")))
        {
            AIControllerClass = AIClass;
        }
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (!NurseIdleSound)
            NurseIdleSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MineZombie_Idle.S_MineZombie_Idle"));
        if (!HelmetDeflectSound)
            HelmetDeflectSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/FreeGameSoundsVol1/SFX/Pickaxe_Strike_Metal_Vein/Pickaxe_Strike_Metal_Vein_01.Pickaxe_Strike_Metal_Vein_01"));
    }
}

void AMinerZombie::EnsureMinerSharedBodyAndBaseClips()
{
    if (!VisualMesh)
        VisualMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base.SK_MinerZombie_Base"));
    if (MinerHelmet && !MinerHelmet->GetStaticMesh())
    {
        if (UStaticMesh* HelmetAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Props/SM_MinerHelmet.SM_MinerHelmet")))
            MinerHelmet->SetStaticMesh(HelmetAsset);
    }
    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.AddUnique(Seq); };
    if (!DeathClip)
    {
        UAnimSequence* Death = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Death.A_MinerZombie_Death"));
        UAnimSequence* DeathB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Death_B.A_MinerZombie_Death_B"));
        DeathClip = Death;
        AddIfValid(DeathVariants, Death); AddIfValid(DeathVariants, DeathB);
    }
    if (!HitReactionClip)
    {
        UAnimSequence* Hit = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Hit.A_MinerZombie_Hit"));
        UAnimSequence* HitB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Hit_B.A_MinerZombie_Hit_B"));
        HitReactionClip = Hit;
        AddIfValid(HitVariants, Hit); AddIfValid(HitVariants, HitB);
    }
    if (!StaggerClip)
    {
        UAnimSequence* Stagger = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Stagger.A_MinerZombie_Stagger"));
        UAnimSequence* StaggerB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Stagger_B.A_MinerZombie_Stagger_B"));
        StaggerClip = Stagger;
        AddIfValid(StaggerVariants, Stagger); AddIfValid(StaggerVariants, StaggerB);
    }
}

void AMinerZombie::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();
    EnsureMinerSharedBodyAndBaseClips();

    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.AddUnique(Seq); };
    if (!IdleClip)
    {
        UAnimSequence* Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle.A_MinerZombie_Idle"));
        UAnimSequence* IdleB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_B.A_MinerZombie_Idle_B"));
        UAnimSequence* IdleC = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_C.A_MinerZombie_Idle_C"));
        IdleClip = Idle;
        AddIfValid(IdleVariants, Idle); AddIfValid(IdleVariants, IdleB); AddIfValid(IdleVariants, IdleC);
    }
    if (!WalkClip)
    {
        UAnimSequence* Walk = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk.A_MinerZombie_Walk"));
        UAnimSequence* WalkB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_B.A_MinerZombie_Walk_B"));
        UAnimSequence* WalkC = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_C.A_MinerZombie_Walk_C"));
        WalkClip = Walk;
        AddIfValid(WalkVariants, Walk); AddIfValid(WalkVariants, WalkB); AddIfValid(WalkVariants, WalkC);
    }
    if (!AttackClip)
    {
        UAnimSequence* Attack = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack.A_MinerZombie_Attack"));
        UAnimSequence* AttackB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack_B.A_MinerZombie_Attack_B"));
        UAnimSequence* AttackC = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Attack_C.A_MinerZombie_Attack_C"));
        AttackClip = Attack;
        AddIfValid(AttackVariants, Attack); AddIfValid(AttackVariants, AttackB); AddIfValid(AttackVariants, AttackC);
    }
    if (!EmergeClip)
        EmergeClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Emerge.A_MinerZombie_Emerge"));

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (PrimaryWeaponMesh && !PrimaryWeaponMesh->GetStaticMesh())
        {
            if (UStaticMesh* PickaxeAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Props/SM_MinerPickaxe.SM_MinerPickaxe")))
                PrimaryWeaponMesh->SetStaticMesh(PickaxeAsset);
        }
        if (!MinerBodyMaterial)
            MinerBodyMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body.M_MinerZombie_Body"));
        if (!MinerHeadMaterial)
            MinerHeadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head.M_MinerZombie_Head"));
        if (!MinerHandMaterial)
            MinerHandMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand.M_MinerZombie_Hand"));
        if (!StepSoundA)
        {
            if (USoundBase* WalkSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")))
                { StepSoundA = WalkSfx; StepSoundB = WalkSfx; }
        }
        if (!SwingAttackSound)
            SwingAttackSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Slam.S_MinerZombie_Slam"));
        if (!NurseDeathSound)
            NurseDeathSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Death.S_MinerZombie_Death"));
    }

    AlignVisual();
    AttachEquipment();
}

void AMinerZombie::PostInitializeComponents()
{
    EnsureAssetsLoaded();
    Super::PostInitializeComponents();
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
        if (!MinerHelmet->IsDropped() && MinerHelmet->GetAttachSocketName() != TEXT("Head"))
            MinerHelmet->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("Head"));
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
        if (!bPrimaryWeaponDropped && PrimaryWeaponMesh->GetAttachSocketName() != TEXT("RightHand"))
            PrimaryWeaponMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("RightHand"));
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
    EnsureAssetsLoaded();
    AlignVisual();
    AttachEquipment();
}

void AMinerZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMinerZombie, ReplicatedDeathPushDir);
    DOREPLIFETIME(AMinerZombie, ReplicatedDeathVariant);
    DOREPLIFETIME(AMinerZombie, ReplicatedDeathHitZone);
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
    EnsureAssetsLoaded();
    if (!Combat->HitClip && HitReactionClip) Combat->HitClip = HitReactionClip;
    if (!Combat->DizzyClip && StaggerClip) Combat->DizzyClip = StaggerClip;
    AlignVisual();
    AttachEquipment();

    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
    if (BodyVoice && !bIsDedicated)
    {
        BodyVoice->SetVolumeMultiplier(IdleVoiceVolume);
        BodyVoice->SetPitchMultiplier(FMath::FRandRange(IdleVoicePitchMin, IdleVoicePitchMax));
        BodyVoice->AttenuationOverrides.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
        BodyVoice->AttenuationOverrides.FalloffDistance = IdleVoiceFalloffCM;
    }

    Super::BeginPlay();

    if (BodyVoice)
    {
        if (bIsDedicated)
        {
            BodyVoice->Stop();
            BodyVoice->SetSound(nullptr);
            BodyVoice->SetComponentTickEnabled(false);
        }
        else if (BodyVoice->Sound && State != ENurseState::Dead)
        {
            const float RawDuration = BodyVoice->Sound->Duration;
            const float LoopSpan = (RawDuration > 0.5f && RawDuration < 120.f) ? RawDuration : 7.8f;
            if (BodyVoice->IsPlaying()) BodyVoice->Stop();
            BodyVoice->Play(FMath::FRandRange(0.f, LoopSpan * 0.92f));
        }
    }
    if (StepVoice && bIsDedicated)
    {
        StepVoice->Stop();
        StepVoice->SetSound(nullptr);
        StepVoice->SetComponentTickEnabled(false);
    }

    if (GetNetMode() == NM_DedicatedServer && HeadlampLight)
    {
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetComponentTickEnabled(false);
    }
    // Keep server AlwaysTickPoseAndRefreshBones for authoritative bone hitboxes, while off-screen clients skip 55-bone tick!
    if (!HasAuthority() && GetMesh())
    {
        GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    }
    // Reconcile after AlignVisual and the base animation initialisation. Initial
    // replication may have arrived before either had a usable anim instance.
    if (bEmerging) OnRep_Emerging();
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
    if (!HasActorBegunPlay() && !IsActorBeginningPlay()) return;
    if (bEmerging && State != ENurseState::Dead)
    {
        const float AlreadyElapsed = (EmergeStartServerTime > 0.f)
            ? FMath::Clamp(float(CurrentSyncedServerTime() - double(EmergeStartServerTime)), 0.f, EmergeDuration)
            : 0.f;
        EmergeElapsed = AlreadyElapsed;
        // Always seek the actual pose, but do not replay the eruption at the end.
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
        if (EmergeElapsed<EmergeDuration-.35f) SpawnEmergeBlackSmoke();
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
    // Keep pre-ragdoll death animation grounded on slopes/steps/airborne kills instead of popping/hovering mid-air!
    if (State == ENurseState::Dead && !bRagdollActive && GetMesh() && !GetMesh()->IsSimulatingPhysics())
    {
        UpdatePreRagdollDeathGrounding(DeltaSeconds, ShouldMoveActorForPreRagdollDeathGrounding());
        if (GetNetMode() != NM_DedicatedServer) UpdateEquipmentVisuals(DeltaSeconds);
        return;
    }
    // Non-authority client Powered Ragdoll V3 decay & handoff speed limiter (retired to 0.00ms upon FreezeDeathRagdoll).
    if (State == ENurseState::Dead && bRagdollActive && !HasAuthority() && GetMesh() && GetMesh()->IsSimulatingPhysics())
    {
        MonsterRagdollPhysics::AdvancePoweredDeathAnim(GetMesh(), ClientMuscleDecay, DeltaSeconds);
        MonsterRagdollPhysics::LimitHandoffSpeed(GetMesh(), ClientRagdollHandoff, DeltaSeconds);
        if (ClientMuscleDecay.bEnabled)
        {
            const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(GetMesh(), TEXT("Hips"), ClientMuscleDecay, 32.f);
            MonsterRagdollPhysics::UpdateMuscleDecay(GetMesh(), ClientMuscleDecay, DeltaSeconds, bTorsoOnFloor);
        }
        return;
    }
    if (bEmerging && State != ENurseState::Dead)
    {
        EmergeElapsed = !HasAuthority() && EmergeStartServerTime>0.f
            ? FMath::Clamp(float(CurrentSyncedServerTime()-double(EmergeStartServerTime)),0.f,EmergeDuration)
            : EmergeElapsed+DeltaSeconds;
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
    // Instant visual anti-moonwalk guard (Listen-Host, Standalone & Remote Clients; zero extra RPCs!):
    // Whenever Chase ground speed drops below 18 cm/s for >= 0.16s (capsule contact, rock block, micro-stall, steering),
    // smoothly crossfade the visual animation to IdleClip WITHOUT fighting authoritative BT State (so BT cannot ping-pong it back
    // to WalkClip on the next tick while still stationary!). Resumes WalkClip immediately once ground speed >= 26 cm/s.
    if (ShouldRunLowSpeedChaseGuard() && State == ENurseState::Chase && !(Knockdown && Knockdown->IsControlling()))
    {
        const auto* MinerAI = Cast<AMonsterAIController>(GetController());
        const bool bSteeringRecovery = MinerAI && MinerAI->IsActivelySteering();
        const float Speed2D = GetVelocity().Size2D();
        if (GetNetMode() != NM_DedicatedServer)
        {
            if (Speed2D < 18.f)
            {
                VisualLowSpeedChaseSeconds += DeltaSeconds;
                if (VisualLowSpeedChaseSeconds >= 0.16f && !bChaseVisualIdle)
                {
                    bChaseVisualIdle = true;
                    if (auto* Animation = GetBlendedAnimation(); Animation && IdleClip)
                    {
                        FMonsterClipTransition Settings;
                        Settings.bContinueOutgoingLoop = true;
                        Settings.InitialPlayRate = 1.f;
                        Animation->TransitionTo(IdleClip, true, false, 0.15f, Settings);
                        Animation->SetLocomotionRate(1.f);
                    }
                }
            }
            else if (Speed2D >= 26.f)
            {
                VisualLowSpeedChaseSeconds = 0.f;
                if (bChaseVisualIdle)
                {
                    bChaseVisualIdle = false;
                    if (auto* Animation = GetBlendedAnimation(); Animation && WalkClip)
                    {
                        UAnimSequence* ResumeWalk = !WalkVariants.IsEmpty()
                            ? PickRandomVariant(WalkVariants, WalkClip, LastWalkVariant)
                            : WalkClip.Get();
                        FMonsterClipTransition Settings;
                        Settings.bContinueOutgoingLoop = true;
                        Settings.InitialPlayRate = FMath::Clamp(Speed2D / FMath::Max(1.f, AnimationWalkSpeed), 0.20f, 2.2f);
                        Animation->TransitionTo(ResumeWalk, true, false, 0.16f, Settings);
                    }
                }
            }
        }
        // Authority stall guard (gives NavigateMinerTo's 0.72s local bypass enough window before clearing locomotion state)
        if (Speed2D < 16.f && !bSteeringRecovery)
        {
            LowSpeedChaseSeconds += DeltaSeconds;
            if (LowSpeedChaseSeconds >= 0.95f && HasAuthority())
            {
                if (Combat) Combat->SetLocomotion(false);
            }
        }
        else
        {
            LowSpeedChaseSeconds = 0.f;
        }
    }
    else
    {
        LowSpeedChaseSeconds = 0.f;
        VisualLowSpeedChaseSeconds = 0.f;
        bChaseVisualIdle = false;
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
    // Align vertical delta with MonsterBTNodes MaxVertDelta (145 cm) so cave ramps/stairs never cause "AtGoal=true yet CanAttack=false"!
    return D <= TriggerDist && FMath::Abs(Aim.Z - GetActorLocation().Z) <= 145.f && HasMeleeSight(Victim);
}

float AMinerZombie::MinerCombatStoppingRange() const
{
    if (APawn* TargetPawn = CombatTarget(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
        return 108.f; // Strictly above body-envelope sum (46 + 42 + 20 cm) while sidestepping around cover!
    const float BaseDist = MonsterCombatTuning::AttackDistance(AttackRange);
    // Leave 18 cm of approach tolerance inside the -10 cm trigger. Keep the
    // closer obstructed approach above so corners never count as arrival.
    return FMath::Max(108.f, BaseDist - 28.f);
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
    if (!bDetached || bHelmetCapsuleAdapted || State == ENurseState::Dead || bRagdollActive) return;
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
    {
        bChaseVisualIdle = false;
        VisualLowSpeedChaseSeconds = 0.f;
        // Avoid redundant Recovery -> Idle crossfade reset when already looping an Idle clip smoothly!
        if (bLoop && State == ENurseState::Idle && Animation->bLooping && Animation->ActiveClip &&
            (Animation->ActiveClip == IdleClip || IdleVariants.Contains(Animation->ActiveClip)))
        {
            return;
        }
        FMonsterClipTransition Settings;
        Settings.bContinueOutgoingLoop = true;
        if (bLoop && State == ENurseState::Chase)
        {
            const float SpeedRatio = GetVelocity().Size2D() / FMath::Max(1.f, AnimationWalkSpeed);
            Settings.InitialPlayRate = FMath::Clamp(SpeedRatio, 0.14f, 2.2f);
        }
        const float BlendSec = bLoop ? FMath::Max(0.20f, AnimationBlendSeconds) : AnimationBlendSeconds;
        Animation->TransitionTo(Clip, bLoop, !bLoop, BlendSec, Settings);
    }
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
    if (bChaseVisualIdle) return;
    if (auto* Animation = GetBlendedAnimation())
    {
        // Track physical ground velocity smoothly down to 0.14x while braking (0.16s stationary guard crossfades cleanly into Idle!).
        const float SpeedRatio = GetVelocity().Size2D() / FMath::Max(1.f, AnimationWalkSpeed);
        Animation->SetLocomotionRate(FMath::Clamp(SpeedRatio, 0.14f, 2.2f));
    }
}

bool AMinerZombie::HasMeleeSight(const AActor* Actor) const
{
    if (!IsValid(Actor) || !GetWorld()) return false;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(MinerMeleeSight), false, this);
    Params.AddIgnoredActor(Actor);
    Params.AddIgnoredActor(MonsterTargeting::ContactBody(Cast<APawn>(Actor)));
    TArray<AActor*> Attached;
    Actor->GetAttachedActors(Attached, true, true);
    if (!Attached.IsEmpty()) Params.AddIgnoredActors(Attached);

    const FVector Aim = VillageDefenseCombat::Aim(Actor, GetActorLocation());
    auto RayClear = [&](const FVector& Start) -> bool
    {
        FHitResult Hit;
        if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, Aim, ECC_Visibility, Params)) return true;
        const AActor* Blocker = Hit.GetActor();
        if (!Blocker) return false;
        // Ignore target's owned/attached equipment actors, fellow monsters, and low floor event props (e.g. Red Event #13 ore sack)!
        if (Blocker == Actor || Blocker->GetOwner() == Actor || Blocker->GetAttachParentActor() == Actor) return true;
        if (const auto* BlockerPawn = Cast<APawn>(Blocker); BlockerPawn && !BlockerPawn->IsPlayerControlled() && BlockerPawn->FindComponentByClass<UMonsterCombatComponent>())
            return true;
        if (Blocker->GetClass()->GetFName() == FName(TEXT("DungeonRandomEventNode")))
            return true;
        return false;
    };
    // Test chest height (+48 cm = 140 cm above floor, clears low mine-tunnel timber beams!) with eye-height (+76 cm) fallback!
    return RayClear(GetActorLocation() + FVector(0.f, 0.f, 48.f))
        || RayClear(GetActorLocation() + FVector(0.f, 0.f, 76.f));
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
    if (Offset.Size2D() > EffectiveReach || FMath::Abs(Offset.Z) > 145.f ||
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
    const float LockAt = ContactTime - FMath::Min(.055f,.14f*ContactTime);
    if (!bMinerMeleeConsumed && IsA<AHammerMinerZombie>())
        MonsterMeleeSpacing::Beat(this, CombatTarget(), Previous, Current, ContactTime, MonsterMeleeSpacing::EStep::Assist);
    if (!bMinerMeleeConsumed && Previous < LockAt && !IsA<AHammerMinerZombie>() &&
        IsValid(CombatTarget()) && HasMeleeSight(CombatTarget()))
        MonsterMeleeSpacing::WindupStep(this, CombatTarget(), Previous, Current, LockAt,
            MonsterCombatTuning::AttackDistance(AttackRange) - 43.f, FMath::Min(50.f, 125.f * LockAt));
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
    IncomingHitBone = NAME_None;
    if (Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& PtEvent = static_cast<const FPointDamageEvent&>(Event);
        IncomingHitDirection = PtEvent.ShotDirection;
        IncomingHitBone = PtEvent.HitInfo.BoneName;
        if (IncomingHitBone.IsNone() && MinerHelmet && PtEvent.HitInfo.GetComponent() == MinerHelmet)
            IncomingHitBone = TEXT("Head");
    }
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
    const FTransform Release = Prop->GetComponentTransform();
    FVector Linear = GetVelocity() * 0.5f;
    FVector Angular = FVector::ZeroVector;
    if (const auto* Hand = GetMesh()->GetBodyInstance(HandBone); Hand && Hand->IsInstanceSimulatingPhysics())
    {
        Linear = Hand->GetUnrealWorldVelocityAtPoint(Release.GetLocation());
        Angular = Hand->GetUnrealWorldAngularVelocityInRadians();
    }
    Prop->BodyInstance.bAutoWeld = false;
    Prop->SetMobility(EComponentMobility::Movable);
    Prop->SetUsingAbsoluteRotation(false);
    Prop->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    Prop->SetWorldTransform(Release, false, nullptr, ETeleportType::TeleportPhysics);
    Prop->SetCollisionProfileName(TEXT("PhysicsActor"));
    Prop->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    Prop->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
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

bool AMinerZombie::TraceWalkableDeathFloor(const FVector& Origin, float TraceUp, float TraceDown, FHitResult& OutHit) const
{
    UWorld* World = GetWorld();
    if (!World) return false;
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MinerWalkableDeathFloor), false, this);
    TArray<FHitResult> Hits;
    const FVector Start = Origin + FVector(0.f, 0.f, TraceUp);
    const FVector End = Origin - FVector(0.f, 0.f, TraceDown);
    if (!World->LineTraceMultiByObjectType(Hits, Start, End, Objects, Query))
        return false;
    const double MaxAcceptableZ = Origin.Z + 32.0;
    for (const FHitResult& Hit : Hits)
    {
        if (!Hit.bBlockingHit || Hit.bStartPenetrating) continue;
        if (Hit.ImpactNormal.Z < 0.55f) continue;
        if (Hit.ImpactPoint.Z > MaxAcceptableZ) continue;
        if (const AActor* HitActor = Hit.GetActor(); HitActor && HitActor->IsA<APawn>()) continue;
        OutHit = Hit;
        return true;
    }
    return false;
}

bool AMinerZombie::ComputeLowestDeathSurfaceZ(double& OutLowestSurfaceZ) const
{
    const auto* BodyMesh = GetMesh();
    if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return false;
    const float Scale = ActorHasTag(TEXT("ForemanZombie")) ? 1.32f : 1.0f;
    struct FBoneClearance { const TCHAR* Name; float RadiusCm; };
    static const FBoneClearance CheckBones[] = {
        {TEXT("LeftToeBase"),  3.1f},
        {TEXT("RightToeBase"), 3.1f},
        {TEXT("LeftFoot"),     5.5f},
        {TEXT("RightFoot"),    5.5f},
        {TEXT("LeftLeg"),      6.0f},
        {TEXT("RightLeg"),     6.0f},
        {TEXT("Hips"),        10.5f},
        {TEXT("Spine02"),     10.0f},
        {TEXT("Spine01"),     10.0f},
        {TEXT("Spine"),       11.0f},
        {TEXT("Head"),        10.5f},
    };
    double Lowest = TNumericLimits<double>::Max();
    for (const FBoneClearance& Entry : CheckBones)
    {
        if (BodyMesh->GetBoneIndex(Entry.Name) != INDEX_NONE)
            Lowest = FMath::Min(Lowest, BodyMesh->GetBoneLocation(Entry.Name).Z - double(Entry.RadiusCm * Scale));
    }
    if (Lowest == TNumericLimits<double>::Max()) return false;
    OutLowestSurfaceZ = Lowest;
    return true;
}

float AMinerZombie::UpdatePreRagdollDeathGrounding(float DeltaSeconds, bool bMoveActorOnAuthority)
{
    auto* BodyMesh = GetMesh();
    if (!BodyMesh || !GetWorld() || BodyMesh->IsSimulatingPhysics() || DeltaSeconds <= 0.f) return 0.f;
    const FVector PelvisLoc = BodyMesh->GetBoneIndex(TEXT("Hips")) != INDEX_NONE
        ? BodyMesh->GetBoneLocation(TEXT("Hips"))
        : GetActorLocation();
    FHitResult FloorHit;
    if (!TraceWalkableDeathFloor(PelvisLoc, 52.f, 280.f, FloorHit)) return 0.f;

    double LowestSurfaceZ = 0.0;
    if (!ComputeLowestDeathSurfaceZ(LowestSurfaceZ)) return 0.f;

    const float Gap = static_cast<float>(LowestSurfaceZ - FloorHit.ImpactPoint.Z);
    float ShiftZ = 0.f;
    if (Gap > 1.2f)
    {
        // Real ballistic gravity fall for airborne/ledge kills + smooth fast slope drop so dying body NEVER floats!
        const float Gravity = FMath::Abs(GetWorld()->GetGravityZ());
        DeathFallVelocityZ = FMath::Min(DeathFallVelocityZ + Gravity * DeltaSeconds, 1200.f);
        const float MaxDrop = FMath::Max(Gap > 16.f ? 0.f : 140.f * DeltaSeconds,
            DeathFallVelocityZ * DeltaSeconds + 0.5f * Gravity * DeltaSeconds * DeltaSeconds);
        ShiftZ = -FMath::Min(Gap, MaxDrop);
    }
    else
    {
        DeathFallVelocityZ = 0.f;
        if (Gap < -2.0f && Gap > -48.f)
        {
            // Gently ease uphill slope penetration without popping upward
            ShiftZ = FMath::Min((-Gap) - 0.5f, 180.f * DeltaSeconds);
        }
    }

    if (FMath::Abs(ShiftZ) > 0.05f)
    {
        if (bMoveActorOnAuthority && HasAuthority())
            AddActorWorldOffset(FVector(0.f, 0.f, ShiftZ), false, nullptr, ETeleportType::TeleportPhysics);
        else
            BodyMesh->AddWorldOffset(FVector(0.f, 0.f, ShiftZ), false, nullptr, ETeleportType::TeleportPhysics);
        BodyMesh->RefreshBoneTransforms();
    }
    return ShiftZ;
}

void AMinerZombie::StartDeathPresentation()
{
    bEmerging = false;
    DeathFallVelocityZ = 0.f;
    ClientFreezeRetryCount = 0;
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
        ReplicatedDeathHitZone = static_cast<uint8>(MonsterRagdollPhysics::ClassifyHitZone(IncomingHitBone));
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

    // Airborne kill check: if killed while falling / knocked off a ledge (>14 cm above walkable floor),
    // engage Chaos ragdoll IMMEDIATELY so gravity pulls the dying body down instead of freezing in mid-air!
    bool bImmediateAirborneRagdoll = false;
    if (const UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        const float CapBottomZ = GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight();
        FHitResult FloorHit;
        const bool bFoundFloor = TraceWalkableDeathFloor(GetActorLocation(), 40.f, 260.f, FloorHit);
        if (!bFoundFloor || (CapBottomZ - FloorHit.ImpactPoint.Z) > 14.f)
            bImmediateAirborneRagdoll = true;
    }
    if (bImmediateAirborneRagdoll)
    {
        ActiveDeathHandoffTime = 0.f;
        StartDeathRagdoll();
        return;
    }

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
    GetWorldTimerManager().ClearTimer(DeathRagdollTimer);
    auto* BodyMesh = GetMesh();
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        ReleaseEquipmentOnDeath();
        if (UCapsuleComponent* Cap = GetCapsuleComponent()) Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (BodyMesh)
        {
            BodyMesh->SetSimulatePhysics(false);
            BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            BodyMesh->bPauseAnims = true;
            BodyMesh->SetComponentTickEnabled(false);
        }
        if (UCharacterMovementComponent* Move = GetCharacterMovement())
        {
            Move->StopMovementImmediately();
            Move->DisableMovement();
            Move->SetComponentTickEnabled(false);
        }
        SetActorTickEnabled(false);
        bRagdollActive = true;
        return;
    }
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
    MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
    const float HandoffTime = ActiveDeathHandoffTime >= 0.f ? ActiveDeathHandoffTime
        : (DeathClip ? DeathClip->GetPlayLength() * FMath::Clamp(DeathRagdollFraction, 0.25f, 0.80f) : 0.f);
    if (DeathClip && HandoffTime > 0.001f)
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->HoldClipAtTime(HandoffTime);
            MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
        }
    BodyMesh->RefreshBoneTransforms();

    // Safe walkable-floor guard: prevents BOTH underground submergence on uphill slopes AND hovering on downhill slopes!
    // Never hits ceilings/walls/overhangs because TraceWalkableDeathFloor enforces ImpactNormal.Z >= 0.55 & Z <= Hips + 32 cm.
    const FVector PelvisLoc = BodyMesh->GetBoneLocation(TEXT("Hips"));
    FHitResult FloorHit;
    double LowestSurfaceZ = 0.0;
    if (TraceWalkableDeathFloor(PelvisLoc, 52.f, 240.f, FloorHit) && ComputeLowestDeathSurfaceZ(LowestSurfaceZ))
    {
        const double Gap = LowestSurfaceZ - FloorHit.ImpactPoint.Z;
        if (Gap < 1.5 && Gap > -90.0)
        {
            const float LiftZ = static_cast<float>(FMath::Clamp(1.5 - Gap, 0.0, 26.0));
            BodyMesh->AddWorldOffset(FVector(0.f, 0.f, LiftZ), false, nullptr, ETeleportType::TeleportPhysics);
            BodyMesh->RefreshBoneTransforms();
        }
        else if (HandoffTime > 0.001f && Gap > 8.0 && Gap < 32.0)
        {
            const float DropZ = static_cast<float>(FMath::Min(Gap - 2.0, 26.0));
            BodyMesh->AddWorldOffset(FVector(0.f, 0.f, -DropZ), false, nullptr, ETeleportType::TeleportPhysics);
            BodyMesh->RefreshBoneTransforms();
        }
    }

    FVector ExtraLinear = FVector::ZeroVector;
    FVector ExtraAngular = FVector::ZeroVector;
    ComputeDeathMomentum(ExtraLinear, ExtraAngular);

    const EMonsterRagdollHitZone HitZone = static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone);

    ReleaseEquipmentOnDeath();
    if (HasAuthority() && Knockdown)
    {
        Knockdown->StartDeath(DeathClip, HandoffTime, ExtraLinear, ExtraAngular, HitZone);
        bRagdollActive = BodyMesh->IsSimulatingPhysics();
        return;
    }
    // Enforce global active-ragdoll solver budget on non-authority clients too!
    if (UWorld* World = GetWorld())
    {
        if (auto* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
        {
            const int32 BodyCount = Physics ? Physics->SkeletalBodySetups.Num() : 16;
            if (!Budget->Acquire(this, BodyCount, true))
            {
                if (UCapsuleComponent* Cap = GetCapsuleComponent()) Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                if (UCharacterMovementComponent* Move = GetCharacterMovement()) Move->DisableMovement();
                BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
                BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
                MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
                Budget->RegisterFrozenMesh(BodyMesh);
                bRagdollActive = true;
                return;
            }
            bClientRagdollBudgetOwned = true;
        }
    }
    // Non-authority client ragdoll parity: shares exact Scheme C decaying SLERP muscle tone,
    // per-bone velocity handoff, anatomical limits, and dead-weight settling with authority!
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
    MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
    BodyMesh->SetCollisionProfileName(TEXT("Ragdoll"));
    BodyMesh->SetCollisionObjectType(ECC_Pawn);
    BodyMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    BodyMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    BodyMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    BodyMesh->UpdateKinematicBonesToAnim(BodyMesh->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);
    MonsterRagdollPhysics::AlignContainerRoot(BodyMesh, TEXT("Hips"));
    const float ClientMass = ActorHasTag(TEXT("ForemanZombie")) ? 185.f : ActorHasTag(TEXT("SupportBeamBrute")) ? 170.f : 72.f;
    const FMonsterRagdollTuningProfile Profile = MonsterRagdollPhysics::MakeMinerCorpseProfile(ClientMass);
    ClientMuscleDecay = FMonsterMuscleDecayState{};
    ClientMuscleDecay.HitZone = HitZone;
    MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(BodyMesh, TEXT("Hips"), Profile, ClientMuscleDecay);
    if (ClientMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, ClientMuscleDecay);
    }
    BodyMesh->SetEnableGravity(true);
    MonsterRagdollPhysics::EnablePoweredRagdollDrive(BodyMesh, ClientMuscleDecay);
    BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    BodyMesh->SetAllBodiesSimulatePhysics(true);
    BodyMesh->SetSimulatePhysics(true);
    BodyMesh->SetAllBodiesPhysicsBlendWeight(1.f);
    if (ClientMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, ClientMuscleDecay);
        MonsterRagdollPhysics::BeginPerBoneHandoff(BodyMesh, TEXT("Hips"), DeathClip, HandoffTime,
            ClientVel, ExtraAngular, HitZone, ClientRagdollHandoff);
    }
    else
    {
        MonsterRagdollPhysics::BeginHandoff(BodyMesh, TEXT("Hips"), ClientVel, ExtraAngular, ClientRagdollHandoff);
    }
    bRagdollActive = true;
    ClientFreezeRetryCount = 0;
    const float FirstFreezeCheck = ClientMuscleDecay.bEnabled ? 1.45f : 2.5f;
    GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::FreezeDeathRagdoll, FirstFreezeCheck, false);
}

void AMinerZombie::FreezeDeathRagdoll()
{
    if (State != ENurseState::Dead || !bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    if (!BodyMesh) return;

    // Never blindly freeze an airborne/falling client corpse on a fixed wall-clock timer!
    if (ClientFreezeRetryCount < 14)
    {
        FHitResult SupportHit;
        const bool bHasSupport = MonsterRagdollPhysics::FindSupport(BodyMesh, SupportHit);
        const bool bSettled = MonsterRagdollPhysics::IsSettled(BodyMesh, 9.f, 0.28f);
        bool bPelvisRested = false;
        const FVector PelvisLoc = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("Hips")).GetLocation();
        FHitResult FloorHit;
        const float MaxRestH = ActorHasTag(TEXT("ForemanZombie")) ? 56.f : 42.f;
        if (TraceWalkableDeathFloor(PelvisLoc, 30.f, 220.f, FloorHit) &&
            (PelvisLoc.Z - FloorHit.ImpactPoint.Z) <= MaxRestH)
        {
            bPelvisRested = true;
        }
        if (!bHasSupport || !bPelvisRested || (!bSettled && ClientFreezeRetryCount < 8))
        {
            ++ClientFreezeRetryCount;
            GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::FreezeDeathRagdoll, 0.35f, false);
            return;
        }
    }

    FPoseSnapshot FrozenPose;
    MonsterRagdollPhysics::CapturePose(BodyMesh, FrozenPose);
    BodyMesh->PutAllRigidBodiesToSleep();
    BodyMesh->SetSimulatePhysics(false);
    BodyMesh->SetAllBodiesSimulatePhysics(false);
    BodyMesh->SetAllBodiesPhysicsBlendWeight(0.f);
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    ClientRagdollHandoff.FramesRemaining = 0;
    ClientMuscleDecay = FMonsterMuscleDecayState{};
    BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
    BodyMesh->bUpdateJointsFromAnimation = false;
    if (FrozenPose.bIsValid)
    {
        if (auto* Animation = GetBlendedAnimation())
            Animation->HoldSnapshot(FrozenPose);
        MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
    }
    GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
    if (UWorld* World = GetWorld())
    {
        if (auto* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
        {
            if (bClientRagdollBudgetOwned)
            {
                Budget->Release(this);
                bClientRagdollBudgetOwned = false;
            }
            Budget->RegisterFrozenMesh(BodyMesh);
        }
    }
}

void AMinerZombie::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(DeathRagdollTimer);
    if (bClientRagdollBudgetOwned)
    {
        if (UWorld* World = GetWorld())
        {
            if (auto* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
            {
                Budget->Release(this);
            }
        }
        bClientRagdollBudgetOwned = false;
    }
    Super::EndPlay(Reason);
}
