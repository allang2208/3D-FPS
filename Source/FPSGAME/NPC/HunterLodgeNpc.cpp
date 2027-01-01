#include "HunterLodgeNpc.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../WorldGeneration/WagonTransferMotion.h"
#include "ArtisanDefenseArrow.h"
#include "../Weapons/Bow/BowFlexMeshComponent.h"
#include "../WorldGeneration/FPSWorkerHeadAppearance.h"
#include "../WorldGeneration/LumberMillTimberWagon.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GroomComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace HunterNpcAssets
{
    // Strong male body + rugged leather-belted V-neck woodsman tunic (ZERO carpenter pencil/yellow nail apron,
    // 0.0 mm collar seam w/ SKM_Jason_head_Customizable + MFC_WorkerCollarTuck=1.0).
    const TCHAR* BodySK = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body.SK_Smith_Body");
    const TCHAR* WorkwearSK = TEXT("/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear.SK_MasterArtisan_Workwear");
    const TCHAR* CoveredMat = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered.M_Smith_Covered");

    // Animations on SKM_Jason_body_Skeleton (reused + 4 bespoke 60fps calibrated clips).
    const TCHAR* IdleAnim = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath.A_Smith_StandingBreath");
    const TCHAR* WalkAnim = TEXT("/Game/Characters/JasonPlayer20261003/Animations/J_MF_Unarmed_Walk_Fwd.J_MF_Unarmed_Walk_Fwd");
    const TCHAR* BowCarryAnim = TEXT("/Game/Characters/JasonPlayer20261003/BowSparrow20261018/AnimationsV3/J_SparrowBowV3_Carry.J_SparrowBowV3_Carry");
    const TCHAR* BowDrawAnim = TEXT("/Game/Characters/JasonPlayer20261003/BowSparrow20261018/AnimationsV3/J_SparrowBowV3_Draw.J_SparrowBowV3_Draw");
    const TCHAR* BowHoldAnim = TEXT("/Game/Characters/JasonPlayer20261003/BowSparrow20261018/AnimationsV3/J_SparrowBowV3_Hold.J_SparrowBowV3_Hold");
    const TCHAR* BowReleaseAnim = TEXT("/Game/Characters/JasonPlayer20261003/BowSparrow20261018/AnimationsV3/J_SparrowBowV3_Release.J_SparrowBowV3_Release");
    const TCHAR* PickupPreyAnim = TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_PickupPrey.A_Hunter_PickupPrey");
    const TCHAR* BoardRearAnim = TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_BoardRear.A_Hunter_BoardRear");
    const TCHAR* RideRearAnim = TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_SitRearBench.A_Hunter_SitRearBench");
    const TCHAR* AlightRearAnim = TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_AlightRear.A_Hunter_AlightRear");
    const TCHAR* SitTavernAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_SitTavern_Relaxed.A_LJ_SitTavern_Relaxed");

    // Official Hunter's Longbow (bow_dark) meshes, string, arrow & audio.
    const TCHAR* BowFlexSK = TEXT("/Game/Weapons/DarkBow20260925/ElasticV15/SK_Bow_Flex_Original.SK_Bow_Flex_Original");
    const TCHAR* BowGripSM = TEXT("/Game/Weapons/DarkBow20260925/GripContactV22/SM_Bow_GripWrap_Fitted.SM_Bow_GripWrap_Fitted");
    const TCHAR* BowRestSM = TEXT("/Game/Weapons/DarkBow20260925/ModularV13/SM_Bow_ArrowRestWood.SM_Bow_ArrowRestWood");
    const TCHAR* BowSightSM = TEXT("/Game/Weapons/DarkBow20260925/WoodBracketV19/SM_Bow_WoodBracketSight.SM_Bow_WoodBracketSight");
    const TCHAR* BowArrowSM = TEXT("/Game/Weapons/DarkBow20260925/ArmsV2/SM_Bow_WoodArrow.SM_Bow_WoodArrow");
    const TCHAR* BowStringMat = TEXT("/Game/Weapons/DarkBow20260925/ArmsV2/Materials/M_BowString.M_BowString");
    const TCHAR* UnitCylinderSM = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
    const TCHAR* BowDrawSfxPath = TEXT("/Game/Weapons/DarkBow20260925/AudioVideoDirect20260926/S_BowVideoDirect_Draw.S_BowVideoDirect_Draw");
    const TCHAR* BowReleaseSfxPath = TEXT("/Game/Weapons/DarkBow20260925/AudioVideoDirect20260926/S_BowVideoDirect_Release.S_BowVideoDirect_Release");

    // Exact bow_dark geometry datums from Content/ColdSteelData/bows.json & ArtisanDefensePresentation.cpp.
    const FTransform BowInLeftHandFallback(
        FQuat(-0.99535266, -0.06922950, -0.06692311, -0.00128438).GetNormalized(),
        FVector(7.674, -2.934, -4.303));
    const FVector UpperTipCm(-24.082, 0.095, 69.51);
    const FVector LowerTipCm(-24.081, 0.152, -70.598);
    const FVector BraceNockCm(-24.081, 0.123, 1.5);
    const FVector ArrowRestCm(-3.5, -3.9, 2.6);
    constexpr float StringRadiusCm = 0.09f;
    constexpr float ArrowLengthCm = 76.f;
    constexpr float ArrowFlightDurationSec = 0.22f;

    // Wildlife hunting prey meshes, animations, dither-fade MIs & death sounds (0 extra textures!).
    const TCHAR* PreyMeshes[3] = {
        TEXT("/Game/AnimalVarietyPack/DeerStagAndDoe/Meshes/SK_DeerDoe.SK_DeerDoe"),
        TEXT("/Game/AnimalVarietyPack/DeerStagAndDoe/Meshes/SK_DeerStag.SK_DeerStag"),
        TEXT("/Game/AnimalVarietyPack/Fox/Meshes/SK_Fox.SK_Fox"),
    };
    const TCHAR* PreyFadeMIs[3] = {
        TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/MI_HunterPrey_DeerDoe.MI_HunterPrey_DeerDoe"),
        TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/MI_HunterPrey_DeerStag.MI_HunterPrey_DeerStag"),
        TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/MI_HunterPrey_Fox.MI_HunterPrey_Fox"),
    };
    const TCHAR* PreyIdleAnims[3] = {
        TEXT("/Game/AnimalVarietyPack/DeerStagAndDoe/Animations/ANIM_DeerDoe_IdleGraze.ANIM_DeerDoe_IdleGraze"),
        TEXT("/Game/AnimalVarietyPack/DeerStagAndDoe/Animations/ANIM_DeerStag_IdleGraze.ANIM_DeerStag_IdleGraze"),
        TEXT("/Game/AnimalVarietyPack/Fox/Animations/ANIM_Fox_IdleBreathe.ANIM_Fox_IdleBreathe"),
    };
    const TCHAR* PreyDeathAnims[3] = {
        TEXT("/Game/AnimalVarietyPack/DeerStagAndDoe/Animations/ANIM_DeerDoe_Death.ANIM_DeerDoe_Death"),
        TEXT("/Game/AnimalVarietyPack/DeerStagAndDoe/Animations/ANIM_DeerStag_Death.ANIM_DeerStag_Death"),
        TEXT("/Game/AnimalVarietyPack/Fox/Animations/ANIM_Fox_Death.ANIM_Fox_Death"),
    };
    const TCHAR* PreyDeathSfxPaths[3] = {
        TEXT("/Game/Monsters/Wildlife/Audio/SW_deer_doe_Death_01.SW_deer_doe_Death_01"),
        TEXT("/Game/Monsters/Wildlife/Audio/SW_deer_stag_Death_01.SW_deer_stag_Death_01"),
        TEXT("/Game/Monsters/Wildlife/Audio/SW_fox_Death_01.SW_fox_Death_01"),
    };
    constexpr float PreyChestHeightCm[3] = { 78.f, 92.f, 34.f };

    constexpr float MaxDrawDistCm = 12000.f;
    constexpr float WagonMinRenderDistCm = 9500.f;
    constexpr float FootHysteresisCm = 700.f;
    constexpr float WagonHysteresisCm = 1000.f;
    constexpr float PreyFadeInSec = 1.00f;
    constexpr float PreyFadeOutSec = 1.05f;
    // Synced 1:1 with HunterOutpostConst durations so one-shot BowDraw (2.47s clip) / BowRelease (0.67s clip) /
    // PickupPrey (2.40s clip) reach exact 100% completion with zero early cut or end-frame freeze!
    constexpr float BowDrawDurationSec = 1.80f;
    constexpr float BowReleaseDurationSec = 0.68f;
    constexpr float PickupPreyDurationSec = 2.40f;
    constexpr float MaxFreshSfxAgeSec = 0.45f;
}

static TAutoConsoleVariable<float> CVarHunterRenderDistCm(
    TEXT("fps.Hills.HunterRenderDistCm"),
    5000.f,
    TEXT("Player-proximity render & animation evaluation radius (cm) for Hilltop Hunter NPC on foot (<=0 disables culling; widens to 95 m when riding Timber Wagon)."),
    ECVF_Default);

