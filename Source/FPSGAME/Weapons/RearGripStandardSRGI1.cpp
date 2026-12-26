#include "RearGripStandardSRGI1.h"

#include "A762WeaponAssets.h"
#include "AKMRedRidge.h"
#include "AKMSovietCalibration.h"
#include "HK416Attachments.h"
#include "HK416WeaponAssets.h"
#include "LMG201WeaponAssets.h"
#include "M249WeaponAssets.h"
#include "M24Attachments.h"
#include "M4EnergyAccelerator.h"
#include "PKMLowpolyWeaponAssets.h"
#include "SniperSkeletonStock.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

namespace RearGripStandardSRGI1
{
namespace
{
    FTransform MakeMount(double Tx, double Ty, double Tz,
                         double Qx, double Qy, double Qz, double Qw,
                         double Sx, double Sy, double Sz)
    {
        return FTransform(FQuat(Qx, Qy, Qz, Qw).GetNormalized(), FVector(Tx, Ty, Tz), FVector(Sx, Sy, Sz));
    }

    UStaticMeshComponent* FindAdapter(USkeletalMeshComponent* Host)
    {
        if (!Host)
            return nullptr;
        TArray<USceneComponent*> Children;
        Host->GetChildrenComponents(false, Children);
        for (USceneComponent* Child : Children)
        {
            if (auto* SMC = Cast<UStaticMeshComponent>(Child); SMC && SMC->ComponentHasTag(AdapterTag))
                return SMC;
        }
        return nullptr;
    }

