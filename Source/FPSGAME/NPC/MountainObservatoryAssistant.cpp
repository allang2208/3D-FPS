#include "MountainObservatoryAssistant.h"
#include "../Characters/FPSFaceCustomizationApply.h"
#include "../Characters/FPSFaceCustomizationTypes.h"
#include "../Characters/FPSPlayerHeadAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"

namespace ObservatoryAssistantAssets
{
    const TCHAR* MaleBodySK = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantMale_Body.SK_Obs_AssistantMale_Body");
    const TCHAR* MaleIdleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstMale_Idle.A_Obs_AsstMale_Idle");
    const TCHAR* MaleObserveAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstMale_ObserveSky.A_Obs_AsstMale_ObserveSky");
    const TCHAR* MaleNotesAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstMale_SurveyNotes.A_Obs_AsstMale_SurveyNotes");

    const TCHAR* FemaleBodySK = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body.SK_Obs_AssistantFemale_Body");
    const TCHAR* FemaleIdleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_Idle.A_Obs_AsstFemale_Idle");
    const TCHAR* FemaleReadAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_ReadLedger.A_Obs_AsstFemale_ReadLedger");
    const TCHAR* FemalePonderAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_PonderStudy.A_Obs_AsstFemale_PonderStudy");

    constexpr float BodyMaxDrawDistCm = 10000.f;
    constexpr float HeadMaxDrawDistCm = 4500.f;
    constexpr float GroomMaxDrawDistCm = 3500.f;
    constexpr float NetCullDistCm = 16000.f;

    UAnimSequence* LoadOptionalAnim(const TCHAR* ObjectPath)
    {
        const FString PackagePath = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
        if (!FPackageName::DoesPackageExist(PackagePath))
        {
            return nullptr;
        }
        return LoadObject<UAnimSequence>(nullptr, ObjectPath);
    }

    // Approved Male B (男 B · 天文观象师 · 儒雅学者) modular face specification.
    FFPSFaceCustomization BuildMaleBFaceSpec()
    {
        FFPSFaceCustomization F;
        F.FaceShapeId = 2;
        F.EyeShapeId = 3;
        F.NoseShapeId = 3;
        F.MouthShapeId = 3;
        F.EyebrowStyleId = 3; // slight_arch
        F.BeardStyleId = 1;   // short_stubble
        F.HairColorId = 1;    // 深褐
        F.EyeColorId = 3;     // 冷灰蓝
        F.JawWidth = -8;
        F.ChinShape = -2;
        F.CheekFullness = -12;
        F.BrowDepth = 18;
        F.EyeTilt = 8;
        F.NoseHeight = 14;
        F.NoseWidth = -8;
        F.SkinToneLightness = 12;
        F.SkinToneWarmth = -4;
        F.HairBrightness = -44;
        return F;
    }

    // Approved Female C (女 C · 观星见习生 · 灵动明朗) modular face specification.
    FFPSFaceCustomization BuildFemaleCFaceSpec()
    {
        FFPSFaceCustomization F;
        F.FaceShapeId = 5;
        F.EyeShapeId = 4;
        F.NoseShapeId = 2;
        F.MouthShapeId = 2;
        F.EyebrowStyleId = 1; // slight_arch
        F.BeardStyleId = 1;   // curl eyelashes (mapped onto BeardStyleId for Kaitlin)
        F.HairColorId = 1;    // 深褐 (warm chestnut)
        F.EyeColorId = 5;     // 森林绿
        F.EyeSpacing = -46;
        F.EyeTilt = -32;
        F.JawWidth = -40;
        F.CheekWidth = -30;
        F.ChinLength = -24;
        F.ChinShape = -10;
        F.CheekFullness = 10;
        F.NoseWidth = -12;
        F.MouthWidth = -36;
        F.LipThickness = -32;
        F.SkinToneLightness = 18;
        F.SkinToneWarmth = 0;
        F.HairBrightness = -16;
        return F;
    }