AHunterLodgeNpc::AHunterLodgeNpc()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;
    bReplicates = true;
    bAlwaysRelevant = false;
    SetNetCullDistanceSquared(FMath::Square(18000.f)); // 180 m net relevancy (0 bandwidth when player is far across the valley)
    SetReplicateMovement(true);
    SetCanBeDamaged(false);
    SetNetUpdateFrequency(6.f);

    Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Capsule"));
    Capsule->InitCapsuleSize(CapsuleRadiusCm, CapsuleHalfHeightCm);
    Capsule->SetCollisionObjectType(ECC_Pawn);
    Capsule->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
    Capsule->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Capsule->SetCanEverAffectNavigation(false);
    Capsule->SetGenerateOverlapEvents(false);
    SetRootComponent(Capsule);

    BodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyMesh"));
    BodyMesh->SetupAttachment(Capsule);
    // Exact SK_Smith_Body sole calibration (-2.69 cm boots -> -85.2 cm = 0.01 cm flush floor contact!).
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -BodyDropZCm), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    BodyMesh->SetAffectDistanceFieldLighting(false);
    BodyMesh->bComponentUseFixedSkelBounds = true;
    BodyMesh->SetBoundsScale(1.65f);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    // Keep URO disabled while within render radius so CopyPoseFromMesh + HairStrands never lag by even 1 frame!
    BodyMesh->bEnableUpdateRateOptimizations = false;
    BodyMesh->PrimaryComponentTick.TickGroup = TG_PrePhysics;
    BodyMesh->LDMaxDrawDistance = HunterNpcAssets::MaxDrawDistCm;

    auto MakeFollower = [&](const TCHAR* Name)
    {
        auto* Comp = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
        Comp->SetupAttachment(BodyMesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetReceivesDecals(false);
        Comp->SetAffectDistanceFieldLighting(false);
        Comp->bUseAttachParentBound = true;
        Comp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Comp->bEnableUpdateRateOptimizations = false;
        Comp->PrimaryComponentTick.TickGroup = TG_PrePhysics;
        Comp->LDMaxDrawDistance = HunterNpcAssets::MaxDrawDistCm;
        return Comp;
    };

    HeadMesh = MakeFollower(TEXT("HeadMesh"));
    WorkwearMesh = MakeFollower(TEXT("WorkwearMesh"));

    BowRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BowRoot"));
    BowRoot->SetupAttachment(BodyMesh);

    BowMesh = CreateDefaultSubobject<UBowFlexMeshComponent>(TEXT("BowMesh"));
    BowMesh->SetupAttachment(BowRoot);
    BowMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BowMesh->SetGenerateOverlapEvents(false);
    BowMesh->SetReceivesDecals(false);
    BowMesh->SetVisibleInRayTracing(false);
    BowMesh->SetAffectDistanceFieldLighting(false);
    BowMesh->LDMaxDrawDistance = HunterNpcAssets::MaxDrawDistCm;
    BowMesh->SetVisibility(false);

    auto MakeBowPart = [&](const TCHAR* Name, USceneComponent* Parent)
    {
        auto* Comp = CreateDefaultSubobject<UStaticMeshComponent>(Name);
        Comp->SetupAttachment(Parent);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetReceivesDecals(false);
        Comp->SetVisibleInRayTracing(false);
        Comp->SetAffectDistanceFieldLighting(false);
        Comp->LDMaxDrawDistance = HunterNpcAssets::MaxDrawDistCm;
        Comp->SetVisibility(false);
        return Comp;
    };

    BowGripMesh = MakeBowPart(TEXT("BowGripMesh"), BowRoot);
    BowRestMesh = MakeBowPart(TEXT("BowRestMesh"), BowRoot);
    BowSightMesh = MakeBowPart(TEXT("BowSightMesh"), BowRoot);
    BowStringUpper = MakeBowPart(TEXT("BowStringUpper"), BowRoot);
    BowStringUpper->SetCastShadow(false);
    BowStringLower = MakeBowPart(TEXT("BowStringLower"), BowRoot);
    BowStringLower->SetCastShadow(false);
    NockedArrowMesh = MakeBowPart(TEXT("NockedArrowMesh"), BowRoot);

    FlyingArrowMesh = MakeBowPart(TEXT("FlyingArrowMesh"), Capsule);
    FlyingArrowMesh->SetAbsolute(true, true, true);

    PreyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("PreyMesh"));
    PreyMesh->SetupAttachment(Capsule);
    PreyMesh->SetAbsolute(true, true, true);
    PreyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PreyMesh->SetGenerateOverlapEvents(false);
    PreyMesh->SetReceivesDecals(false);
    PreyMesh->SetVisibleInRayTracing(false);
    PreyMesh->SetAffectDistanceFieldLighting(false);
    PreyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    PreyMesh->LDMaxDrawDistance = 9000.f;
    PreyMesh->SetVisibility(false);
    PreyMesh->SetHiddenInGame(true);
    PreyMesh->SetComponentTickEnabled(false);
}

void AHunterLodgeNpc::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedAnimState);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedMoveSpeed);
    DOREPLIFETIME(AHunterLodgeNpc, MountedWagon);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedTransferMode);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedTransferStartTime);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedActionStartTime);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedNarrowPassage);
    DOREPLIFETIME(AHunterLodgeNpc, ReplicatedPrey);
}

void AHunterLodgeNpc::BeginPlay()
{
    Super::BeginPlay();
    WagonTransfer::RegisterWagonOrNpcCollisionIgnore(this, false);
    UpdateCapsuleCollision();
    UpdateProximityPresentation(true);
}

void AHunterLodgeNpc::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ReleaseAppearanceAndAnims();
    if (BodyMesh && BodyPoseFinalizedHandle.IsValid())
    {
        BodyMesh->UnregisterOnBoneTransformsFinalizedDelegate(BodyPoseFinalizedHandle);
        BodyPoseFinalizedHandle.Reset();
    }
    if (ALumberMillTimberWagon* OldWagon = TickPrereqWagon.Get())
    {
        RemoveTickPrerequisiteActor(OldWagon);
    }
    TickPrereqWagon.Reset();
    Super::EndPlay(EndPlayReason);
}

double AHunterLodgeNpc::GetServerNowSeconds() const
{
    if (const UWorld* World = GetWorld())
    {
        if (const AGameStateBase* GS = World->GetGameState())
        {
            return GS->GetServerWorldTimeSeconds();
        }
        return World->GetTimeSeconds();
    }
    return 0.0;
}

void AHunterLodgeNpc::EnsureVisualPreload()
{
    if (GetNetMode() == NM_DedicatedServer || VisualLoadHandle.IsValid()) return;
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(40);
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BodySK));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::WorkwearSK));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::CoveredMat));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::IdleAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::WalkAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowCarryAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowDrawAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowHoldAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowReleaseAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::PickupPreyAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BoardRearAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::RideRearAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::AlightRearAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::SitTavernAnim));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowFlexSK));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowGripSM));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowRestSM));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowSightSM));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowArrowSM));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowStringMat));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowDrawSfxPath));
    Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::BowReleaseSfxPath));
    for (int32 I = 0; I < 3; ++I)
    {
        Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::PreyMeshes[I]));
        Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::PreyFadeMIs[I]));
        Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::PreyIdleAnims[I]));
        Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::PreyDeathAnims[I]));
        Paths.AddUnique(FSoftObjectPath(HunterNpcAssets::PreyDeathSfxPaths[I]));
    }
    FPSWorkerHeadAppearance::GatherWorkerRoleHeadAssetPaths(FPSWorkerHeadAppearance::EWorkerSite::HunterLodge, 0, Paths);

    VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            UpdateProximityPresentation(true);
        }));
}

