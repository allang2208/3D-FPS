#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "TemperateForestAuthoringLibrary.generated.h"

/** Small editor-only bridge for the native material-attribute pin API. */
UCLASS()
class FPSGAME_API UTemperateForestAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Development|Temperate Forest")
    static int32 AddWindOffsetPin(UObject* Expression);

    UFUNCTION(BlueprintCallable, Category="Development|Temperate Forest")
    static int32 AddVisibilityMaskPin(UObject* Expression);

    UFUNCTION(BlueprintCallable, Category="Development|Temperate Forest")
    static int32 AddSurfaceBlendPin(UObject* Expression,int32 Channel);

    /** X=fade start, Y=visible end, Z=runtime generation radius, all in cm. */
    UFUNCTION(BlueprintPure, Category="Development|Temperate Forest")
    static FVector GetVisibilityDistances(int32 Layer);

    /** Convert a UE 5.8 Megaplants Nanite Assembly SkeletalMesh into a Nanite Voxelized Foliage StaticMesh
     *  with optional secondary-development crown widening, trunk thickening, outer branch drooping & trunk-only collision. */
    UFUNCTION(BlueprintCallable, Category="Development|Temperate Forest")
    static class UStaticMesh* ConvertMegaplantSkeletalToStaticMesh(
        class USkeletalMesh* SourceSK,
        const FString& DestPackagePath,
        float CrownWidthScale = 1.0f,
        float CrownStartZFrac = 0.22f,
        float OuterDroopStrength = 0.0f,
        float TrunkRadiusScale = 1.0f,
        bool bAddTrunkCollision = true);

    /** Pump Nanite::GStreamingManager + texture streaming across multiple frames for commandlet D3D12 SceneCapture2D
     *  so Nanite Foliage Assemblies stream past Root Page 0 to full micro-triangle fidelity matching live PIE. */
    UFUNCTION(BlueprintCallable, Category="Development|Temperate Forest")
    static void PumpNaniteStreamingAndCapture(
        class USceneCaptureComponent2D* CaptureComp,
        const TArray<class UStaticMesh*>& PrefetchMeshes,
        int32 NumFrames = 14);

    /** Reliably build multi-LOD reduction chains + WPO bounds padding for non-Nanite masked foliage StaticMeshes
     *  in headless -nullrhi commandlets (where UStaticMeshEditorSubsystem is unavailable). */
    UFUNCTION(BlueprintCallable, Category="Development|Temperate Forest")
    static bool BuildFoliageStaticMeshLODs(
        class UStaticMesh* Mesh,
        const TArray<float>& PercentTriangles,
        const TArray<float>& ScreenSizes,
        FVector BoundsExtension = FVector(12.0, 12.0, 8.0));
};