    FTransform ResolveBaseMount(const USkeletalMeshComponent* Host, const FHostMount& Info)
    {
        if (Info.bUseHK416ReferenceMount)
            return HK416Attachments::ReferenceMount(Host, TEXT("WPN_root"));
        if (Info.bUseM24Mount)
            return M24Attachments::Mount(Host);
        // Dynamically compensate for WPN_root bone scale (100.0 on standard viewmodels vs 1.0 on unit-scale rigs).
        double InvS = 0.01;
        if (Host)
        {
            const double RootScale = Host->GetSocketTransform(TEXT("WPN_root"), RTS_Component).GetScale3D().GetAbsMax();
            if (RootScale > 0.01)
                InvS = (RootScale > 10.0) ? (1.0 / RootScale) : 1.0;
        }
        return FTransform(FQuat::Identity, FVector::ZeroVector, FVector(InvS));
    }
}

bool IsDirectUGR2Definition(const FString& Definition)
{
    return Definition == TEXT("ue_m4a1")
        || Definition == TEXT("ue_hk416")
        || Definition == TEXT("ue_m16a2")
        || Definition == TEXT("ue_qbz191")
        || Definition == TEXT("ue_akm")
        || Definition == TEXT("ue_a762")
        || Definition == TEXT("ue_m249")
        || Definition == TEXT("ue_pkm_lowpoly")
        || Definition == TEXT("ue_lmg201")
        || Definition == TEXT("ue_saiga12k")
        || Definition == TEXT("ue_m24");
}

const TCHAR* UniversalGripMeshPath(const FString& Variant, bool bDirectUGR2)
{
    if (!bDirectUGR2)
        return nullptr;
    if (Variant == TEXT("phantom_reargrip"))
        return TEXT("/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_PhantomSL.SM_UGR2_PhantomSL");
    if (Variant == TEXT("stable_antislip_reargrip"))
        return TEXT("/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_StableAntiSlip.SM_UGR2_StableAntiSlip");
    if (Variant == TEXT("balanced_reargrip"))
        return TEXT("/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced.SM_UGR2_Balanced");
    if (Variant == TEXT("hk416_reargrip"))
        return TEXT("/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_HK416Tactical.SM_UGR2_HK416Tactical");
    if (Variant == TEXT("qbz191_obsidian_grip"))
        return TEXT("/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_QBZ191_Obsidian.SM_UGR2_QBZ191_Obsidian");
    if (Variant == TEXT("qbz191_argent_grip"))
        return TEXT("/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_QBZ191_Argent.SM_UGR2_QBZ191_Argent");
    return nullptr;
}

const TCHAR* UniversalGripMeshPathForDefinition(const FString& Definition, const FString& Variant)
{
    return UniversalGripMeshPath(Variant, IsDirectUGR2Definition(Definition));
}

bool IsStandardizedForHost(const USkeletalMeshComponent* Host, const UStaticMeshComponent* StockAttachment, const FString& Variant)
{
    FHostMount MountInfo;
    if (!ResolveHost(Host, StockAttachment, MountInfo))
        return false;
    return UniversalGripMeshPath(Variant, MountInfo.bDirectUGR2) != nullptr;
}

FString VariantFromMeshName(FName MeshName)
{
    if (MeshName == TEXT("SM_UGR2_PhantomSL") || MeshName == TEXT("SM_SRGI1_PhantomSL"))
        return TEXT("phantom_reargrip");
    if (MeshName == TEXT("SM_UGR2_StableAntiSlip"))
        return TEXT("stable_antislip_reargrip");
    if (MeshName == TEXT("SM_UGR2_Balanced"))
        return TEXT("balanced_reargrip");
    if (MeshName == TEXT("SM_UGR2_HK416Tactical"))
        return TEXT("hk416_reargrip");
    if (MeshName == TEXT("SM_UGR2_QBZ191_Obsidian"))
        return TEXT("qbz191_obsidian_grip");
    if (MeshName == TEXT("SM_UGR2_QBZ191_Argent"))
        return TEXT("qbz191_argent_grip");
    return FString();
}

const TCHAR* AdapterMeshPathForDefinition(const FString& Definition, const FString& Body)
{
    (void)Definition;
    (void)Body;
    // All 11 long-gun platforms (6 rifles + M249 + PKM + LMG-201 + Saiga 12K + M24 Advanced Action Independent-Grip)
    // use zero-adapter direct UGR-2 `倒 L` mounting; legacy SRGI-1 adapters are fully retired.
    return nullptr;
}

bool ResolveHost(const USkeletalMeshComponent* Host, const UStaticMeshComponent* StockAttachment, FHostMount& Out)
{
    const USkeletalMesh* Asset = Host ? Host->GetSkeletalMeshAsset() : nullptr;
    if (!Asset)
        return false;

    const FString Path = Asset->GetPathName();
    Out = FHostMount{};

    // 1. M249 (Direct UGR-2 `倒 L` aligned to -5.00 deg FN SAW receiver cant, zero adapter!)
    if (M249WeaponAssets::Matches(Host))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.06, 2.75, 1.50, 0.0, -0.043619, 0.0, 0.999048, 1.00, 1.00, 1.00);
        return true;
    }

    // 2. M24 (STRICT: ONLY Advanced Action + Independent-Grip Skeleton/Carbon Stock!
    //         Factory wood/composite stock & Advanced Action + Cheekrest composite stock stay untouched!)
    if (Path.Contains(TEXT("/Weapons/M24/")))
    {
        if (!SniperSkeletonStock::UsesM24DirectStock(StockAttachment))
            return false;
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.00, -4.60, 8.40, 0.0, 0.0, 1.0, 0.0, 1.00, 1.00, 1.00);
        Out.bUseM24Mount = true;
        return true;
    }

    // 3. HK416 (Factory, Silent Hunter, Heavy Hydraulic — Direct UGR-2 `倒 L`, zero adapter!)
    if (HK416WeaponAssets::Matches(Host))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.00, 1.94, 2.49, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 4. Saiga 12K (Direct UGR-2 `倒 L` forged swept guard, zero adapter!)
    if (Path.Contains(TEXT("/Weapons/Saiga12K/")))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.08, -0.87, 0.65, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 5. QBZ-191 (Factory, Obsidian, Argent — Direct UGR-2 `倒 L`, zero adapter!)
    if (Path.Contains(TEXT("/Weapons/QBZ191/")))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.07, 1.62, 2.50, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 6. LMG-201 (Direct UGR-2 `倒 L` tactical CNC billet guard, zero adapter!)
    if (LMG201WeaponAssets::Matches(Host))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.08, 1.46, -0.58, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 7. PKM (Direct UGR-2 `倒 L` forged Soviet guard + riveted tang block, zero adapter!)
    if (PKMLowpolyWeaponAssets::Matches(Host))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.00, 2.05, 1.95, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 8. A762 (Factory, EM Rail, Amethyst — Direct UGR-2 `倒 L`, zero adapter!)
    if (A762WeaponAssets::Matches(Host))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.06, -0.88, 1.88, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 9. AKM (Factory, AEGIS-74MC BlackFalcon, FireLance V4 RedRidge — Direct UGR-2 `倒 L`, zero adapter!)
    if (AKMSoviet::Matches(Host) || Path.Contains(TEXT("/Weapons/AKM")))
    {
        Out.bDirectUGR2 = true;
        if (AKMRedRidge::InstalledOn(Host) || Path.Contains(TEXT("SK_AKM_FireLance_Base")))
            Out.GripMountLocalCM = MakeMount(0.08, -0.35, 0.84, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        else
            Out.GripMountLocalCM = MakeMount(0.08, -0.35, 1.42, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 10. M16A2 (Factory, Dawn Verdict, Astral Orrery — Direct UGR-2 `倒 L`, zero adapter!)
    if (Path.Contains(TEXT("/Weapons/M16A2/")))
    {
        Out.bDirectUGR2 = true;
        const bool bLegendaryM16 = Path.Contains(TEXT("DawnVerdict")) || Path.Contains(TEXT("AstralOrrery"));
        Out.GripMountLocalCM = MakeMount(0.00, 2.98, bLegendaryM16 ? 1.63 : 1.65, 0.0, 0.0, 0.0, 1.0, 1.00, 1.00, 1.00);
        return true;
    }

    // 11. M4A1 (Factory, Frost Arcane, Energy Accelerator — Direct UGR-2 `倒 L`, zero adapter!)
    if (M4EnergyAccelerator::InstalledOn(Host))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.00, 2.41, 1.755, 0.0, 0.0, 0.0, 1.0, 0.96, 0.90, 1.00);
        return true;
    }
    if (Path.Contains(TEXT("/Weapons/M4")))
    {
        Out.bDirectUGR2 = true;
        Out.GripMountLocalCM = MakeMount(0.00, 2.41, 2.100, 0.0, 0.0, 0.0, 1.0, 1.00, 0.94, 1.00);
        return true;
    }

    return false;
}

