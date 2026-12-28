#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "AfternoonCarry.h"
#include "AfternoonVisitor.generated.h"

class USkeletalMeshComponent;
class UMaterialInstanceDynamic;
class UAfternoonTide;
struct FStreamableHandle;

UENUM(BlueprintType)
enum class EAfternoonSky : uint8 { Calm, Joy, Sadness, Wonder, Anger };

UCLASS(Transient)
class UAfternoonIdle final : public UAnimSingleNodeInstance
{
    GENERATED_BODY()
protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};

/** World-local visual reactions. The fixed resident and its location are authoritative. */
UCLASS(NotPlaceable)
class AAfternoonVisitor final : public AActor
{
    GENERATED_BODY()
public:
    AAfternoonVisitor();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    UFUNCTION(BlueprintCallable, Category="Afternoon")
    void ShowWeather(EAfternoonSky Emotion, float Duration = 4.f);
    UFUNCTION(BlueprintCallable, Category="Afternoon")
    void Greet();
    void RequestTide(bool bEnabled);
    bool IsInTide() const;
    int32 GetTidePoseFrame() const;
    const FAfternoonCarry& GetCarrySample() const { return Satchel; }
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Afternoon")
    TObjectPtr<USkeletalMeshComponent> Outfit;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Afternoon")
    TObjectPtr<USkeletalMeshComponent> Hood;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> Weather;
    FVector2D Look = FVector2D::ZeroVector;
    float Tilt = 0.f;
    float Nod = 0.f;
    float WaveTime = 10.f;
    float BreathTime = 0.f;
    float Blend = 1.f;
    EAfternoonSky Shown = EAfternoonSky::Calm;
    bool bReady = false;
#if WITH_EDITOR
    bool bReview = false;
    void ReviewTick();
#endif
private:
    UPROPERTY(ReplicatedUsing=ReceiveTide)
    double TideEpoch = -1.;
    UFUNCTION()
    void ReceiveTide();
    UPROPERTY(Transient)
    TObjectPtr<UAfternoonTide> Tide;
    void Assemble();
    void UpdateReaction(float Dt);
    void OnPoseReady();
    FAfternoonCarry Satchel;
    FDelegateHandle PoseUpdated;
    float PoseDelta = 0.f;
    TSharedPtr<FStreamableHandle> Request;
    EAfternoonSky Override = EAfternoonSky::Calm;
    float OverrideTime = 0.f;
    float GreetDelay = 0.f;
    float Attention = 0.f;
    bool bClose = false;
};

/** Spawn on the hub server or standalone only. Ordinary maps, editor worlds and asset viewers are untouched. */
UCLASS()
class UAfternoonPlaza final : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
    virtual void OnWorldBeginPlay(UWorld& World) override;
};
