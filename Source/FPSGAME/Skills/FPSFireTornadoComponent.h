#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FireTornadoTypes.h"
#include "FPSLeftHandNotice.h"
#include "FPSFireTornadoComponent.generated.h"

class AFPSFireTornado;
class UColdSteelStatusModel;
class UFPSFireballComponent;
class UNiagaraComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;

/** Player ability component for II mid-tier fire attack ("火龙卷"): staff-required detached hover + corridor preview. */
UCLASS(ClassGroup=(Skills), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSFireTornadoComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSFireTornadoComponent();
    UFUNCTION(BlueprintCallable, Category="Skills") void Trigger();
    void CancelPending();
    void InterruptPending(bool bCancelVortex);
    void SuspendPreview();
    void SetAimPreview(bool bActive);
    void ReleaseAimPreview();
    bool IsAimPreviewActive() const { return bAimPreview; }
    bool IsPrepared() const { return bCommitted && bGathered && !bReleaseRequested; }
    bool HasPreparedCast() const { return bCommitted; }
    bool HasQueuedAction() const { return bQueued || bReleaseRequested; }
    bool HasUnreleasedCast() const { return bCommitted || bNetAwaitingCancel; }
    FString StatusText() const;
    float CooldownFraction() const;
    bool IsHandOccupiedNotice() const;
    float HandNoticeAlpha() const;
    float HandNoticeRise() const;
    // ── 联机 ──
    bool NetCommitTornado(APawn* Caster, const struct FColdSteelNetCastRequest& Req, UColdSteelStatusModel* Shadow, const FFireTornadoCast& Spell);
    void NetCastAccepted(uint8 Phase);
    void NetCastRejected(uint8 Phase, uint8 Code);
    void NetCastCancelled(uint8 Phase);
    void FinishTornadoesForRemoval();
protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Assets;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> GatherFX;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> AimPlane;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> AimMID;
    TArray<TWeakObjectPtr<AFPSFireTornado>> ActiveTornadoes;

    FFireTornadoCast CastSnapshot;
    FVector LockedOrigin = FVector::ZeroVector;
    FVector LockedForward = FVector::ForwardVector;
    float PreviewLength = 0.f;
    FFPSLeftHandNotice HandNotice;
    FString Message;
    FString PreviewFailure;
    double MessageUntil = 0.0;
    double NetWaitSince = 0.0;
    float PaidMana = 0.f;
    float PreparedAge = 0.f;
    float PreviewAge = 0.f;
    bool bQueued = false;
    bool bCommitted = false;
    bool bGathered = false;
    bool bReleaseRequested = false;
    bool bAimPreview = false;
    bool bPreviewValid = false;
    bool bPreviewBlocked = false;
    bool bStaffGather = false;
    bool bAssetsReady = false;
    bool bNetPaid = false;
    bool bNetPrepared = false;
    bool bNetAwaitingRelease = false;
    bool bNetAwaitingCancel = false;

    UColdSteelStatusModel* Model() const;
    UFPSFireballComponent* Hands() const;
    bool InputAvailable(bool bContinuing = false) const;
    bool Allowed(const FFireTornadoCast& Spell, FString& Failure) const;
    void ServiceQueue();
    void Gathered();
    void ReleaseAtContact();
    void CompleteRelease();
    void UpdateGatherVortex();
    void RefreshPreview();
    void ClearTornadoes();
    void Feedback(const FString& Text);
    FVector GatherOrigin() const;
};