void AHunterLodgeNpc::ApplyAppearanceAndAnims()
{
    if (bAppearanceApplied) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (BodyMesh) { BodyMesh->SetSkeletalMeshAsset(nullptr); BodyMesh->SetVisibility(false); BodyMesh->SetComponentTickEnabled(false); }
        if (HeadMesh) { HeadMesh->SetSkeletalMeshAsset(nullptr); HeadMesh->SetVisibility(false); HeadMesh->SetComponentTickEnabled(false); }
        if (WorkwearMesh) { WorkwearMesh->SetSkeletalMeshAsset(nullptr); WorkwearMesh->SetVisibility(false); WorkwearMesh->SetComponentTickEnabled(false); }
        bAppearanceApplied = true;
        return;
    }

    USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, HunterNpcAssets::BodySK);
    USkeletalMesh* WearSK = LoadObject<USkeletalMesh>(nullptr, HunterNpcAssets::WorkwearSK);
    if (!BodySK)
    {
        UE_LOG(LogTemp, Error, TEXT("HUNTER_NPC missing strong male BodySK: %s"), HunterNpcAssets::BodySK);
        return;
    }

    BodyMesh->SetSkeletalMeshAsset(BodySK);
    BodyMesh->SetComponentTickEnabled(true);
    BodyMesh->AddTickPrerequisiteActor(this);
    BodyMesh->SetVisibleInRayTracing(false);
    if (!BodyPoseFinalizedHandle.IsValid())
    {
        BodyPoseFinalizedHandle = BodyMesh->RegisterOnBoneTransformsFinalizedDelegate(
            FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &AHunterLodgeNpc::OnBodyPoseFinalized));
    }

    // Mask covered SK_Smith_Body slots (0=Sleeves, 3=SkinTorso, 5=NeckSeam) -> seamless MetaHuman neck!
    if (UMaterialInterface* Covered = LoadObject<UMaterialInterface>(nullptr, HunterNpcAssets::CoveredMat))
    {
        BodyMesh->SetMaterial(0, Covered);
        BodyMesh->SetMaterial(3, Covered);
        BodyMesh->SetMaterial(5, Covered);
    }

    if (WearSK)
    {
        WorkwearMesh->SetSkeletalMeshAsset(WearSK);
        WorkwearMesh->SetLeaderPoseComponent(BodyMesh);
        WorkwearMesh->SetComponentTickEnabled(false);
        WorkwearMesh->SetVisibleInRayTracing(false);
    }

    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UHunterLodgeAnimInstance::StaticClass());
    if (auto* Anim = Cast<UHunterLodgeAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::IdleAnim);
        Anim->WalkClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::WalkAnim);
        Anim->BowCarryClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::BowCarryAnim);
        Anim->BowDrawClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::BowDrawAnim);
        Anim->BowHoldClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::BowHoldAnim);
        Anim->BowReleaseClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::BowReleaseAnim);
        Anim->PickupPreyClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::PickupPreyAnim);
        Anim->BoardRearClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::BoardRearAnim);
        Anim->RideRearBenchClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::RideRearAnim);
        Anim->AlightRearClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::AlightRearAnim);
        Anim->SitTavernClip = LoadObject<UAnimSequence>(nullptr, HunterNpcAssets::SitTavernAnim);
        const EHunterNpcAnimState EffState = ResolveEffectiveAnimState();
        Anim->SetAnimInputs(EffState, ReplicatedMoveSpeed, 1.f, true, ComputeEffectiveExplicitTime(EffState));
    }

    if (BodyMesh->IsRegistered() && !BodyMesh->IsRunningParallelEvaluation())
    {
        BodyMesh->RefreshBoneTransforms();
    }

    // Apply customizable MetaHuman face + Groom hair/beard strictly bound via CopyPoseFromMesh & TG_PostUpdateWork!
    FPSWorkerHeadAppearance::ApplyWorkerHead(
        this, BodyMesh, HeadMesh, HeadGrooms,
        FPSWorkerHeadAppearance::EWorkerSite::HunterLodge, 0, HunterNpcAssets::MaxDrawDistCm);

    // Load Hunter's Longbow (bow_dark) assembly meshes & audio.
    if (USkeletalMesh* BowSK = LoadObject<USkeletalMesh>(nullptr, HunterNpcAssets::BowFlexSK))
    {
        BowMesh->SetFlexMesh(BowSK);
    }
    if (UStaticMesh* GripSM = LoadObject<UStaticMesh>(nullptr, HunterNpcAssets::BowGripSM))
    {
        BowGripMesh->SetStaticMesh(GripSM);
    }
    if (UStaticMesh* RestSM = LoadObject<UStaticMesh>(nullptr, HunterNpcAssets::BowRestSM))
    {
        BowRestMesh->SetStaticMesh(RestSM);
    }
    if (UStaticMesh* SightSM = LoadObject<UStaticMesh>(nullptr, HunterNpcAssets::BowSightSM))
    {
        BowSightMesh->SetStaticMesh(SightSM);
    }
    UStaticMesh* CylSM = LoadObject<UStaticMesh>(nullptr, HunterNpcAssets::UnitCylinderSM);
    UMaterialInterface* StrMat = LoadObject<UMaterialInterface>(nullptr, HunterNpcAssets::BowStringMat);
    for (UStaticMeshComponent* Str : { BowStringUpper.Get(), BowStringLower.Get() })
    {
        if (Str)
        {
            if (CylSM) Str->SetStaticMesh(CylSM);
            if (StrMat) Str->SetMaterial(0, StrMat);
        }
    }
    if (UStaticMesh* ArrowSM = LoadObject<UStaticMesh>(nullptr, HunterNpcAssets::BowArrowSM))
    {
        NockedArrowMesh->SetStaticMesh(ArrowSM);
        FlyingArrowMesh->SetStaticMesh(ArrowSM);
    }
    BowDrawSfx = LoadObject<USoundBase>(nullptr, HunterNpcAssets::BowDrawSfxPath);
    BowReleaseSfx = LoadObject<USoundBase>(nullptr, HunterNpcAssets::BowReleaseSfxPath);
    for (int32 I = 0; I < 3; ++I)
    {
        PreyDeathSfx[I] = LoadObject<USoundBase>(nullptr, HunterNpcAssets::PreyDeathSfxPaths[I]);
    }

    bAppearanceApplied = true;
}

void AHunterLodgeNpc::ReleaseAppearanceAndAnims()
{
    if (VisualLoadHandle.IsValid())
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }
    FPSWorkerHeadAppearance::ReleaseWorkerHead(HeadMesh, HeadGrooms);
    if (WorkwearMesh)
    {
        WorkwearMesh->SetLeaderPoseComponent(nullptr);
        WorkwearMesh->SetSkeletalMeshAsset(nullptr);
        WorkwearMesh->SetVisibility(false, true);
        WorkwearMesh->SetHiddenInGame(true, false);
    }
    if (BodyMesh)
    {
        BodyMesh->bPauseAnims = true;
        BodyMesh->SetAnimInstanceClass(nullptr);
        BodyMesh->SetSkeletalMeshAsset(nullptr);
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetHiddenInGame(true, false);
        BodyMesh->SetVisibleInRayTracing(false);
        BodyMesh->MarkRenderStateDirty();
    }
    if (BowMesh) { BowMesh->SetSkinnedAssetAndUpdate(nullptr); BowMesh->SetVisibility(false); }
    for (UStaticMeshComponent* Part : { BowGripMesh.Get(), BowRestMesh.Get(), BowSightMesh.Get(), BowStringUpper.Get(), BowStringLower.Get(), NockedArrowMesh.Get(), FlyingArrowMesh.Get() })
    {
        if (Part) { Part->SetStaticMesh(nullptr); Part->SetVisibility(false); }
    }
    if (PreyMesh)
    {
        PreyMesh->bPauseAnims = true;
        PreyMesh->SetSkeletalMeshAsset(nullptr);
        PreyMesh->SetVisibility(false, true);
        PreyMesh->SetHiddenInGame(true, false);
        PreyMesh->SetComponentTickEnabled(false);
    }
    PreyFadeMID = nullptr;
    AppliedPreySpecies = 255;
    AppliedPreyAnimStage = 255;
    bAppearanceApplied = false;
    bProximityRenderActive = false;
}

void AHunterLodgeNpc::UpdateCapsuleCollision()
{
    if (!Capsule) return;
    const EHunterNpcAnimState State = static_cast<EHunterNpcAnimState>(ReplicatedAnimState);
    const bool bSeatedOrTransferring = MountedWagon.IsValid() || State == EHunterNpcAnimState::SitTavern
        || State == EHunterNpcAnimState::RideRearBench
        || State == EHunterNpcAnimState::BoardRear
        || State == EHunterNpcAnimState::AlightRear;

    if (bSeatedOrTransferring)
    {
        // QueryOnly while seated/riding/boarding prevents colliding with wagon rear bench, backrest, left-seat Player, or Tavern stool.
        Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
        Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    }
    else
    {
        // Full grounded collision volume while on foot! Suppress ECC_Pawn blocking only in tight
        // Tavern doorway / Bay 1<->Bay 2 aisles so the Hunter never traps a player while staying grounded.
        Capsule->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
        Capsule->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
        Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        Capsule->SetCollisionResponseToChannel(ECC_Pawn, ReplicatedNarrowPassage ? ECR_Ignore : ECR_Block);
    }
}

void AHunterLodgeNpc::SetServerPresentation(
    EHunterNpcAnimState InAnim, float InSpeedCmPerSec, ALumberMillTimberWagon* InMountedWagon,
    EWagonTransferMode InTransferMode, float InTransferStartServerTime, float InActionStartServerTime,
    bool bInNarrowPassage)
{
    if (!HasAuthority()) return;
    const uint8 NextAnim = static_cast<uint8>(InAnim);
    const uint8 NextTransfer = InMountedWagon ? static_cast<uint8>(InTransferMode) : 0;
    const float NextTransferStart = (InMountedWagon && NextTransfer != 0) ? InTransferStartServerTime : -1.f;
    const uint8 NextNarrow = bInNarrowPassage ? 1 : 0;
    const bool bMountChanged = (MountedWagon.Get() != InMountedWagon);
    const bool bNarrowChanged = (ReplicatedNarrowPassage != NextNarrow);
    const bool bMajor = (ReplicatedAnimState != NextAnim) || bMountChanged || (ReplicatedTransferMode != NextTransfer)
        || bNarrowChanged || !FMath::IsNearlyEqual(ReplicatedActionStartTime, InActionStartServerTime, 0.02f);

    ReplicatedAnimState = NextAnim;
    ReplicatedMoveSpeed = InSpeedCmPerSec;
    MountedWagon = InMountedWagon;
    ReplicatedTransferMode = NextTransfer;
    ReplicatedNarrowPassage = NextNarrow;
    if (!FMath::IsNearlyEqual(ReplicatedTransferStartTime, NextTransferStart, 0.01f))
    {
        ReplicatedTransferStartTime = NextTransferStart;
    }
    ReplicatedActionStartTime = InActionStartServerTime;

    // Bandwidth-friendly net rate: 10 Hz only while actively walking on foot; 1 Hz while seated/riding/hunting stationary.
    const float DesiredNetHz = (!InMountedWagon && InSpeedCmPerSec > 5.f) ? 10.f : 1.f;
    if (!FMath::IsNearlyEqual(GetNetUpdateFrequency(), DesiredNetHz, 0.1f))
    {
        SetNetUpdateFrequency(DesiredNetHz);
    }
    if (bMajor)
    {
        UpdateCapsuleCollision();
        if (bMountChanged)
        {
            UpdateProximityPresentation(true);
            FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
        }
        ForceNetUpdate();
    }
}