    UGroomComponent* SpawnAssistantGroom(
        AActor* Owner,
        USkeletalMeshComponent* HeadMesh,
        const TCHAR* AssetPath,
        const TCHAR* BindingPath,
        UMaterialInterface* HairMat,
        FName RoleTag)
    {
        if (!Owner || !HeadMesh || !AssetPath || !BindingPath) return nullptr;
        auto* Asset = LoadObject<UGroomAsset>(nullptr, AssetPath);
        auto* Binding = LoadObject<UGroomBindingAsset>(nullptr, BindingPath);
        if (!Asset || !Binding)
        {
            UE_LOG(LogTemp, Warning, TEXT("OBS_ASSISTANT missing groom or binding: %s / %s"), AssetPath, BindingPath);
            return nullptr;
        }

        auto* Groom = NewObject<UGroomComponent>(Owner, NAME_None, RF_Transient);
        Owner->AddInstanceComponent(Groom);
        Groom->ComponentTags.Add(RoleTag);
        Groom->SetupAttachment(HeadMesh);
        Groom->SetRelativeTransform(FTransform::Identity);
        Groom->SetGroomAsset(Asset, Binding, false);
        // All 7 referenced customizable/native groom assets already have enable_simulation=False baked in;
        // do NOT set SimulationSettings.bOverrideSettings=true with default SimulationSetup, which offsets bound strands.
        Groom->bUseAttachParentBound = true;
        Groom->bVisibleInRayTracing = false;
        Groom->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Groom->SetGenerateOverlapEvents(false);
        Groom->SetReceivesDecals(false);
        Groom->LDMaxDrawDistance = GroomMaxDrawDistCm;
        if (HairMat)
        {
            for (int32 Slot = 0; Slot < Groom->GetNumMaterials(); ++Slot)
            {
                Groom->SetMaterial(Slot, HairMat);
            }
        }
        Groom->RegisterComponent();
        Groom->AddTickPrerequisiteComponent(HeadMesh);
        return Groom;
    }
}

AMountainObservatoryAssistant::AMountainObservatoryAssistant()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = true;
    bAlwaysRelevant = false;
    SetNetCullDistanceSquared(FMath::Square(ObservatoryAssistantAssets::NetCullDistCm));
    SetReplicateMovement(true);
    SetCanBeDamaged(false);
    SetNetUpdateFrequency(1.f);

    Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Capsule"));
    Capsule->InitCapsuleSize(CapsuleRadius, CapsuleHalfHeight);
    Capsule->SetCollisionObjectType(ECC_WorldDynamic);
    Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
    Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Capsule->SetCanEverAffectNavigation(false);
    Capsule->SetGenerateOverlapEvents(false);
    SetRootComponent(Capsule);

    BodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyMesh"));
    BodyMesh->SetupAttachment(Capsule);
    // Assistant meshes face +Y in UE asset space (exact parity with SK_Jason_Base / SK_Kaitlin_Base) -> yaw -90 deg aligns forward with actor +X.
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -CapsuleHalfHeight), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    BodyMesh->bVisibleInRayTracing = false;
    BodyMesh->SetCastShadow(true);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    BodyMesh->bEnableUpdateRateOptimizations = true;
    BodyMesh->LDMaxDrawDistance = ObservatoryAssistantAssets::BodyMaxDrawDistCm;

    HeadMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("HeadMesh"));
    HeadMesh->SetupAttachment(BodyMesh);
    HeadMesh->SetRelativeTransform(FTransform::Identity);
    HeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HeadMesh->SetGenerateOverlapEvents(false);
    HeadMesh->SetReceivesDecals(false);
    HeadMesh->bVisibleInRayTracing = false;
    HeadMesh->SetCastShadow(true);
    HeadMesh->bUseAttachParentBound = true;
    HeadMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    HeadMesh->bEnableUpdateRateOptimizations = true;
    HeadMesh->LDMaxDrawDistance = ObservatoryAssistantAssets::HeadMaxDrawDistCm;
}

void AMountainObservatoryAssistant::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMountainObservatoryAssistant, ReplicatedRole);
    DOREPLIFETIME(AMountainObservatoryAssistant, ReplicatedResearchAnim);
    DOREPLIFETIME(AMountainObservatoryAssistant, ReplicatedAnimSeq);
}

void AMountainObservatoryAssistant::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (BodyMesh)
        {
            BodyMesh->SetSkeletalMeshAsset(nullptr);
            BodyMesh->SetVisibility(false);
            BodyMesh->SetComponentTickEnabled(false);
        }
        if (HeadMesh)
        {
            HeadMesh->SetSkeletalMeshAsset(nullptr);
            HeadMesh->SetVisibility(false);
            HeadMesh->SetComponentTickEnabled(false);
        }
        return;
    }
    ApplyAppearance();
}

void AMountainObservatoryAssistant::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClearHeadGrooms();
    Super::EndPlay(EndPlayReason);
}

void AMountainObservatoryAssistant::SetAssistantRole(EObservatoryAssistantRole InRole)
{
    if (!HasAuthority()) return;
    const uint8 NextRole = static_cast<uint8>(InRole);
    if (ReplicatedRole == NextRole && bAppearanceApplied) return;
    ReplicatedRole = NextRole;
    if (HasActorBegunPlay() && GetNetMode() != NM_DedicatedServer)
    {
        ApplyAppearance();
    }
    ForceNetUpdate();
}

