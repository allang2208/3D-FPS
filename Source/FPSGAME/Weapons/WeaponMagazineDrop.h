#pragma once
#include "CoreMinimal.h"

class AActor;
class UMeshComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UWorld;

namespace WeaponMagazineDrop
{
    // Fixed observer slot, driven by the existing body motion sample.
    inline const FName AKIncomingBox(TEXT("AKIncomingBox"));
    inline constexpr int32 MaxActiveDroppedMagazines = 24;
    inline constexpr float DefaultLifeSpanSeconds = 15.f;

    struct FDropProfile
    {
        bool bSupported = false;
        float ReleaseSourceSeconds = 0.f;
        float MassKg = 0.45f;
        // Camera-space release velocity (cm/s): X=Forward, Y=Right, Z=Up
        FVector CameraLinearVel = FVector(25.f, -55.f, -100.f);
        // Camera-space angular velocity (deg/s): X=Roll(around Fwd), Y=Pitch(around Right), Z=Yaw(around Up)
        FVector CameraAngularDeg = FVector(-140.f, 95.f, -45.f);
    };

    /** Returns true for all magazine/box-fed firearms (excludes revolvers & tube-fed shotguns). */
    bool IsMagazineFedDefinition(const FString& Definition);

    /** Factory drop StaticMesh path under /Game/Weapons/DroppedMagazines_20261218/ (nullptr if SVCH or unsupported). */
    const TCHAR* FactoryDropMeshPath(const FString& Definition, bool bLMG201ClothBox = false);

    /** Runtime bone on the weapon SkeletalMesh that drives the factory magazine or ammo box. */
    FName FactoryDropBoneName(const FString& Definition, bool bLMG201ClothBox = false);

    /** Appends factory drop StaticMesh soft paths for a weapon definition (for zero-hitch preloading). */
    void AppendPreloadPaths(const FString& Definition, TArray<FSoftObjectPath>& OutPaths);

    /** Resolves exact source-clock release time, mass & physical trajectory for any firearm + magazine setup. */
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
        bool bDualOneHand = false,
        int32 DualHandIndex = 0);

    /**
     * Spawns a client-local, CCD-enabled physical residual magazine actor (ring-buffered to MaxActiveDroppedMagazines).
     * Copies live materials from MaterialSource (by MaterialSlotName when bCopyBySlotName is true,
     * otherwise by slot index) so legendary weapon skins & dynamic overrides carry onto the dropped magazine.
     */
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
        float LifeSpanSeconds = DefaultLifeSpanSeconds);

    /** Scans a weapon skeletal mesh for a visible attached magazine UStaticMeshComponent (for dual/lone pistols). */
    UStaticMeshComponent* FindAttachedMagazineMesh(const USkeletalMeshComponent* WeaponMesh);
}