void ClearAdapter(USkeletalMeshComponent* Host)
{
    if (UStaticMeshComponent* Adapter = FindAdapter(Host))
    {
        Adapter->SetStaticMesh(nullptr);
        Adapter->SetVisibility(false);
    }
}

UStaticMeshComponent* Configure(
    AActor* Owner,
    USkeletalMeshComponent* Host,
    const UStaticMeshComponent* StockAttachment,
    UStaticMeshComponent* ExistingGrip,
    const FString& Variant,
    bool bEnabled)
{
    if (!Owner || !Host || !Host->GetSkeletalMeshAsset() || !bEnabled)
    {
        ClearAdapter(Host);
        if (ExistingGrip)
        {
            ExistingGrip->SetVisibility(false);
            ExistingGrip->SetStaticMesh(nullptr);
        }
        return ExistingGrip;
    }

    FHostMount MountInfo;
    if (!ResolveHost(Host, StockAttachment, MountInfo))
    {
        ClearAdapter(Host);
        return ExistingGrip;
    }
    const TCHAR* GripPath = UniversalGripMeshPath(Variant, MountInfo.bDirectUGR2);
    if (!GripPath || (!MountInfo.bDirectUGR2 && !MountInfo.AdapterMeshPath))
    {
        ClearAdapter(Host);
        return ExistingGrip;
    }

    UStaticMesh* GripMesh = LoadObject<UStaticMesh>(nullptr, GripPath);
    UStaticMesh* AdapterMesh = MountInfo.bDirectUGR2 ? nullptr : LoadObject<UStaticMesh>(nullptr, MountInfo.AdapterMeshPath);
    if (!GripMesh || (!MountInfo.bDirectUGR2 && !AdapterMesh))
    {
        UE_LOG(LogTemp, Error, TEXT("RearGripStandard missing asset: grip=%s adapter=%s"), GripPath, MountInfo.AdapterMeshPath ? MountInfo.AdapterMeshPath : TEXT("<direct-ugr2>"));
        ClearAdapter(Host);
        if (ExistingGrip)
        {
            ExistingGrip->SetVisibility(false);
            ExistingGrip->SetStaticMesh(nullptr);
        }
        return ExistingGrip;
    }

    const FTransform BaseMount = ResolveBaseMount(Host, MountInfo);

    // 1) Mount gun-side CNC Adapter ONLY for Phase-2 non-rifles; Direct UGR-2 rifles use ZERO adapter!
    if (MountInfo.bDirectUGR2)
    {
        ClearAdapter(Host);
    }
    else
    {
        UStaticMeshComponent* Adapter = FindAdapter(Host);
        if (!Adapter)
        {
            Adapter = NewObject<UStaticMeshComponent>(Owner, NAME_None, RF_Transient);
            Adapter->ComponentTags.AddUnique(AdapterTag);
            Adapter->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Adapter->SetCastShadow(false);
            Adapter->bReceivesDecals = false;
            Adapter->SetVisibleInRayTracing(false);
            Adapter->SetAffectDistanceFieldLighting(false);
            Adapter->SetAffectDynamicIndirectLighting(false);
            Adapter->SetCullDistance(4500.f);
            Adapter->SetupAttachment(Host, TEXT("WPN_root"));
            Adapter->RegisterComponent();
        }
        else if (Adapter->GetAttachParent() != Host || Adapter->GetAttachSocketName() != TEXT("WPN_root"))
        {
            Adapter->AttachToComponent(Host, FAttachmentTransformRules::KeepRelativeTransform, TEXT("WPN_root"));
        }
        if (Adapter->GetStaticMesh() != AdapterMesh)
            Adapter->EmptyOverrideMaterials();
        Adapter->SetStaticMesh(AdapterMesh);
        Adapter->SetRelativeTransform(BaseMount);
        Adapter->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        Adapter->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
        Adapter->SetOwnerNoSee(Host->bOwnerNoSee);
        Adapter->SetVisibility(Host->IsVisible());
        Adapter->SetHiddenInGame(Host->bHiddenInGame);
    }

    // 2) Mount universal Grip directly onto WPN_root at GripMountLocalCM * BaseMount
    if (!ExistingGrip)
    {
        ExistingGrip = NewObject<UStaticMeshComponent>(Owner, NAME_None, RF_Transient);
        ExistingGrip->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ExistingGrip->SetCastShadow(false);
        ExistingGrip->bReceivesDecals = false;
        ExistingGrip->SetVisibleInRayTracing(false);
        ExistingGrip->SetAffectDistanceFieldLighting(false);
        ExistingGrip->SetAffectDynamicIndirectLighting(false);
        ExistingGrip->SetCullDistance(4500.f);
        ExistingGrip->SetupAttachment(Host, TEXT("WPN_root"));
        ExistingGrip->RegisterComponent();
    }
    else if (ExistingGrip->GetAttachParent() != Host || ExistingGrip->GetAttachSocketName() != TEXT("WPN_root"))
    {
        ExistingGrip->AttachToComponent(Host, FAttachmentTransformRules::KeepRelativeTransform, TEXT("WPN_root"));
    }
    if (ExistingGrip->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
        ExistingGrip->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (ExistingGrip->CastShadow)
        ExistingGrip->SetCastShadow(false);
    if (ExistingGrip->bReceivesDecals)
        ExistingGrip->bReceivesDecals = false;
    if (ExistingGrip->bVisibleInRayTracing)
        ExistingGrip->SetVisibleInRayTracing(false);
    if (ExistingGrip->bAffectDistanceFieldLighting)
        ExistingGrip->SetAffectDistanceFieldLighting(false);
    if (ExistingGrip->bAffectDynamicIndirectLighting)
        ExistingGrip->SetAffectDynamicIndirectLighting(false);
    if (ExistingGrip->LDMaxDrawDistance <= 0.f || ExistingGrip->LDMaxDrawDistance > 4500.f)
        ExistingGrip->SetCullDistance(4500.f);
    if (ExistingGrip->GetStaticMesh() != GripMesh)
        ExistingGrip->EmptyOverrideMaterials();
    ExistingGrip->SetStaticMesh(GripMesh);
    ExistingGrip->SetRelativeTransform(MountInfo.GripMountLocalCM * BaseMount);
    ExistingGrip->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
    ExistingGrip->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
    ExistingGrip->SetOwnerNoSee(Host->bOwnerNoSee);
    ExistingGrip->SetVisibility(Host->IsVisible());
    ExistingGrip->SetHiddenInGame(Host->bHiddenInGame);

    return ExistingGrip;
}
}