void AHunterLodgeNpc::NotifyMovedForHeadGrooms()
{
    if (bProximityRenderActive && bAppearanceApplied)
    {
        FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
    }
}

void AHunterLodgeNpc::SetServerPreyState(const FHunterPreyNetState& InPreyState)
{
    if (!HasAuthority()) return;
    const bool bChanged = (ReplicatedPrey.Species != InPreyState.Species)
        || (ReplicatedPrey.Stage != InPreyState.Stage)
        || !FMath::IsNearlyEqual(ReplicatedPrey.StageStartServerTime, InPreyState.StageStartServerTime, 0.02f)
        || !FMath::IsNearlyEqual(ReplicatedPrey.ArrowLaunchServerTime, InPreyState.ArrowLaunchServerTime, 0.02f);
    ReplicatedPrey = InPreyState;
    if (bChanged)
    {
        if (bProximityRenderActive)
        {
            UpdatePreyAndArrowPresentation();
        }
        ForceNetUpdate();
    }
}

void AHunterLodgeNpc::SetLocalConversation(APlayerController* Viewer)
{
    LocalConversationViewer = Viewer;
    if (Viewer)
    {
        UpdateProximityPresentation(true);
    }
}

void AHunterLodgeNpc::OnRep_ReplicatedMovement()
{
    if (HasAuthority())
    {
        Super::OnRep_ReplicatedMovement();
        return;
    }
    if (MountedWagon.IsValid())
    {
        bHasClientRepTarget = false;
        bWasMountedOnClient = true;
        return;
    }
    const FRepMovement& Rep = GetReplicatedMovement();
    ClientRepTargetLoc = Rep.Location;
    ClientRepTargetRot = Rep.Rotation;
    if (!bHasClientRepTarget || FVector::DistSquared(GetActorLocation(), ClientRepTargetLoc) > FMath::Square(450.0))
    {
        SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
        FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
        bHasClientRepTarget = true;
    }
    if (bProximityRenderActive || MountedWagon.IsValid())
    {
        SetActorTickInterval(0.f);
    }
}

void AHunterLodgeNpc::OnRep_WorkState()
{
    UpdateCapsuleCollision();
    UpdateProximityPresentation(true);
    if (!HasAuthority())
    {
        const bool bNowMounted = MountedWagon.IsValid();
        if (bWasMountedOnClient && !bNowMounted)
        {
            const FRepMovement& Rep = GetReplicatedMovement();
            if (!Rep.Location.IsNearlyZero())
            {
                ClientRepTargetLoc = Rep.Location;
                ClientRepTargetRot = Rep.Rotation;
                SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
                FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
                bHasClientRepTarget = true;
            }
        }
        bWasMountedOnClient = bNowMounted;
    }
}

void AHunterLodgeNpc::OnRep_PreyState()
{
    if (bProximityRenderActive)
    {
        UpdatePreyAndArrowPresentation();
    }
}

EHunterNpcAnimState AHunterLodgeNpc::ResolveEffectiveAnimState() const
{
    const EHunterNpcAnimState Base = static_cast<EHunterNpcAnimState>(ReplicatedAnimState);
    if (LocalConversationViewer.IsValid() && !MountedWagon.IsValid()
        && Base != EHunterNpcAnimState::Walk
        && Base != EHunterNpcAnimState::SitTavern
        && Base != EHunterNpcAnimState::RideRearBench
        && Base != EHunterNpcAnimState::BoardRear
        && Base != EHunterNpcAnimState::AlightRear)
    {
        return EHunterNpcAnimState::Idle;
    }
    return Base;
}

float AHunterLodgeNpc::ComputeEffectiveExplicitTime(EHunterNpcAnimState EffState) const
{
    if (ActiveExplicitTimeSec >= 0.f)
    {
        return ActiveExplicitTimeSec;
    }
    if (ReplicatedActionStartTime < 0.f)
    {
        return -1.f;
    }
    float ActionDuration = 0.f;
    if (EffState == EHunterNpcAnimState::BowDraw) ActionDuration = HunterNpcAssets::BowDrawDurationSec;
    else if (EffState == EHunterNpcAnimState::BowRelease) ActionDuration = HunterNpcAssets::BowReleaseDurationSec;
    else if (EffState == EHunterNpcAnimState::PickupPrey) ActionDuration = HunterNpcAssets::PickupPreyDurationSec;
    else return -1.f;

    const float Elapsed = FMath::Max(0.f, float(GetServerNowSeconds() - double(ReplicatedActionStartTime)));
    const auto* Anim = BodyMesh ? Cast<UHunterLodgeAnimInstance>(BodyMesh->GetAnimInstance()) : nullptr;
    const float ClipLen = Anim ? Anim->GetClipPlayLength(EffState) : 0.f;
    if (ClipLen > 0.05f && ActionDuration > 0.05f)
    {
        return FMath::Clamp(Elapsed * (ClipLen / ActionDuration), 0.f, ClipLen);
    }
    return Elapsed;
}

double AHunterLodgeNpc::SampleGroundZAt(const FVector& WorldXY, double FallbackZ) const
{
    const double TerrainZ = CachedHills.IsValid() ? CachedHills->Height(WorldXY.X, WorldXY.Y) : FallbackZ;
    const UWorld* World = GetWorld();
    if (!World) return TerrainZ;
    const double TopZ = FMath::Max(TerrainZ, FallbackZ) + 125.0;
    const double BotZ = TerrainZ - 65.0;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(HunterTransferGround), false);
    Params.AddIgnoredActor(this);
    if (const ALumberMillTimberWagon* W = MountedWagon.Get())
    {
        Params.AddIgnoredActor(W);
    }
    FHitResult Hit;
    if (World->LineTraceSingleByChannel(Hit, FVector(WorldXY.X, WorldXY.Y, TopZ), FVector(WorldXY.X, WorldXY.Y, BotZ), ECC_WorldStatic, Params))
    {
        if (Hit.ImpactNormal.Z >= 0.65f && Hit.ImpactPoint.Z >= TerrainZ - 20.0 && Hit.ImpactPoint.Z <= TerrainZ + 115.0)
        {
            return double(Hit.ImpactPoint.Z);
        }
    }
    return TerrainZ;
}

