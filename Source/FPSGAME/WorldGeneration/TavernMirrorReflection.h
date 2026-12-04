#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TavernMirrorReflection.generated.h"

class APawn;
class UFPSPlayerBodyComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneCaptureComponent2D;
class UStaticMeshComponent;
class UTextureRenderTarget2D;
class UWorld;
struct FStreamableHandle;

USTRUCT()
struct FRoomMirrorSlot
{
    GENERATED_BODY()

    UPROPERTY(Transient) TWeakObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> RestingGlass;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MID;
    FVector LocalCenter = FVector::ZeroVector;
    FVector LocalNormal = FVector(0.0, -1.0, 0.0);
    float WidthCm = 39.8f;
    float HeightCm = 58.6f;
    int32 GlassIndex = 2;
};

/**
 * One proximity-gated capture shared by the glass surfaces of a tavern or dungeon generator.
 */
UCLASS(ClassGroup=(WorldGeneration))
class FPSGAME_API UTavernMirrorReflectionComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UTavernMirrorReflectionComponent();

    void SetRepairedState(bool bInRepaired);
    static void RegisterFacilityMirror(UStaticMeshComponent* Glass);
    static void UnregisterFacilityMirror(UStaticMeshComponent* Glass);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;

private:
    void DiscoverMirrors();
    void RequestFacilitySurface();
    void RemoveMirrorAt(int32 Index);
    void RestoreActiveGlass();
    bool EnsureCaptureResources();
    void ReleaseCaptureResources();
    void ClearMirrors();
    void DeactivateAll();
    void SetActiveMirrorBody(UFPSPlayerBodyComponent* Body);
    void CollectHiddenFirstPersonPrimitives(UWorld* World, APawn* LocalPawn, UStaticMeshComponent* ActiveMesh, const FVector& MirrorCenter);

    UPROPERTY(Transient) TArray<FRoomMirrorSlot> Mirrors;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FacilityLiveSurface;
    TSharedPtr<FStreamableHandle> FacilitySurfaceLoad;
    UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> SharedRT;
    UPROPERTY(Transient) TObjectPtr<USceneCaptureComponent2D> CaptureComp;
    TWeakObjectPtr<UFPSPlayerBodyComponent> ActiveMirrorBody;
    FTransform LastGlassTransform = FTransform::Identity;
    int32 ActiveIndex = INDEX_NONE;
    bool bFacility = false;
    bool bRepaired = false;
    bool bMirrorsDiscovered = false;
    double LastActiveTimeSec = -1000.0;
};
