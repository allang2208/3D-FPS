#include "WeaponMagazineDrop.h"
#include "AKMMW19Assets.h"
#include "PKMMW19Assets.h"
#include "M249MW19Assets.h"
#include "LMG201MW19Assets.h"
#include "DesertEagleAssets.h"
#include "DualAkimboMW19Assets.h"
#include "G18WeaponAssets.h"
#include "LMG201WeaponAssets.h"
#include "M249SideMagazine.h"
#include "M249WeaponAssets.h"
#include "M4A1MW19Assets.h"
#include "SVDMW19Assets.h"
#include "SVCHMW19Assets.h"
#include "M24MW19Assets.h"
#include "PolymerMagazine.h"
#include "PKMLowpolyWeaponAssets.h"
#include "Saiga12KMagazineAssets.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

namespace WeaponMagazineDrop
{
bool IsMagazineFedDefinition(const FString& Definition)
{
    if (Definition.IsEmpty()) return false;
    // Exclude revolvers and tube-fed shotguns
    if (Definition == TEXT("ue_dan_wesson715") || Definition == TEXT("ue_rsh12")
        || Definition == TEXT("ue_super90") || Definition == TEXT("ue_m870"))
    {
        return false;
    }
    return Definition == TEXT("ue_m4a1")
        || Definition == TEXT("ue_hk416")
        || Definition == TEXT("ue_qbz191")
        || Definition == TEXT("ue_akm")
        || Definition == TEXT("ue_a762")
        || Definition == TEXT("ue_m16a2")
        || Definition == TEXT("ue_ash12")
        || Definition == TEXT("ue_svd")
        || Definition == TEXT("ue_svch")
        || Definition == TEXT("ue_m24")
        || Definition == TEXT("ue_saiga12k")
        || Definition == TEXT("ue_pkm_lowpoly")
        || Definition == TEXT("ue_m249")
        || Definition == TEXT("ue_lmg201")
        || Definition == TEXT("ue_m1911")
        || Definition == TEXT("ue_nightjar_n9")
        || Definition == TEXT("ue_pit_viper2011")
        || Definition == TEXT("ue_g18")
        || Definition == TEXT("ue_desert_eagle");
}

const TCHAR* FactoryDropMeshPath(const FString& Definition, bool bLMG201ClothBox)
{
    if (Definition == TEXT("ue_m4a1"))        return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m4a1.SM_DropMag_m4a1");
    if (Definition == TEXT("ue_hk416"))       return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_hk416.SM_DropMag_hk416");
    if (Definition == TEXT("ue_qbz191"))      return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_qbz191.SM_DropMag_qbz191");
    if (Definition == TEXT("ue_akm"))         return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_akm.SM_DropMag_akm");
    if (Definition == TEXT("ue_a762"))        return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_a762.SM_DropMag_a762");
    if (Definition == TEXT("ue_m16a2"))       return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m16a2.SM_DropMag_m16a2");
    if (Definition == TEXT("ue_ash12"))       return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_ash12.SM_DropMag_ash12");
    if (Definition == TEXT("ue_svd"))         return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_svd.SM_DropMag_svd");
    if (Definition == TEXT("ue_m24"))         return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m24.SM_DropMag_m24");
    if (Definition == TEXT("ue_saiga12k"))    return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_saiga12k.SM_DropMag_saiga12k");
    if (Definition == TEXT("ue_pkm_lowpoly")) return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_pkm.SM_DropMag_pkm");
    if (Definition == TEXT("ue_m249"))        return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m249.SM_DropMag_m249");
    if (Definition == TEXT("ue_lmg201"))
    {
        return bLMG201ClothBox
            ? TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_lmg201_cloth.SM_DropMag_lmg201_cloth")
            : LMG201MW19Assets::Mag40MeshPath;
    }
    if (Definition == TEXT("ue_m1911") || Definition == TEXT("ue_nightjar_n9"))
        return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m1911.SM_DropMag_m1911");
    if (Definition == TEXT("ue_pit_viper2011")) return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_pit_viper2011.SM_DropMag_pit_viper2011");
    if (Definition == TEXT("ue_g18"))           return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_g18.SM_DropMag_g18");
    if (Definition == TEXT("ue_desert_eagle"))  return TEXT("/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_desert_eagle.SM_DropMag_desert_eagle");
    // Note: ue_svch always mounts SM_SVCH_Magazine10 / SM_SVCH_Magazine20 on LargeDrum.
    return nullptr;
}

FName FactoryDropBoneName(const FString& Definition, bool bLMG201ClothBox)
{
    if (Definition == TEXT("ue_pkm_lowpoly") || Definition == TEXT("ue_m249"))
        return TEXT("PKM_Box");
    if (Definition == TEXT("ue_lmg201") && bLMG201ClothBox)
        return TEXT("LMG201_Box");
    if (Definition == TEXT("ue_m24"))
        return TEXT("WPN_Magazine");
    return TEXT("WPN_SOCKET_Magazine");
}

void AppendPreloadPaths(const FString& Definition, TArray<FSoftObjectPath>& OutPaths)
{
    if (const TCHAR* Primary = FactoryDropMeshPath(Definition, false))
    {
        OutPaths.AddUnique(FSoftObjectPath(Primary));
    }
    if (Definition == TEXT("ue_lmg201"))
    {
        if (const TCHAR* Cloth = FactoryDropMeshPath(Definition, true))
        {
            OutPaths.AddUnique(FSoftObjectPath(Cloth));
        }
    }
}

FDropProfile ResolveProfile(
    const FString& Definition,
    const FString& MagAttachmentId,
    bool bEmpty,
    bool bDrum,
    bool bLMG201ClothBox,
    bool bM249SideMag,
    bool bMW19Rifle,
    bool bMW19AKM,
    float SourceClipLength,
    bool bDualOneHand,
    int32 DualHandIndex)
{
    FDropProfile P;
    if (!IsMagazineFedDefinition(Definition)) return P;
    // The two-hand Viper clip already carries the magazine away, including
    // its mirrored and extended variants. Only the independent hand lets it fall.
    if (Definition == TEXT("ue_pit_viper2011") && !bDualOneHand) return P;
    P.bSupported = true;

    const bool bExt = MagAttachmentId == TEXT("ext_mag")
        || MagAttachmentId.Contains(TEXT("ext"))
        || MagAttachmentId.Contains(TEXT("long"));

    // --- Pistols (Single 1P & Dual/Lone-Left 1P) ---
    const bool bIsPistol = Definition == TEXT("ue_m1911")
        || Definition == TEXT("ue_nightjar_n9")
        || Definition == TEXT("ue_pit_viper2011")
        || Definition == TEXT("ue_g18")
        || Definition == TEXT("ue_desert_eagle");
    if (bIsPistol)
    {
        const bool bG18Drum = Definition == TEXT("ue_g18") && MagAttachmentId == G18WeaponAssets::Drum50Id;
        P.MassKg = bG18Drum ? 0.90f : (bExt ? 0.42f : 0.30f);

        const bool bMW19Dual = bDualOneHand && DualAkimboMW19Assets::Supports(*Definition)
            && (FMath::IsNearlyEqual(SourceClipLength, DualAkimboMW19Assets::ReloadSourceLen, 0.05f)
                || FMath::IsNearlyEqual(SourceClipLength, DualAkimboMW19Assets::ReloadEmptySourceLen, 0.05f));

        if (bMW19Dual)
        {
            P.ReleaseSourceSeconds = DualAkimboMW19Assets::MagDropReleaseSource(DualHandIndex);
        }
        else if (Definition == TEXT("ue_g18"))
        {
            const float Len = SourceClipLength > 0.1f ? SourceClipLength : (bG18Drum ? 3.0f : 2.0f);
            P.ReleaseSourceSeconds = G18WeaponAssets::Contacts(bEmpty, Len).Out;
        }
        else if (bDualOneHand)
        {
            P.ReleaseSourceSeconds = 0.3167f;
        }
        else if (Definition == DesertEagleAssets::Definition)
        {
            P.ReleaseSourceSeconds = bEmpty ? (42.f / 180.f) : (126.f / 180.f);
        }
        else
        {
            // M1911 / Nightjar N9 (single 60 Hz R5 timing)
            P.ReleaseSourceSeconds = bEmpty ? 0.40f : (22.f / 60.f);
        }

        if (bDualOneHand)
        {
            const float SideSign = (DualHandIndex == 1) ? -1.f : 1.f;
            P.CameraLinearVel = FVector(18.f, SideSign * 22.f, -125.f);
            P.CameraAngularDeg = FVector(SideSign * 165.f, 110.f, SideSign * 45.f);
        }
        else if (bEmpty)
        {
            // Free gravity drop out of grip with subtle forward-outward momentum
            P.CameraLinearVel = FVector(16.f, -15.f, -128.f);
            P.CameraAngularDeg = FVector(-175.f, 125.f, -55.f);
        }
        else
        {
            // Tactical hand pull clear & release
            P.CameraLinearVel = FVector(20.f, -55.f, -110.f);
            P.CameraAngularDeg = FVector(-150.f, 95.f, -45.f);
        }
        return P;
    }

    // Unified R5 large-drum physical drop timing across ALL 8 large-drum long guns:
    //   - Tactical reload_drum (181f): retained two-phase swap, residual offscreen drop at f56 (0.933s)
    //   - Empty reload_empty_drum: under-drum knockout strike releases spent drum at f44 (0.733s)
    if (bDrum && (AKMMW19Assets::SupportsDefinition(Definition) || Definition == TEXT("ue_saiga12k")
        || M4A1MW19Assets::SupportsDefinition(Definition) || Definition == TEXT("ue_m16a2")
        || LMG201MW19Assets::SupportsDefinition(Definition)))
    {
        P.ReleaseSourceSeconds = bEmpty ? (44.f / 60.f) : (56.f / 60.f);
        P.MassKg = 2.4f;
        if (bEmpty)
        {
            P.CameraLinearVel = FVector(175.f, -30.f, 95.f);
            P.CameraAngularDeg = FVector(-320.f, -480.f, 160.f);
        }
        else
        {
            P.CameraLinearVel = FVector(20.f, -75.f, -95.f);
            P.CameraAngularDeg = FVector(-110.f, 75.f, -40.f);
        }
        return P;
    }

    // Saiga shells follow their own mesh and mass on the MW19 AKM release frames.
    const bool bSaiga = Definition == TEXT("ue_saiga12k");
    if (bMW19AKM || bSaiga || Definition == TEXT("ue_akm") || Definition == TEXT("ue_a762"))
    {
        if (bDrum)
        {
            // Empty drum uses native AKMMW19 KnockoutDrum drop path; tactical drum pulls down offscreen at f56!
            P.ReleaseSourceSeconds = bEmpty ? (AKMMW19Assets::DrumEmptyReleaseFrame / 60.f) : (56.f / 60.f);
            P.MassKg = 2.2f;
            if (bEmpty)
            {
                P.CameraLinearVel = FVector(175.f, -30.f, 95.f);
                P.CameraAngularDeg = FVector(-320.f, -480.f, 160.f);
            }
            else
            {
                P.CameraLinearVel = FVector(20.f, -75.f, -95.f);
                P.CameraAngularDeg = FVector(-110.f, 75.f, -40.f);
            }
            return P;
        }
        P.MassKg = bSaiga ? (bExt ? 0.90f : 0.70f) : (bExt ? 0.65f : 0.48f);
        if (bEmpty)
        {
            // MW19 AKM knock-out reload: incoming mag strikes old mag forward-upward-outward at f44!
            P.ReleaseSourceSeconds = 44.f / 60.f;
            P.CameraLinearVel = FVector(165.f, -25.f, 85.f);
            P.CameraAngularDeg = FVector(-300.f, -440.f, 145.f);
        }
        else
        {
            // Tactical pull dip bottom before offscreen swap
            P.ReleaseSourceSeconds = 50.f / 60.f;
            P.CameraLinearVel = FVector(22.f, -58.f, -98.f);
            P.CameraAngularDeg = FVector(-140.f, 90.f, -45.f);
        }
        return P;
    }

    // All 4 M4-family rifles (M4A1, HK416, QBZ-191, M16A2) share the MW19 right-toss
    // handoff clock on BOTH tactical (f32 -> f39) and empty (f24 -> f31) box/extended reloads.
    if (Definition == TEXT("ue_m16a2") || M4A1MW19Assets::SupportsDefinition(Definition))
    {
        const bool bLong = bExt || MagAttachmentId == PolymerMagazine::Extended;
        P.MassKg = bDrum ? 2.5f : (bLong ? .55f : .40f);
        P.ReleaseSourceSeconds = (bDrum ? (bEmpty ? 35.f : 36.f) : (bEmpty ? 24.f : 32.f)) / 60.f;
        // Camera-space fallbacks only. Normal gameplay inherits the measured
        // centre velocity and rotation of the actual installed magazine.
        P.CameraLinearVel = bDrum ? FVector(125.,205.,-30.) : FVector(185.,485.,135.);
        P.CameraAngularDeg = bDrum ? FVector(620.,-80.,-25.) : FVector(940.,145.,165.);
        return P;
    }
    // --- MW19 SVD Dragunov (strictly isolated from SVCh!) ---
    // Must appear BEFORE the generic bMW19Rifle fallback below.
    // Standard tactical reload (3.567s) retains the magazine in hand (no floor drop);
    // empty reload (4.567s) drops the spent mag at f55 (0.917s);
    // Sleight-of-Hand dual-mag fast reloads (2.200s / 2.800s) knock out the old mag at f48 (0.800s).
    if (Definition == TEXT("ue_svd"))
    {
        const bool bFastClip = SourceClipLength > 0.1f && SourceClipLength < 3.1f;
        if (!bEmpty && !bFastClip)
        {
            P.bSupported = false;
            return P;
        }
        P.MassKg = bExt ? 0.65f : 0.45f;
        if (bFastClip)
        {
            P.ReleaseSourceSeconds = SVDMW19Assets::ReloadFastMagDrop;
            P.CameraLinearVel = FVector(145.f, -35.f, 55.f);
            P.CameraAngularDeg = FVector(-260.f, -380.f, 125.f);
        }
        else
        {
            P.ReleaseSourceSeconds = SVDMW19Assets::ReloadEmptyMagDrop;
            P.CameraLinearVel = FVector(35.f, -55.f, -110.f);
            P.CameraAngularDeg = FVector(-145.f, 95.f, -45.f);
        }
        return P;
    }

    // --- MW19 SVCh (strictly isolated from SVD!) ---
    // Standard tactical reload (2.567s) retains the magazine in hand via dual-mag L-grip (no floor drop);
    // empty reload (2.967s) drops the spent mag at f45 (0.750s);
    // Sleight-of-Hand fast reloads (1.800s / 2.167s) speed-drop the mag at f26 (0.433s).
    if (Definition == TEXT("ue_svch"))
    {
        const bool bFastClip = SourceClipLength > 0.1f && SourceClipLength < 2.35f;
        if (!bEmpty && !bFastClip)
        {
            P.bSupported = false;
            return P;
        }
        P.MassKg = bExt ? 0.65f : 0.45f;
        if (bFastClip)
        {
            P.ReleaseSourceSeconds = SVCHMW19Assets::ReloadFastMagDrop;
            P.CameraLinearVel = FVector(45.f, -55.f, -125.f);
            P.CameraAngularDeg = FVector(-185.f, 120.f, -55.f);
        }
        else
        {
            P.ReleaseSourceSeconds = SVCHMW19Assets::ReloadEmptyMagDrop;
            P.CameraLinearVel = FVector(30.f, -55.f, -110.f);
            P.CameraAngularDeg = FVector(-145.f, 95.f, -45.f);
        }
        return P;
    }

    // --- MW19 M4A1 / HK416 / QBZ191 ---
    if (bMW19Rifle || Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_hk416") || Definition == TEXT("ue_qbz191"))
    {
        P.MassKg = bExt ? 0.55f : 0.40f;
        if (bEmpty)
        {
            // MW19 M4/HK416/QBZ191 canted flick empty mag release (before f30=0.50s offscreen snap)
            P.ReleaseSourceSeconds = 0.43f;
            P.CameraLinearVel = FVector(65.f, 150.f, -32.f);
            P.CameraAngularDeg = FVector(280.f, -95.f, 60.f);
        }
        else
        {
            // Fallback for other definitions using the generic MW19 flag.
            P.ReleaseSourceSeconds = 0.58f;
            P.CameraLinearVel = FVector(25.f, -65.f, -110.f);
            P.CameraAngularDeg = FVector(-135.f, 95.f, -45.f);
        }
        return P;
    }

    // --- ASH-12 (Bullpup Oden_R1 / Surface / Eclipse / RoseLine) ---
    if (Definition == TEXT("ue_ash12"))
    {
        P.MassKg = bExt ? 0.85f : 0.65f;
        P.ReleaseSourceSeconds = bEmpty ? 0.78f : 1.05f;
        P.CameraLinearVel = bEmpty ? FVector(-15.f, -35.f, -120.f) : FVector(10.f, -55.f, -100.f);
        P.CameraAngularDeg = FVector(-165.f, 115.f, -55.f);
        return P;
    }

    // --- MW19 M24 (SP-R 208 R2b) ---
    // Standard tactical reloads (2.967s / 3.133s) retain the magazine in pocket (no floor drop);
    // empty reloads (3.933s / 4.067s) drop the spent mag at f86 (1.433s);
    // Sleight-of-Hand dual-mag fast reloads (2.100s..3.233s) speed-drop the old mag at f41/f43 (0.683s / 0.717s).
    if (Definition == TEXT("ue_m24"))
    {
        const bool bFastClip = SourceClipLength > 0.1f && (bEmpty ? (SourceClipLength < 3.55f) : (SourceClipLength < 2.55f));
        if (!bEmpty && !bFastClip)
        {
            P.bSupported = false;
            return P;
        }
        P.MassKg = bExt ? 0.55f : 0.35f;
        if (bFastClip)
        {
            P.ReleaseSourceSeconds = bExt ? M24MW19Assets::ReloadXMagFastMagDrop : M24MW19Assets::ReloadFastMagDrop;
            P.CameraLinearVel = FVector(35.f, -45.f, -115.f);
            P.CameraAngularDeg = FVector(-175.f, 110.f, -50.f);
        }
        else
        {
            P.ReleaseSourceSeconds = bExt ? M24MW19Assets::ReloadXMagEmptyMagDrop : M24MW19Assets::ReloadEmptyMagDrop;
            P.CameraLinearVel = FVector(20.f, -42.f, -95.f);
            P.CameraAngularDeg = FVector(-130.f, 90.f, -40.f);
        }
        return P;
    }

    // --- PKM & M249 ---
    if (Definition == TEXT("ue_pkm_lowpoly") || Definition == M249WeaponAssets::Definition)
    {
        if (bM249SideMag)
        {
            // Release right before MW19 M249 side-mag hides LargeDrum offscreen (0.78s tac / 0.82s empty)
            P.ReleaseSourceSeconds = bEmpty ? M249MW19Assets::SideMagEmptyDrop : M249MW19Assets::SideMagDrop;
            P.MassKg = 0.55f;
            P.CameraLinearVel = FVector(25.f, -75.f, -100.f);
            P.CameraAngularDeg = FVector(-150.f, 100.f, -50.f);
        }
        else
        {
            // Release cleanly right before __OldBox hides offscreen (PKM R9; M249 full MW19 1.48s/3.92s)
            P.ReleaseSourceSeconds = (Definition == TEXT("ue_pkm_lowpoly"))
                ? PKMReloadTiming::Drop
                : (bEmpty ? M249MW19Assets::BoxReloadEmptyDrop : M249MW19Assets::BoxReloadDrop);
            P.MassKg = (Definition == TEXT("ue_pkm_lowpoly")) ? 1.80f : 1.50f;
            P.CameraLinearVel = FVector(20.f, -70.f, -95.f);
            P.CameraAngularDeg = FVector(-90.f, 60.f, -35.f);
        }
        return P;
    }

    // --- LMG201 ---
    if (Definition == LMG201WeaponAssets::Definition)
    {
        if (bLMG201ClothBox)
        {
            P.ReleaseSourceSeconds = LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothOldHidden - 0.05f, bEmpty);
            P.MassKg = 1.40f;
            P.CameraLinearVel = FVector(25.f, -70.f, -95.f);
            P.CameraAngularDeg = FVector(-85.f, 55.f, -30.f);
        }
        else
        {
            P.ReleaseSourceSeconds = 0.82f;
            P.MassKg = bExt ? 0.78f : 0.62f;
            P.CameraLinearVel = FVector(30.f, -65.f, -100.f);
            P.CameraAngularDeg = FVector(-140.f, 95.f, -45.f);
        }
        return P;
    }

    P.ReleaseSourceSeconds = 0.55f;
    return P;
}

AActor* SpawnPhysicalMagazine(
    UWorld* World,
    AActor* Owner,
    TArray<TWeakObjectPtr<AActor>>& Pool,
    UStaticMesh* Mesh,
    const FTransform& VisualWorldTransform,
    const UMeshComponent* MaterialSource,
    bool bCopyBySlotName,
    float MassKg,
    const FVector& WorldLinearVel,
    const FVector& WorldAngularDeg,
    float LifeSpanSeconds)
{
    if (!World || World->GetNetMode() == NM_DedicatedServer || !Mesh)
    {
        return nullptr;
    }

    // Ring-buffer cap to guarantee bounded physics & drawcall cost
    for (int32 i = Pool.Num() - 1; i >= 0; --i)
    {
        if (!Pool[i].IsValid())
        {
            Pool.RemoveAtSwap(i);
        }
    }
    while (Pool.Num() >= MaxActiveDroppedMagazines)
    {
        if (AActor* Oldest = Pool[0].Get())
        {
            Oldest->Destroy();
        }
        Pool.RemoveAt(0);
    }

    const FBoxSphereBounds LocalBounds = Mesh->GetBounds();
    const FVector ScaleAbs = VisualWorldTransform.GetScale3D().GetAbs();
    const FVector WorldCenter = VisualWorldTransform.TransformPosition(LocalBounds.Origin);
    FVector BoxExtent = LocalBounds.BoxExtent * ScaleAbs;
    if (BoxExtent.IsNearlyZero(0.05f))
    {
        BoxExtent = FVector(1.8f, 4.5f, 7.5f);
    }
    else
    {
        // Floor half-extent at 1.0 cm so slim pistol magazines never tunnel with Chaos CCD
        BoxExtent = BoxExtent.ComponentMax(FVector(1.0f));
    }

    FActorSpawnParameters Params;
    Params.Owner = Owner;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    AActor* Dropped = World->SpawnActor<AActor>(AActor::StaticClass(), WorldCenter, VisualWorldTransform.Rotator(), Params);
    if (!Dropped)
    {
        return nullptr;
    }

    UBoxComponent* Body = NewObject<UBoxComponent>(Dropped, TEXT("DroppedMagBody"));
    Dropped->SetRootComponent(Body);
    Body->SetBoxExtent(BoxExtent);
    Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Body->SetCollisionObjectType(ECC_PhysicsBody);
    Body->SetCollisionResponseToAllChannels(ECR_Ignore);
    Body->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    Body->SetGenerateOverlapEvents(false);
    Body->SetCanEverAffectNavigation(false);
    if (Owner)
    {
        Body->IgnoreActorWhenMoving(Owner, true);
    }
    Body->BodyInstance.bUseCCD = true;
    Body->SetLinearDamping(0.25f);
    Body->SetAngularDamping(0.45f);
    Body->RegisterComponent();
    Body->SetWorldLocationAndRotation(WorldCenter, VisualWorldTransform.GetRotation());

    UStaticMeshComponent* Visual = NewObject<UStaticMeshComponent>(Dropped, TEXT("DroppedMagVisual"));
    Visual->SetStaticMesh(Mesh);
    Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Visual->SetCastShadow(true);
    Visual->bReceivesDecals = false;
    // These are short-lived cosmetic copies. Keep physics on the separate body.
    Visual->SetVisibleInRayTracing(false);
    Visual->bAffectDistanceFieldLighting=false;
    Visual->bAffectDynamicIndirectLighting=false;
    Visual->LDMaxDrawDistance=4500.f;
    Visual->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::None);
    Visual->SetupAttachment(Body);
    Visual->RegisterComponent();
    Visual->SetWorldTransform(VisualWorldTransform);

