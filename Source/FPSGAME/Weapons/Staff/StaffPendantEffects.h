#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/StreamableManager.h"
#include "StaffPendantEffects.generated.h"

class APawn;
class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UPointLightComponent;
class UAudioComponent;
struct FColdSteelItem;

/** 魔法系别分类：用于法杖尾坠的「全系保底 + 同系深化」精准判定。 */
enum class EStaffSpellElement : uint8
{
    Generic = 0,
    Ice,
    Electric,
    Light,
    Fire
};

/** 爆鸣雷铃范围雷爆表现（服务端生成并复制至全端，Dedicated Server 零视觉/音频分配）。 */
UCLASS(NotBlueprintable, Transient)
class FPSGAME_API AFPSStaffThunderBurstFX : public AActor
{
    GENERATED_BODY()
public:
    AFPSStaffThunderBurstFX();
    void Setup(const FVector& InCenter, float InRadius, bool bInElectric);
    virtual void BeginPlay() override;
    virtual void Tick(float Delta) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
private:
    UPROPERTY(Replicated) FVector_NetQuantize NetCenter = FVector::ZeroVector;
    UPROPERTY(Replicated) float NetRadius = 300.f;
    UPROPERTY(Replicated) double NetSpawnServerTime = 0.;
    UPROPERTY(Replicated) bool bNetElectric = false;
    UPROPERTY(Replicated) bool bNetSetup = false;

    UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;
    UPROPERTY() TArray<TObjectPtr<UObject>> KeptAssets;
    TSharedPtr<FStreamableHandle> AssetLoad;
    bool bAssetsRequested = false;
    bool bAssetsReady = false;
    bool bPresented = false;
    float Age = 0.f;
    float BaseLightIntensity = 0.f;
    void TryPresent();
};

/** 烈焰吊坠炽焰地面（服务端 0.5 s 权威伤害跳动 + 全端复用 NS_MeteorGroundFireR8 写实表现）。 */
UCLASS(NotBlueprintable, Transient)
class FPSGAME_API AFPSStaffFlameGround : public AActor
{
    GENERATED_BODY()
public:
    AFPSStaffFlameGround();
    void SetupServer(APawn* InCaster, const FVector& InOrigin, const FVector& InNormal,
        float InRadius, float InDuration, float InTickInterval, float InTickDamage,
        float InMagicPenetration, float InMagicDamageBonus, bool bInFireEmpowered);
    static void EnforceActiveCap(APawn* Caster, int32 MaxActive);
    virtual void BeginPlay() override;
    virtual void Tick(float Delta) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
private:
    UPROPERTY(Replicated) FVector_NetQuantize NetOrigin = FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal NetNormal = FVector::UpVector;
    UPROPERTY(Replicated) float NetRadius = 220.f;
    UPROPERTY(Replicated) float NetDuration = 5.f;
    UPROPERTY(Replicated) double NetSpawnServerTime = 0.;
    UPROPERTY(Replicated) bool bNetFireEmpowered = false;
    UPROPERTY(Replicated) bool bNetSetup = false;

    // Server-only authoritative combat snapshot (never replicated).
    TWeakObjectPtr<APawn> CasterPawn;
    float TickDamage = 1.f;
    float TickInterval = .5f;
    float MagicPenetration = 0.f;
    float MagicDamageBonus = 0.f;
    float TickAccum = 0.f;
    float Age = 0.f;

    // Client / Listen-Server presentation (zero allocation on Dedicated Server).
    UPROPERTY() TObjectPtr<UNiagaraComponent> GroundFlames;
    UPROPERTY() TObjectPtr<UPointLightComponent> EmberLight;
    UPROPERTY() TObjectPtr<UAudioComponent> BurnAudio;
    UPROPERTY() TArray<TObjectPtr<UObject>> KeptAssets;
    TSharedPtr<FStreamableHandle> AssetLoad;
    bool bAssetsRequested = false;
    bool bAssetsReady = false;
    bool bPresented = false;
    float WindAccum = 1.f;
    float BaseLightIntensity = 0.f;

    void TryPresent();
    void UpdatePresentation(float Delta);
    void TickAuthorityDamage(float Delta);
};

namespace ColdSteelStaffPendant
{
    /** 全系法术命中后的尾坠触发入口（冰魄/爆鸣雷铃/烈焰吊坠），内置防递归守卫。 */
    FPSGAME_API void OnSpellHit(AActor* Caster, AActor* Target, float Applied,
        const UMonsterCombatComponent& Combat, bool bCritical, EStaffSpellElement Element);

    /** 全系法术真实释放后的尾坠触发入口（净厄藤坠：自动自净、施法回体、光系净化回血）。 */
    FPSGAME_API void OnSpellReleased(UColdSteelStatusModel* Model, AFPSGAMECharacter* Pawn,
        const FColdSteelItem& Staff, FName SkillId);

    /** 光系治疗友方后的尾坠触发入口（净厄藤坠：友方单驱，单目标 8 s 冷却）。 */
    FPSGAME_API void OnAllyHealed(AActor* Caster, AActor* Target);
}
