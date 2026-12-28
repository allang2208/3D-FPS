#include "PistolGripSurface.h"
#include "DesertEagleFerro.h"
#include "DesertEagleSovereignPyre.h"
#include "M1911DeadeyeBounty.h"
#include "M1911SplitBoltIds.h"
#include "GunsmithSystem.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

namespace PistolGripSurface
{
namespace
{
const FJsonObject* Variant(const FGunsmithWeapon* Weapon, const FString& Part)
{
    const TSharedPtr<FJsonObject>* Binding = nullptr;
    const TSharedPtr<FJsonObject>* Variants = nullptr;
    const TSharedPtr<FJsonObject>* Entry = nullptr;
    if (Weapon && Weapon->Source.IsValid()
        && Weapon->Source->TryGetObjectField(TEXT("pistol_grip_surface"), Binding)
        && (*Binding)->TryGetObjectField(TEXT("variants"), Variants)
        && (*Variants)->TryGetObjectField(Part, Entry)) return Entry->Get();
    return nullptr;
}
}
bool IsPart(const FString& Part)
{
    return Part == TEXT("pistol_grip_granular") || Part == TEXT("pistol_grip_diamond")
        || Part == TEXT("pistol_grip_quickdot") || Part == TEXT("pit_viper_vip_scales")
        || Part == M1911SplitBolt::GripId || Part == M1911DeadeyeBounty::GripId
        || Part == DesertEagleFerro::GripId;
}
FString MeshPath(const FGunsmithWeapon* Weapon, const FString& Part)
{
    if (const auto* Entry = Variant(Weapon, Part))
    {
        FString Path; Entry->TryGetStringField(TEXT("mesh"), Path); return Path;
    }
    if (Part == TEXT("pit_viper_vip_scales") || Part == M1911SplitBolt::GripId
        || Part == M1911DeadeyeBounty::GripId || Part == DesertEagleFerro::GripId) return FString();
    const TSharedPtr<FJsonObject>* Binding = nullptr;
    FString Path;
    if (Weapon && Weapon->Source.IsValid() && Weapon->Source->TryGetObjectField(TEXT("pistol_grip_surface"), Binding))
        (*Binding)->TryGetStringField(TEXT("mesh"), Path);
    return Path;
}
bool Supports(const FGunsmithWeapon* Weapon) { return !MeshPath(Weapon).IsEmpty(); }
FString MaterialPath(const FString& Part, const FGunsmithWeapon* Weapon)
{
    if (const auto* Entry = Variant(Weapon, Part))
    {
        FString Path; Entry->TryGetStringField(TEXT("material"), Path); return Path;
    }
    if (Part == TEXT("pit_viper_vip_scales") || Part == M1911SplitBolt::GripId
        || Part == M1911DeadeyeBounty::GripId || Part == DesertEagleFerro::GripId) return FString();
    return IsPart(Part) ? TEXT("/Game/Weapons/PistolGripSurface20260927/Materials/M_") + Part : FString();
}
void MergeOptions(const TSharedPtr<FJsonObject>& Catalog, const TSharedPtr<FJsonObject>& Weapon, TArray<FString>& Allowed)
{
    const TSharedPtr<FJsonObject>* Binding = nullptr;
    const TArray<TSharedPtr<FJsonValue>>* Shared = nullptr;
    FString Mesh;
    if (!Weapon->TryGetObjectField(TEXT("pistol_grip_surface"), Binding)
        || !(*Binding)->TryGetStringField(TEXT("mesh"), Mesh) || Mesh.IsEmpty()
        || !Catalog->TryGetArrayField(TEXT("pistol_grip_surface_options"), Shared)) return;
    // Explicit host binding only: never broadcast the family to every firearm.
    // A surface-treatment slot does not merge in full replacement grips.
    TArray<TSharedPtr<FJsonValue>> Options = *Shared;
    const TArray<TSharedPtr<FJsonValue>>* Exclusive = nullptr;
    if ((*Binding)->TryGetArrayField(TEXT("exclusive_options"), Exclusive))
        Options.Append(*Exclusive);
    Weapon->GetObjectField(TEXT("options"))->SetArrayField(TEXT("reargrip"), Options);
    Allowed.AddUnique(TEXT("reargrip"));
}
UStaticMeshComponent* Configure(AActor* Owner, USkeletalMeshComponent* Host,
    UStaticMeshComponent* Existing, const FGunsmithWeapon* Weapon, const FString& Part, bool bEnabled)
{
    auto Remove = [&]() -> UStaticMeshComponent*
    {
        // Weapon-wide visibility propagation must not resurrect an old overlay.
        if (Existing) Existing->DestroyComponent();
        return nullptr;
    };
    auto* Asset = Host ? Host->GetSkeletalMeshAsset() : nullptr;
    if (!bEnabled || !Asset || !Supports(Weapon) || !IsPart(Part)) return Remove();
    if (Part == DesertEagleFerro::GripId && Weapon->Id != DesertEagleFerro::Weapon) return Remove();
    // Ferro's curved inset shares the receiver's UVs.
    if (DesertEagleFerro::IsMesh(Asset)) return Remove();
    const auto Binding = Weapon->Source->GetObjectField(TEXT("pistol_grip_surface"));
    FString BoneName = TEXT("WPN_root");Binding->TryGetStringField(TEXT("bone"), BoneName);
    const FName Bone(*BoneName);
    const auto& Ref = Asset->GetRefSkeleton();
    if (Ref.FindBoneIndex(Bone) == INDEX_NONE) return Remove();
    FString ResolvedMeshPath = MeshPath(Weapon, Part);
    FString ResolvedMatPath = MaterialPath(Part, Weapon);
    if (Part == DesertEagleFerro::GripId && DesertEagleSovereignPyre::InstalledOn(Host))
    {
        ResolvedMeshPath = DesertEagleFerro::PyreGrip;
        ResolvedMatPath = DesertEagleFerro::PyreFinish;
    }
    if (M1911DeadeyeBounty::InstalledOn(Host) && Part != M1911SplitBolt::GripId && Part != M1911DeadeyeBounty::GripId)
    {
        ResolvedMeshPath = TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Meshes/SM_M1911_DeadeyeBounty_GripSurface.SM_M1911_DeadeyeBounty_GripSurface");
        if (Part == TEXT("pistol_grip_granular"))
            ResolvedMatPath = TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_Granular.MI_N9DE_Grip_Granular");
        else if (Part == TEXT("pistol_grip_diamond"))
            ResolvedMatPath = TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_Diamond.MI_N9DE_Grip_Diamond");
        else if (Part == TEXT("pistol_grip_quickdot"))
            ResolvedMatPath = TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_QuickDot.MI_N9DE_Grip_QuickDot");
    }
    auto* Mesh = LoadObject<UStaticMesh>(nullptr, *ResolvedMeshPath);
    auto* Material = LoadObject<UMaterialInterface>(nullptr, *ResolvedMatPath);
    if (!Mesh || !Material)
    {
        UE_LOG(LogTemp, Error, TEXT("Missing pistol grip surface for %s / %s"), *Weapon->Id, *Part);
        return Remove();
    }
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
    Existing->SetMaterial(0, Material);
    FTransform Bind = FTransform::Identity;
    for (int32 I = Ref.FindBoneIndex(Bone); I != INDEX_NONE; I = Ref.GetParentIndex(I))
        Bind = Bind * Ref.GetRefBonePose()[I];
    // Per-host mesh frame, original factory grip visible underneath.
    Existing->SetRelativeTransform(FTransform::Identity.GetRelativeTransform(Bind));
    Existing->SetVisibility(true);
    return Existing;
}
}
