#include "M4EnergyAccelerator.h"
#include "FullAutoTrigger.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

bool M4EnergyAccelerator::MatchesMesh(const USkeletalMesh* Mesh)
{
    return Mesh && Mesh->GetPathName() == MeshPath;
}

bool M4EnergyAccelerator::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool M4EnergyAccelerator::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool M4EnergyAccelerator::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

bool M4EnergyAccelerator::IsEnergyMagazineId(const FString& MagId)
{
    return MagId == MagazineId || MagId == ExtMagazineId;
}

bool M4EnergyAccelerator::IsEnergyMagazineMesh(const UStaticMesh* Mesh)
{
    if (!Mesh) return false;
    const FString Path = Mesh->GetPathName();
    return Path == MagazineMeshPath || Path == ExtMagazineMeshPath;
}

const TCHAR* M4EnergyAccelerator::ResolveMagazineMeshPath(const FString& MagId)
{
    return MagId == ExtMagazineId ? ExtMagazineMeshPath : MagazineMeshPath;
}

bool M4EnergyAccelerator::IsAutomaticMode(const FColdSteelItem& Item)
{
    const auto Data = ColdSteelItemData::Read(Item.Data);
    FString Mode;
    if (!Data || !Data->TryGetStringField(FullAutoTrigger::ModeKey, Mode))
        return true; // Defaults to Full-Auto until player toggles V into Semi-Auto discharge
    return Mode != TEXT("semi");
}

float M4EnergyAccelerator::DischargeDamageScale(int32 ConsumedRounds, int32 ChargeStacks)
{
    const float Rounds = static_cast<float>(FMath::Max(1, ConsumedRounds));
    const float Stacks = static_cast<float>(FMath::Clamp(ChargeStacks, 0, MaxChargeStacks));
    return Rounds * DischargeBaseRatio * (1.f + Stacks * ChargeDamageBonusPerStack);
}

FString M4EnergyAccelerator::FireModeHint(bool bAutomatic)
{
    return FullAutoTrigger::Hint(bAutomatic, 0);
}

void M4EnergyAccelerator::FitForegrip(const USkeletalMeshComponent* Host, UStaticMeshComponent* Grip, EForegripSeat Seat)
{
    if (!InstalledOn(Host) || !Grip || !Grip->IsVisible() || !Grip->GetStaticMesh())
        return;
    // Energy Accelerator's cylindrical handguard shell bottoms at WPN_root Z=+4.45 cm with its
    // V7 CNC MIL-STD-1913 lower rail lugs at Z=+3.90..+4.42 cm (vs Factory M4's Z=+5.23 cm).
    // All foregrips are attached to WPN_root (bone scale 100x -> 1 unit = 1 m; +Y forward, +Z up).
    FVector RelLoc = Grip->GetRelativeLocation();
    switch (Seat)
    {
    case EForegripSeat::Angled:
        // SM_ResonanceGrip crown sits at Z=+5.86 cm & spans Y_b=[-34.86, -19.43] cm.
        // Seat crown onto CNC rail teeth at Z=+4.02 cm (-1.84 cm) and shift rearward 0.80 cm
        // (-Y in UE WPN_root) to clear the front copper collar and center directly under the rail.
        RelLoc.Z -= 0.0184;
        RelLoc.Y -= 0.0080;
        break;
    case EForegripSeat::Vertical:
    case EForegripSeat::Canted:
        // Saddle pivot mounted at Z=+5.23 cm (top +5.30 cm) -> clamp cleanly onto Z=+3.90 cm rail teeth.
        RelLoc.Z -= 0.0124;
        break;
    case EForegripSeat::Prism:
        // Top plane mounted at Z=+5.23 cm -> clamp cleanly onto Z=+3.90 cm rail teeth.
        RelLoc.Z -= 0.0120;
        break;
    }
    Grip->SetRelativeLocation(RelLoc);
}

