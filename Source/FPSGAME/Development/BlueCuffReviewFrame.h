#pragma once

#if WITH_EDITOR
#include "CoreMinimal.h"
#include "Templates/Function.h"

class AActor;
class FColdSteelPreviewScene;
class FJsonObject;
class UAnimSequence;
class USceneCaptureComponent2D;
class USkeletalMesh;
class USkeletalMeshComponent;
class UTextureRenderTarget2D;
class UWorld;
struct FFPSOutfitSecondaryMotion;

namespace BlueSleeveReview
{
inline constexpr float Step=1.f/60.f;
using FObj=TSharedPtr<FJsonObject>;

// Synchronous view of Take's scene. The owner keeps the camera, target,
// assets and callbacks alive for the entire call. Never copy into a task.
struct FReviewFrame
{
    const FObj& Config;
    const FString& Params;
    const FString& Name;
    const FString& Dir;
    const FString& ArmPath;
    const FString& AnimPath;
    FColdSteelPreviewScene* Studio;
    UWorld* World;
    AActor* Host;
    UAnimSequence* Clip;
    USkeletalMesh* WeaponMesh;
    USkeletalMesh* SleeveMesh;
    USkeletalMesh* NewMesh;
    USkeletalMeshComponent* Rig;
    USkeletalMeshComponent* Skin;
    USkeletalMeshComponent* (&Sleeves)[2];
    FFPSOutfitSecondaryMotion (&Motion)[2];
    const TArray<FString>& Masters;
    const FTransform& PoseSpace;
    USceneCaptureComponent2D* Cam;
    UTextureRenderTarget2D* Target;
    int32 W,H,Frames;
    FName Hand;
    TFunctionRef<USkeletalMeshComponent*(USkeletalMesh*,USkeletalMeshComponent*,AActor*)> MakePart;
    TFunctionRef<void(USkeletalMeshComponent*,int32)> Animate;
    TFunctionRef<void(int32)> Pose;
    TFunctionRef<void(bool)> View;
    TFunctionRef<void(int32,bool)> Select;
    TFunctionRef<void()> Settle;
    USkeletalMeshComponent* Part(USkeletalMesh* Mesh,USkeletalMeshComponent* Leader,AActor* Instance=nullptr)
    {
        return MakePart(Mesh,Leader,Instance);
    }
    int32 RunClothTiming();
    int32 RunJumpProbe();
    int32 RunCost();
};

int32 PublishHem(const FString& Cut);
}
#endif
