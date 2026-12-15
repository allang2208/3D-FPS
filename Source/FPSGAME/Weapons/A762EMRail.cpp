#include "A762EMRail.h"
#include "A762Amethyst.h"
#include "A762WeaponAssets.h"
#include "GunsmithSystem.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Skills/FPSLightningComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Rendering/SkeletalMeshRenderData.h"

void A762EMRail::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host || !A762WeaponAssets::Matches(Host))
        return;

    const USkeletalMesh* Current = Host->GetSkeletalMeshAsset();
    if (!Current)
        return;

    const TCHAR* TargetPath = A762Amethyst::ResolveBodyMeshPath(Body);
    if (Current->GetPathName() == TargetPath)
        return;

    USkeletalMesh* Next = LoadObject<USkeletalMesh>(nullptr, TargetPath);
    if (!Next || Next->GetSkeleton() != Current->GetSkeleton())
        return;

    // Preserve ONLY 1P outfit arm overrides (slots 7/8) across body swaps; clear ALL weapon
    // material overrides (e.g. Amethyst dynamic MIDs on slots 0, 1, 9, 10) so they never bleed
    // onto EM-Rail or Factory A762 in 1P, Gunsmith preview, 3P world mesh, pickups, or icons!
    TMap<FName, UMaterialInterface*> PreservedArmOverrides;
    const TArray<FSkeletalMaterial>& CurrentMaterials = Current->GetMaterials();
    for (int32 M = 0; M < CurrentMaterials.Num(); ++M)
    {
        if (WeaponPresentationMaterials::IsArmSection(CurrentMaterials[M])
            && Host->OverrideMaterials.IsValidIndex(M) && Host->OverrideMaterials[M] != nullptr)
        {
            PreservedArmOverrides.Add(CurrentMaterials[M].MaterialSlotName, Host->OverrideMaterials[M]);
        }
    }

    // Preserve hidden material sections per LOD by MaterialSlotName (robust across 9-slot <-> 11-slot swaps
    // and varying LOD section order, e.g. swapped stock, grip, mag, flash hider).
    // On 1P owner viewmodels, let UFPSModularOutfitComponent own arm-section visibility.
    TArray<TSet<FName>> HiddenSlotsByLOD;
    if (const FSkeletalMeshRenderData* CurrentRender = Current->GetResourceForRendering())
    {
        HiddenSlotsByLOD.SetNum(CurrentRender->LODRenderData.Num());
        for (int32 L = 0; L < CurrentRender->LODRenderData.Num(); ++L)
        {
            const auto& Sections = CurrentRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (CurrentMaterials.IsValidIndex(MatIdx) && !Host->IsMaterialSectionShown(MatIdx, L))
                {
                    if (Host->bOnlyOwnerSee && WeaponPresentationMaterials::IsArmSection(CurrentMaterials[MatIdx]))
                        continue;
                    HiddenSlotsByLOD[L].Add(CurrentMaterials[MatIdx].MaterialSlotName);
                }
            }
        }
    }

    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next, false);

    // Component LOD visibility can survive a mesh swap when LOD counts match (4 == 4); reset before restoring.
    for (int32 L = 0; L < Next->GetLODNum(); ++L)
        Host->ShowAllMaterialSections(L);

    const TArray<FSkeletalMaterial>& NextMaterials = Next->GetMaterials();
    for (int32 M = 0; M < NextMaterials.Num(); ++M)
    {
        if (UMaterialInterface* const* SavedArm = PreservedArmOverrides.Find(NextMaterials[M].MaterialSlotName))
            Host->SetMaterial(M, *SavedArm);
    }

    if (const FSkeletalMeshRenderData* NextRender = Next->GetResourceForRendering())
    {
        for (int32 L = 0; L < NextRender->LODRenderData.Num(); ++L)
        {
            const TSet<FName>* Hidden = HiddenSlotsByLOD.IsValidIndex(L)
                ? &HiddenSlotsByLOD[L]
                : (HiddenSlotsByLOD.Num() > 0 ? &HiddenSlotsByLOD[0] : nullptr);
            if (!Hidden || Hidden->IsEmpty())
                continue;
            const auto& Sections = NextRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (NextMaterials.IsValidIndex(MatIdx) && Hidden->Contains(NextMaterials[MatIdx].MaterialSlotName))
                    Host->ShowMaterialSection(MatIdx, S, false, L);
            }
        }
    }

    Host->RefreshBoneTransforms();
    Host->UpdateChildTransforms();
    if (Host->bOnlyOwnerSee)
        if (AActor* Owner = Host->GetOwner())
            if (auto* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
}

bool A762EMRail::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && Host->GetSkeletalMeshAsset() && Host->GetSkeletalMeshAsset()->GetPathName() == MeshPath;
}

bool A762EMRail::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

bool A762EMRail::GetBarrelLightningAttachment(
    const USkeletalMeshComponent* Host,
    USceneComponent*& OutParent,
    FName& OutSocket,
    FTransform& OutLocalFrame,
    float& OutLength)
{
    if (!InstalledOn(Host) || !Host->IsVisible())
        return false;
    static const FName RootSocket(TEXT("WPN_root"));
    if (!Host->DoesSocketExist(RootSocket))
        return false;

    // WPN_root has native 100x scale (metres -> centimetres). Carbon EM coil shroud spans
    // Y = +0.193..+0.473 m centered at X = 0.00056 m, Z = 0.064 m (strictly below Picatinny Z = 0.0995 m).
    // Rotate +X -> +Y so blade arc spline runs cleanly down the 4 exposed copper coil bays toward the muzzle.
    OutParent = const_cast<USkeletalMeshComponent*>(Host);
    OutSocket = RootSocket;
    OutLocalFrame = FTransform(
        FQuat(FVector::UpVector, UE_HALF_PI),
        FVector(0.00056f, 0.193f, 0.064f),
        FVector(0.01f, 0.01f, 0.01f));
    OutLength = 28.0f;
    return true;
}

void A762EMRail::HandleBulletHit(
    AFPSGAMECharacter* Shooter,
    UColdSteelStatusModel* Model,
    AActor* Victim,
    const FVector& VictimLocation,
    bool bCritical,
    bool bKilled)
{
    if (!Shooter || !Shooter->HasAuthority() || !Model)
        return;

    float DamageScale = 0.f;
    bool bTargetAlreadyDead = false;
    if (bKilled)
    {
        DamageScale = KillDamageScale;
        bTargetAlreadyDead = true;
    }
    else if (bCritical && FMath::FRand() < CritProcChance)
    {
        DamageScale = CritDamageScale;
        bTargetAlreadyDead = false;
    }
    else
    {
        return;
    }

    auto* Lightning = Shooter->FindComponentByClass<UFPSLightningComponent>();
    if (!Lightning)
        return;

    // Resolve arc launch origin safely across Standalone, Listen Server, and Dedicated Server (remote clients).
    FVector Origin = Shooter->GetPawnViewLocation() + Shooter->GetBaseAimRotation().Vector() * 55.f - FVector(0.f, 0.f, 12.f);
    if (Shooter->IsLocallyControlled() && Shooter->GetNetMode() != NM_DedicatedServer && Shooter->AKMViewmodel)
    {
        Origin = Shooter->GetEffectiveMuzzleTransform(true).GetLocation();
    }

    Lightning->TriggerWeaponProcLightning(Shooter, Model, Victim, Origin, VictimLocation, DamageScale, bTargetAlreadyDead);
}