const TCHAR* M4EnergyAccelerator::ResolveRearGripExtensionPath(const FString& Variant)
{
    // Stable anti-slip grip (Silver Vanguard model) and balanced rear grip both carry tall swept beavertails natively.
    if (Variant == TEXT("stable_antislip_reargrip") || Variant == TEXT("balanced_reargrip"))
        return nullptr;
    if (Variant == TEXT("phantom_reargrip"))
        return GripExtPhantomMeshPath;
    if (Variant == TEXT("hk416_reargrip"))
        return GripExt416MeshPath;
    // Factory Grip_Default_001 (empty or "false" or "default")
    return GripExtFactoryMeshPath;
}

void M4EnergyAccelerator::ConfigureRearGripExtension(AActor* Owner, USkeletalMeshComponent* Host, UStaticMeshComponent* RearGrip, const FString& Variant, bool bWeaponReady)
{
    if (!Host || Host->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return;
    static const FName ExtTag(TEXT("M4EnergyRearGripExt"));
    UStaticMeshComponent* ExtComp = nullptr;
    TArray<USceneComponent*> Children;
    Host->GetChildrenComponents(false, Children);
    for (USceneComponent* Child : Children)
    {
        if (auto* SMC = Cast<UStaticMeshComponent>(Child); SMC && SMC->ComponentHasTag(ExtTag))
        {
            ExtComp = SMC;
            break;
        }
    }

    const TCHAR* ExtPath = (bWeaponReady && InstalledOn(Host)) ? ResolveRearGripExtensionPath(Variant) : nullptr;
    if (!ExtPath)
    {
        if (ExtComp)
            ExtComp->SetVisibility(false);
        return;
    }

    UStaticMesh* ExtMesh = LoadObject<UStaticMesh>(nullptr, ExtPath);
    if (!ExtMesh)
    {
        if (ExtComp)
            ExtComp->SetVisibility(false);
        return;
    }

    if (!ExtComp && Owner)
    {
        // Use NAME_None (transient) so 1P viewmodel and 3P world mesh on the same Owner never collide on FName!
        ExtComp = NewObject<UStaticMeshComponent>(Owner, NAME_None, RF_Transient);
        ExtComp->ComponentTags.AddUnique(ExtTag);
        ExtComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ExtComp->SetCastShadow(false);
        ExtComp->bReceivesDecals = false;
        ExtComp->bVisibleInRayTracing = false;
        ExtComp->bAffectDynamicIndirectLighting = false;
        ExtComp->bAffectDistanceFieldLighting = false;
        ExtComp->SetCullDistance(4500.f);
        ExtComp->SetupAttachment(Host, TEXT("WPN_root"));
        ExtComp->RegisterComponent();
    }
    if (!ExtComp)
        return;

    if (ExtComp->GetStaticMesh() != ExtMesh)
    {
        ExtComp->EmptyOverrideMaterials();
        ExtComp->SetStaticMesh(ExtMesh);
    }
    ExtComp->AttachToComponent(Host, FAttachmentTransformRules::KeepRelativeTransform, TEXT("WPN_root"));
    ExtComp->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
    ExtComp->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
    ExtComp->SetOwnerNoSee(Host->bOwnerNoSee);
    ExtComp->SetRelativeTransform(FTransform(FQuat::Identity, FVector::ZeroVector, FVector(.01f)));

    // Unify material 100% with the equipped rear-grip mod (or factory Grip_Default_001 material on Host)!
    UMaterialInterface* UnifiedMat = nullptr;
    if (ExtPath == GripExtFactoryMeshPath)
    {
        if (const USkeletalMesh* Asset = Host->GetSkeletalMeshAsset())
        {
            const auto& Mats = Asset->GetMaterials();
            for (int32 i = 0; i < Mats.Num(); ++i)
            {
                if (Mats[i].MaterialSlotName == TEXT("Grip_Default_001"))
                {
                    UnifiedMat = Host->GetMaterial(i);
                    break;
                }
            }
        }
    }
    else if (RearGrip && RearGrip->IsVisible())
    {
        UnifiedMat = RearGrip->GetMaterial(0);
    }
    if (UnifiedMat)
        ExtComp->SetMaterial(0, UnifiedMat);

    ExtComp->SetVisibility(true);
}