void AMountainObservatoryAssistant::SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq)
{
    if (!HasAuthority()) return;
    const uint8 NextVal = FMath::Min<uint8>(static_cast<uint8>(InAnim), static_cast<uint8>(EScientistResearchAnim::WriteCalc));
    if (!bForceNextSeq && ReplicatedResearchAnim == NextVal) return;
    ReplicatedResearchAnim = NextVal;
    ++ReplicatedAnimSeq;
    PushAnimState(false);
    ForceNetUpdate();
}

void AMountainObservatoryAssistant::OnRep_AssistantRole()
{
    if (GetNetMode() != NM_DedicatedServer && HasActorBegunPlay())
    {
        ApplyAppearance();
    }
}

void AMountainObservatoryAssistant::OnRep_ResearchAnim()
{
    PushAnimState(false);
}

void AMountainObservatoryAssistant::ClearHeadGrooms()
{
    for (TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
    {
        if (IsValid(Groom))
        {
            Groom->DestroyComponent();
        }
    }
    HeadGrooms.Reset();
}

void AMountainObservatoryAssistant::PushAnimState(bool bSnapImmediate)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (UObservatoryScientistAnimInstance* Anim = AssistantAnim.Get())
    {
        const uint8 Clamped = FMath::Min<uint8>(ReplicatedResearchAnim, static_cast<uint8>(EScientistResearchAnim::WriteCalc));
        Anim->SetResearchState(static_cast<EScientistResearchAnim>(Clamped), ReplicatedAnimSeq, bSnapImmediate);
    }
}

