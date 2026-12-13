#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TownEnergyMotion.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

/** Local visual rig. Gameplay collision, pathfinding and the four footplates stay stationary. */
UCLASS(Transient)
class UTownEnergyMotion final : public UActorComponent
{
    GENERATED_BODY()
public:
    UTownEnergyMotion();
    void Assemble(UStaticMeshComponent* Display, UStaticMesh* SingleLink);
    void SetCondition(float Life, UMaterialInterface* Unpowered);
    void SetViewDistanceSquared(double DistanceSquared);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTick) override;

private:
    enum class EAnimState : uint8 { Floating = 0, Collapsing = 1, Collapsed = 2, Restoring = 3 };
    static constexpr int32 Runs = 4;
    static constexpr int32 Links = 29;
    struct FChain
    {
        FVector Upper, Lower, Across;
        FVector P[Links + 1], Previous[Links + 1];
        double Pitch = 0;
    };
    FChain Chains[Runs];
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Quartz;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Iron;
    TArray<FTransform> Instances;
    FVector Rest = FVector::ZeroVector;
    FVector BodyOffset = FVector::ZeroVector;
    FQuat BodyQuat = FQuat::Identity;
    double Remainder = 0, Clock = 0, Height = 0, Speed = 0;
    double AnimTime = 0, CollapseAlpha = 0, SettleTime = 0;
    float PreviousLife = -1.f;
    bool bDown = false;
    bool bWithinViewRange = false;
    EAnimState AnimState = EAnimState::Floating;

    void UpdateBodyPose(double Step);
    void Integrate(double Step);
    void Pose();
    void SnapImmediate(bool bCollapsed);
    bool NeedsActiveTick() const { return AnimState == EAnimState::Collapsing || AnimState == EAnimState::Restoring || SettleTime > 0.; }
};
