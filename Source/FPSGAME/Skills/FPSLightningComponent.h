#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "LightningTypes.h"
#include "FPSLeftHandNotice.h"
#include "FPSLightningComponent.generated.h"
class UColdSteelStatusModel;
class UFPSFireballComponent;
class UNiagaraSystem;
class USoundBase;
class AFPSLightningArc;

UCLASS(ClassGroup=(Skills),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSLightningComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSLightningComponent();
    UFUNCTION(BlueprintCallable,Category="Skills") void Trigger();
    void Cancel();
    void InterruptPending();
    bool HasQueuedAction() const{return bQueued;}
    bool HasUnreleasedCast() const{return bCommitted;}
    FString StatusText() const;
    float CooldownFraction() const;
    bool IsHandOccupiedNotice() const;
    float HandNoticeAlpha() const;
    float HandNoticeRise() const;
    // ── 联机 ──
    bool NetRelease(APawn* Caster,const struct FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FLightningCast& Spell);
    void NetCastAccepted(uint8 Phase);
    void NetCastRejected(uint8 Phase,uint8 Code);
    void NetCastCancelled(uint8 Phase);
    /** Authoritative firearm legendary proc: matches caster's lightning magic params with DamageScale (0.5 crit / 1.0 kill), zero mana/cooldown cost. */
    void TriggerWeaponProcLightning(APawn* Caster,UColdSteelStatusModel* M,AActor* Victim,const FVector& Origin,const FVector& VictimLocation,float DamageScale,bool bTargetAlreadyDead);
protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ArcSystem;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> CastSounds;
    TArray<TWeakObjectPtr<AFPSLightningArc>> Arcs;
    TWeakObjectPtr<AActor> LockedTarget;
    FLightningCast CastSnapshot;
    FFPSLeftHandNotice HandNotice;
    bool bQueued=false,bCommitted=false;
    /** 联机客人：扣账后等待服务端结算的窗口。 */
    bool bNetPaid=false;
    bool bNetResultPending=false;
    float NetPaidMana=0.f;
    FString Message;
    double MessageUntil=0;
    struct FPendingSkyThunder
    {
        TWeakObjectPtr<APawn> Caster;
        TWeakObjectPtr<UColdSteelStatusModel> Model;
        TWeakObjectPtr<AActor> Target;
        FLightningCast Spell;
        int32 RemainingHops=0;
        int32 RefluxUsed=0;
        int32 OverloadsUsed=0;
        float DelayRemaining=0.f;
    };
    TArray<FPendingSkyThunder> PendingSkyThunders;
    UColdSteelStatusModel* Model() const;
    UFPSFireballComponent* Hands() const;
    bool IsTarget(AActor* Target) const;
    bool VisibleFrom(AActor* Origin,AActor* Target,const FVector& Start) const;
    AActor* SelectTarget(const FLightningCast& Spell,FString& Failure) const;
    void ServiceQueue();
    void ReleaseAtContact();
    /** 链式结算主体：本地释放与服务端权威释放共用——Model/起点可换。 */
    void RunChain(APawn* Player,UColdSteelStatusModel* M,AActor* First,const FVector& Start,const FLightningCast& Spell,FLightningRewards& Rewards);
    void SpawnArc(const FVector& Start,const FVector& End,const FLightningCast& Spell,float Width=1.f,bool bOverload=false,bool bContactLight=true,float Brightness=50.f);
    void Overload(AActor* Origin,const FLightningCast& Spell,FLightningRewards& Rewards,UColdSteelStatusModel* M,int32& OverloadCount,int32& RefluxUsed);
    void TickSkyThunders(float Delta);
    void ExecuteSkyThunder(const FPendingSkyThunder& Pending);
    void Feedback(const FString& Text);
    void RejectHeldHand();
};