void AMountainObservatoryAssistant::ApplyAppearance()
{
    if (GetNetMode() == NM_DedicatedServer || !BodyMesh || !HeadMesh) return;
    if (bAppearanceApplied && AppliedRole == ReplicatedRole) return;

    ClearHeadGrooms();

    const bool bFemale = (GetAssistantRole() == EObservatoryAssistantRole::Female2F);
    const TCHAR* BodyPath = bFemale ? ObservatoryAssistantAssets::FemaleBodySK : ObservatoryAssistantAssets::MaleBodySK;
    USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, BodyPath);
    if (!BodySK)
    {
        UE_LOG(LogTemp, Error, TEXT("OBS_ASSISTANT missing BodySK: %s"), BodyPath);
        return;
    }

    BodyMesh->SetSkeletalMeshAsset(BodySK);
    BodyMesh->bVisibleInRayTracing = false;
    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UObservatoryScientistAnimInstance::StaticClass());
    if (auto* Anim = Cast<UObservatoryScientistAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = ObservatoryAssistantAssets::LoadOptionalAnim(
            bFemale ? ObservatoryAssistantAssets::FemaleIdleAnim : ObservatoryAssistantAssets::MaleIdleAnim);
        Anim->StudyNotesClip = ObservatoryAssistantAssets::LoadOptionalAnim(
            bFemale ? ObservatoryAssistantAssets::FemaleReadAnim : ObservatoryAssistantAssets::MaleObserveAnim);
        Anim->WriteCalcClip = ObservatoryAssistantAssets::LoadOptionalAnim(
            bFemale ? ObservatoryAssistantAssets::FemalePonderAnim : ObservatoryAssistantAssets::MaleNotesAnim);
        Anim->PonderChinClip = nullptr;
        Anim->InspectAstrolabeClip = nullptr;
        Anim->ConversationPlayer = nullptr;
        AssistantAnim = Anim;
        PushAnimState(true);
    }

    // Bind real modular customizable head via UFPSPlayerHeadAnimInstance (CopyPoseFromMesh over exact 342-bone rest parity).
    const TCHAR* HeadPath = FPSFaceCatalog::CustomizableHeadMeshPathFor(bFemale);
    USkeletalMesh* HeadSK = LoadObject<USkeletalMesh>(nullptr, HeadPath);
    if (!HeadSK)
    {
        UE_LOG(LogTemp, Error, TEXT("OBS_ASSISTANT missing customizable head mesh: %s"), HeadPath);
        bAppearanceApplied = true;
        AppliedRole = ReplicatedRole;
        return;
    }

    HeadMesh->SetLeaderPoseComponent(nullptr);
    HeadMesh->SetSkeletalMeshAsset(HeadSK);
    HeadMesh->SkinCacheUsage.Init(ESkinCacheUsage::Enabled, FMath::Max(1, HeadSK->GetLODNum()));
    HeadMesh->SetForcedLOD(1); // Keep LOD0 active up to LDMaxDrawDistance so 40 MFC_* morphs never pop to neutral
    HeadMesh->SetDisablePostProcessBlueprint(true);
    HeadMesh->bUseAttachParentBound = true;
    HeadMesh->bVisibleInRayTracing = false;

    if (bFemale)
    {
        if (auto* EyeL = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FemaleEyeLMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("eyeLeft_shader_shader"), EyeL);
        }
        if (auto* EyeR = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FemaleEyeRMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("eyeRight_shader_shader"), EyeR);
        }
    }
    else
    {
        if (auto* FaceMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FaceMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("lambert1"), FaceMat);
        }
        if (auto* EyeMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::EyeMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("mat_eye"), EyeMat);
        }
    }

    HeadMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    HeadMesh->SetAnimInstanceClass(UFPSPlayerHeadAnimInstance::StaticClass());
    HeadMesh->InitAnim(true);
    HeadMesh->SetComponentTickEnabled(true);
    HeadMesh->AddTickPrerequisiteComponent(BodyMesh);

    const FFPSFaceCustomization FaceSpec = bFemale
        ? ObservatoryAssistantAssets::BuildFemaleCFaceSpec()
        : ObservatoryAssistantAssets::BuildMaleBFaceSpec();
    UMaterialInterface* HairMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::HairMaterialPathFor(bFemale));

    if (bFemale)
    {
        // Female C: curl lashes + slight_arch brows + bob_curly chestnut hair
        const auto& LashOpt = FPSFaceCatalog::FemaleEyelashStyles[FMath::Min<uint8>(FaceSpec.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, LashOpt.GroomAssetPath, LashOpt.BindingAssetPath, HairMat, TEXT("HeadEyelashes")))
        {
            HeadGrooms.Add(G);
        }
        const auto& BrowOpt = FPSFaceCatalog::FemaleEyebrowStyles[FMath::Min<uint8>(FaceSpec.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, BrowOpt.GroomAssetPath, BrowOpt.BindingAssetPath, HairMat, TEXT("HeadEyebrows")))
        {
            HeadGrooms.Add(G);
        }
        const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(TEXT("bob_curly")), true);
        const auto& HairOpt = FPSFaceCatalog::FemaleHairStyles[HairIdx];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, HairOpt.GroomAssetPath, HairOpt.BindingAssetPath, HairMat, TEXT("HeadScalpHair")))
        {
            HeadGrooms.Add(G);
        }
    }
    else
    {
        // Male B: default sparse lashes + slight_arch brows + short_stubble beard + swept_up dark-brown hair
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, FPSFaceCatalog::EyelashGroomPath, FPSFaceCatalog::EyelashBindingPath, HairMat, TEXT("HeadEyelashes")))
        {
            HeadGrooms.Add(G);
        }
        const auto& BrowOpt = FPSFaceCatalog::EyebrowStyles[FMath::Min<uint8>(FaceSpec.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, BrowOpt.GroomAssetPath, BrowOpt.BindingAssetPath, HairMat, TEXT("HeadEyebrows")))
        {
            HeadGrooms.Add(G);
        }
        const auto& BeardOpt = FPSFaceCatalog::BeardStyles[FMath::Min<uint8>(FaceSpec.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
        if (BeardOpt.GroomAssetPath && BeardOpt.BindingAssetPath)
        {
            if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, BeardOpt.GroomAssetPath, BeardOpt.BindingAssetPath, HairMat, TEXT("HeadBeard")))
            {
                HeadGrooms.Add(G);
            }
        }
        const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(TEXT("swept_up")), false);
        const auto& HairOpt = FPSFaceCatalog::HairStyles[HairIdx];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, HairOpt.GroomAssetPath, HairOpt.BindingAssetPath, HairMat, TEXT("HeadScalpHair")))
        {
            HeadGrooms.Add(G);
        }
    }

    // Apply all modular morph targets, iris eye tint, skin tone, and calibrated hair/brow/beard color.
    FPSFaceCustomizationApply::ApplyAll(HeadMesh, BodyMesh, HeadGrooms, FaceSpec);
    if (!bFemale)
    {
        // Tuck upper-chest/clavicle head skirt cleanly inside Male Option 1 stand collar.
        HeadMesh->SetMorphTarget(TEXT("MFC_WorkerCollarTuck"), 1.0f);
    }
    if (HeadMesh->IsRegistered() && !HeadMesh->IsRunningParallelEvaluation())
    {
        HeadMesh->RefreshBoneTransforms();
    }
    HeadMesh->MarkRenderDynamicDataDirty();

    bAppearanceApplied = true;
    AppliedRole = ReplicatedRole;
}
