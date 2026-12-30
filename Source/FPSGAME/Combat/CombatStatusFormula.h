#pragma once
#include "CoreMinimal.h"
#include "CombatChill.h"
#include "Components/ActorComponent.h"
#include "GameFramework/DamageType.h"
#include "CombatStatusFormula.generated.h"

UCLASS()
class FPSGAME_API UCombatDirectDamage : public UDamageType { GENERATED_BODY() };

/** Status-driven magic damage (mine gas, revive-agnostic DoTs); consumes the magic-defense chain. */
UCLASS()
class FPSGAME_API UStatusMagicDamage : public UDamageType { GENERATED_BODY() };

/** Burn status / ground fire DoT magic damage; uses mdef and Fire vulnerability, but cannot be guarded or treated as ranged. */
UCLASS()
class FPSGAME_API UBurnStatusMagicDamage : public UStatusMagicDamage { GENERATED_BODY() };

/** Burn status / ground fire DoT magic damage; uses mdef and Fire vulnerability, but cannot be guarded or treated as ranged. */
UCLASS()
class FPSGAME_API UBurnStatusMagicDamage : public UStatusMagicDamage { GENERATED_BODY() };

class UZhenmoRuneComponent;
class UPrimitiveComponent;
class APawn;
/** Target-owned temporary reductions; seconds in UE, milliseconds in gamedev. */
UCLASS(ClassGroup=(Combat),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UCombatStatusFormula : public UActorComponent
{
    GENERATED_BODY()
public:
    UCombatStatusFormula();
    void AddExhaustion();
    float ExhaustionRemaining() const { return ExhaustionTime; }
    static constexpr float ExhaustionDuration=5.f;
    static constexpr float ExhaustionMovementMultiplier=.5f;
    UFUNCTION(BlueprintCallable) static UCombatStatusFormula* GetOrAdd(AActor* Target);
    /** Resolve an attack actor back to its owning combatant (projectiles/hazards included). */
    static const UCombatStatusFormula* ForDamageSource(const AActor* Source);
    /** Authoritative player debuff duration multiplier (e.g. 0.75 for Knight Plate -25% debuff duration). */
    static float DebuffDurationMultiplier(const AActor* Target);
    /** 虚弱：每层输出-10%，上限5层；叠加刷新8秒，到期整组清除。 */
    UFUNCTION(BlueprintCallable) void AddWeakness(int32 Stacks=1);
    /** 带封顶虚弱（冰魄吊坠等）：仅在未超过 MaxCap 时叠加并刷新时长，绝不削减已有更高层数。 */
    void AddCappedWeakness(int32 Stacks,int32 MaxCap);
    int32 WeaknessCount() const;
    float WeaknessRemaining() const;
    float WeaknessDamageMultiplier() const{return 1.f-.1f*WeaknessCount();}
    static constexpr float WeaknessDuration=8.f;
    static constexpr int32 WeaknessMaxStacks=5;
    /** 暴击易伤：每层被暴击率+5%，上限5层；叠加刷新8秒，到期整组清除。 */
    UFUNCTION(BlueprintCallable) void AddCriticalVulnerability(int32 Stacks=1);
    int32 CriticalVulnerabilityCount() const;
    float CriticalVulnerabilityRemaining() const;
    float CriticalVulnerabilityBonusPercent() const{return 5.f*CriticalVulnerabilityCount();}
    static constexpr float CriticalVulnerabilityDuration=8.f;
    static constexpr int32 CriticalVulnerabilityMaxStacks=5;
    UFUNCTION(BlueprintCallable) void AddCorrosion(int32 Stacks=1,float Seconds=5,float ReductionPerStack=.05f);
    void AddArmorCorrosion(int32 Contacts);
    int32 ArmorCorrosionCount() const;
    float ArmorCorrosionRemaining() const;
    static constexpr float ArmorCorrosionDuration=8.f;
    static constexpr int32 ArmorCorrosionMaxStacks=12;
    /** 焦熔蚀甲（QBZ-191 螺旋过热 50+ 命中）：每层物理防御 -3%，上限 10 层（-30%），持续 5 s 刷新。 */
    void AddScorchArmorShred(int32 Stacks=1,float Seconds=5.f);
    int32 ScorchArmorShredCount() const;
    float ScorchArmorShredRemaining() const;
    static constexpr float ScorchArmorShredDuration=5.f;
    static constexpr int32 ScorchArmorShredMaxStacks=10;
    UFUNCTION(BlueprintCallable) void AddMagicResistanceShred(float Ratio,float Seconds);
    UFUNCTION(BlueprintCallable) void AddHolyWard(float Multiplier,float Seconds);
    /** 光盾圣耀（圣光核心）：溢疗护盾吸收承伤，破盾或到期时引爆 4.5 m 圣爆。 */
    void AddHolyAegis(APawn* Caster,float AddAmount,float MaxAmount,float Seconds,
        float NovaRadiusCM,float NovaDamage,float NovaZombieMul,float NovaStunSeconds,float NovaKnockbackCM,
        float NovaToughness,float NovaMagicPen,float NovaCritChance,float NovaCritDamage,float NovaMagicDamageBonus);
    float HolyAegisRemaining() const;
    float HolyAegisShieldAmount() const { return HolyAegisRemaining()>0.f?HolyAegisAmount:0.f; }
    float AbsorbHolyAegis(float IncomingDamage);
    UFUNCTION(BlueprintCallable) void AddMagicVulnerability(int32 Stacks=1);
    /** Uncapped Magic Vulnerability (e.g. Boss BlueCrystalKnight's Severed Left Hand): +Stacks, refreshes 5s timer, unlimited stacking. */
    UFUNCTION(BlueprintCallable) void AddMagicVulnerabilityUncapped(int32 Stacks=1, float Seconds=5.f);
    void AddRuneMagicVulnerability(float Ratio,float Seconds);
    void AddZhenmoSource(UZhenmoRuneComponent* Source);
    void RemoveZhenmoSource(UZhenmoRuneComponent* Source);
    float ZhenmoDamageMultiplier() const;
    float ZhenmoMovementMultiplier() const;
    /** 虎啸：三类韧性抵抗归零，受到的韧性伤害提高；重复命中刷新，不叠加。 */
    void AddTigerRoar(float ToughnessBonus,float Seconds);
    float TigerRoarRemaining() const;
    float TigerRoarToughnessMultiplier() const{return TigerRoarRemaining()>0.f?1.f+TigerRoarBonus:1.f;}
    /** 物理易伤：目标物理承伤提高，重复命中只刷新时长。 */
    void AddPhysicalVulnerability(float Bonus,float Seconds);
    float PhysicalVulnerabilityRemaining() const;
    float PhysicalVulnerabilityMultiplier() const;
    /** 火焰易伤（陨星·碎甲震荡）：目标火焰魔法与灼烧承伤提高，重复命中刷新时长并取较高比例。 */
    void AddFireVulnerability(float Bonus,float Seconds);
    float FireVulnerabilityRemaining() const;
    float FireVulnerabilityMultiplier() const;
    /** 冰堡庇护（冰墙·冰堡回息）：贴近己方冰墙时减免承伤，重复刷新时长并取较高比例。 */
    void AddIceWallCover(float Reduction,float Seconds);
    float IceWallCoverRemaining() const;
    float IceWallCoverDamageMultiplier() const;
    /** 霜甲庇护（绝对零度·霜甲反哺）：未穿坚冰铠甲时释放绝对零度获瞬时极寒护盾减伤，刷新时长并取较高比例。 */
    void AddFrostBastion(float Reduction,float Seconds);
    float FrostBastionRemaining() const;
    float FrostBastionDamageMultiplier() const;
    /** 瞬凝雷护（天罚神雷·瞬凝雷护）：落锁施放获瞬时雷盾减伤，刷新时长并取较高比例。 */
    void AddThunderJudgmentWard(float Reduction,float Seconds);
    float ThunderJudgmentWardRemaining() const;
    float ThunderJudgmentWardDamageMultiplier() const;
    /** 铁壁余势（盾牌冲撞·铁壁余势）：冲撞收招后获护体钢壁减伤与轻度抗打断。 */
    void AddShieldChargeWard(float Reduction,float Seconds);
    float ShieldChargeWardRemaining() const;
    float ShieldChargeWardDamageMultiplier() const;
    bool HasShieldChargePoise() const { return ShieldChargeWardRemaining()>0.f; }
    /** 破阵乘胜（盾牌冲撞·战阵连击）：撞敌后 4s 内攻速提升，下一次盾牌猛击免体增伤破韧，或强化下一次单手近战重击。 */
    void AddShieldChargeMomentum(float Seconds,float DamageBonus,float ToughnessBonus,float AttackSpeedBonus);
    float ShieldChargeMomentumRemaining() const;
    bool HasShieldChargeMomentum() const { return ShieldChargeMomentumRemaining()>0.f; }
    float ShieldChargeMomentumDamageBonus() const { return HasShieldChargeMomentum()?ShieldChargeMomentumDamage:0.f; }
    float ShieldChargeMomentumToughnessBonus() const { return HasShieldChargeMomentum()?ShieldChargeMomentumToughness:0.f; }
    float ShieldChargeMomentumAttackSpeed() const { return HasShieldChargeMomentum()?1.f+ShieldChargeMomentumAttackSpeedBonus:1.f; }
    bool ConsumeShieldChargeMomentum(uint32 AttackSerial=0,float* OutDamageBonus=nullptr,float* OutToughnessBonus=nullptr);
    /** 磐石钢护（盾牌猛击·磐石护盾）：吸收承伤的临时钢盾。 */
    void AddShieldSlamAegis(float AddAmount,float MaxCapAmount,float Seconds);
    float ShieldSlamAegisRemaining() const;
    float ShieldSlamAegisAmount() const { return ShieldSlamAegisRemaining()>0.f?ShieldSlamAegisShield:0.f; }
    float AbsorbShieldSlamAegis(float IncomingDamage);
    /** 格挡反扫（盾牌猛击·招架瞬扫）：完美招架后 4s 下一次盾牌猛击免体增伤破韧。 */
    void AddShieldSlamParryCounter(float Seconds,float DamageBonus,float ToughnessBonus);
    float ShieldSlamParryCounterRemaining() const;
    bool HasShieldSlamParryCounter() const { return ShieldSlamParryCounterRemaining()>0.f; }
    float ShieldSlamParryCounterDamageBonus() const { return HasShieldSlamParryCounter()?ShieldSlamParryCounterDamage:0.f; }
    float ShieldSlamParryCounterToughnessBonus() const { return HasShieldSlamParryCounter()?ShieldSlamParryCounterToughness:0.f; }
    bool ConsumeShieldSlamParryCounter();
    /** 横扫疾行（盾牌猛击·横扫回涌）：命中 >=3 敌后 4s 移速提升。 */
    void AddShieldSlamSwiftStride(float Seconds,float MoveSpeedBonus);
    float ShieldSlamSwiftStrideRemaining() const;
    float ShieldSlamSwiftStrideMultiplier() const { return ShieldSlamSwiftStrideRemaining()>0.f?1.f+ShieldSlamSwiftSpeedBonus:1.f; }
    /** 铁壁反杀（盾牌猛击·核心 B）：5s 持盾格挡省体 -40%、招架窗口 +25%、完美招架自动反击波。 */
    void AddShieldSlamBastion(float Seconds,float GuardStaminaReduction,float ParryWindowBonus);
    float ShieldSlamBastionRemaining() const;
    bool HasShieldSlamBastion() const { return ShieldSlamBastionRemaining()>0.f; }
    float ShieldSlamBastionStaminaMultiplier() const { return HasShieldSlamBastion()?FMath::Clamp(1.f-ShieldSlamBastionGuardStamReduction,.2f,1.f):1.f; }
    float ShieldSlamBastionParryMultiplier() const { return HasShieldSlamBastion()?1.f+ShieldSlamBastionParryBonus:1.f; }
    /** 飞盾铁护（复仇飞盾·归盾铁护）：飞盾脱手飞行期间全向减伤，归手或取消时立刻清除。 */
    void AddShieldThrowFlightWard(float Reduction,float Seconds);
    void ClearShieldThrowFlightWard();
    float ShieldThrowFlightWardRemaining() const;
    float ShieldThrowFlightDamageMultiplier() const;
    /** 飞盾协战（复仇飞盾·单手协战）：飞盾飞行中及接盾后 3.5s 内右手武器攻速/射速/施速与攻击伤害提升。 */
    void AddShieldThrowSynergy(float Seconds,float ActionSpeedBonus,float DamageBonus);
    float ShieldThrowSynergyRemaining() const;
    float ShieldThrowSynergyActionSpeed() const { return ShieldThrowSynergyRemaining()>0.f?1.f+ShieldThrowSynergySpeedBonus:1.f; }
    float ShieldThrowSynergyDamageMultiplier() const { return ShieldThrowSynergyRemaining()>0.f?1.f+ShieldThrowSynergyDamageBonus:1.f; }
    /** 双旋速投（复仇飞盾·核心 B）：5s 内下一次盾牌猛击或盾牌冲撞免除体力消耗。 */
    void AddShieldThrowDuelistTempo(float Seconds);
    float ShieldThrowDuelistTempoRemaining() const;
    bool HasShieldThrowDuelistTempo() const { return ShieldThrowDuelistTempoRemaining()>0.f; }
    bool ConsumeShieldThrowDuelistTempo();
    /** 神雷共鸣（天罚神雷 × 疾雷锤座）：8s 疾雷蓄力提速、免蓝耗、落雷扩域。 */
    void AddThunderJudgmentResonance(float Seconds,float ChargeSpeedBonus=.5f,float CallRadiusCM=450.f);
    float ThunderJudgmentResonanceRemaining() const;
    bool HasThunderJudgmentResonance() const { return ThunderJudgmentResonanceRemaining()>0.f; }
    float ThunderJudgmentResonanceChargeSpeedBonus() const { return HasThunderJudgmentResonance()?ThunderJudgmentResonanceChargeSpeed:0.f; }
    float ThunderJudgmentResonanceCallRadiusCM() const { return HasThunderJudgmentResonance()?ThunderJudgmentResonanceCallRadius:0.f; }
    /** 贯雷余雷接锤：接回天劫充能锤后 3s 免重击蓄力体力消耗。 */
    void AddJudgmentFreeHeavy(float Seconds);
    bool HasJudgmentFreeHeavy() const;
    float BreakingSealRemaining() const;
    void GrantMagicInspiration();
    float MagicInspirationAttackSpeed() const{return MagicInspirationTime>0.f?1.25f:1.f;}
    void GrantRiposteGuard(float Seconds,float AttackSpeed,float Stamina);
    float RiposteAttackSpeed()const{return RiposteTime>0?RiposteSpeed:1;}
    float RiposteStaminaMultiplier()const{return RiposteTime>0?RiposteStamina:1;}
    UFUNCTION(BlueprintCallable) void AddBleeding(AActor* Source,int32 Stacks=1);
    void AddBleedingDuration(AActor* Source,int32 Stacks,float DurationSeconds);
    void AddBleedingHit(AActor* Source,int32 Stacks,const FHitResult& Hit,float DurationSeconds=10.f);
    /** One wound with its own expiry, sharing the normal bleed tick, UI and cleanse. */
    void AddIndependentBleedingHit(AActor* Source,const FHitResult& Hit,float DurationSeconds);
    void AddOilBurn(AActor* Source,float MagicAttack,int32 Stacks=1);
    int32 BurnCount() const { return Burns.Num(); }
    int32 ConsumeBurnStacks(int32 MaxConsume);
    /** Detonate hook (QBZ-191 Thermal Vortex Vent): sums remaining DoT of all active burns, clears them, and returns count. */
    int32 DetonateAllBurns(float& OutRemainingDamage);
    UFUNCTION(BlueprintCallable) void AddBurn(AActor* Source,float MagicAttack,int32 Stacks=1,float Seconds=3,float DamageMultiplier=.5f,float TickSeconds=.5f);
    UFUNCTION(BlueprintCallable) void SetStatusImmune(bool Immune);
    bool IsImmune()const{return bImmune||ImmuneTime>0;}
    /** 状态免疫（计时版）：免疫一切增减益状态；到期自动解除。旧 applyStatusImmune。 */
    UFUNCTION(BlueprintCallable) void AddStatusImmune(float Seconds);
    // Returns true once at the overload threshold. The spell owns the resulting chain.
    bool AddElectrified(int32 Stacks,float Seconds,int32 OverloadThreshold,float BonusPerStack,int32 RetainedStacks=0);
    /** Detonate hook (Thunder Judgment): returns prior stack count and clears (or keeps RetainedStacks). */
    int32 ConsumeElectrified(int32 RetainedStacks=0);
    float ElectricMultiplier()const{return ElectrifiedTime>0?1+ElectrifiedStacks*ElectrifiedBonus:1.f;}
    int32 ElectrifiedCount()const{return ElectrifiedTime>0?ElectrifiedStacks:0;}

    // ===== gamedev 状态机制迁移（旧 DamageableEntity.apply* 家族） =====
    /** 眩晕：移速/闪避/动作封锁 + 状态栏卡片；玩家额外走破防输入锁。旧 applyStun。 */
    UFUNCTION(BlueprintCallable) void AddStun(float Seconds);
    /** 束缚：移速/闪避封锁，施法与攻击不受影响。旧 applyBind。 */
    UFUNCTION(BlueprintCallable) void AddBind(float Seconds);
    /** 减速（默认 -50% 移速）。旧 'slow' 状态。 */
    UFUNCTION(BlueprintCallable) void AddSlow(float Seconds,float Percent=.5f);
    /** 致残：机制同 -50% 减速，显示借用 slow 类型（🦴 致残）。旧 applyCripple。 */
    UFUNCTION(BlueprintCallable) void AddCripple(float Seconds);
    /** 封蜡减速：只刷新时间与数值不叠层，封顶 90%。旧 applyWaxSealSlow。 */
    UFUNCTION(BlueprintCallable) void AddWaxSeal(float Seconds,float Percent=.2f);
    /** 命中动能（P4040 等）：独立乘区、只刷新；与通用加速互不干扰。旧 applyWeaponHaste。 */
    UFUNCTION(BlueprintCallable) void AddWeaponHaste(float Seconds,float Percent=.10f);
    /** 石化：定格动作 + 魔法/电系承伤 ×MagicTakenMul。旧 applyPetrify。 */
    UFUNCTION(BlueprintCallable) void AddPetrify(float Seconds,float MagicTakenMul=1.5f);
    /** 标记（铁匠铺能力）：受所有伤害 ×(1+Value)，重复取更高 value。旧 addStatusEffect('marked')。 */
    UFUNCTION(BlueprintCallable) void AddMarked(float Seconds,float Value=.15f);
    /** 激励：移速 ×SpeedMul、攻击 ×AtkMul；已存在只刷新时长。旧 applyInspire。 */
    UFUNCTION(BlueprintCallable) void AddInspire(float Seconds,float SpeedMul=1.33f,float AtkMul=1.5f);
    /** 骆驼惊吓（受击者侧来源减伤）：自身输出 ×(1-Reduction)。旧 applyCamelFright。 */
    UFUNCTION(BlueprintCallable) void AddCamelFright(float Seconds,float Reduction=.1f);
    /** 矿毒：由毒区每帧刷新，离开后按 linger（默认3s）残留；每秒 maxHp×0.5% 魔法伤害。 */
    UFUNCTION(BlueprintCallable) void AddMinePoison(float RefreshSeconds,float LingerSeconds=3.f);
    /** 无人机易伤：按来源标记，最强快照生效；玩家侧攻击享受承伤/暴击加成。旧 applyDroneVulnerability。 */
    UFUNCTION(BlueprintCallable) void AddDroneMark(FName SourceId,float DamageBonusPercent,float CritBonusPercent,float Seconds,AActor* MarkOwner=nullptr);
    UFUNCTION(BlueprintCallable) void RemoveDroneMark(FName SourceId,bool bImmediate=true);
    /** 仅当攻击者是受益阵营（玩家/友军/召唤物）时返回 >1 的加成。 */
    float DroneDamageMultiplier(const AActor* Attacker)const;
    /** 受益攻击者对被标记目标的暴击率加成（百分点）。 */
    float DroneCritBonusPercent(const AActor* Attacker)const;
    bool IsStunned()const{return StunTime>0;}
    void AddStunWithExtension(float BaseSeconds,float ExtraSeconds);
    /** 弹反等已自带打断与击退的硬控：同步写入正式 stun 状态、HUD 图标与联机复制，不重复触发 ReceiveStun。 */
    void RegisterExternalStunStatus(float Seconds);
    bool IsFrozen()const{return FrozenTime>0;}
    bool IsPetrified()const{return PetrifyTime>0;}
    bool IsMinePoisoned()const{return MineTime>0;}
    /** 眩晕/束缚/冻结/石化封锁闪避与位移（施法攻击不受此闸影响）。 */
    bool BlocksMovement()const{return FrozenTime>0||StunTime>0||BindTime>0||PetrifyTime>0;}
    /** Fixed -5% per stack for every source; duration mode remains source-owned. */
    void AddChill(int32 Stacks,float Seconds,bool bRefreshDuration=false);
    /** Direct freeze (e.g. Ice Spike Glacial Lance headshot); respects control immunity. */
    void AddFreeze(float Seconds);
    /** Elemental Arrow Freeze spec: freezes chilled target once per perTargetCooldown seconds. */
    bool TryApplyElementalArrowFreeze(float FreezeSeconds,float CooldownSeconds);
    /** Shatter hook: breaks Frozen first; otherwise consumes up to ChillCost chill stacks. */
    void ConsumeFrostForShatter(int32 ChillCost);
    int32 ChillCount() const{return ChillTime>0.f?ChillStacks:0;}
    float ChillRemaining() const{return FMath::Max(0.f,ChillTime);}
    float ChillMovementMultiplier() const{return CombatChill::MovementMultiplier(ChillCount());}
    void AddHaste(int32 Stacks,float Seconds);
    void RefreshHaste(int32 TargetStacks,float Seconds);
    /** 狂暴：命中只加层，首次获得后按固定周期减层，不刷新倒计时。 */
    void AddBerserk(float SpeedPerStack,float DecaySeconds,int32 StackLimit);
    int32 BerserkCount() const;
    float BerserkRemaining() const;
    float BerserkDuration() const{return BerserkPeriod;}
    float BerserkAttackSpeed() const{return 1.f+BerserkCount()*BerserkSpeedPerStack;}
    /** 赌注：命中增加一层并刷新整组时长；暴击结算先读取加成，再清空。 */
    void AddWager(float BonusPerStack,float Seconds,int32 StackLimit);
    void ConsumeWager();
    int32 WagerCount() const;
    float WagerRemaining() const;
    float WagerDuration() const{return WagerPeriod;}
    float WagerCriticalBonus() const{return WagerCount()*WagerBonusPerStack;}
    /** 沉着冷静：暴击加一层并刷新整组时长；到期一次性清空。 */
    void AddComposure(float StabilityPerStack,float RecoilReductionPerStack,float Seconds,int32 StackLimit);
    int32 ComposureCount() const;
    float ComposureRemaining() const;
    float ComposureDuration() const{return ComposurePeriod;}
    float ComposureStabilityBonus() const{return ComposureCount()*ComposureStabilityPerStack;}
    float ComposureRecoilMultiplier() const{return FMath::Max(0.f,1.f-ComposureCount()*ComposureRecoilReductionPerStack);}
    void AddChainSpell(int32 MaxStacks=5,float Seconds=6.f);
    void ConsumeChainSpell();
    int32 ChainSpellStacks()const{return ChainTime>0?ChainStacks:0;}
    /** 电弧步频（电流杖冠）：施法叠层并刷新时长，每层移速 +5%，上限 5 层，独立于净厄藤坠加速。 */
    void AddCrownArcStride(float SpeedPerStack,float Seconds,int32 MaxStacks);
    int32 CrownArcStrideCount() const;
    float CrownArcStrideRemaining() const;
    float CrownArcStrideMovementMultiplier() const;
    /** 玉叶护心（花环杖冠）：施法后短期减伤。 */
    void AddCrownLeafWard(float Reduction,float Seconds);
    float CrownLeafWardRemaining() const;
    float CrownLeafWardDamageMultiplier() const;
    /** 灵泉回涌（花环杖冠）：单次施法命中敌人或治疗友方时仅触发 1 次的权威返蓝凭证。 */
    void ArmCrownManaRefund(float ManaAmount);
    float ConsumeCrownManaRefund();
    void ClearCrownManaRefund();
    bool TryConsumeCrownReleaseDebounce(double MinIntervalSeconds=.04);
    /** 尾坠服务端触发冷却辅助（零联机同步需求，PurgeTransient 自动复位）。 */
    bool TryConsumePendantChillCooldown(double Seconds);
    bool TryConsumePendantWeaknessCooldown(double Seconds);
    bool TryConsumePendantThunderCooldown(double Seconds);
    bool TryConsumePendantFlameGroundCooldown(double Seconds);
    bool TryConsumePendantStaminaCooldown(double Seconds);
    bool CanPendantSelfCleanse(double Seconds) const;
    void MarkPendantSelfCleansed();
    bool CanPendantAllyCleanse(double Seconds) const;
    void MarkPendantAllyCleansed();
    float MovementMultiplier()const;
    float FrozenRemaining()const{return FrozenTime;}
    double CorrosionMultiplier()const{return FMath::Max(0.f,1-CorrosionStacks*CorrosionReduction)*(100-5*ArmorCorrosionCount())/100.*(100-3*ScorchArmorShredCount())/100.;}
    float MagicShred()const{return ShredTime>0?Shred:0;}
    float FinalMultiplier()const{return WardTime>0?Ward:1;}
    /** 标记承伤乘区（所有伤害类型）。 */
    float MarkedRemaining() const {return MarkedTime;}
    float MarkedMultiplier() const;
    double ApplyMarkedDamage(double Damage) const;
    /** 石化承伤乘区（魔法/电系）。 */
    float PetrifiedMagicMultiplier()const{return PetrifyTime>0?PetrifyMul:1;}
    /** 骆驼惊吓：本实体作为攻击方的输出折减。 */
    float OutgoingDamageMultiplier(bool bAllowShieldSynergy=true)const;
    /** 激励在战斗面板结算处消费的物理/魔法攻乘区。 */
    float InspireAttackMultiplier()const{return InspireTime>0?InspireAtk:1;}
    float InspireRemaining()const{return FMath::Max(0.f,InspireTime);}
    float MagicVulnerabilityMultiplier()const{return (1+VulnerabilityStacks*.05f)*(1+(RuneVulnerabilityTime>0?RuneVulnerability:0));}
    /** 击杀触发：grant Marble/ginseng 类 1 秒治疗窗口的显示钩子（数据面在 StatusModel）。 */
    UFUNCTION(BlueprintCallable) void ShowProcTile(FName Type,float Seconds);
    /** 复活/重生清理：清空所有瞬时状态与卡片（旧 _reviveInplace 的状态清算）。 */
    UFUNCTION(BlueprintCallable) void PurgeTransient();
    /** 旧 SUPPORT_CLEANSE_TYPES 净化：按白名单顺序最多清除 Count 条负面状态（含毒/恐惧组件；感电连层数硬清）。 */
    UFUNCTION(BlueprintCallable) int32 CleanseDebuffs(int32 Count);
    /** 清除全部负面状态与控制（含眩晕、石化、标记、矿毒、护甲/魔抗削减及全部 CleanseDebuffs 项，保留增益与状态免疫）。 */
    UFUNCTION(BlueprintCallable) void ClearAllDebuffs();
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Fn)override;
private:
    friend class UFPSStatusReplicationComponent;
    TArray<TWeakObjectPtr<UZhenmoRuneComponent>> ZhenmoSources;
    void InterruptOwnerActions(float Seconds);
    float ScaleDebuffSeconds(float Seconds) const { return Seconds > 0.f ? Seconds * DebuffDurationMultiplier(GetOwner()) : Seconds; }
    bool bImmune=false;
    void ClearWeakness();
    int32 WeaknessStacks=0;
    double WeaknessEndsAt=0.;
    void ClearCriticalVulnerability();
    void ClearArmorCorrosion();
    int32 ArmorCorrosionStacks=0;
    double ArmorCorrosionEndsAt=0.;
    void ClearScorchArmorShred();
    int32 ScorchArmorShredStacks=0;
    double ScorchArmorShredEndsAt=0.;
    int32 CriticalVulnerabilityStacks=0;
    double CriticalVulnerabilityEndsAt=0.;
    float NetworkZhenmoMovement=1.f;
    int32 ElectrifiedStacks=0;
    float ElectrifiedTime=0,ElectrifiedBonus=.03f;
    int32 ChillStacks=0,HasteStacks=0,ChainStacks=0;
    float ChillTime=0,FrozenTime=0,HasteTime=0,ChainTime=0;
    int32 CorrosionStacks=0;
    float CorrosionTime=0,CorrosionDuration=5,CorrosionReduction=.05f;
    float ShredTime=0,Shred=0,WardTime=0,Ward=1;
    int32 VulnerabilityStacks=0,BleedStacks=0;
    float VulnerabilityTime=0,VulnerabilityDuration=5.f,BleedTime=0,BleedDuration=10.f,BleedTick=0,BurnTick=0,BurnInterval=.5f;
    float RuneVulnerability=0,RuneVulnerabilityTime=0;
    float TigerRoarBonus=0.f;
    double TigerRoarEndsAt=0.;
    float PhysicalVulnerabilityBonus=0.f;
    double PhysicalVulnerabilityEndsAt=0.;
    float FireVulnerabilityBonus=0.f;
    double FireVulnerabilityEndsAt=0.;
    float IceWallCoverReduction=0.f;
    double IceWallCoverEndsAt=0.;
    float FrostBastionReduction=0.f;
    double FrostBastionEndsAt=0.;
    float ThunderJudgmentWardReduction=0.f;
    double ThunderJudgmentWardEndsAt=0.;
    float ShieldChargeWardReduction=0.f;
    double ShieldChargeWardEndsAt=0.;
    double ShieldChargeMomentumEndsAt=0.;
    float ShieldChargeMomentumDamage=0.f;
    float ShieldChargeMomentumToughness=0.f;
    float ShieldChargeMomentumAttackSpeedBonus=0.f;
    uint32 ShieldChargeMomentumConsumedSerial=0;
    double ShieldChargeMomentumConsumedUntil=0.;
    float ShieldChargeMomentumConsumedDamage=0.f;
    float ShieldChargeMomentumConsumedToughness=0.f;
    float ShieldSlamAegisShield=0.f;
    double ShieldSlamAegisEndsAt=0.;
    double ShieldSlamParryCounterEndsAt=0.;
    float ShieldSlamParryCounterDamage=0.f;
    float ShieldSlamParryCounterToughness=0.f;
    double ShieldSlamSwiftEndsAt=0.;
    float ShieldSlamSwiftSpeedBonus=0.f;
    double ShieldSlamBastionEndsAt=0.;
    float ShieldSlamBastionGuardStamReduction=0.f;
    float ShieldSlamBastionParryBonus=0.f;
    double ShieldThrowFlightWardEndsAt=0.;
    float ShieldThrowFlightWardReduction=0.f;
    double ShieldThrowSynergyEndsAt=0.;
    float ShieldThrowSynergySpeedBonus=0.f;
    float ShieldThrowSynergyDamageBonus=0.f;
    double ShieldThrowDuelistTempoEndsAt=0.;
    double ThunderJudgmentResonanceEndsAt=0.;
    float ThunderJudgmentResonanceChargeSpeed=.5f;
    float ThunderJudgmentResonanceCallRadius=450.f;
    double JudgmentFreeHeavyEndsAt=0.;
    double ElementalFreezeCooldownUntil=0.;
    void ClearHolyAegis(bool bDetonate);
    TWeakObjectPtr<APawn> HolyAegisCaster;
    float HolyAegisAmount=0.f;
    double HolyAegisEndsAt=0.;
    float HolyAegisNovaRadiusCM=450.f,HolyAegisNovaDamage=0.f,HolyAegisNovaZombieMul=2.f;
    float HolyAegisNovaStunSeconds=1.5f,HolyAegisNovaKnockbackCM=180.f,HolyAegisNovaToughness=0.f;
    float HolyAegisNovaMagicPen=0.f,HolyAegisNovaCritChance=0.f,HolyAegisNovaCritDamage=0.f,HolyAegisNovaMagicDamageBonus=0.f;
    float MagicInspirationTime=0.f;
    float RiposteTime=0,RiposteSpeed=1,RiposteStamina=1;
    TWeakObjectPtr<AActor> BleedSource;
    struct FBleedWindow { float StartedAt, ExpiresAt; };
    TArray<FBleedWindow> IndependentBleedTimes;
    float RollingBleedTime=0.f;
    void SetBleedContact(const FHitResult& Hit);
    void SyncBleedDeadline();
    TWeakObjectPtr<UPrimitiveComponent> BleedSurface;
    FName BleedBone;
    FVector BleedLocalPoint=FVector::ZeroVector,BleedLocalNormal=FVector::ForwardVector;
    double LastBleedBurstAt=-10.;
    void EmitBleedingBurst();
    struct FBurn {TWeakObjectPtr<AActor> Source;float Damage=0,Remaining=0;bool bOil=false;};
    TArray<FBurn> Burns;
    // gamedev 迁移字段（单位秒）：
    float StunTime=0,BindTime=0,SlowTime=0,SlowPct=0,WaxTime=0,WaxPct=0;
    float ExhaustionTime=0.f;
    float WeaponHasteTime=0,WeaponHasteMul=1;
    float PetrifyTime=0,PetrifyMul=1.5f;
    float MarkedTime=0,MarkedValue=.15f;
    float InspireTime=0,InspireSpeed=1,InspireAtk=1;
    float CamelTime=0,CamelReduction=0;
    float ImmuneTime=0;
    float MineTime=0,MineLinger=3,MineTick=0;
    struct FDroneMark {FName SourceId;float DamagePercent=0,CritPercent=0,Remaining=0;TWeakObjectPtr<AActor> Owner;};
    TMap<FName,FDroneMark> Drones;
    void AdvanceBerserk();
    int32 BerserkStacks=0,BerserkLimit=20;
    float BerserkPeriod=5.f,BerserkSpeedPerStack=.05f;
    double BerserkDecayAt=0.;
    int32 WagerStacks=0;
    float WagerPeriod=30.f,WagerBonusPerStack=.5f;
    double WagerEndsAt=0.;
    double CrownArcStrideEndsAt=0.;
    double CrownLeafWardEndsAt=0.;
    double LastCrownReleaseAt=-10.;
    double LastPendantChillAt=-100.;
    double LastPendantWeaknessAt=-100.;
    double LastPendantThunderAt=-100.;
    double LastPendantFlameGroundAt=-100.;
    double LastPendantStaminaAt=-100.;
    double LastPendantSelfCleanseAt=-100.;
    double LastPendantAllyCleanseAt=-100.;
    void ClearComposure();
    int32 ComposureStacks=0;
    float ComposurePeriod=10.f,ComposureStabilityPerStack=.01f,ComposureRecoilReductionPerStack=.01f;
    double ComposureEndsAt=0.;
};