void AHunterLodgeNpc::UpdateProximityPresentation(bool bForce)
{
    if (!BodyMesh) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (!bProximityInitialized || bProximityRenderActive)
        {
            bProximityInitialized = true;
            bProximityRenderActive = false;
            BodyMesh->bPauseAnims = true;
            BodyMesh->SetComponentTickEnabled(false);
            BodyMesh->SetVisibility(false, true);
            if (PreyMesh) { PreyMesh->bPauseAnims = true; PreyMesh->SetVisibility(false, true); PreyMesh->SetComponentTickEnabled(false); }
        }
        const float DesiredDSTick = MountedWagon.IsValid() ? 0.f : 0.50f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredDSTick, 0.01f))
        {
            SetActorTickInterval(DesiredDSTick);
        }
        return;
    }

    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && bProximityInitialized && Now < NextProximityCheckAt) return;
    NextProximityCheckAt = Now + ((!bProximityRenderActive && !bAppearanceApplied && !MountedWagon.IsValid()) ? 0.50 : 0.20);

    bool bHasView = false;
    const double ViewDist = VillagePresentationView::Distance(*World, GetActorLocation(), 90.0, &bHasView);

    const float BaseEnterDist = CVarHunterRenderDistCm.GetValueOnGameThread();
    bool bWantActive = (BaseEnterDist <= 0.f) || LocalConversationViewer.IsValid();
    if (!bWantActive)
    {
        const bool bMounted = MountedWagon.IsValid();
        const double EnterDist = bMounted
            ? FMath::Max(double(BaseEnterDist), double(HunterNpcAssets::WagonMinRenderDistCm))
            : double(BaseEnterDist);
        const double Hysteresis = bMounted
            ? double(HunterNpcAssets::WagonHysteresisCm)
            : double(HunterNpcAssets::FootHysteresisCm);
        const double Cutoff = (bProximityInitialized && bProximityRenderActive) ? (EnterDist + Hysteresis) : EnterDist;
        bWantActive = bHasView && (ViewDist <= Cutoff);
    }

    const bool bForceKeepVisuals = bWantActive || LocalConversationViewer.IsValid();
    const auto Residency = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        Now, ViewDist, bHasView, bAppearanceApplied, bForceKeepVisuals, /*bHiddenResting*/ false, LastVisualNeededAt);

    if (Residency == FPSWorkerHeadAppearance::EOutpostVisualAction::Release)
    {
        if (bAppearanceApplied || VisualLoadHandle.IsValid() || !bProximityInitialized || bProximityRenderActive)
        {
            ReleaseAppearanceAndAnims();
            bProximityInitialized = true;
        }
        const float DesiredIdleTick = MountedWagon.IsValid() ? 0.f : 0.50f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredIdleTick, 0.01f))
        {
            SetActorTickInterval(DesiredIdleTick);
        }
        return;
    }

    if (Residency == FPSWorkerHeadAppearance::EOutpostVisualAction::PreloadOnly)
    {
        if (!bAppearanceApplied) EnsureVisualPreload();
    }
    else if (Residency == FPSWorkerHeadAppearance::EOutpostVisualAction::KeepOrHydrate && !bAppearanceApplied)
    {
        if (!bHasView || LocalConversationViewer.IsValid())
        {
            ApplyAppearanceAndAnims();
        }
        else
        {
            EnsureVisualPreload();
            if (!VisualLoadHandle.IsValid() || VisualLoadHandle->HasLoadCompleted())
            {
                ApplyAppearanceAndAnims();
            }
        }
    }

    if (bWantActive && !bAppearanceApplied)
    {
        bWantActive = false;
    }

    if (bAppearanceApplied)
    {
        FPSWorkerHeadAppearance::UpdateWorkerHeadDetail(HeadMesh, HeadGrooms, float(ViewDist), bHasView, bWantActive);
    }

    if (bProximityInitialized && bWantActive == bProximityRenderActive)
    {
        return;
    }

    bProximityInitialized = true;
    bProximityRenderActive = bWantActive;

    if (bWantActive)
    {
        SetActorTickInterval(0.f);
        BodyMesh->bPauseAnims = false;
        BodyMesh->SetComponentTickEnabled(true);
        BodyMesh->SetVisibility(true, false);
        BodyMesh->SetHiddenInGame(false, false);
        if (WorkwearMesh)
        {
            WorkwearMesh->SetVisibility(true, false);
            WorkwearMesh->SetHiddenInGame(false, false);
        }
        FPSWorkerHeadAppearance::SetWorkerHeadVisibility(HeadMesh, HeadGrooms, true, false);
        if (auto* Anim = Cast<UHunterLodgeAnimInstance>(BodyMesh->GetAnimInstance()))
        {
            const EHunterNpcAnimState EffState = ResolveEffectiveAnimState();
            Anim->SetAnimInputs(EffState, ReplicatedMoveSpeed, 1.f, true, ComputeEffectiveExplicitTime(EffState));
        }
        // Immediate 0-dt evaluation + Groom transform flush -> ZERO T-pose pop and ZERO detached hair frame!
        BodyMesh->TickAnimation(0.f, false);
        BodyMesh->RefreshBoneTransforms();
        if (HeadMesh)
        {
            HeadMesh->TickAnimation(0.f, false);
            HeadMesh->RefreshBoneTransforms();
        }
        FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
        UpdateBowAndStringTransform();
        UpdatePreyAndArrowPresentation();
    }
    else
    {
        SetActorTickInterval(MountedWagon.IsValid() ? 0.f : 0.25f);
        BodyMesh->bPauseAnims = true;
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetHiddenInGame(true, false);
        if (WorkwearMesh)
        {
            WorkwearMesh->SetVisibility(false, false);
            WorkwearMesh->SetHiddenInGame(true, false);
        }
        FPSWorkerHeadAppearance::SetWorkerHeadVisibility(HeadMesh, HeadGrooms, false, false);
        if (BowMesh) BowMesh->SetVisibility(false);
        for (UStaticMeshComponent* Part : { BowGripMesh.Get(), BowRestMesh.Get(), BowSightMesh.Get(), BowStringUpper.Get(), BowStringLower.Get(), NockedArrowMesh.Get(), FlyingArrowMesh.Get() })
        {
            if (Part) Part->SetVisibility(false);
        }
        if (PreyMesh)
        {
            PreyMesh->bPauseAnims = true;
            PreyMesh->SetComponentTickEnabled(false);
            PreyMesh->SetVisibility(false, true);
            PreyMesh->SetHiddenInGame(true, false);
        }
    }
}

void AHunterLodgeNpc::UpdateMountedSeatTransform()
{
    ALumberMillTimberWagon* Wagon = MountedWagon.Get();
    if (TickPrereqWagon.Get() != Wagon)
    {
        if (ALumberMillTimberWagon* Old = TickPrereqWagon.Get())
        {
            RemoveTickPrerequisiteActor(Old);
        }
        if (IsValid(Wagon))
        {
            AddTickPrerequisiteActor(Wagon);
        }
        TickPrereqWagon = Wagon;
    }
    if (!IsValid(Wagon))
    {
        ActiveExplicitTimeSec = -1.f;
        return;
    }

    if (USceneComponent* RearAnchor = Wagon->GetRearSeatAnchor())
    {
        const EWagonTransferMode Mode = static_cast<EWagonTransferMode>(ReplicatedTransferMode);
        if (WagonTransfer::IsTransferring(Mode))
        {
            UWorld* World = GetWorld();
            if (!CachedHills.IsValid() && World)
            {
                for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
                {
                    if (IsValid(*It)) { CachedHills = *It; break; }
                }
            }
            const double ServerNow = GetServerNowSeconds();
            const float Elapsed = (ReplicatedTransferStartTime >= 0.f)
                ? FMath::Clamp(float(ServerNow - double(ReplicatedTransferStartTime)), 0.f, WagonTransfer::DurationFor(Mode))
                : 0.f;
            ActiveExplicitTimeSec = Elapsed;

            const FVector StageXY = WagonTransfer::ComputeRearGroundStagingXYWorld(Wagon, WagonTransfer::RearSeatYCm);
            const double GroundZ = SampleGroundZAt(StageXY, Wagon->GetActorLocation().Z);
            FVector WorldPos;
            FRotator WorldRot;
            WagonTransfer::EvalRearBenchWorldPose(Wagon, RearAnchor, Mode, Elapsed, GroundZ, WorldPos, WorldRot);
            SetActorLocationAndRotation(WorldPos, WorldRot);
            if (bProximityRenderActive)
            {
                FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
            }
            return;
        }

        ActiveExplicitTimeSec = -1.f;
        FVector WorldPos;
        FRotator WorldRot;
        WagonTransfer::EvalRearBenchWorldPose(Wagon, RearAnchor, EWagonTransferMode::Seated, 0.f, 0.0, WorldPos, WorldRot);
        SetActorLocationAndRotation(WorldPos, WorldRot);
        if (bProximityRenderActive)
        {
            FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
        }
    }
}

void AHunterLodgeNpc::SetRodBetween(UStaticMeshComponent* Rod, const FVector& A, const FVector& B, float RadiusCm) const
{
    if (!Rod) return;
    const FVector Delta = B - A;
    const double Len = Delta.Size();
    if (Len < 0.2)
    {
        Rod->SetVisibility(false);
        return;
    }
    const FQuat Rot = FQuat::FindBetweenNormals(FVector::UpVector, Delta / Len);
    Rod->SetRelativeLocationAndRotation((A + B) * 0.5, Rot.Rotator());
    Rod->SetRelativeScale3D(FVector(RadiusCm / 50.0, RadiusCm / 50.0, Len / 100.0));
    Rod->SetVisibility(true);
}

void AHunterLodgeNpc::OnBodyPoseFinalized()
{
    if (!bProximityRenderActive || !bAppearanceApplied) return;
    UpdateBowAndStringTransform();
}

