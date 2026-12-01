#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ThunderJudgmentTypes.h"
#include "FPSLeftHandNotice.h"
#include "FPSThunderJudgmentComponent.generated.h"

class APawn;
class AThunderHammerThrown;
class AFPSThunderJudgmentZone;
class UColdSteelStatusModel;
class UFPSFireballComponent;
class UDecalComponent;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
struct FStreamableHandle;

UCLASS(ClassGroup=(Skills),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSThunderJudgmentComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSThunderJudgmentComponent();
    UFUNCTION(BlueprintCallable,Category="Skills") void Trigger();
    void CancelPending();
    void InterruptPending(bool bCancelPrepared);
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
    /** Locate a grounded GuanLei Thunder Hammer owned by Caster within SnapRadius of Point. */
    static AThunderHammerThrown* FindGroundedAnchorHammer(APawn* Caster,const FVector& Point,float SnapRadius,FVector* OutFloorPoint=nullptr,FVector* OutFloorNormal=nullptr);
    // ── Multiplayer ──
    bool NetCommitZone(APawn* Caster,const struct FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FThunderJudgmentCast& Spell);
    void NetCastRejected(uint8 Phase,uint8 Code);
    void NetCastAccepted(uint8 Phase);
    void NetCastCancelled(uint8 Phase);
    void FinishZonesForRemoval();
protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Assets;
    TSharedPtr<FStreamableHandle> AssetLoad;
    TArray<TWeakObjectPtr<AFPSThunderJudgmentZone>> Zones;
    FThunderJudgmentCast CastSnapshot;
    FVector LockedPoint=FVector::ZeroVector;
    FVector LockedNormal=FVector::UpVector;
    FVector LockedAxis=FVector::RightVector;
    TWeakObjectPtr<AThunderHammerThrown> PreviewAnchorHammer;
    FFPSLeftHandNotice HandNotice;
    FString Message;
    FString PreviewFailure;
    double MessageUntil=0.;
    bool bQueued=false,bCommitted=false,bGathered=false,bReleaseRequested=false;
    bool bAimPreview=false,bPreviewValid=false,bPreviewSnappedToHammer=false;
    bool bHammerCast=false,bAssetsReady=false;
    bool bNetPaid=false,bNetPrepared=false,bNetAwaitingRelease=false,bNetAwaitingCancel=false;
    float PaidMana=0.f,PreparedAge=0.f;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> GatherFX;
    UPROPERTY(Transient) TObjectPtr<UDecalComponent> AimDecal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> AimMID;

    UColdSteelStatusModel* Model() const;
    UFPSFireballComponent* Hands() const;
    bool HasCastWeapon(const UColdSteelStatusModel* M) const;
    bool InputAvailable(bool bContinuing=false) const;
    bool Allowed(const FThunderJudgmentCast& Spell,FString& Failure) const;
    bool SelectGround(const FThunderJudgmentCast& Spell,FString& Failure,AThunderHammerThrown** OutAnchor=nullptr);
    bool ValidateGround(APawn* Caster,const FThunderJudgmentCast& Spell,FVector& Point,FVector& Normal,FVector& Axis,FString& Failure,AThunderHammerThrown** OutAnchor=nullptr) const;
    void ServiceQueue();
    void Gathered();
    void ReleaseAtContact();
    void CompleteRelease();
    void UpdateGatherFX();
    void RefreshPreview();
    FVector GatherOrigin() const;
    void Feedback(const FString& Text);
    void ClearZones();
    void ApplyReleaseCastBuffs(APawn* Caster,const FThunderJudgmentCast& Spell);
};
