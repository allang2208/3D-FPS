#pragma once

#include "CoreMinimal.h"

class AActor;
class USkeletalMeshComponent;
class UStaticMeshComponent;

/**
 * SRGI-1 Standard Rear-Grip Interface (N + M Decoupled Architecture).
 *
 * - Grip side:  1 single universal StaticMesh per rear-grip variant authored at SRGI-1 local origin
 *               (0, 0, 0) = parting flange center (+X Left, +Y Forward, +Z Up) with recessed male tenon.
 * - Weapon side: 1 sculpted streamlined CNC Receiver Adapter per firearm (and geometrically distinct
 *               legendary receiver), terminating in the exact SRGI-1 female chamfered socket.
 * - Runtime:    Mounts Adapter + Universal Grip directly onto WPN_root so 1P, 3P (including DS->Client
 *               replication via CaptureWeapon), Gunsmith Preview, Icons and Pickups stay 100% consistent.
 */
namespace RearGripStandardSRGI1
{
    inline const FName AdapterTag(TEXT("SRGI1RearGripAdapter"));

    /** True for all 11 long-gun platforms upgraded to zero-adapter direct UGR-2 (`倒 L`) receivers. */
    bool IsDirectUGR2Definition(const FString& Definition);

    /** Returns the universal UGR-2 grip path (all 6 universal grips) when bDirectUGR2 is true. */
    const TCHAR* UniversalGripMeshPath(const FString& Variant, bool bDirectUGR2 = true);

    /** Definition-aware universal grip path for icon/preload subsystems (UGR-2 across all 11 long-gun platforms). */
    const TCHAR* UniversalGripMeshPathForDefinition(const FString& Definition, const FString& Variant);

    inline bool IsStandardizedVariant(const FString& Variant)
    {
        return UniversalGripMeshPath(Variant, true) != nullptr;
    }

    inline bool IsStandardizedForDefinition(const FString& Definition, const FString& Variant)
    {
        return UniversalGripMeshPathForDefinition(Definition, Variant) != nullptr;
    }

    /** True if Host supports mounting Variant via either direct UGR-2 (rifles) or SRGI-1 adapter (non-rifles). */
    bool IsStandardizedForHost(const USkeletalMeshComponent* Host, const UStaticMeshComponent* StockAttachment, const FString& Variant);

    /** Reverse-maps a universal UGR-2 or SRGI-1 grip mesh name back to its gunsmith variant ID. */
    FString VariantFromMeshName(FName MeshName);

    /** Returns the adapter mesh path for preload/icon helpers (nullptr for direct UGR-2 rifles; SRGI-1 path for non-rifles). */
    const TCHAR* AdapterMeshPathForDefinition(const FString& Definition, const FString& Body);

    struct FHostMount
    {
        const TCHAR* AdapterMeshPath = nullptr;
        FTransform GripMountLocalCM = FTransform::Identity;
        bool bDirectUGR2 = false;
        bool bUseHK416ReferenceMount = false;
        bool bUseM24Mount = false;
    };

    /** Resolves the weapon/body's SRGI-1 adapter and rigid GripMount transform from the live skeletal host. */
    bool ResolveHost(const USkeletalMeshComponent* Host, const UStaticMeshComponent* StockAttachment, FHostMount& Out);

    /** Hides & clears any existing SRGI-1 gun-side adapter attached to Host. */
    void ClearAdapter(USkeletalMeshComponent* Host);

    /**
     * Unified mount entrypoint for all 11 standard long-gun platforms.
     * Mounts the weapon-side streamlined Adapter + universal SRGI-1 grip onto Host (`WPN_root`).
     * Returns the updated RearGripAttachment component (or hides/clears both when !bEnabled).
     */
    UStaticMeshComponent* Configure(
        AActor* Owner,
        USkeletalMeshComponent* Host,
        const UStaticMeshComponent* StockAttachment,
        UStaticMeshComponent* ExistingGrip,
        const FString& Variant,
        bool bEnabled);
}
