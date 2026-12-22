#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FPSCombatHealthComponent.generated.h"

UCLASS(ClassGroup=(Combat), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSCombatHealthComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSCombatHealthComponent();
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category="Combat") float MaxHealth = 100.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_Health, Category="Combat") float Health = 100.f;
    UFUNCTION(BlueprintPure, Category="Combat") bool IsDead() const { return Health <= 0.f; }
    float GetDeathStartedAt() const { return DeathStartedAt; }
    bool DeathFromCrouch() const { return bDeathFromCrouch; }
    UFUNCTION(BlueprintPure, Category="Combat") bool IsInvulnerable() const;
    /** Server-authoritative time-bounded dialogue/cutscene invulnerability (clears active poison/DOT and auto-expires as safety net). */
    void SetDialogueInvulnerable(float SafetyTimeoutSeconds = 45.f);
    void ClearDialogueInvulnerable();
    UFUNCTION(BlueprintPure, Category="Combat") bool IsDialogueInvulnerable() const;
    float DamageAfterArmor(float Damage,const UDamageType* Type,AActor* Attacker=nullptr) const;
    void ApplySurvivalDamage(float Amount);
    /** Armor/shield/moonshadow-bypassing true damage (e.g. dungeon event traps); returns accepted damage dealt. */
    float ApplyTrueDamage(float Amount, AActor* Source = nullptr);
    /** Instant lethal environmental abyss fall (e.g. M4 chasm bridge): bypasses invuln/aegis/Peach-revive so player never revives trapped in a pit. */
    void KillFromAbyssFall(AActor* Source = nullptr);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    /**
     * 滞延回放位姿查询：服务端按 25Hz 录制本目标的胶囊中轴（中心+头顶）环形历史，
     * 命中校验按客户端上报的服务端时钟时间戳取目标"当时"的位姿做几何复算。
     * 历史不足/过旧时取最近边界帧；无记录返回 false。
     */
    bool GetLagPose(double ServerTime, FVector& OutCenter, FVector& OutTop) const;
    /** Diagnostic counter: number of unified fallback knockbacks actually applied (0 when skipped for attacks that already have knockback/knockdown). */
    uint32 GetUnifiedFallbackKnockbackCount() const { return UnifiedFallbackKnockbackCount; }
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
private:
    friend class AFPSGAMECharacter;
    // Stack-scoped by TakeDamage; nested damage callbacks keep their own receipt.
    float* AcceptedDamageReceipt=nullptr;
    UPROPERTY(Replicated) float DeathStartedAt=-1.f;
    UPROPERTY(Replicated) bool bDeathFromCrouch=false;
    UPROPERTY(Replicated) double DialogueInvulnUntil=-1.0;
    bool bDeathApplied=false;
    void ApplyPlayerDeath();
    UFUNCTION() void OnRep_Health();
    UFUNCTION() void OnDamage(AActor* Actor, float Damage, const UDamageType* Type, AController* Instigator, AActor* Causer);
    UFUNCTION(Client,Reliable) void ClientApplyM10HowlCripple(double ServerExpiresAt);
    UFUNCTION(Client,Reliable) void ClientApplyM27HitStatus(AActor* Source, bool bPounce, bool bBleeding, double ServerHitAt);
    UFUNCTION(Client,Unreliable) void ClientDamageFeedback(float RemainingHealth);
    UFUNCTION(Client,Unreliable) void ClientApplyUnifiedKnockback(FVector_NetQuantizeNormal PushDirection, float DistanceCm, float DurationSeconds);
    UFUNCTION(Client,Reliable) void ClientAbyssDeathFeedback();
    UFUNCTION(Client,Reliable) void ClientPeachRevive();
    void Respawn();
    void RecordLagPose();
    void QueueUnifiedFallbackKnockback(AActor* Attacker, float AcceptedDamage, const UDamageType* Type);
    void FlushPendingUnifiedKnockback();
    void StartUnifiedKnockbackLocal(const FVector& Direction, float DistanceCm, float DurationSeconds);
    void TickUnifiedKnockback(float DeltaTime);
    struct FFPSLagPose { double Time; FVector Center; FVector Top; };
    /** 队首最旧；24 帧 × 40ms ≈ 0.96s，覆盖常规 RTT + 客户端插值延迟。 */
    TArray<FFPSLagPose> LagPoses;
    static constexpr int32 MaxLagPoseEntries = 24;
    static constexpr float LagPoseInterval = 0.04f;
    bool bRecordLagPoses = false;
    float LagPoseAccum = 0.f;
    struct FPendingUnifiedKnockback
    {
        bool bPending = false;
        FVector Direction = FVector::ZeroVector;
        float DistanceCm = 0.f;
        uint32 PrePushSerial = 0;
        FVector PreVelocity = FVector::ZeroVector;
        bool bPreFalling = false;
    };
    FPendingUnifiedKnockback PendingUnifiedPush;
    bool bUnifiedFlushScheduled = false;
    double LastUnifiedKnockbackAt = -10.0;
    FVector UnifiedPushDir = FVector::ZeroVector;
    float UnifiedPushDistance = 0.f;
    float UnifiedPushAge = 0.f;
    float UnifiedPushDuration = 0.16f;
    uint32 UnifiedFallbackKnockbackCount = 0;
    FTimerHandle RespawnTimer;
};
