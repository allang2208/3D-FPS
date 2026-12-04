#pragma once

#include "CoreMinimal.h"
#include "Components/DynamicMeshComponent.h"
#include "ForemanProceduralWhipComponent.generated.h"

class UMaterialInterface;
class USkeletalMeshComponent;

/** Full-length (760 cm, matching Foreman's 2x WhipEffectiveReachCM) procedural braided leather bullwhip:
 *  - World-space 64-particle XPBD Soft-Rope solver with bending compliance, throttled terrain height tracing,
 *    anisotropic Coulomb ground-drag friction (natural trailing & snaking on ground during idle/walk/turn),
 *    boss capsule clearance, full 7.6 m traveling-wave strike crack, and seamless XPBD death drop.
 *  - Geometry rebuilt in-place via 96-ring x 12-seg Centripetal Catmull-Rom + Bishop 0-deg-twist parallel-transport
 *    tube (ZERO candy-wrapper twist pinch, 100% smooth monotonic radius taper) + lathe-revolved brass/leather handle.
 *  - Dedicated-server safe: mesh & tick stay completely inert on NM_DedicatedServer.
 */
UCLASS(ClassGroup=(Custom), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UForemanProceduralWhipComponent : public UDynamicMeshComponent
{
    GENERATED_BODY()

public:
    UForemanProceduralWhipComponent(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

    virtual void BeginPlay() override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    /** Bind to owner's skeletal mesh right hand with exact ForemanGripR2 rigid local transform. */
    void BindToHand(USkeletalMeshComponent* InOwnerMesh, FName InHandSocket, const FTransform& InHandleLocalOnHand);

    /** Update live environment (capsule clearance + floor fallback + strike target) each frame. */
    void SetEnvironment(float InFallbackFloorZ, const FVector& InBodyCenter, float InBodyHalfHeight, float InBodyRadius);

    /** Drive physically continuous rolling-loop crack strike (Variant 0 = overhead slash, Variant 1 = sidearm sweep). */
    void SetStrikeState(bool bInActive, float InStrikeTime, float InDuration, float InContactTime, const FVector& InTargetWorld, uint8 InStrikeVariant = 0);

    /** Seamlessly release handle & lash on death (unpins P[0..1], keeps rigid 28cm handle + smooth zero-pinch XPBD ground coil). */
    void DropToGround(const FVector& ReleaseLinearVelocity, const FVector& ReleaseAngularVelocity = FVector::ZeroVector);

    /** Reset & re-drape whip immediately onto ground behind Foreman (e.g. after teleport / spawn). */
    void ResetDrapeToGround();

    /** Authoring / headless verification helpers (callable from UE Python / Blueprint). */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    void StepPhysicsForPreview(int32 NumSteps, float StepDt = 0.016667f);

    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    void DropForPreview(const FVector& InitialVelocity = FVector::ZeroVector);

    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    void SetPreviewStrike(bool bActive, float InStrikeTime, float InDuration, float InContactTime, const FVector& InTargetWorld, int32 InStrikeVariant = 0);

    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    float GetLastStepMaxParticleJumpCm() const { return LastStepMaxParticleJumpCm; }

    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    float GetSimulatedTotalLengthCm() const;

    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    float GetGroundedParticleRatio() const;

    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Whip")
    FVector GetTipWorldLocation() const;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Whip")
    TObjectPtr<UMaterialInterface> LeatherMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Whip")
    TObjectPtr<UMaterialInterface> BrassMaterial;

    static constexpr int32 NumParticles = 64;   // P[0]=Pommel(-13cm), P[1]=BolsterExit(+15cm), P[2..63]=62 thong pts
    static constexpr float PommelOffsetZ = -13.0f;
    static constexpr float BolsterOffsetZ = 15.0f;
    static constexpr float HandleRigidLengthCm = BolsterOffsetZ - PommelOffsetZ; // 28.0 cm
    static constexpr float ThongSegLengthCm = 12.0f; // 62 * 12.0 = 744.0 cm (+15cm bolster = 759 cm ~= 760 cm reach!)
    static constexpr int32 RadialSegs = 12;
    static constexpr int32 HandleProfileCount = 15;
    static constexpr int32 ThongRings = 144;

private:
    void EnsureTopologyBuilt();
    bool ResolveHandleWorldTransform(FTransform& OutHandleWorld) const;
    float QueryNearestCameraDistSq() const;
    void RefreshGroundHeights(bool bForceAll);
    void StepSimulation(float DeltaTime, const FTransform& HandleWorld, int32 NumSubsteps = 6);
    void UpdateDynamicMeshGeometry();
    float EvaluateThongRadius(float U) const;

    TWeakObjectPtr<USkeletalMeshComponent> OwnerMesh;
    FName HandSocketName = TEXT("RightHand");
    FTransform HandleLocalOnHand = FTransform::Identity;

    // XPBD particle buffers
    FVector P[NumParticles];
    FVector PrevP[NumParticles];
    float InvMass[NumParticles];
    float ParticleRadius[NumParticles];
    float GroundZ[NumParticles];

    // Live simulation / gameplay state
    bool bTopologyBuilt = false;
    bool bParticlesInitialized = false;
    bool bDropped = false;
    bool bPreviewOverride = false;
    float DropRestSeconds = 0.f;
    float IdleRestSeconds = 0.f;
    float GroundTraceTimer = 0.f;
    float CameraDistTimer = 0.f;
    float CachedCameraDistSq = 0.f;
    float LodAccumDt = 0.f;

    float FallbackFloorZ = 0.f;
    FVector BodyCenter = FVector::ZeroVector;
    float BodyHalfHeight = 118.f;
    float BodyRadius = 46.f;

    bool bStrikeActive = false;
    uint8 StrikeVariant = 0; // 0 = Overhead vertical slash (Whip), 1 = Sidearm horizontal sweep (Whip_B)
    float StrikeTime = 0.f;
    float StrikeDuration = 1.05f;
    float StrikeContactTime = 0.45f;
    FVector StrikeTargetWorld = FVector::ZeroVector;
    FVector StrikeStartOffset[NumParticles]; // Captured P[I] - P[1] at exact attack start for 100% seamless peel-off!
    bool bHasStrikeStartCapture = false;
    float LastStepMaxParticleJumpCm = 0.f;

    FVector LastHandleX = FVector::ForwardVector;
    FVector LastHandlePos = FVector::ZeroVector;

    // Topology vertex offsets inside FDynamicMesh3
    int32 HandleRingStartVert = 0;
    int32 PommelCapVert = 0;
    int32 ThongRingStartVert = 0;
    int32 TipCapVert = 0;
};