    // Preserve live weapon skin / legendary material overrides with +0.0 MB extra VRAM
    if (MaterialSource)
    {
        if (bCopyBySlotName)
        {
            const TArray<FStaticMaterial>& StaticMats = Mesh->GetStaticMaterials();
            for (int32 SlotIdx = 0; SlotIdx < StaticMats.Num(); ++SlotIdx)
            {
                const int32 SrcIdx = MaterialSource->GetMaterialIndex(StaticMats[SlotIdx].MaterialSlotName);
                if (SrcIdx != INDEX_NONE)
                {
                    if (UMaterialInterface* LiveMat = MaterialSource->GetMaterial(SrcIdx))
                    {
                        Visual->SetMaterial(SlotIdx, LiveMat);
                    }
                }
            }
        }
        else
        {
            const int32 NumMats = FMath::Min(Visual->GetNumMaterials(), MaterialSource->GetNumMaterials());
            for (int32 MatIdx = 0; MatIdx < NumMats; ++MatIdx)
            {
                if (UMaterialInterface* LiveMat = MaterialSource->GetMaterial(MatIdx))
                {
                    Visual->SetMaterial(MatIdx, LiveMat);
                }
            }
        }
    }

    Body->SetSimulatePhysics(true);
    Body->SetMassOverrideInKg(NAME_None, FMath::Clamp(MassKg, 0.15f, 4.0f), true);
    Body->SetPhysicsLinearVelocity(WorldLinearVel);
    Body->SetPhysicsAngularVelocityInDegrees(WorldAngularDeg);
    Body->WakeRigidBody();

    Dropped->SetLifeSpan(LifeSpanSeconds);
    Pool.Add(Dropped);
    return Dropped;
}

UStaticMeshComponent* FindAttachedMagazineMesh(const USkeletalMeshComponent* WeaponMesh)
{
    if (!WeaponMesh) return nullptr;
    TArray<USceneComponent*> Children;
    WeaponMesh->GetChildrenComponents(false, Children);
    for (USceneComponent* Child : Children)
    {
        if (UStaticMeshComponent* SMC = Cast<UStaticMeshComponent>(Child))
        {
            if (SMC->IsVisible() && !SMC->bHiddenInGame && SMC->GetStaticMesh()
                && (SMC->GetAttachSocketName() == TEXT("WPN_SOCKET_Magazine")
                    || SMC->GetAttachSocketName() == TEXT("WPN_Magazine")))
            {
                return SMC;
            }
        }
    }
    return nullptr;
}
} // namespace WeaponMagazineDrop
