#pragma once
#include "CoreMinimal.h"
#include "Components/MeshComponent.h"
#include "Engine/DataAsset.h"
#include "DrownedNunWater.generated.h"

UCLASS()
class FPSGAME_API UDNWaterData : public UDataAsset
{
    GENERATED_BODY()
public:
    UPROPERTY() TArray<uint8> Data;
};

UCLASS()
class FPSGAME_API UDNWaterSurface : public UMeshComponent
{
    GENERATED_BODY()
public:
    UPROPERTY(Transient) TObjectPtr<UDNWaterData> Cache;
    /** Optional custom local bounds for wide sweeping fluid caches (e.g. SteleCantor 820 cm wide deluge). */
    FBox CustomLocalBounds = FBox(ForceInit);
    bool bUseCustomLocalBounds = false;
    /** Optional sample-rate override (Hz) for DNW2 caches authored at 60 Hz (0 = default DrownedNun 20/30 Hz). */
    float CustomSampleRateHz = 0.f;
    void Show(int32 Clip,float Age,const TArray<uint16>& Limits,const TArray<int16>& Bed);
    void ClearSurface();
    void ShowBurst(float Age,const TArray<uint16>& Limits,const TArray<int16>& Beds);
#if WITH_EDITOR
    UFUNCTION(BlueprintCallable,Category="DrownedNun|Authoring")
    int32 AuthorFrame(int32 Clip,float Seconds,bool bSimulate);
    UFUNCTION(BlueprintCallable,Category="DrownedNun|Authoring")
    void AuthorBurstFrame(float Age);
    UFUNCTION(BlueprintCallable,Category="DrownedNun|Authoring")
    static void AuthorPoseSkeletal(class USkeletalMeshComponent* Mesh,class UAnimSequence* Clip,float Seconds);
    UFUNCTION(BlueprintCallable,Category="DrownedNun|Authoring")
    static FString NunAuditLODs(USkeletalMesh* Mesh);
#endif
    virtual FPrimitiveSceneProxy* CreateSceneProxy() override;
    virtual FBoxSphereBounds CalcBounds(const FTransform& Transform) const override;
    virtual int32 GetNumMaterials() const override {return 1;}
    virtual void SendRenderDynamicData_Concurrent() override;
private:
    TSharedPtr<const TArray<uint8>,ESPMode::ThreadSafe> Packet;
    float Alpha=0.f,Phase=0.f;
    int32 Offset=INDEX_NONE;
};
