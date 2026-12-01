#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "HolyLightTypes.h"
#include "FPSLeftHandNotice.h"
#include "FPSHolyLightComponent.generated.h"
class UColdSteelStatusModel;
class UFPSFireballComponent;
class UNiagaraSystem;
class USoundBase;
class AFPSHolyLightEffect;

UCLASS(ClassGroup=(Skills),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSHolyLightComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSHolyLightComponent();
    UFUNCTION(BlueprintCallable,Category="Skills") void Trigger(bool bSelf=false);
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
    bool NetRelease(APawn* Caster,const struct FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FHolyLightCast& Spell);
    /** 光盾圣耀（martyrAegisCore）护盾破灭或自然到期时在受盾者脚下引爆 4.5 m 圣爆。 */
    static void DetonateAegisNova(APawn* Caster,AActor* ShieldedOwner,float RadiusCM,float BaseDamage,
        float ZombieMul,float StunSeconds,float KnockbackCM,float Toughness,
        float MagicPen,float CritChance,float CritDamage,float MagicDamageBonus);
    void NetCastAccepted(uint8 Phase);
    void NetCastRejected(uint8 Phase,uint8 Code);
    void NetCastCancelled(uint8 Phase);
protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> MoteSystem;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> CastSounds;
    TArray<TWeakObjectPtr<AFPSHolyLightEffect>> Effects;
    TWeakObjectPtr<AActor> LockedTarget;
    FHolyLightCast CastSnapshot;
    FFPSLeftHandNotice HandNotice;
    bool bQueued=false,bCommitted=false,bQueuedSelf=false;
    /** 联机客人：扣账后等待服务端结算回执的窗口。 */
    bool bNetPaid=false;
    bool bNetResultPending=false;
    float NetPaidMana=0.f;
    FString Message;
    double MessageUntil=0;
    UColdSteelStatusModel* Model() const;
    UFPSFireballComponent* Hands() const;
    bool IsTarget(AActor* Target) const;
    bool VisibleFrom(AActor* Origin,AActor* Target,const FVector& Start) const;
    AActor* SelectTarget(const FHolyLightCast& Spell,FString& Failure) const;
    void ServiceQueue();
    void ReleaseAtContact();

    void Feedback(const FString& Text);
    void RejectHeldHand();
};
