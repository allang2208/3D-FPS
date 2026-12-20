#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HedgeWhisperStele.generated.h"

USTRUCT()
struct FWhisperSteleTurn
{
    GENERATED_BODY()

    UPROPERTY() double StartTime = 0.;
    UPROPERTY() uint8 FromQuarter = 0;
    UPROPERTY() int8 Direction = 0;
};

UCLASS()
class FPSGAME_API AHedgeWhisperStele final : public AActor
{
    GENERATED_BODY()
public:
    AHedgeWhisperStele();
    // For future puzzle logic. No input, interaction prompt or autonomous turning.
    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category="HedgeMaze")
    void TurnQuarter(bool bClockwise);

    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Stone;
    UPROPERTY() TObjectPtr<class UAudioComponent> Grinding;
    UPROPERTY() TObjectPtr<class UNiagaraSystem> Smoke;
    UPROPERTY(Transient) TArray<TObjectPtr<class UNiagaraComponent>> Vents;
    UPROPERTY(ReplicatedUsing=OnRep_Turn) FWhisperSteleTurn Turn;
    // Sample server time once. Time sync corrections must not freeze or rewind a moving stele.
    double LocalTurnStartSeconds = 0.;
    UFUNCTION() void OnRep_Turn();

    void SetUpBreathVisuals();
    double Clock() const;
    void UpdatePose(double Age);
    void UpdateDust(double Yaw, float Speed);
};
