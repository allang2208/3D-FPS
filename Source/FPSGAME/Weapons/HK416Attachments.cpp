#include "HK416Attachments.h"
#include "SkeletonFamily.h"
#include "HK416WeaponAssets.h"
#include "HK416HeavyHydraulic.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Rendering/SkeletalMeshRenderData.h"

FTransform HK416Attachments::ReferenceMount(const USkeletalMeshComponent* Host, FName Bone)
{
    const auto& Ref = Host->GetSkeletalMeshAsset()->GetRefSkeleton();
    FTransform Bind = FTransform::Identity;
    for (int32 I = Ref.FindBoneIndex(Bone); I != INDEX_NONE; I = Ref.GetParentIndex(I))
        Bind = Bind * Ref.GetRefBonePose()[I];
    return FTransform::Identity.GetRelativeTransform(Bind);
}

UStaticMeshComponent* HK416Attachments::Configure(AActor* Owner, USkeletalMeshComponent* Host,
    UStaticMeshComponent* Existing, const FString& Part, bool Enabled, FName Bone)
{
    if (Existing) Existing->SetVisibility(false);
    if (!Enabled || !HK416WeaponAssets::Matches(Host)) return Existing;
    auto* Mesh = LoadObject<UStaticMesh>(nullptr, Part==TEXT("skeleton")?*SkeletonFamily::Path(TEXT("ue_hk416")):*HK416WeaponAssets::AttachmentPath(Part));
    if (!Mesh) return Existing;
    if (!Existing)
    {
        Existing = NewObject<UStaticMeshComponent>(Owner);
        Existing->SetupAttachment(Host, Bone);
        Existing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Existing->SetCastShadow(false);
        Existing->bReceivesDecals = false;
        Existing->SetVisibleInRayTracing(false);
        Existing->SetAffectDistanceFieldLighting(false);
        Existing->SetAffectDynamicIndirectLighting(false);
        Existing->SetCullDistance(4500.f);
        Existing->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        Existing->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
        Existing->SetOwnerNoSee(Host->bOwnerNoSee);
        Existing->RegisterComponent();
    }
    else
    {
        if (Existing->GetAttachParent() != Host || Existing->GetAttachSocketName() != Bone)
            Existing->AttachToComponent(Host, FAttachmentTransformRules::KeepRelativeTransform, Bone);
        if (Existing->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
            Existing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (Existing->CastShadow)
            Existing->SetCastShadow(false);
        if (Existing->bReceivesDecals)
            Existing->bReceivesDecals = false;
        if (Existing->bVisibleInRayTracing)
            Existing->SetVisibleInRayTracing(false);
        if (Existing->bAffectDistanceFieldLighting)
            Existing->SetAffectDistanceFieldLighting(false);
        if (Existing->bAffectDynamicIndirectLighting)
            Existing->SetAffectDynamicIndirectLighting(false);
        if (Existing->LDMaxDrawDistance <= 0.f || Existing->LDMaxDrawDistance > 4500.f)
            Existing->SetCullDistance(4500.f);
        Existing->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        Existing->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
        Existing->SetOwnerNoSee(Host->bOwnerNoSee);
    }
    Existing->EmptyOverrideMaterials();
    Existing->SetStaticMesh(Mesh);
    FTransform Mount = ReferenceMount(Host, Bone);
    const bool bMuzzlePart = (Part == TEXT("suppressor") || Part == TEXT("tactical_suppressor") || Part == TEXT("brake") || Part == TEXT("titanium_brake"));
    if (bMuzzlePart && HK416HeavyHydraulic::InstalledOn(Host))
    {
        // Shift open-muzzle attachments forward along SK_HK416_Manny RefPose bore axis (-Y) to seat flush on V5 long barrel!
        const auto& Ref = Host->GetSkeletalMeshAsset()->GetRefSkeleton();
        FTransform Bind = FTransform::Identity;
        for (int32 I = Ref.FindBoneIndex(Bone); I != INDEX_NONE; I = Ref.GetParentIndex(I))
            Bind = Bind * Ref.GetRefBonePose()[I];
        Mount = FTransform(FQuat::Identity, FVector(0.f, -HK416HeavyHydraulic::BarrelExtensionCM, 0.f)).GetRelativeTransform(Bind);
    }
    Existing->SetRelativeTransform(Mount);
    Existing->SetVisibility(true);
    return Existing;
}

void HK416Attachments::FactorySections(USkeletalMeshComponent* Host, const FString& Section, bool Visible)
{
    if (!HK416WeaponAssets::Matches(Host)) return;
    const auto* Asset = Host->GetSkeletalMeshAsset();
    if (const auto* Render = Asset->GetResourceForRendering())
        for (int32 L = 0; L < Render->LODRenderData.Num(); ++L)
            for (int32 S = 0; S < Render->LODRenderData[L].RenderSections.Num(); ++S)
            {
                const int32 M = Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                if (Asset->GetMaterials().IsValidIndex(M) && Asset->GetMaterials()[M].MaterialSlotName.ToString().Contains(Section))
                    Host->ShowMaterialSection(M, S, Visible, L);
            }
}
