#pragma once

#include "CoreMinimal.h"
#include "Components/MeshComponent.h"
#include "Camera/CameraModifier.h"
#include "MothFilament.generated.h"

struct FMothInkFrame;

// View-local response. Never changes input, rotation or saved post processing.
UCLASS(Transient)
class UMothExposure final : public UCameraModifier
{
	GENERATED_BODY()
public:
	void Pulse(APawn* Pawn,bool bSong);
	virtual bool ModifyCamera(float DeltaTime,FMinimalViewInfo& InOutPOV) override;
private:
	TWeakObjectPtr<APawn> Recipient;
	float AmberTime=0.f;
	float MistTime=0.f;
};

// One transient, two-sided translucent draw for the active stroke, wave and pollen.
// No replicated particles, resources, simulation or FX ticks on a dedicated server.
UCLASS(Transient)
class UMothFilament final : public UMeshComponent
{
	GENERATED_BODY()
public:
	UMothFilament();
	void Clear();
	virtual void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual int32 GetNumMaterials() const override { return 1; }
	virtual FPrimitiveSceneProxy* CreateSceneProxy() override;
	virtual FBoxSphereBounds CalcBounds(const FTransform& Transform) const override;
	virtual void SendRenderDynamicData_Concurrent() override;
#if WITH_EDITOR
	UFUNCTION(BlueprintCallable,Category="Moth|Review")
	static TArray<float> PreviewQuads(int32 Action, float Age, const TArray<FVector>& Anchors, FVector Camera);
#endif
private:
	TSharedPtr<const FMothInkFrame,ESPMode::ThreadSafe> Packet;
	// Buffers are reused only after the render proxy releases the last read.
	TSharedPtr<FMothInkFrame,ESPMode::ThreadSafe> Scratch[2];
	bool bWideBounds=false;
	double CachedStart[2] = {-1.,-1.};
	TArray<float> Limits[2];
};
