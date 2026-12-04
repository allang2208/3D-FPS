#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MountainObservatoryMechanism.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class APawn;

/**
 * Replicated 360-degree rotating glass dome and monumental brass telescope mechanism
 * for the Mountain-Top Observatory landmark.
 *
 * - Coaxial Z-axis azimuth rotation (0..360 deg): RotatingDomeMesh + DomeFinialMesh + TelescopeYawMesh
 * - Independent altitude pitch (+10..+75 deg): TelescopeTubeMesh inside the open meridian slit
 * - Zero idle Tick cost (auto-disables Tick when unoperated and settled at target angles)
 * - Dedicated-server safe (pure authoritative replicated angles; no client UI/audio dependency)
 */
UCLASS(Blueprintable)
class FPSGAME_API AMountainObservatoryMechanism : public AActor
{
    GENERATED_BODY()

public:
    AMountainObservatoryMechanism();

    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    static constexpr float MinPitchDeg = 10.f;
    static constexpr float MaxPitchDeg = 75.f;
    static constexpr float YawRateDegPerSec = 36.f;
    static constexpr float PitchRateDegPerSec = 22.f;
    static constexpr float MaxOperateDistanceCm = 380.f;

    UFUNCTION(BlueprintCallable, Category = "Observatory")
    float GetCurrentYawDeg() const { return CurrentYawDeg; }

    UFUNCTION(BlueprintCallable, Category = "Observatory")
    float GetCurrentPitchDeg() const { return CurrentPitchDeg; }

    UFUNCTION(BlueprintCallable, Category = "Observatory")
    float GetTargetYawDeg() const { return TargetYawDeg; }

    UFUNCTION(BlueprintCallable, Category = "Observatory")
    float GetTargetPitchDeg() const { return TargetPitchDeg; }

    UFUNCTION(BlueprintCallable, Category = "Observatory")
    bool IsOccupied() const { return IsValid(OperatorPawn); }

    UFUNCTION(BlueprintCallable, Category = "Observatory")
    bool IsOperatedBy(const APawn* Pawn) const { return Pawn != nullptr && OperatorPawn == Pawn; }

    bool CanPawnOperate(const APawn* Pawn) const;
    FVector GetControlWheelWorldLocation() const;

    /** Authoritative server entry/exit toggle triggered by E key on the 3F brass handwheel. */
    bool ServerToggleOperate(APawn* RequestPawn);

    /** Authoritative server release when operator leaves, dies, or presses Esc/E. */
    void ServerReleaseOperator(APawn* RequestPawn);

    /** Authoritative server target update from the active operator's A/D & W/S input. */
    void ServerSetTargetAngles(APawn* RequestPawn, float NewYawDeg, float NewPitchDeg);

    /** Client-side immediate responsive prediction while locally steering. */
    void ApplyLocalSteerPreview(float NewYawDeg, float NewPitchDeg);

    /** Editor/Python helper to assign the imported static meshes cleanly. */
    UFUNCTION(BlueprintCallable, Category = "Observatory")
    void ConfigureObservatoryMeshes(
        UStaticMesh* DomeMesh,
        UStaticMesh* FinialMesh,
        UStaticMesh* TelescopeYawMeshAsset,
        UStaticMesh* TelescopeTubeMeshAsset);

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory")
    TObjectPtr<USceneComponent> PivotRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory")
    TObjectPtr<UStaticMeshComponent> RotatingDomeMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory")
    TObjectPtr<UStaticMeshComponent> DomeFinialMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory")
    TObjectPtr<UStaticMeshComponent> TelescopeYawMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory")
    TObjectPtr<UStaticMeshComponent> TelescopeTubeMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory")
    TObjectPtr<UBoxComponent> ControlWheelTrigger;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_MechanismState, Category = "Observatory")
    float TargetYawDeg = 30.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_MechanismState, Category = "Observatory")
    float TargetPitchDeg = 30.f;

    UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MechanismState, Category = "Observatory")
    TObjectPtr<APawn> OperatorPawn = nullptr;

protected:
    UFUNCTION()
    void OnRep_MechanismState();

    void ApplyMechanismPose();
    void WakeTickIfNeeded();
    static float WrapYaw360(float Degrees);

private:
    float CurrentYawDeg = 30.f;
    float CurrentPitchDeg = 30.f;
};
