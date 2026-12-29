#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "IlluminationArrowTypes.h"
#include "IlluminationMarkComponent.generated.h"
class UFPSIlluminationArrowComponent;
class AVillageSearchlight;
class UPrimitiveComponent;
class UMaterialInterface;
struct FStreamableHandle;
class APlayerController;
class FSlateWindowElementList;
struct FGeometry;

USTRUCT()
struct FPrecisionLock
{
    GENERATED_BODY()
    UPROPERTY() uint8 Stacks=0;
    UPROPERTY() double EndsAt=0.;
    UPROPERTY() float AcquiredAt=-1.f;
};

/** Target-owned scan mark; authority owns duration, damage and kill attribution. */
UCLASS(ClassGroup=(Skills))
class FPSGAME_API UIlluminationMarkComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UIlluminationMarkComponent();
    static bool Apply(AActor* Target,APawn* Shooter,const FIlluminationArrowCast& Cast);
    /** Show the shared silhouette without applying an arrow debuff or awarding skill XP. */
    static void SetVillageThreat(AActor* Target,bool Active);
    /** A lamp owns only its own contribution. Zero releases it immediately. */
    static bool SetSearchlight(AActor* Target,AVillageSearchlight* Lamp,uint8 Percent);
    uint8 SearchlightPercent() const { return LampPercent; }
    static double ApplyBonus(const AActor* Target,double Damage,float OtherMark=0.f);
    static float DamageBonus(const AActor* Target);
    static bool IsMarked(const AActor* Target);
    static bool HasPresentation(const UWorld* World);
    static uint8 AddCalibration(AActor* Target);
    static bool IsCalibrated(const AActor* Target);
    static void SustainCalibration(AActor* Target);
    static int32 PaintCalibration(APlayerController* PC,const FGeometry& Geometry,FSlateWindowElementList& Out,int32 Layer);
    bool HasCalibration() const {return Lock.Stacks>0;}
    float CalibrationRemaining() const {return Lock.Stacks==3?FMath::Max(0.f,float(Lock.EndsAt-Clock())):0.f;}
    void ClearCalibration();
    float Remaining() const;
    void Clear();
    void ObserveKill(const APawn* Killer);
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
private:
    struct FMark {TWeakObjectPtr<UFPSIlluminationArrowComponent> Source;FGuid CastId;double EndsAt=0;float Bonus=0;};
    TArray<FMark> Marks;
    UPROPERTY(ReplicatedUsing=OnRep_Mark) double MarkEndsAt=0;
    UPROPERTY(Replicated) float MarkBonus=0;
    UPROPERTY(ReplicatedUsing=UpdateOutline) bool bVillageThreat=false;
    TMap<TWeakObjectPtr<AVillageSearchlight>,uint8> LampSources;
    UPROPERTY(ReplicatedUsing=OnRep_LampPercent) uint8 LampPercent=0;
    UPROPERTY(ReplicatedUsing=OnRep_Calibration) FPrecisionLock Lock;
    UFUNCTION() void OnRep_Calibration();
    bool Calibrated() const {return Lock.Stacks==3 && Lock.EndsAt>Clock();}
    void TickCalibration();
    void TrackBrackets(bool Show);
    double PulseAt=-1.;
    uint8 PresentedStacks=0;
    bool bBracketTracked=false;
    UPROPERTY(Transient) TArray<TObjectPtr<UPrimitiveComponent>> Proxies;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> DepthMaterial;
    TSharedPtr<FStreamableHandle> Load;
    bool bLoadRequested=false,bDeathObserved=false,bTracked=false;
    void TrackPresentation(bool Active);
    static UIlluminationMarkComponent* FindOrCreate(AActor* Target);
    UFUNCTION() void OnRep_Mark();
    UFUNCTION() void OnRep_LampPercent();
    void RefreshLampPercent();
    float ActiveArrowBonus() const;
    UFUNCTION() void UpdateOutline();
    void Refresh();
    void Present();
    void RemovePresentation();
    double Clock() const;
};
