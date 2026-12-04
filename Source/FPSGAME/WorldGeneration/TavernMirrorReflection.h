#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TavernMirrorReflection.generated.h"

class APawn;
class UFPSPlayerBodyComponent;
class UMaterialInstanceDynamic;
class USceneCaptureComponent2D;
class UStaticMeshComponent;
class UTextureRenderTarget2D;
class UWorld;

/**
 * Lightweight proximity-gated real-time optical mirror driver for Village_02_Tavern 2F/3F wall mirrors.
 *
 * Uses ONE shared 224x320 RGBA16f HDR RenderTarget + ONE on-demand SceneCaptureComponent2D
 * active ONLY when the local viewer is within 3.0 m in front of and facing a mirror (0.00 ms GPU
 * elsewhere, released when leaving the tavern; 100% disabled on NM_DedicatedServer;
 * runtime toggle via fps.Tavern.LiveMirrors).
 */
UCLASS(ClassGroup=(WorldGeneration))
class FPSGAME_API UTavernMirrorReflectionComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UTavernMirrorReflectionComponent();

    void SetRepairedState(bool bInRepaired);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    struct FMirrorSlot
    {
        TWeakObjectPtr<UStaticMeshComponent> Mesh;
        UMaterialInstanceDynamic* MID = nullptr;
        FVector LocalCenter = FVector::ZeroVector;
        FVector LocalNormal = FVector(0.0, -1.0, 0.0);
        float WidthCm = 39.8f;
        float HeightCm = 58.6f;
        float CurrentAlpha = 0.0f;
    };

    void DiscoverMirrors();
    bool EnsureCaptureResources();
    void ReleaseCaptureResources();
    void DeactivateAll();
    void SetActiveMirrorBody(UFPSPlayerBodyComponent* Body);
    void CollectHiddenFirstPersonPrimitives(UWorld* World, APawn* LocalPawn, UStaticMeshComponent* ActiveMesh, const FVector& MirrorCenter);

    TArray<FMirrorSlot> Mirrors;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> OwnedMIDs;
    UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> SharedRT;
    UPROPERTY(Transient) TObjectPtr<USceneCaptureComponent2D> CaptureComp;
    TWeakObjectPtr<UFPSPlayerBodyComponent> ActiveMirrorBody;
    int32 ActiveIndex = INDEX_NONE;
    int32 WarmupCapturesRemaining = 0;
    bool bRepaired = false;
    bool bMirrorsDiscovered = false;
    FVector LastCaptureEyeLoc = FVector::ZeroVector;
    FRotator LastCaptureEyeRot = FRotator::ZeroRotator;
    double LastCaptureTimeSec = -10.0;
    double LastActiveTimeSec = -1000.0;
};