void AHunterLodgeNpc::UpdateBowAndStringTransform()
{
    if (!bProximityRenderActive || !bAppearanceApplied || !BodyMesh || !BowRoot || !BowMesh) return;

    const EHunterNpcAnimState EffState = ResolveEffectiveAnimState();
    const bool bInHand = (EffState == EHunterNpcAnimState::BowCarry
        || EffState == EHunterNpcAnimState::BowDraw
        || EffState == EHunterNpcAnimState::BowHold
        || EffState == EHunterNpcAnimState::BowRelease);
    const bool bSeated = (EffState == EHunterNpcAnimState::RideRearBench
        || EffState == EHunterNpcAnimState::BoardRear
        || EffState == EHunterNpcAnimState::AlightRear
        || EffState == EHunterNpcAnimState::SitTavern);

    // Hide bow cleanly while seated on Rear Tailboard Bench or Tavern Stool (zero backrest/table/log clipping!).
    if (bSeated)
    {
        BowMesh->SetVisibility(false);
        BowGripMesh->SetVisibility(false);
        BowRestMesh->SetVisibility(false);
        BowSightMesh->SetVisibility(false);
        BowStringUpper->SetVisibility(false);
        BowStringLower->SetVisibility(false);
        NockedArrowMesh->SetVisibility(false);
        return;
    }

    BowMesh->SetVisibility(true);
    BowGripMesh->SetVisibility(BowGripMesh->GetStaticMesh() != nullptr);
    BowRestMesh->SetVisibility(BowRestMesh->GetStaticMesh() != nullptr);
    BowSightMesh->SetVisibility(BowSightMesh->GetStaticMesh() != nullptr);

    const auto* Anim = Cast<UHunterLodgeAnimInstance>(BodyMesh->GetAnimInstance());
    FVector NockLocal = HunterNpcAssets::BraceNockCm;
    bool bShowNockedArrow = false;

    if (bInHand)
    {
        // Attach bow using exact authored SparrowBowRightHold / SparrowBowGrip / SparrowBowRightGrip curves!
        FTransform GripLocal = HunterNpcAssets::BowInLeftHandFallback;
        FVector HandRNock = FVector::ZeroVector;
        float EvalPhase = 0.5f;
        bool bRightHandHold = false;
        if (Anim)
        {
            Anim->GetEvaluatedBowContact(GripLocal, HandRNock, EvalPhase, bRightHandHold);
        }
        const FTransform HandWorld = BodyMesh->GetSocketTransform(bRightHandHold ? TEXT("hand_r") : TEXT("hand_l"), RTS_World);
        const FTransform BowWorld = GripLocal * HandWorld;
        BowRoot->SetWorldTransform(BowWorld);

        const bool bDrawing = !bRightHandHold && (EffState == EHunterNpcAnimState::BowDraw || EffState == EHunterNpcAnimState::BowHold);
        if (bDrawing)
        {
            const FTransform HandRWorld = BodyMesh->GetSocketTransform(TEXT("hand_r"), RTS_World);
            const FVector PullLocal = BowWorld.InverseTransformPosition(HandRWorld.TransformPosition(HandRNock));
            // Clamp string draw smoothly along bow plane (-X pull) so string never kinks or inverts!
            const float DrawWeight = (EffState == EHunterNpcAnimState::BowHold)
                ? 1.f
                : FMath::SmoothStep(0.15f, 0.92f, EvalPhase);
            FVector TargetNock(
                FMath::Clamp(PullLocal.X, -58.0, -24.081),
                FMath::Clamp(PullLocal.Y, -6.0, 6.0),
                FMath::Clamp(PullLocal.Z, -5.0, 8.0));
            NockLocal = FMath::Lerp(HunterNpcAssets::BraceNockCm, TargetNock, DrawWeight);
            bShowNockedArrow = true;
        }
    }
    else
    {
        // Slung flat & diagonally across upper back (bow X-Z plane PERPENDICULAR to character forward facing!),
        // upper limb rising behind right shoulder and lower limb behind left hip, with arrow rest & sight
        // facing cleanly outward (+ChestBack) and zero tunic/shoulder/hip clipping!
        const FVector SpinePos = BodyMesh->GetSocketLocation(TEXT("spine_03"));
        const FVector PelvisPos = BodyMesh->GetSocketLocation(TEXT("pelvis"));
        const FVector ClavL = BodyMesh->GetSocketLocation(TEXT("clavicle_l"));
        const FVector ClavR = BodyMesh->GetSocketLocation(TEXT("clavicle_r"));
        FVector ChestUp = (SpinePos - PelvisPos).GetSafeNormal();
        if (ChestUp.IsNearlyZero()) ChestUp = FVector::UpVector;
        FVector ChestRight = ClavR - ClavL;
        ChestRight = (ChestRight - ChestUp * FVector::DotProduct(ChestRight, ChestUp)).GetSafeNormal();
        if (ChestRight.IsNearlyZero()) ChestRight = GetActorRightVector();
        FVector ChestBack = FVector::CrossProduct(ChestUp, ChestRight).GetSafeNormal();
        if (ChestBack.IsNearlyZero()) ChestBack = -GetActorForwardVector();

        // BowZ: diagonal up-right (~30 deg tilt from vertical) with subtle anatomical back slope (-0.045 * ChestBack)
        // so lower tip clears glutes/thighs while walking and upper tip tracks cleanly past the right shoulder blade.
        const FVector BowZ = (ChestUp * 0.862 + ChestRight * 0.504 - ChestBack * 0.045).GetSafeNormal();
        const FVector BackNormal = (ChestBack + ChestUp * 0.045).GetSafeNormal();
        // BowY = -BackNormal -> bow flat plane (X-Z) sits parallel to back & perpendicular to character facing,
        // and protruding sight/arrow-rest (local Y < 0) project outward along +ChestBack away from his back!
        const FVector BowY = (-BackNormal - BowZ * FVector::DotProduct(-BackNormal, BowZ)).GetSafeNormal();
        const FVector BowX = FVector::CrossProduct(BowY, BowZ).GetSafeNormal();
        const FQuat BowQ = FRotationMatrix::MakeFromXZ(BowX, BowZ).ToQuat();
        // Center bow visual midpoint (local X = -12 cm between grip X=0 & string X=-24) flush behind shoulder blades:
        const FVector BackCenter = SpinePos + ChestBack * 17.8 + ChestUp * 3.5;
        const FVector BowPos = BackCenter + BowX * 12.0;
        BowRoot->SetWorldTransform(FTransform(BowQ, BowPos));
    }

    // Flex the 11-bone wooden longbow limbs dynamically with string draw load and read deflected tips!
    FVector UpperTip = HunterNpcAssets::UpperTipCm;
    FVector LowerTip = HunterNpcAssets::LowerTipCm;
    BowMesh->ApplyStringLoad(NockLocal, HunterNpcAssets::BraceNockCm, 1.15f);
    BowMesh->Tips(UpperTip, LowerTip);

    SetRodBetween(BowStringUpper, UpperTip, NockLocal, HunterNpcAssets::StringRadiusCm);
    SetRodBetween(BowStringLower, LowerTip, NockLocal, HunterNpcAssets::StringRadiusCm);

    if (bShowNockedArrow && NockedArrowMesh->GetStaticMesh())
    {
        const FVector Axis = (HunterNpcAssets::ArrowRestCm - NockLocal).GetSafeNormal();
        AArtisanDefenseArrow::FitWoodArrow(*NockedArrowMesh, NockLocal, NockLocal + Axis * HunterNpcAssets::ArrowLengthCm);
        NockedArrowMesh->SetVisibility(true);
    }
    else
    {
        NockedArrowMesh->SetVisibility(false);
    }
}

void AHunterLodgeNpc::ApplyPreySpeciesMeshAndMat(EHunterPreySpecies Species)
{
    if (!PreyMesh) return;
    const uint8 Idx = FMath::Clamp<uint8>(static_cast<uint8>(Species), 0, 2);
    if (AppliedPreySpecies == Idx && PreyMesh->GetSkeletalMeshAsset() && PreyFadeMID) return;

    USkeletalMesh* PreySK = LoadObject<USkeletalMesh>(nullptr, HunterNpcAssets::PreyMeshes[Idx]);
    UMaterialInterface* FadeMI = LoadObject<UMaterialInterface>(nullptr, HunterNpcAssets::PreyFadeMIs[Idx]);
    if (!PreySK || !FadeMI) return;

    PreyMesh->SetSkeletalMeshAsset(PreySK);
    PreyFadeMID = UMaterialInstanceDynamic::Create(FadeMI, this);
    if (PreyFadeMID)
    {
        for (int32 Slot = 0; Slot < PreyMesh->GetNumMaterials(); ++Slot)
        {
            PreyMesh->SetMaterial(Slot, PreyFadeMID);
        }
    }
    AppliedPreySpecies = Idx;
    AppliedPreyAnimStage = 255;
}

