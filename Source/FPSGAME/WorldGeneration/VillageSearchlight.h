#pragma once

#include "CoreMinimal.h"
#include "VillageDefenseSection.h"
#include "VillageSearchlight.generated.h"

class USpotLightComponent;
class UInstancedStaticMeshComponent;

/** The server selects a cone, never a victim. Local lamps follow replicated bearings. */
UCLASS()
class FPSGAME_API AVillageSearchlight : public AVillageDefenseSection
{
    GENERATED_BODY()
public:
    AVillageSearchlight();
    static FSoftObjectPath MeshAsset(const TCHAR* Part);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    virtual void Tick(float DeltaSeconds) override;
    virtual bool BlocksPassage() const override { return false; }
    virtual FVector TargetPoint(const FVector& From) const override;
    virtual float TakeDamage(float Amount,const FDamageEvent& Event,AController* Source,AActor* Causer) override;
    void DetachPower();
    bool HasGridDecision() const { return GridFeed!=0; }
    bool HasGridPower() const { return GridFeed==1; }
    void SetGridPower(bool bSupplied);

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void OnRep_Setup() override;
    virtual void ApplyHealth() override;
    virtual bool IsRepairSiteClear() const override;
    virtual void PresentCollapse(const FVector& Direction,int32 NoiseSeed,float Travel) override;

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Yoke;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Head;
    UPROPERTY(Transient) TObjectPtr<USpotLightComponent> Beam;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Shaft;
    // 0: pending grid registration, 1: powered, 2: no capacity.
    UPROPERTY(ReplicatedUsing=OnRep_GridFeed) uint8 GridFeed=0;
    UFUNCTION() void OnRep_GridFeed();
    UPROPERTY(ReplicatedUsing=OnRep_Aim) FRotator Aim = FRotator::ZeroRotator;
    UPROPERTY(ReplicatedUsing=OnRep_LampRanks) uint32 LampRanks = 0;
    UFUNCTION() void OnRep_Aim();
    UFUNCTION() void OnRep_LampRanks();
    void AssignParts();
    void CreateShaft();
    void RefreshShaft();
    void UpdateLightOutput();
    bool IsMounted() const;
    void Scan();
    void RefreshLightMarks();
    void ClearLightMarks();
    bool CanShine() const;
    double LightValue(int32 Stat) const;
    FRotator SelectCone(double Range);
    FTimerHandle ScanTimer;
    FTimerHandle MarkTimer;
    FTimerHandle ShaftTimer;
    TSharedPtr<FStreamableHandle> ShaftLoad;
    float DisplayShaftLength=-1.f;
    TSet<TWeakObjectPtr<APawn>> Illuminated;
    TSet<TWeakObjectPtr<APawn>> LitNow;
    TSharedPtr<FStreamableHandle> AssemblyLoad;
    TSharedPtr<FStreamableHandle> BurstLoad;
    FRotator Shown = FRotator::ZeroRotator;
    int32 ScanCursor = 0;
    bool bDisconnected = false;
};