void AHunterLodgeNpc::UpdatePreyAndArrowPresentation()
{
    if (!bProximityRenderActive || !bAppearanceApplied || !PreyMesh) return;

    const EHunterPreyStage Stage = static_cast<EHunterPreyStage>(ReplicatedPrey.Stage);
    const EHunterPreySpecies Species = static_cast<EHunterPreySpecies>(FMath::Clamp<uint8>(ReplicatedPrey.Species, 0, 2));
    const double ServerNow = GetServerNowSeconds();

    if (Stage == EHunterPreyStage::Hidden)
    {
        PreyMesh->bPauseAnims = true;
        PreyMesh->SetComponentTickEnabled(false);
        PreyMesh->SetVisibility(false, true);
        PreyMesh->SetHiddenInGame(true, false);
        if (FlyingArrowMesh) FlyingArrowMesh->SetVisibility(false);
        AppliedPreyAnimStage = 255;
        return;
    }

    ApplyPreySpeciesMeshAndMat(Species);
    if (!PreyMesh->GetSkeletalMeshAsset() || !PreyFadeMID) return;

    const float StageAge = (ReplicatedPrey.StageStartServerTime >= 0.f)
        ? FMath::Max(0.f, float(ServerNow - double(ReplicatedPrey.StageStartServerTime)))
        : 0.f;

    // Smooth dithered fade-in on bow draw (0 -> 1) & smooth fade-out during harvest pickup (1 -> 0)!
    float FadeAlpha = 1.f;
    if (Stage == EHunterPreyStage::FadingIn)
    {
        FadeAlpha = FMath::SmoothStep(0.f, 1.f, FMath::Clamp(StageAge / HunterNpcAssets::PreyFadeInSec, 0.f, 1.f));
    }
    else if (Stage == EHunterPreyStage::FadingOut)
    {
        FadeAlpha = 1.f - FMath::SmoothStep(0.f, 1.f, FMath::Clamp(StageAge / HunterNpcAssets::PreyFadeOutSec, 0.f, 1.f));
    }
    PreyFadeMID->SetScalarParameterValue(TEXT("PreyFadeAlpha"), FadeAlpha);

    // AnimalVarietyPack meshes face +Y locally -> Yaw - 90 deg aligns +X forward with ReplicatedPrey.YawDeg (exact wildlife.json meshYaw=-90).
    PreyMesh->SetWorldLocationAndRotation(ReplicatedPrey.WorldPos, FRotator(0.f, ReplicatedPrey.YawDeg - 90.f, 0.f));
    const bool bShowPrey = (FadeAlpha > 0.005f);
    PreyMesh->SetVisibility(bShowPrey, false);
    PreyMesh->SetHiddenInGame(!bShowPrey, false);
    PreyMesh->bPauseAnims = !bShowPrey;
    PreyMesh->SetComponentTickEnabled(bShowPrey);

    // Play grazing idle when alive, and exact one-shot Death animation when hit!
    const uint8 DesiredAnimGroup = (Stage == EHunterPreyStage::FadingIn || Stage == EHunterPreyStage::AliveTarget) ? 0 : 1;
    const uint8 SpIdx = static_cast<uint8>(Species);
    if (AppliedPreyAnimStage != DesiredAnimGroup)
    {
        UAnimSequence* Clip = LoadObject<UAnimSequence>(nullptr,
            DesiredAnimGroup == 0 ? HunterNpcAssets::PreyIdleAnims[SpIdx] : HunterNpcAssets::PreyDeathAnims[SpIdx]);
        if (Clip)
        {
            PreyMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
            PreyMesh->PlayAnimation(Clip, DesiredAnimGroup == 0);
            if (DesiredAnimGroup == 1)
            {
                const float Len = FMath::Max(Clip->GetPlayLength(), 0.05f);
                const float StartPos = (Stage == EHunterPreyStage::Dying) ? FMath::Clamp(StageAge, 0.f, Len) : Len;
                PreyMesh->SetPosition(StartPos, false);
                if (Stage == EHunterPreyStage::Dying && !FMath::IsNearlyEqual(LastPlayedDeathStartTime, ReplicatedPrey.StageStartServerTime, 0.05f))
                {
                    LastPlayedDeathStartTime = ReplicatedPrey.StageStartServerTime;
                    if (PreyDeathSfx[SpIdx] && StageAge <= HunterNpcAssets::MaxFreshSfxAgeSec)
                    {
                        ColdSteelSpatialAudio::PlayAtLocation(this, PreyDeathSfx[SpIdx], ReplicatedPrey.WorldPos, EColdSteelAudioTier::BowAndMelee, 0.42f);
                    }
                }
            }
            PreyMesh->TickAnimation(0.f, false);
            PreyMesh->RefreshBoneTransforms();
        }
        AppliedPreyAnimStage = DesiredAnimGroup;
    }

    // Flying & embedded arrow presentation from bow release straight into prey chest!
    if (FlyingArrowMesh && FlyingArrowMesh->GetStaticMesh() && ReplicatedPrey.ArrowLaunchServerTime >= 0.f)
    {
        const float FlightAge = float(ServerNow - double(ReplicatedPrey.ArrowLaunchServerTime));
        if (FlightAge >= 0.f && bShowPrey && FadeAlpha > 0.25f)
        {
            if (!FMath::IsNearlyEqual(LastPlayedArrowLaunchTime, ReplicatedPrey.ArrowLaunchServerTime, 0.05f))
            {
                LastPlayedArrowLaunchTime = ReplicatedPrey.ArrowLaunchServerTime;
                if (BowReleaseSfx && FlightAge <= HunterNpcAssets::MaxFreshSfxAgeSec)
                {
                    ColdSteelSpatialAudio::PlayAtLocation(this, BowReleaseSfx, ReplicatedPrey.ShotOrigin, EColdSteelAudioTier::BowAndMelee, 0.55f);
                }
            }
            const FVector StartP = ReplicatedPrey.ShotOrigin;
            const FVector HitP = ReplicatedPrey.WorldPos + FVector(0.0, 0.0, double(HunterNpcAssets::PreyChestHeightCm[SpIdx]));
            const float T = FMath::Clamp(FlightAge / HunterNpcAssets::ArrowFlightDurationSec, 0.f, 1.f);
            if (T < 1.f)
            {
                // Parabolic ballistic flight arc (oriented via FitWoodArrow for exact tip-first SM_Bow_WoodArrow axis!).
                const double ArcZ = 38.0 * 4.0 * double(T) * double(1.f - T);
                const FVector TipPos = FMath::Lerp(StartP, HitP, double(T)) + FVector(0.0, 0.0, ArcZ);
                const float TNext = FMath::Min(1.f, T + 0.05f);
                const FVector NextP = FMath::Lerp(StartP, HitP, double(TNext))
                    + FVector(0.0, 0.0, 38.0 * 4.0 * double(TNext) * double(1.f - TNext));
                const FVector Dir = (NextP - TipPos).GetSafeNormal();
                AArtisanDefenseArrow::FitWoodArrow(*FlyingArrowMesh, TipPos - Dir * HunterNpcAssets::ArrowLengthCm, TipPos);
                FlyingArrowMesh->SetVisibility(true);
            }
            else if (Stage == EHunterPreyStage::Dying)
            {
                // Embedded briefly in prey flank as it drops, then hides cleanly on corpse ground settle
                const FVector Dir = (HitP - StartP).GetSafeNormal();
                const float DropZ = FMath::Lerp(HunterNpcAssets::PreyChestHeightCm[SpIdx], 22.f, FMath::Clamp(StageAge / 0.85f, 0.f, 1.f));
                const FVector TipPos = ReplicatedPrey.WorldPos + FVector(0.0, 0.0, double(DropZ)) + Dir * 14.0;
                AArtisanDefenseArrow::FitWoodArrow(*FlyingArrowMesh, TipPos - Dir * HunterNpcAssets::ArrowLengthCm, TipPos);
                FlyingArrowMesh->SetVisibility(StageAge < 1.0f);
            }
            else
            {
                FlyingArrowMesh->SetVisibility(false);
            }
        }
        else
        {
            FlyingArrowMesh->SetVisibility(false);
        }
    }
    else if (FlyingArrowMesh)
    {
        FlyingArrowMesh->SetVisibility(false);
    }
}

void AHunterLodgeNpc::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    UpdateMountedSeatTransform();
    if (!MountedWagon.IsValid() && !HasAuthority() && bHasClientRepTarget)
    {
        const FVector NewLoc = FMath::VInterpTo(GetActorLocation(), ClientRepTargetLoc, DeltaSeconds, 12.f);
        const FRotator NewRot = FMath::RInterpTo(GetActorRotation(), ClientRepTargetRot, DeltaSeconds, 12.f);
        SetActorLocationAndRotation(NewLoc, NewRot);
    }

    UpdateProximityPresentation(false);
    if (!bProximityRenderActive)
    {
        return;
    }

    // Play bow draw sound once per fresh draw start when player is nearby (suppresses stale late-join replay).
    const EHunterNpcAnimState EffState = ResolveEffectiveAnimState();
    if (EffState == EHunterNpcAnimState::BowDraw && ReplicatedActionStartTime >= 0.f
        && !FMath::IsNearlyEqual(LastPlayedDrawStartTime, ReplicatedActionStartTime, 0.05f))
    {
        LastPlayedDrawStartTime = ReplicatedActionStartTime;
        const float DrawAge = float(GetServerNowSeconds() - double(ReplicatedActionStartTime));
        if (BowDrawSfx && DrawAge <= HunterNpcAssets::MaxFreshSfxAgeSec)
        {
            ColdSteelSpatialAudio::PlayAtLocation(this, BowDrawSfx, GetActorLocation() + FVector(0, 0, 50), EColdSteelAudioTier::BowAndMelee, 0.40f);
        }
    }

    // Compute exact clip-scaled explicit one-shot action time for synced BowDraw / BowRelease / PickupPrey on Host & Clients.
    const float ExplicitTime = ComputeEffectiveExplicitTime(EffState);

    // Gentle local facing toward conversing player when standing on foot.
    if (!MountedWagon.IsValid() && EffState != EHunterNpcAnimState::Walk
        && EffState != EHunterNpcAnimState::SitTavern && EffState != EHunterNpcAnimState::RideRearBench)
    {
        if (APlayerController* Viewer = LocalConversationViewer.Get())
        {
            if (const APawn* P = Viewer->GetPawn())
            {
                const FVector Delta = (P->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
                if (!Delta.IsNearlyZero())
                {
                    const FRotator Goal(0.f, FMath::RadiansToDegrees(FMath::Atan2(Delta.Y, Delta.X)), 0.f);
                    SetActorRotation(FMath::RInterpTo(GetActorRotation(), Goal, DeltaSeconds, 7.f));
                }
            }
        }
    }

    if (auto* Anim = Cast<UHunterLodgeAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->SetAnimInputs(EffState, ReplicatedMoveSpeed, 1.f, false, ExplicitTime);
    }

    UpdatePreyAndArrowPresentation();
}

void AHunterLodgeNpc::ConfigureForHeadlessQA(
    int32 AnimStateIdx,
    float ExplicitTimeSec,
    ALumberMillTimberWagon* Wagon,
    int32 TransferModeIdx,
    float TransferElapsedSec,
    double GroundZWorld,
    int32 PreySpeciesIdx,
    int32 PreyStageIdx,
    FVector PreyPos,
    float PreyYawDeg,
    float PreyFadeAlphaOverride,
    FVector ArrowTailWorld,
    FVector ArrowTipWorld,
    bool bShowFlyingArrow)
{
    if (!bAppearanceApplied)
    {
        ApplyAppearanceAndAnims();
    }
    bProximityInitialized = true;
    bProximityRenderActive = true;

    ReplicatedAnimState = static_cast<uint8>(FMath::Clamp(AnimStateIdx, 0, static_cast<int32>(EHunterNpcAnimState::SitTavern)));
    MountedWagon = Wagon;
    ReplicatedTransferMode = static_cast<uint8>(FMath::Clamp(TransferModeIdx, 0, static_cast<int32>(EWagonTransferMode::AlightRear)));
    ActiveExplicitTimeSec = ExplicitTimeSec;
    UpdateCapsuleCollision();

    if (IsValid(Wagon) && Wagon->GetRearSeatAnchor())
    {
        FVector WPos;
        FRotator WRot;
        WagonTransfer::EvalRearBenchWorldPose(
            Wagon, Wagon->GetRearSeatAnchor(), static_cast<EWagonTransferMode>(ReplicatedTransferMode),
            TransferElapsedSec, GroundZWorld, WPos, WRot);
        SetActorLocationAndRotation(WPos, WRot);
    }

    if (BodyMesh)
    {
        BodyMesh->SetUpdateAnimationInEditor(true);
        BodyMesh->bPauseAnims = false;
        BodyMesh->SetComponentTickEnabled(true);
        BodyMesh->SetVisibility(true, false);
        BodyMesh->SetHiddenInGame(false, false);
    }
    if (HeadMesh)
    {
        HeadMesh->SetUpdateAnimationInEditor(true);
    }
    if (WorkwearMesh)
    {
        WorkwearMesh->SetUpdateAnimationInEditor(true);
        WorkwearMesh->SetVisibility(true, false);
        WorkwearMesh->SetHiddenInGame(false, false);
    }
    FPSWorkerHeadAppearance::SetWorkerHeadVisibility(HeadMesh, HeadGrooms, true, false);

    if (BodyMesh)
    {
        if (auto* Anim = Cast<UHunterLodgeAnimInstance>(BodyMesh->GetAnimInstance()))
        {
            Anim->SetAnimInputs(static_cast<EHunterNpcAnimState>(ReplicatedAnimState), 0.f, 1.f, true, ExplicitTimeSec);
        }
        BodyMesh->TickAnimation(0.016f, false);
        BodyMesh->RefreshBoneTransforms();
    }
    if (HeadMesh)
    {
        HeadMesh->TickAnimation(0.016f, false);
        HeadMesh->RefreshBoneTransforms();
        HeadMesh->UpdateBounds();
        HeadMesh->MarkRenderTransformDirty();
        HeadMesh->MarkRenderDynamicDataDirty();
    }
    if (WorkwearMesh)
    {
        WorkwearMesh->RefreshBoneTransforms();
        WorkwearMesh->UpdateBounds();
        WorkwearMesh->MarkRenderTransformDirty();
    }
    FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
    for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
    {
        if (IsValid(Groom) && Groom->IsRegistered())
        {
            Groom->UpdateComponentToWorld();
            Groom->UpdateBounds();
            Groom->TickComponent(0.016f, LEVELTICK_All, nullptr);
            Groom->MarkRenderTransformDirty();
            Groom->MarkRenderDynamicDataDirty();
        }
    }
    UpdateBowAndStringTransform();

    // Configure prey mesh & dither fade alpha deterministically for QA capture.
    if (PreyMesh)
    {
        PreyMesh->SetUpdateAnimationInEditor(true);
        const EHunterPreyStage Stage = static_cast<EHunterPreyStage>(FMath::Clamp(PreyStageIdx, 0, static_cast<int32>(EHunterPreyStage::FadingOut)));
        if (Stage == EHunterPreyStage::Hidden)
        {
            PreyMesh->SetVisibility(false, true);
            PreyMesh->SetHiddenInGame(true, false);
        }
        else
        {
            const EHunterPreySpecies Sp = static_cast<EHunterPreySpecies>(FMath::Clamp(PreySpeciesIdx, 0, 2));
            ApplyPreySpeciesMeshAndMat(Sp);
            if (PreyFadeMID)
            {
                PreyFadeMID->SetScalarParameterValue(TEXT("PreyFadeAlpha"), FMath::Clamp(PreyFadeAlphaOverride, 0.f, 1.f));
            }
            PreyMesh->SetWorldLocationAndRotation(PreyPos, FRotator(0.f, PreyYawDeg - 90.f, 0.f));
            PreyMesh->SetVisibility(true, false);
            PreyMesh->SetHiddenInGame(false, false);
            const uint8 SpIdx = static_cast<uint8>(Sp);
            const bool bDead = (Stage == EHunterPreyStage::Dying || Stage == EHunterPreyStage::DownedCorpse || Stage == EHunterPreyStage::FadingOut);
            if (UAnimSequence* Clip = LoadObject<UAnimSequence>(nullptr, bDead ? HunterNpcAssets::PreyDeathAnims[SpIdx] : HunterNpcAssets::PreyIdleAnims[SpIdx]))
            {
                PreyMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
                PreyMesh->PlayAnimation(Clip, !bDead);
                PreyMesh->SetPosition(bDead ? Clip->GetPlayLength() : 0.4f, false);
                PreyMesh->TickAnimation(0.f, false);
                PreyMesh->RefreshBoneTransforms();
            }
        }
    }

    if (FlyingArrowMesh)
    {
        if (bShowFlyingArrow && FlyingArrowMesh->GetStaticMesh())
        {
            AArtisanDefenseArrow::FitWoodArrow(*FlyingArrowMesh, ArrowTailWorld, ArrowTipWorld);
            FlyingArrowMesh->SetVisibility(true);
            FlyingArrowMesh->SetHiddenInGame(false);
        }
        else
        {
            FlyingArrowMesh->SetVisibility(false);
        }
    }

    // Flush ALL dirty SkinCache / Groom / StaticMesh scene proxies into World->Scene before offscreen commandlet capture!
    if (UWorld* World = GetWorld())
    {
        World->SendAllEndOfFrameUpdates();
    }
}

FVector AHunterLodgeNpc::GetBoneWorldLocationQA(FName BoneName) const
{
    return BodyMesh ? BodyMesh->GetSocketLocation(BoneName) : FVector::ZeroVector;
}

FVector AHunterLodgeNpc::GetHeadMeshBoneWorldLocationQA(FName BoneName) const
{
    return HeadMesh ? HeadMesh->GetSocketLocation(BoneName) : FVector::ZeroVector;
}

int32 AHunterLodgeNpc::GetActiveGroomCountQA() const
{
    int32 Count = 0;
    for (const TObjectPtr<UGroomComponent>& G : HeadGrooms)
    {
        if (IsValid(G) && G->GroomAsset != nullptr) ++Count;
    }
    return Count;
}

FVector AHunterLodgeNpc::GetPrimaryGroomWorldLocationQA() const
{
    for (const TObjectPtr<UGroomComponent>& G : HeadGrooms)
    {
        if (IsValid(G) && G->GroomAsset != nullptr)
        {
            return G->GetComponentLocation();
        }
    }
    return FVector::ZeroVector;
}

bool AHunterLodgeNpc::IsBodyAnimPausedQA() const
{
    return BodyMesh ? BodyMesh->bPauseAnims : true;
}

void AHunterLodgeNpc::EvaluateProximityAtDistanceQA(float SimulatedDistCm)
{
    const float EnterDist = MountedWagon.IsValid()
        ? FMath::Max(CVarHunterRenderDistCm.GetValueOnGameThread(), HunterNpcAssets::WagonMinRenderDistCm)
        : CVarHunterRenderDistCm.GetValueOnGameThread();
    const bool bWantActive = (EnterDist <= 0.f) || (SimulatedDistCm <= EnterDist);
    bProximityInitialized = true;
    bProximityRenderActive = bWantActive;
    if (BodyMesh)
    {
        BodyMesh->bPauseAnims = !bWantActive;
        BodyMesh->SetComponentTickEnabled(bWantActive);
        BodyMesh->SetVisibility(bWantActive, !bWantActive);
        BodyMesh->SetHiddenInGame(!bWantActive, false);
    }
    if (WorkwearMesh)
    {
        WorkwearMesh->SetVisibility(bWantActive, false);
        WorkwearMesh->SetHiddenInGame(!bWantActive, false);
    }
    FPSWorkerHeadAppearance::SetWorkerHeadVisibility(HeadMesh, HeadGrooms, bWantActive, false);
    if (!bWantActive && PreyMesh)
    {
        PreyMesh->bPauseAnims = true;
        PreyMesh->SetVisibility(false, true);
    }
}
