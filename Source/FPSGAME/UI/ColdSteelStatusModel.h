#pragma once
struct FKukriPairedHeavyHit;
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "ColdSteelInventoryTypes.h"
#include "../Movement/StableHorseAffixes.h"
#include "ColdSteelWarehouseRules.h"
#include "ColdSteelAmmoTypes.h"
#include "ColdSteelAcquisitionNotice.h"
#include "ColdSteelToastTypes.h"
#include "ColdSteelMagicReadout.h"
#include "../Movement/FPSStaminaTuning.h"
#include "ColdSteelStatusModel.generated.h"

class APawn;
struct FMeleeModifiers;
struct FProductionToolStats;
struct FSlateBrush;
struct FFoodClockSample;
class UTexture2D;

DECLARE_MULTICAST_DELEGATE(FColdSteelStatusChanged);

/** Local single-player profile; every inventory and progression mutation is saved before publication. */
UCLASS()
class FPSGAME_API UColdSteelStatusModel : public UGameInstanceSubsystem
{
    GENERATED_BODY()
    friend class UBowSkillTrainingAuditCommandlet;
    friend class UShovelEquipAuditCommandlet;
    friend class ULargeLambMealAuditCommandlet;
    friend class UFoodSpoilageAuditCommandlet;
    friend class UWoodworkingAuditCommandlet;
public:
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Character") FString CharacterName = TEXT("轮回者");
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Character") FString CharacterClass = TEXT("初心者");
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Character") int32 Level = 1;
    double EquipmentBonus(FName Key) const;
    const FColdSteelSkillDefinition& MasteryDefinition(FName Id) const;
    FColdSteelSkillProgress MasteryProgress(FName Id) const;
    FColdSteelSkillEffect MasteryEffect(FName Id,int32 AtLevel=-1) const;
    float AdditionalWeaponDamage(const FColdSteelItem& Item,float Damage) const;
    bool TrainHeavyStrike(int32 Hits,int32 Kills);
    bool TrainSwordUppercut(int32 Hits,int32 Kills);
    bool CommitSwordUppercutRelease();
    float SwordUppercutCooldown() const;
    float SwordUppercutCooldownSeconds() const;
    float SwordUppercutStaminaCost() const;
    float SwordUppercutCooldownDuration() const { return Current.SwordUppercutCooldownDuration; }
    FWhirlwindCast WhirlwindStats(int32 AtLevel=-1) const;
    FChainSlashCast ChainSlashStats(int32 AtLevel=-1) const;
    float ChainSlashCooldown() const { return HasNoAbilityCooldown()?0.f:Current.ChainSlashCooldown; }
    float ChainSlashCooldownDuration() const { return Current.ChainSlashCooldownDuration; }
    bool CommitChainSlashCast(const FChainSlashCast& Cast);
    void ApplyChainSlashReceipt(double TotalSpent,float Cooldown,float Duration,int64 Revision,double ServerAt);
    void TrainChainSlash(int32 Kills);
    FLeapStrikeCast LeapStrikeStats(int32 AtLevel=-1) const;
    FLeapStrikeCast LeapStrikeBaseStats(int32 AtLevel=-1) const;
    float LeapStrikeCooldown() const { return HasNoAbilityCooldown()?0.f:Current.LeapStrikeCooldown; }
    float LeapStrikeCooldownDuration() const { return Current.LeapStrikeCooldownDuration; }
    bool CommitLeapStrikeCast(const FLeapStrikeCast& Cast);
    void ApplyLeapStrikeReceipt(double TotalSpent,float Cooldown,float Duration,int64 Revision,double ServerAt);
    void TrainLeapStrike(int32 Kills);
    FShadowStepCast ShadowStepStats(int32 AtLevel=-1) const;
    float ShadowStepCooldown() const { return HasNoAbilityCooldown()?0.f:Current.ShadowStepCooldown; }
    float ShadowStepCooldownDuration() const { return Current.ShadowStepCooldownDuration; }
    bool CommitShadowStepCast(const FShadowStepCast& Cast);
    void ApplyShadowStepReceipt(double TotalSpent,float Cooldown,float Duration,int64 Revision,double ServerAt);
    void TrainShadowStep(int32 Kills);
    FShieldSlamCast ShieldSlamStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float ShieldSlamCooldown() const { return HasNoAbilityCooldown()?0.f:Current.ShieldSlamCooldown; }
    float ShieldSlamCooldownDuration() const { return Current.ShieldSlamCooldownDuration; }
    bool CommitShieldSlamCast(const FShieldSlamCast& Cast);
    void ApplyShieldSlamReceipt(double TotalSpent,float Cooldown,float Duration,int64 Revision,double ServerAt);
    void ApplyShieldSlamReflux(float SlamCooldownSeconds,float ChargeCooldownSeconds,float StaminaAmount);
    void ResetShieldSlamCooldown();
    void TrainShieldSlam(int32 Hits,int32 Kills);
    FShieldChargeCast ShieldChargeStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float ShieldChargeCooldown() const { return HasNoAbilityCooldown()?0.f:Current.ShieldChargeCooldown; }
    float ShieldChargeCooldownDuration() const { return Current.ShieldChargeCooldownDuration; }
    bool CommitShieldChargeCast(const FShieldChargeCast& Cast);
    void ApplyShieldChargeReceipt(double TotalSpent,float Cooldown,float Duration,int64 Revision,double ServerAt);
    void ApplyShieldChargeReflux(float CooldownSeconds,float StaminaAmount);
    void RestoreShieldChargeStamina(float StaminaAmount);
    void TrainShieldCharge(int32 Hits,int32 Kills);
    FShieldThrowCast ShieldThrowStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float ShieldThrowCooldown() const { return HasNoAbilityCooldown()?0.f:Current.ShieldThrowCooldown; }
    float ShieldThrowCooldownDuration() const { return Current.ShieldThrowCooldownDuration; }
    bool CommitShieldThrowCast(const FShieldThrowCast& Cast);
    void ApplyShieldThrowReceipt(double TotalSpent,float Cooldown,float Duration,int64 Revision,double ServerAt);
    void ApplyShieldThrowReflux(float ThrowCooldownSeconds,float OtherShieldCooldownSeconds,float StaminaAmount,float ThrowPercentRefund=0.f);
    int32 TopOffShieldThrowPistolMagazine(float Fraction);
    void TrainShieldThrow(int32 Hits,int32 Kills);
    void TrainShieldMastery(int32 Experience);
    double ShieldDefenseBonusRatio() const { return double(MasteryEffect(TEXT("shieldMastery")).DamagePercent); }
    FWhirlwindCast ZhufengWhirlwindStats() const;
    float WhirlwindCooldown() const;
    float WhirlwindCooldownDuration() const { return Current.WhirlwindCooldownDuration; }
    bool CommitWhirlwindCast(const FWhirlwindCast& Cast,bool FromZhufengDash=false);
    void TrainWhirlwind(int32 Hits,int32 Kills);
    FDashAttackCast DashAttackStats(int32 AtLevel=-1) const;
    void TrainDashAttack(int32 Hits,int32 Kills);
    FName WeaponMastery(const FColdSteelItem* Item) const;
    float MeleeMasteryIntervalMultiplier(const FColdSteelItem& Item) const;
    FString ArmorSet() const;
    bool BlueMageSetComplete() const;
    bool SteelChainmailSetComplete() const;
    bool KnightPlateSetComplete() const;
    bool ArcaneTemplarSetComplete() const;
    bool RangerFieldSetComplete() const;
    /** ST6 战术五件套（枪械手感）。头盔目前是数据占位，凑齐前恒为 false。 */
    bool St6TacticalSetComplete() const;
    double SetEffect(FName Key) const;
    double MagicRangeMultiplier() const;
    double AdjustCombatStat(FName Key,double Value) const;
    double EquipmentMagicAttack() const;
    double ItemMagicAttack(const FColdSteelItem& Item) const;
    const FColdSteelItem* ActiveSpellbook() const;
    FColdSteelStaffManaReadout StaffManaReadout(const class AFPSGAMECharacter* Pawn) const;
    FColdSteelSpellbookReadout SpellbookReadout(const class AFPSGAMECharacter* Pawn) const;
    void ApplySpellCastSpeed(float& CastSpeed) const;
    /** Current spell cost only; shared with cast stats, without damage/attribute evaluation. */
    float AdjustedManaCost(float BaseCost,bool bApplyFocus=false) const;
    float SpellManaCost(FName Id,int32 AtLevel=-1,bool bApplyFocus=true) const;
    float SpellbookFocusMovementMultiplier() const;
    bool ApplySpellbookFocusBreak();
    double SpellbookFocusManaLossTotal() const {return Current.SpellbookFocusManaLoss;}
    void ReconcileSpellbookFocusManaLoss(double Total);
    UFUNCTION(BlueprintPure) double TributeEffect(FName Key) const;
    /** 献祭 "special" 块聚合（取最强值，原样毫秒/百分比）。 */
    UFUNCTION(BlueprintPure) double TributeSpecial(FName Key) const;
    /** 蟠桃续命：一次生命机会，消耗后需重新献祭才会恢复。返回复活生命比例（0-1）。 */
    bool ConsumePeachRevive(double& OutRatio);
    /** 月影庇护：首次受击触发参战无敌（旧“进入战斗”口径）；返回无敌结束时刻。 */
    double TryActivateMoonshadow();
    bool IsMoonshadowActive() const;
    /** 与旧 syncTributeBuffs 对齐：把生效中的献祭特殊 buff 映射成玩家状态栏卡片。 */
    void SyncTributeTiles();
    /** 击杀回复（白玉/人参）：1 秒滴灌池，AwardKill 注入、TickRuntime 结算。 */
    float KillProcHp=0,KillProcMp=0,KillProcTime=0;
    TSet<FName> PublishedTributeTiles;
    TMap<FName,int32> PublishedDungeonTiles;
    double MoonshadowUntil=0;
    UFUNCTION(BlueprintPure) double DungeonEffect(FName Key) const;
    float CombatMoveMultiplier() const;
    float BerserkAttackSpeedMultiplier() const;
    void TickFormulaBuffs(float Delta);
    UFUNCTION(BlueprintCallable) bool OfferTribute(const FString& ItemId);
    UFUNCTION(BlueprintCallable) bool ApplyDungeonFormulaBuff(FName Id,const TMap<FName,float>& Effects,int32 Battles);
    /** 限时地牢事件增益（如古老女神像 10 分钟赐福）：按 RemainingSeconds 倒计时，不受战斗场次扣减影响。 */
    UFUNCTION(BlueprintCallable) bool ApplyDungeonTimedBuff(FName Id,const TMap<FName,float>& Effects,float DurationSeconds);
    /** 按随机事件判定次数消耗的地牢增益（如「镜中洞察」：后续 3 次随机事件判定成功率 +15%）。 */
    UFUNCTION(BlueprintCallable) bool ApplyDungeonEventCheckBuff(FName Id,const TMap<FName,float>& Effects,int32 CheckCharges);
    /** 当前生效中的随机事件判定成功率总加成（百分点，如 +15.0）。 */
    UFUNCTION(BlueprintPure) double EventCheckSuccessBonusPct() const;
    UFUNCTION(BlueprintPure) double ConsumableEventCheckBonusPct() const;
    UFUNCTION(BlueprintPure) double PersistentEventCheckBonusPct() const;
    /** 当前生效中的随机事件判定加成剩余次数。 */
    UFUNCTION(BlueprintPure) int32 EventCheckBonusCharges() const;
    /** 消耗 1 次随机事件判定加成次数（权威端掷骰后调用；归零自动移除并刷新状态栏）。 */
    UFUNCTION(BlueprintCallable) bool ConsumeDungeonEventCheckCharge();
    // Stage event changes alongside the offering, loot and claim in one authoritative profile commit.
    static bool StageDungeonCheckCharge(FColdSteelProfile& State);
    static void StageDungeonBuff(FColdSteelProfile& State,FName Id,const TMap<FName,float>& Effects,float Seconds,int32 Checks);
    /** 旧 _applyTemporaryBuff 通道：按事件 ID 从 dungeon_event_buffs.json 取参数并挂「N场」buff。 */
    UFUNCTION(BlueprintCallable) bool ApplyDungeonEventBuff(FName Id);
    UFUNCTION(BlueprintCallable) bool CompleteDungeonFormulaBattle();
    /** 把地牢战斗型 buff 的剩余场次同步为「N场」卡片（goddessBless/demonPrayer）。 */
    void SyncDungeonBattleTiles();
    static double EquipmentBonusFor(const FColdSteelProfile& State,FName Key);
    static double ResourceMaximum(const FColdSteelProfile& State,bool Mana);
    static double StaminaMaximum(const FColdSteelProfile& State,const FColdSteelStaminaTuning& Tuning);
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Character") int32 AttributePoints = 0;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Character") TMap<FName, int32> Attributes;
    FColdSteelStatusChanged OnChanged;
    FColdSteelStatusChanged OnStaminaChanged;
    void SetAcquisitionFeedEnabled(bool Enabled);
    void ResetAcquisitionNotices();
    bool PopAcquisitionNotice(FColdSteelAcquisitionNotice& Out,const FString& MatchKey=FString());
    void PostToastCard(const FColdSteelToastCard& Card);
    bool PopToastCard(FColdSteelToastCard& Out);
    void ResetToastCards();
    int32 PendingToastCardCount() const { return ToastCards.Num(); }
    uint32 AcquisitionNoticeEpoch() const { return AcquisitionEpoch; }
    UFUNCTION(BlueprintPure, Category="Stamina") float Stamina() const { return Current.Stamina; }
    UFUNCTION(BlueprintPure, Category="Stamina") float MaxStamina() const;
    UFUNCTION(BlueprintPure, Category="Stamina") float StaminaRecoveryRate() const;
    float FoodStaminaRecoveryMultiplier() const;
    float FoodStaminaMaximumMultiplier() const;
    float FoodMoveSpeedMultiplier() const;
    float FoodPhysicalAttackMultiplier() const;
    float FoodPhysicalDamageMultiplier() const;
    float FoodMagicDamageMultiplier() const;
    float FoodMagicCooldownMultiplier() const;
    float FoodCritRateBonusPercent() const;
    UFUNCTION(BlueprintPure, Category="Stamina") bool CanSprint() const;
    bool CanSpendStamina(float Amount) const;
    bool SpendStamina(float Amount);
    // Cost producers apply this once; SpendStamina and network receipts take final costs.
    float ActionStaminaMultiplier() const;
    /** Debuff duration multiplier (e.g. 0.75 for Knight Plate -25% debuff duration). */
    float DebuffDurationMultiplier() const;
    float HeavyChargeStaminaPerSecond() const;
    void DelayStaminaRecovery();
    // Called on an attributed death, independently of experience/gold eligibility.
    void ApplyKillStaminaRecovery(AActor* Victim);
    void RestoreCombatStamina(float Amount);
    double ConfirmedMartialStaminaSpent() const { return Current.UppercutStaminaSpent; }
    double RefundOathStamina(float Amount);
    void ApplyOathRefundReceipt(double Total);
    float StaminaRecoveryWait() const { return Current.StaminaRecoveryDelay; }
    FColdSteelMeleeStaminaReadout MeleeStaminaReadout(const class AFPSGAMECharacter* Pawn) const;
    bool SprintExhausted() const { return Current.bSprintExhausted; }
    const FColdSteelStaminaTuning& StaminaSettings() const { return StaminaTuning; }
    const FColdSteelSkillDefinition& DodgeDefinition() const { return DodgeSkill; }
    UFUNCTION(BlueprintPure, Category="Skills") FColdSteelSkillProgress DodgeProgress() const;
    FColdSteelSkillEffect DodgeEffect(int32 AtLevel=-1) const;
    float DodgeStaminaCost(int32 AtLevel=-1) const;
    float SprintStaminaPerSecond() const;
    /** 装备 ADS 时间倍率：adsPercent 为负时缩短开镜耗时，枪械与弓共用；对齐配件 ads_percent 语义。 */
    double ADSTimeMultiplier() const;
    double BowADSTimeMultiplier() const {return FMath::Clamp(ADSTimeMultiplier(),.5,1.5);}
    class AFPSGAMECharacter* RuntimePawn() const;
    bool TrainDodge(int32 Amount);
    /** 巧手通用修炼入口（近战命中/击杀走命中事务，翻越与消耗品等一次性动作用本入口）。 */
    bool TrainDexterousHands(int32 Amount);
    const FColdSteelSkillDefinition& DexterousHandsDefinition() const { return DexterousHandsSkill; }
    UFUNCTION(BlueprintPure, Category="Skills") FColdSteelSkillProgress DexterousHandsProgress() const;
    FColdSteelSkillEffect DexterousHandsEffect(int32 AtLevel=-1) const;
    UFUNCTION(BlueprintPure, Category="Skills") float ReloadSpeedMultiplier() const;
    /** 「快速进战」：定义、进度、按等级与当前力量取值的施放结算与 F 键入口。 */
    const FColdSteelSkillDefinition& QuickCombatDefinition() const { return QuickCombatSkill; }
    UFUNCTION(BlueprintPure, Category="Skills") FColdSteelSkillProgress QuickCombatProgress() const;
    // Preview overrides isolate a workbench item's parts from the equipped weapon.
    FQuickCombatCast QuickCombatStats(int32 AtLevel=-1,const FMeleeModifiers* PreviewModifiers=nullptr,const FColdSteelItem* PreviewWeapon=nullptr,
        const TMap<FString,FString>* PreviewParts=nullptr) const;
    bool SpendQuickCombatResources(float StaminaCost,float& ManaPaid);
    float QuickCombatStaminaCost(int32 AtLevel=-1,const FMeleeModifiers* PreviewModifiers=nullptr,const FColdSteelItem* PreviewWeapon=nullptr,const TMap<FString,FString>* PreviewParts=nullptr) const;
    /** 快捷栏沿用 CD 接口，数值仅表示当前武器动作周期，不是技能冷却。 */
    float QuickCombatCooldown() const;
    float QuickCombatCooldownDuration() const { return Current.QuickCombatCooldownDuration; }
    /** 按 F/快捷栏触发；完整快速近战动作未结束时拒绝再次触发。 */
    bool TriggerQuickCombat();
    bool TrainQuickCombat(int32 Amount);
    /** 动作开始扣一次体力并占用；由实际动画时钟更新，结束即解除。 */
    bool CommitQuickCombatCast(float ActionDuration);
    void UpdateQuickCombatAction(float Remaining,float Duration);
    void FinishQuickCombatCast();
    const FColdSteelSkillDefinition& RifleDefinition() const { return RifleSkill; }
    UFUNCTION(BlueprintPure, Category="Skills") FColdSteelSkillProgress RifleProgress() const;
    FColdSteelSkillEffect RifleEffect(int32 AtLevel=-1) const;
    float RifleWeaponDamage(const FColdSteelItem& Item,float WeaponDamage) const;
    const FColdSteelSkillDefinition& PistolDefinition() const { return PistolSkill; }
    UFUNCTION(BlueprintPure, Category="Skills") FColdSteelSkillProgress PistolProgress() const;
    FColdSteelSkillEffect PistolEffect(int32 AtLevel=-1) const;
    float PistolWeaponDamage(const FColdSteelItem& Item,float WeaponDamage) const;
    UFUNCTION(BlueprintPure, Category="Skills") float PistolMovementMultiplier() const;
    /** 机枪类持械减速倍率（0.85 = 减速 15%）；非机枪或不持械时为 1。 */
    UFUNCTION(BlueprintPure, Category="Skills") float MachineGunMovementMultiplier() const;
    const FColdSteelSkillDefinition& CriticalStrikeDefinition() const { return CriticalStrikeSkill; }
    UFUNCTION(BlueprintPure, Category="Skills") FColdSteelSkillProgress CriticalStrikeProgress() const;
    FColdSteelSkillEffect CriticalStrikeEffect(int32 AtLevel=-1) const;
    const FColdSteelSkillDefinition& FireballDefinition() const { return FireballSkill; }
    const FColdSteelSkillDefinition& IceSpikeDefinition() const { return IceSpikeSkill; }
    FColdSteelSkillProgress IceSpikeProgress() const;
    const FColdSteelSkillDefinition& LightningDefinition() const { return LightningSkill; }
    const FColdSteelSkillDefinition& ElectricMagicDefinition(FName Id) const;
    FColdSteelSkillProgress ElectricMagicProgress(FName Id) const;
    FElectricMagicCast ElectricMagicStats(FName Id,int32 AtLevel=-1,bool bApplySpecs=true) const;
    float ElectricMagicCooldown(FName Id) const;
    float ElectricMagicCooldownDuration(FName Id) const;
    bool BeginElectricMagicCast(FName Id,const FElectricMagicCast& Spell);
    bool CommitElectricMagicRelease(FName Id);
    void ApplyStormDomainReflux(float CooldownSeconds,float ManaAmount);
    void FinishElectricMagicCast(FName Id,const FElectricMagicRewards& Rewards);
    FColdSteelSkillProgress LightningProgress() const;
    FLightningCast LightningStats(int32 AtLevel=-1,bool bApplyFocus=true,bool bApplySpecs=true) const;
    float LightningCooldown() const { return HasNoAbilityCooldown()?0.f:Current.LightningCooldown; }
    float LightningCooldownDuration() const { return Current.LightningCooldownDuration; }
    bool BeginLightningCast(const FLightningCast& Cast);
    bool ApplyLightningHit(APawn* Shooter,AActor* Target,const FVector& Origin,const FLightningCast& Cast,float Damage,FLightningRewards& Rewards,bool bTrain=true,const FHitResult* DirectHit=nullptr,struct FEclipseBowShot* EclipseShot=nullptr,float BonusToughness=0.f,bool* bOutKill=nullptr);
    void ApplyLightningReflux(float CooldownSeconds,float ManaAmount);
    void FinishLightningCast(const FLightningRewards& Rewards,bool bElementalArrow=false);
    const FColdSteelSkillDefinition& HolyLightDefinition() const { return HolyLightSkill; }
    FColdSteelSkillProgress HolyLightProgress() const;
    FHolyLightCast HolyLightStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float HolyLightCooldown() const { return HasNoAbilityCooldown()?0.f:Current.HolyLightCooldown; }
    float HolyLightCooldownDuration() const { return Current.HolyLightCooldownDuration; }
    bool BeginHolyLightCast(const FHolyLightCast& Cast);
    bool ApplyHolyLightHit(APawn* Shooter,AActor* Target,const FVector& Origin,const FHolyLightCast& Cast,float Damage,FHolyLightRewards& Rewards,bool bTrain=true,float BonusToughness=0.f,bool* bOutKill=nullptr);
    void FinishHolyLightCast(const FHolyLightRewards& Rewards);
    bool ApplyHolyLightHealing(AActor* Target,const FHolyLightCast& Cast,FHolyLightRewards& Rewards,APawn* Caster=nullptr);
    FIceSpikeCast IceSpikeStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    const FColdSteelSkillDefinition& IceWallDefinition() const { return IceWallSkill; }
    FColdSteelSkillProgress IceWallProgress() const;
    FIceWallCast IceWallStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float IceWallCooldown() const { return HasNoAbilityCooldown()?0.f:Current.IceWallCooldown; }
    float IceWallCooldownDuration() const { return Current.IceWallCooldownDuration; }
    bool BeginIceWallCast(const FIceWallCast& Cast);
    bool CommitIceWallRelease();
    const FColdSteelSkillDefinition& BlizzardDefinition() const { return BlizzardSkill; }
    FColdSteelSkillProgress BlizzardProgress() const;
    FBlizzardCast BlizzardStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    const FColdSteelSkillDefinition& AbsoluteZeroDefinition() const { return AbsoluteZeroSkill; }
    FColdSteelSkillProgress AbsoluteZeroProgress() const;
    FAbsoluteZeroCast AbsoluteZeroStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float AbsoluteZeroCooldown() const;
    float AbsoluteZeroCooldownDuration() const;
    bool BeginAbsoluteZeroCast(const FAbsoluteZeroCast& Spell);
    bool CommitAbsoluteZeroRelease();
    bool ApplyAbsoluteZeroNovaHit(APawn* Shooter,AActor* Target,const FAbsoluteZeroCast& Spell,float Distance,FAbsoluteZeroRewards& Rewards,bool bSecondWave=false,bool* bOutShatterOrKill=nullptr);
    bool ApplyAbsoluteZeroWallShardHit(APawn* Shooter,AActor* Target,const FAbsoluteZeroCast& Spell,float HealthRatio,int32 TargetShardIndex,FAbsoluteZeroRewards& Rewards,bool* bOutKill=nullptr);
    int32 ApplyAbsoluteZeroWallDetonationBlast(APawn* Shooter,const FVector& WallCenter,const FAbsoluteZeroCast& Spell,FAbsoluteZeroRewards& Rewards,int32& OutShatterOrKillCount);
    void ApplyAbsoluteZeroReflux(float CooldownSeconds,float ManaAmount);
    void FinishAbsoluteZeroCast(const FAbsoluteZeroRewards& Rewards);
    const FColdSteelSkillDefinition& ThunderJudgmentDefinition() const { return ThunderJudgmentSkill; }
    FColdSteelSkillProgress ThunderJudgmentProgress() const;
    FThunderJudgmentCast ThunderJudgmentStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float ThunderJudgmentCooldown() const;
    float ThunderJudgmentCooldownDuration() const;
    bool HasEquippedThunderHammer() const;
    bool HasThunderJudgmentWeapon() const;
    bool BeginThunderJudgmentCast(const FThunderJudgmentCast& Spell);
    bool CommitThunderJudgmentRelease();
    bool ApplyThunderJudgmentHit(APawn* Shooter,AActor* Target,const FVector& Origin,const FThunderJudgmentCast& Spell,
        float RawDamage,float ToughnessDamage,float CritChance,float MagicPen,FThunderJudgmentRewards& Rewards,bool bTrain=true,bool* bOutKill=nullptr);
    void ApplyThunderJudgmentReflux(float CooldownSeconds,float ManaAmount);
    void FinishThunderJudgmentCast(const FThunderJudgmentRewards& Rewards);
    const FColdSteelSkillDefinition& FireTornadoDefinition() const { return FireTornadoSkill; }
    FColdSteelSkillProgress FireTornadoProgress() const;
    FFireTornadoCast FireTornadoStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float FireTornadoCooldown() const;
    float FireTornadoCooldownDuration() const;
    bool BeginFireTornadoCast(const FFireTornadoCast& Spell);
    bool CommitFireTornadoRelease();
    bool ApplyFireTornadoHit(APawn* Shooter,AActor* Target,const FFireTornadoCast& Spell,const FVector& TornadoCenter,FFireTornadoRewards& Rewards);
    bool ApplyFireTornadoEndBlastHit(APawn* Shooter,AActor* Target,const FFireTornadoCast& Spell,const FVector& BlastCenter,FFireTornadoRewards& Rewards);
    void FinishFireTornadoCast(const FFireTornadoRewards& Rewards);
    FIlluminationArrowCast IlluminationArrowStats(int32 AtLevel=-1) const;
    float IlluminationArrowCooldown() const;
    float IlluminationArrowCooldownDuration() const;
    bool CanPrepareIlluminationArrow(FString& Reason) const;
    void StageIlluminationArrowCost(FColdSteelProfile& Profile,const FIlluminationArrowCast& Cast,float StaminaCost=0.f) const;
    void TrainIlluminationArrow(int32 Experience);
    FElementalArrowCast ElementalArrowStats(EArrowElement Element,int32 AtLevel=-1,bool bApplySpecs=true) const;
    bool BuildTripleVolleyCasts(const FElementalArrowCast& Primary,float DrawCharge,float ExtraManaRequired,TArray<FElementalArrowCast>& OutCasts,float& OutDamageScale) const;
    void StageElementalArrowTraining(FColdSteelProfile& Profile,int32 Hits,int32 Kills) const;
    float ElementalArrowCooldown(EArrowElement Element) const;
    float ElementalArrowCooldownDuration(EArrowElement Element) const;
    bool CanPrepareElementalArrow(EArrowElement Element,FString& Reason) const;
    void StageElementalArrowCost(FColdSteelProfile& Profile,const FElementalArrowCast& Cast,float BowStaminaCost=0.f) const;
    FMagicArrowRainCast MagicArrowRainStats(int32 AtLevel=-1) const;
    float MagicArrowRainCooldown() const;
    float MagicArrowRainCooldownDuration() const;
    bool BeginMagicArrowRain(const FMagicArrowRainCast& Cast);
    bool ReleaseMagicArrowRain(const FMagicArrowRainCast& Cast,bool bSpendArrow);
    void CancelMagicArrowRain();
    void ApplyMagicArrowRain(APawn* Shooter,const FVector& Ground,const FVector& Burst,const FMagicArrowRainCast& Cast);
    float BlizzardCooldown() const;
    float BlizzardCooldownDuration() const;
    bool BeginBlizzardCast(const FBlizzardCast& Spell);
    bool CommitBlizzardRelease();
    bool ApplyBlizzardHit(APawn* Shooter,AActor* Target,const FBlizzardCast& Spell,FBlizzardRewards& Rewards,bool* bOutCritical=nullptr,bool* bOutFreezeOrKill=nullptr);
    bool ApplyBlizzardHailBurst(APawn* Shooter,AActor* PrimaryTarget,const FVector& Origin,const FBlizzardCast& Spell,FBlizzardRewards& Rewards,int32& OutFreezeOrKillCount);
    int32 ApplyBlizzardSpireStrike(APawn* Shooter,const FVector& ImpactPoint,const FBlizzardCast& Spell,FBlizzardRewards& Rewards,int32& OutFreezeOrKillCount);
    void ApplyBlizzardReflux(float CooldownSeconds,float ManaAmount);
    void FinishBlizzardCast(const FBlizzardRewards& Rewards);
    void ApplyIceWallSpawn(APawn* Shooter,const FIceWallPlacement& Placement,const FIceWallCast& Cast,TSet<AActor*>* Impacted=nullptr);
    void ApplyIceWallChill(APawn* Shooter,const FIceWallPlacement& Placement,const FIceWallCast& Cast,const TSet<AActor*>* Excluded=nullptr);
    void ApplyIceWallThornReflect(APawn* Caster,AActor* Attacker,const FIceWallCast& Cast);
    void ApplyIceWallShatterBlast(APawn* Caster,const FIceWallPlacement& Placement,const FIceWallCast& Cast,bool bCasterDetonated);
    void RestoreIceWallCoverMana(float Amount);
    float IceSpikeCooldown() const { return HasNoAbilityCooldown()?0.f:Current.IceSpikeCooldown; }
    float IceSpikeCooldownDuration() const { return Current.IceSpikeCooldownDuration; }
    bool BeginIceSpikeCast(const FIceSpikeCast& Cast);
    void ApplyIceSpikeHit(APawn* Shooter,const FHitResult& Hit,const FIceSpikeCast& Cast,FIceSpikeRewards& Rewards,struct FEclipseBowShot* EclipseShot=nullptr,float DamageMultiplier=1.f,bool bGlacialLance=false);
    void FinishIceSpikeCast(const FIceSpikeRewards& Rewards,bool bElementalArrow=false);
    FColdSteelSkillProgress FireballProgress() const;
    FFireballCast FireballStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    /** Elemental arrow mana cost incl. the 节能 specialization; shared by cast, prepare and hold checks. */
    float ElementalArrowManaCost(float SpellCost) const;
    /**
     * Wand hook: the spell multiplier carried by the equipped wand's item data
     * (`wandSpellMultiplier`, 1 = unchanged). No wand exists yet, so every spell
     * multiplies by 1 and today's damage numbers do not move.
     */
    double MagicImplementMultiplier() const;
    float FireballCooldown() const;
    float FireballCooldownDuration() const { return Current.FireballCooldownDuration; }
    bool HasInfiniteMana() const;
    bool CanSpendMana(float Amount) const;
    bool BeginStarMarrowCharge();
    void ReconcileStarMarrowSpend(double Total);
    bool HasNoAbilityCooldown() const;
    void RefreshDevelopmentTuning();
    bool BeginFireballCast();
    bool RefundInterruptedSpellMana(float PaidMana);
    void RestoreMagicCrystalResources(AActor* Shooter,float HealthAmount,float ManaAmount);
    void ReconcileMagicCrystalMana(double Total);
    /** 手势已扣蓝并起冷却，但法术没有放出时退回。Skill 为空则只退蓝。 */
    bool RefundUnreleasedCast(float PaidMana, FName Skill);
    void FinishFireballCast();
    void ApplyFireballExplosion(APawn* Shooter,const FVector& Center,const FFireballCast& Cast,const FHitResult* DirectHit=nullptr,EFireballOrigin Origin=EFireballOrigin::Spell,struct FEclipseBowShot* EclipseShot=nullptr);
    void ApplyFireballAftershock(APawn* Shooter,const FVector& Center,const FFireballCast& Cast);
    void TriggerFireballWildfire(APawn* Killer,AActor* Victim);
    float ApplySkillWeaponHit(AActor* Shooter,const FHitResult& Hit,float Damage,const FVector& Direction,const FColdSteelSkillShot& Shot,FWeaponDamageResult* Result=nullptr,FKukriPairedHeavyHit* PairedHeavy=nullptr);
    bool PopProgressNotice(FColdSteelProgressNotice& Out);
    bool TakeInteractionNotice(FColdSteelProgressNotice& Out);
    /** 角色经验到账飘字队列：只服务 HUD，不写入档案；批量击杀在 StageTraining 合并。 */
    void QueueExperienceNotice(int64 Amount);
    bool TakeExperienceNotice(int64& OutAmount);
    void ResetExperienceNotices();
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    double Attribute(FName Key) const;
    double InfectionAttributeMultiplier() const { return Current.Infection.AttributeMultiplier(); }
    double EffectiveAttributeMultiplier() const;
    void SetSurvivalState(const FFPSSurvivalState& State,AActor* Source);
    void SetInfectionState(const FInfectionState& State, bool bStageChanged);
    UFUNCTION(BlueprintCallable, Category="Character") bool AllocateAttribute(FName Key);
    UFUNCTION(BlueprintCallable, Category="Character") void GrantAttributePoints(int32 Amount);
    UFUNCTION(BlueprintCallable, Category="Character") void NotifyChanged() { OnChanged.Broadcast(); }
    float Derived(FName Key) const;
    UFUNCTION(BlueprintCallable, Category="Character") bool GainExperience(int64 Amount);
    UFUNCTION(BlueprintCallable, Category="Character") bool AwardKill(AActor* Victim, int64 ExperienceReward);
    /** 地牢联机队友共享击杀奖励：仅发放角色经验与灵魂（含升级与坐骑经验），不增加击杀者武器/法术熟练度、击杀计数或击杀触发效果。 */
    bool AwardSharedDungeonKill(AActor* Victim, int64 ExperienceReward);
    /** 开发面板：直接提升角色等级，按正常升级发放属性点，经验夹到当前等级门槛以下。 */
    UFUNCTION(BlueprintCallable, Category="Development") bool GrantLevel(int32 Count=1);
    /** 开发面板：存档中的技能目录（规范顺序，与 ColdSteelSkills::Migrate 的键一致）。 */
    const TArray<FName>& SkillCatalog() const;
    /** 开发面板：技能的真实定义（名称／满级／图标）；MasteryDefinition 只覆盖武器精通，其余会回退到步枪。 */
    const FColdSteelSkillDefinition& DevelopmentSkillDefinition(FName Id) const;
    /** 开发面板：把指定技能提升 Count 级，不超过满级；满级清零修炼值。 */
    UFUNCTION(BlueprintCallable, Category="Development") bool RaiseSkillLevel(FName Id,int32 Count=1);
    /** 开发面板：把指定技能直接提升到满级。 */
    UFUNCTION(BlueprintCallable, Category="Development") bool MaxSkillLevel(FName Id);
    // ---- 技能树（2026-11-15，Content/ColdSteelData/skill-tree.json） ----
    /** 不在技能树中的技能始终为已习得。 */
    bool IsSkillLearned(FName Id) const;
    bool CanLearnSkill(FName Id, FString* Reason=nullptr) const;
    /** 条件满足后免费习得，走存档事务并推送顶部提示。 */
    bool LearnSkill(FName Id);
    int32 SpecRank(FName Skill, FName Node) const;
    int32 SpecPointsFree(FName Skill) const;
    bool CanInvestSpec(FName Skill, FName Node, FString* Reason=nullptr) const;
    bool InvestSpec(FName Skill, FName Node);
    /** 开发面板：返还该技能（或全部，Skill 为 None）的专精点，不改等级与修炼值。返回返还点数，-1 表示失败。 */
    int32 ResetSpecs(FName Skill);
    /** 专精数值：已实现节点按 PerRank × 等级累加。 */
    float SpecStat(FName Skill, const TCHAR* Stat) const;
    /** 火焰元素箭按比例继承的火球专精数值。 */
    float InheritedFireSpecStat(const TCHAR* Stat) const;
    const FColdSteelProfile& ProfileView() const { return Current; }
    /** 开发面板：当前加载的物品目录（定义 id、名称与归纳类别），供分类下拉使用。 */
    const TArray<FColdSteelCatalogEntry>& ItemCatalog() const;
    /**
     * 全量物品定义（定义 id → 目录 JSON 文本）。只读：调用方不得改写。
     * 浮窗统计套装件数要用它遍历目录，因此不能走 ItemCatalog（那是开发面板的归纳视图）。
     */
    const TMap<FString,FString>& ItemDefinitions() const { return Definitions; }
    int64 MaxExperience() const;
    int64 Experience() const { return Current.Experience; }
    int32 Kills() const { return Current.Kills; }
    float Mana() const;
    const TArray<FColdSteelItem>& Items() const { return Current.Items; }
    const FColdSteelItem* FindItem(const FString& Id) const;
    const FColdSteelItem* Equipped(int32 Slot=-1) const;
    int32 ActiveOffhandSlot() const { return Current.ActiveWeaponSlot==6 ? 8 : 11; }
    int32 TorchBurnRate(const FColdSteelItem& Item) const;
    /** 当前驱动单枪状态机的枪械：主手装备；主手空置时是顶替它的副手手枪（见 LoneOffhandPistol）。 */
    const FColdSteelItem* ActiveFirearm() const;
    /** 弯刀族招式（UKukriWeaponComponent 与其服务端回执）出手的武器：主手装备；主手空置时是独自出手的副手弯刀/斧头
     *  （见 LoneOffhandBlade）。主手有物品时与 Equipped() 相同。 */
    const FColdSteelItem* ActiveKukriWeapon() const;
    /** 当前武器组激活中的副手盾牌（双手工具激活或副手槽被双手武器锁定时返回 nullptr）。 */
    const FColdSteelItem* ActiveShield() const;
    bool HasEquippedStaff() const;
    UFUNCTION(BlueprintCallable, Category="Inventory") bool CycleWeapon();
    const FColdSteelItem* ResolveHotbar(int32 Index) const;
    const TArray<FColdSteelQuickBinding>& QuickBindings() const { return Current.QuickBindings; }
    FColdSteelQuickBinding QuickBinding(int32 Index) const;
    const FColdSteelItem* ResolveQuickItem(int32 Index) const;
    /** 快捷栏合并计数：绑定定义在背包+夹层的同类消耗品总数（视为一体显示与消耗）。 */
    int64 QuickItemCount(int32 Index) const;
    const FColdSteelSkillDefinition* QuickSkillDefinition(FName Id) const;
    bool CanBindQuickSkill(FName Id) const;
    bool BindQuickSkill(int32 Index,FName Id);
    bool BindQuickItem(int32 Index,const FString& Id);
    bool SwapQuickBindings(int32 From,int32 To);
    bool ClearQuickBinding(int32 Index);
    bool UseQuickBinding(int32 Index);
    bool UseQuickSkill(FName Skill);
    const TArray<FName>& MagicBindings() const { return Current.MagicWheelSkills; }
    int32 SelectedMagicSlot() const { return Current.SelectedMagicSlot; }
    FName SelectedMagicSkill() const;
    float MagicCooldownRemaining(FName Skill) const;
    bool CanBindMagic(FName Skill) const;
    bool BindMagic(int32 Index,FName Skill);
    bool ClearMagic(int32 Index);
    bool SelectMagic(int32 Index);
    bool PressStaffMagic();
    void ReleaseStaffMagic();
    void CancelStaffMagic();
    FName PreparedStaffMagicSkill() const;
    /**
     * Magic hold-to-preview: a press while the bound projectile hovers starts the red
     * trajectory preview instead of firing, and the matching release fires it. A quick tap
     * behaves like a normal press; drops the request when the preview already died with its
     * projectile (timeout, death, loadout change).
     */
    bool BeginSpellAimPreview(int32 Index);
    bool BeginSpellAimPreviewForSkill(FName Skill,int32 InputSource);
    bool EndSpellAimPreview(int32 Index);
    /** Clears only the preview owned by InputSource without disturbing other in-progress spells. */
    void CancelOwnedAimPreview(int32 InputSource);
    /** Clears any held preview, e.g. when a menu opens and the key release will not arrive. */
    void CancelSpellAimPreview();
    /** Moves a still-queued learned skill to the front of background asset preparation. */
    void PrioritizeSkillAssets(FName Skill) const;
    FColdSteelItem CreateItem(const FString& Definition, int64 Count=1) const;
    /**
     * Host-side admission check for an item instance arriving in a guest upload.
     * The definition must exist in this host's catalog, stack/magazine bounds are
     * clamped to the catalog, and client-editable combat numbers are bounded.
     * Returns false when the instance cannot be represented safely.
     */
    bool SanitizeNetworkItem(FColdSteelItem& Item) const;
    FColdSteelProposal ProposeMove(const FString& Id,int32 Place,int32 Cell,int32 Orientation=-1) const;
    bool MoveItem(const FString& Id,int32 Place,int32 Cell,int32 Orientation=-1);
    bool CommitProposal(const FColdSteelProposal& Proposal);
    UFUNCTION(BlueprintCallable, Category="Inventory") bool AddItem(const FString& Definition,int64 Count=1);
    /** Claim and all items commit together; full backpacks receive saved world drops. */
    bool GrantDungeonReward(const FString& RunId,FName Claim,const TArray<TPair<FString,int64>>& Loot,FVector DropPosition);
    bool AppendDungeonReward(FColdSteelProfile& State,FName Claim,const TArray<TPair<FString,int64>>& Loot,
        FVector DropPosition,TArray<FColdSteelItem>* Overflow=nullptr)const;
    /** Save the staged event and any overflow in one player/world transaction. */
    bool CommitDungeonEvent(FColdSteelProfile State,FName Claim,const TArray<TPair<FString,int64>>& Loot,
        FVector DropPosition,class AColdSteelPlayerState* Guest);
    /** 地牢宝箱战利品入箱（2026-10-02）：roll 结果写进宝箱自己的仓库容器（Place 4 + Container 键），
     *  同事务登记页数与领取标记；重复调用（已领取）直接返回 true 不再写入，面板改由交互层打开。
     *  弹药条目按全局拾取口径直接入弹药池——弹药物品只作为地面/宝箱暂存态存在。
     *  与 GrantDungeonReward 一样要求 RunId 匹配当前运行；主神空间测试箱（bHubTest）豁免运行匹配，
     *  RunId 允许为空。失败返回 false，宝箱保持可重试。 */
    bool StoreDungeonChestLoot(const FString& RunId,FName Claim,const TArray<TPair<FString,int64>>& Loot,
        const FString& ContainerKey,int32 Pages,bool bHubTest=false);
    /** 该领取标记在当前运行里是否已发放过（重复开箱不重 roll，只开面板）。 */
    bool HasDungeonClaim(FName Claim) const { return Current.DungeonRun.Claimed.Contains(Claim); }
    /** Stage a facility search result and its claim together; caller owns the durable commit. */
    bool AppendSceneSearchLoot(FColdSteelProfile& State,const class AColdSteelSceneContainer* Scene,FString& Reason) const;
    /** 测试箱专用：领取标记在案但容器已空＝清除标记，下次开箱重新 roll。 */
    bool ReleaseHubTestClaimIfEmpty(const FString& ContainerKey,FName Claim);
    /** 弹药物品离开储物箱进背包＝按拾取口径转弹药池（MoveItem/TransferWarehouse 共用）。 */
    bool ConvertChestAmmoToPool(const FString& Id);
    /** 全有或全无地扣除物品（背包优先、仓库兜底），一次事务；不足时不扣任何东西并写入原因。 */
    bool ConsumeItem(const FString& Definition,int64 Count,FString& OutReason);
    bool Split(const FString& Id,int64 Count);
    bool Sort();
    /** 整理夹层(Place 5)：与 Sort 同口径（大件优先/类别+名称），布局保留语义一致。 */
    bool SortCompartment();
    bool BindHotbar(int32 Index,const FString& Id);
    bool SwapHotbar(int32 A,int32 B);
    bool UseItem(const FString& Id);
    bool ConsumeThrowableItem(const FString& Id);
    bool UseHotbar(int32 Index);
    bool Drop(const FString& Id);
    bool Pickup(const FString& Id);
    /** Z 键范围拾取：把半径内的地面掉落一次事务收进背包；放不下的留在地面并在提示栏播报。 */
    int32 PickupNearby(float RadiusCm);
    /** 残骸转体素块：把一组方块物品放到世界坐标，一次事务。 */
    bool GrantWorldBlocks(const TMap<FString,int64>& Blocks,const FVector& Position);
    /** 普通交互共用一个即时反馈位置，新的结果覆盖尚未显示的旧结果。 */
    void PostNotice(const FString& Title,const FString& Detail=FString(),const FString& Icon=FString(),float Duration=2.8f);
    bool DefaultAction(const FString& Id);
    FColdSteelProposal ProposeWarehouse(const FString& Id,int32 Place,int32 Cell=-1,int32 Orientation=-1) const;
    bool TransferWarehouse(const FString& Id,int32 Place,int32 Cell=-1,int32 Orientation=-1);
    /** 夹层(Place 5)提案：由背包装备撑出的独立格空间，容量随装备动态变化。 */
    FColdSteelProposal ProposeCompartment(const FString& Id,int32 Place,int32 Cell=-1,int32 Orientation=-1) const;
    bool WarehouseBatch(bool bMatching);
    bool StoreMatchingToWarehouse();
    bool SortWarehouse(const FString& Mode,int32 Category=-1);
    bool GrantStartingArmory();
    bool GrantEnhancementMaterials();
    bool GrantProductionTools();
    const FColdSteelItem* ActiveProductionTool() const;
    /** 主手武器槽上当前装备的弓；非弓（枪械／剑／工具）返回 nullptr。 */
    const FColdSteelItem* ActiveBow() const;
    /** 首次进入世界时把目录里的弓与箭发进背包（幂等，不覆盖玩家已有摆放）。 */
    bool GrantBow();
    bool ToggleProductionTool(const FString& InstanceId);
    bool SelectProductionTool(const FString& Definition);
    bool StowProductionTool();
    int32 HarvestProgress(const FString& Id) const;
    /** 树木剩余生命比例（0..1）：缺省满血；旧档按累计命中换算；成熟的重生树读作满血。 */
    float TreeHealthRatio(const FString& Id) const;
    /** 岩块剩余生命比例（0..1）：缺省满血；旧档按累计命中（1..3）换算。岩块不重生。 */
    float RockHealthRatio(const FString& Id) const;
    /** Clears one harvest counter so an excavated topsoil cell can be dug again. */
    bool ResetHarvestProgress(const FString& Id);
    bool HasTreeGrowth(const FString& Id) const;
    float TreeGrowthScale(const FString& Id) const;
    /** 树桩显示比例：1＝保留待劈，0＝已劈开（不再渲染）。桩不再随幼树长大而消失（2026-09-28）。 */
    float TreeStumpScale(const FString& Id) const;
    /** 幼树相对候选点基点的随机偏移（cm）；无记录或旧记录为 0＝原地再生。 */
    FVector2D TreeSaplingOffset(const FString& Id) const;
    /** 当前树桩相对候选点基点的偏移（cm）＝被砍那棵树当时站的位置。 */
    FVector2D TreeStumpOffset(const FString& Id) const;
    /** 树桩剩余生命比例（0..1，缺省/无记录＝1 满血）。 */
    float StumpHealthRatio(const FString& Id) const;
    bool IsTreeMature(const FString& Id) const;
    void TickTreeGrowthClock(float Delta);
    void SetMirroredTreeGrowthDay(double Day);
    bool CommitHarvestStrike(struct FProductionResource& Target,bool& Depleted);
    /** 树木专用结算：一次挥砍按伐木伤害扣生命值，归零的那一挥才走倒树事务。 */
    bool CommitTreeStrike(struct FProductionResource& Target,const struct FProductionToolStats& ToolStats,bool& Depleted);
    /** 岩块专用结算（2026-09-30 与树木统一为伤害驱动）：一次挥砍按采集伤害扣岩块生命，归零才碎。 */
    bool CommitRockStrike(struct FProductionResource& Target,const struct FProductionToolStats& ToolStats,bool& Depleted);
    /** 树桩专用结算（2026-09-28）：扣树桩生命，劈尽的那一挥掉一块木材并关闭桩记录；不触树倒。 */
    bool CommitStumpStrike(const struct FProductionResource& Target,const struct FProductionToolStats& ToolStats,bool& Depleted);
    bool AddWarehouseItem(const FColdSteelItem& Item,int32 Preferred=-1);
    int64 WarehouseRemainingCapacity(const FColdSteelItem& Item) const;
    int64 DepositWarehouseAmount(const FColdSteelItem& Item);
    bool ReceiveHunterLodgeDelivery(const FGuid& WorldId,uint32 Generation,int32 DeliveryDay,
        const FString& GuestSlot,bool bPostNotice=true,uint64 OutpostRanksExt=0,int32 ScalePct=100,
        FString* OutSummary=nullptr,bool* OutBountyCrit=nullptr,int32* OutCritMultPct=nullptr);
    bool RetrieveAllFromWarehouse();
    int64 CountWarehouseMaterial(TFunctionRef<bool(const FColdSteelItem&)> Predicate) const;
    int64 ConsumeWarehouseMaterial(TFunctionRef<bool(const FColdSteelItem&)> Predicate,int64 Amount);
    int64 CountMaterial(const FString& Definition) const;
    int64 SoulBalance() const { return Current.Souls; }
    bool GrantSouls(int64 Amount);
    bool SpendSouls(int64 Amount);
    bool ConsumeMaterial(const FString& Definition,int64 Amount);
    int32 WarehouseCapacity() const { return Current.WarehousePages*ColdSteelWarehouse::CellsPerPage; }
    /** ---- 当前储物会话 ----：同一套仓库面板既服务档案主仓库，也服务储物箱 Actor。
     *  ActiveContainer=="" 时是主仓库（既有语义逐字节不变）；非空时面板绑定该容器的
     *  独立格空间（物品仍在 Items 平铺数组内，Place==4 + Container 归属区分），容量
     *  取 StoragePages 登记的页数，只增不减，防止调档后箱内物品越界。 */
    FString ActiveContainer;
    FString ActiveStorageCaption; // "仓库"/"木质储物箱"…：面板标题与按钮文案跟随
    int32 OpenStorageCapacity() const;
    void BeginStorageSession(const FString& ContainerKey,int32 Pages,const FString& Caption);
    void EndStorageSession();
    void BeginMountBagSession(FGuid HorseId,const FString& HorseName);
    void EndMountBagSession();
    bool InOpenStorage(const FColdSteelItem& Item) const { return Item.Place==ColdSteelWarehouse::Place&&Item.Container==ActiveContainer; }
    int32 WarehousePage = 0;
    bool bWarehouseOpen = false;
    bool bMountBagOpen = false;
    int32 CachedMountBagCapacity = 0;
    bool bIncineratorOpen = false;
    bool SaveNow();
    bool ReloadProfile();
    void AttachPawn(class AFPSGAMECharacter* Pawn);
    void TickRuntime(float Delta,class AFPSGAMECharacter* Pawn);
    /** Rune rewards shorten running magic cooldowns only; reserved casts and martial clocks stay separate. */
    void ReduceMagicCooldowns(float Seconds,bool bNotifyReduction=true);
    /** Confirmed rune-sword melee hit: magic clocks plus the G blade clock only. */
    void ReduceRuneSwordHitCooldowns(float Seconds);
    uint32 CooldownReductionRevision(FName Skill) const { return CooldownReductionRevisions.FindRef(Skill); }
    void ReduceAllAbilityCooldowns(float Seconds);
    void ReduceMartialCooldowns(float Seconds);
    void NotifyMagicReleased(FName SkillId=NAME_None);
    void ArmStaffCrownManaRefund(float PaidMana);
    void ClearStaffCrownManaRefund();
    float MagicInspirationAttackSpeedMultiplier() const;
    void SyncMartialCooldowns(bool Immediate=false);
    void SyncRuntime();
    /** Lightweight hot-path sync for dual-wield/offhand pistol shots (updates magazine counters only; skips spoilage & world pickup scans). */
    void SyncDualPistolAmmoOnly();
    FString AmmoDefinitionFor(const FColdSteelItem& Item) const;
    const TArray<FColdSteelAmmoType>& AmmoCatalog() const { return AmmoTypes; }
    const FColdSteelAmmoType* AmmoType(const FString& Id) const;
    FString AmmoGroupFor(const FColdSteelItem& Item) const;
    FString AmmoLabel(const FString& Id) const;
    TArray<FColdSteelAmmoChoice> CompatibleAmmo(const FColdSteelItem& Item) const;
    int64 PouchCount(const FString& Id) const;
    bool GrantAmmo(const FString& Id,int64 Count);
    bool SpendAmmo(const FString& Id,int64 Count);
    bool AddAmmoToState(FColdSteelProfile& State,const FString& Id,int64 Count) const;
    bool CanSwitchAmmo(const FString& WeaponId,const FString& Target) const;
    bool SelectBowAmmo(const FString& WeaponId,const FString& Target);
    bool CommitAmmoSwitch(const FString& WeaponId,const FString& Target,int32 Capacity,
        int32 NeedsCycle=0,int32 LoadLimit=MAX_int32,bool Completed=true);
    bool CompleteWeaponReloadCycle(const FString& WeaponId);
    void MarkM870PumpInterrupted(const FString& WeaponId);
    void MarkM24CycleInterrupted(const FString& WeaponId,bool Interrupted=true,bool CasingPending=false);
    float AmmoDamageMultiplier(const FColdSteelItem& Item) const;
    float AmmoArmorPenetration(const FColdSteelItem& Item) const;
    int32 AmmoProjectileCount(const FColdSteelItem& Item,int32 DefaultCount=1) const;
    float AmmoRangeMultiplier(const FColdSteelItem& Item) const;
    FString AmmoEffectSummary(const FString& Id) const;
    const FSlateBrush* AmmoIcon(const FString& Id);
    void PrepareAmmoIcon(const FString& Id);
    int32 AmmoCountFor(const FColdSteelItem& Item) const;
    int32 ReloadDualPistol(const FString& InstanceId,int32 Requested,int32 Capacity,bool Completed,int32 NeedsCycle=0);
    // Cowboy transfers real pouch rounds only and finishes the mechanism in the
    // same saved transaction. Returns the number loaded, or zero on no change.
    int32 ReloadCowboyPistol(const FString& InstanceId,int32 Capacity);
    bool EjectDualPistolCases(const FString& InstanceId,bool DiscardLive);
    void AddRoseLineRounds(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Rounds);
    void ApplyThermalVentAmmoClient(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Magazine,int32 Virtual,int64 ReservePouch);
    int32 ConsumeAmmo(int32 Requested, bool bCompletedReload=false, bool bReloadStep=false, int32 NeedsCycle=0);
    bool ClearRevolverSpentCases(bool bDiscardLiveRounds = false);
    int32 AmmoCount() const;
    FString AmmoDefinition() const;
    const FString& ResultMessage() const { return Message; }
    FColdSteelProfile Snapshot() const;
    const TArray<FColdSteelCropPlant>& PlantingCrops() const {return Current.PlantingCrops;}
    struct FFoodClockSample FoodClockSnapshot() const;
    void ObserveFoodClock(const struct FFoodClockSample& Sample);
    double FoodRemainingDays(const FColdSteelItem& Item) const;
    bool SettleFoodSpoilage(bool Force=false);
    FName PlayerHeadId() const { return Current.PlayerHeadId; }
    FName PlayerHairId() const { return Current.PlayerHairId; }
    const FFPSFaceCustomization& PlayerFaceCustomization() const { return Current.PlayerFaceCustomization; }
    bool SetPlayerAppearance(FName HeadId,FName HairId);
    bool SetPlayerFaceCustomization(FName HeadId,FName HairId,FFPSFaceCustomization Face);
    /** M2 联机：为远端玩家创建影子档案模型——只读目录状态从本实例整体复制，档案以传入值发布；
     *  影子永不写盘（bPersistenceBlocked），持久化由联机会话显式处理。 */
    UColdSteelStatusModel* CreateShadowModel(const FColdSteelProfile& GuestProfile);
    /** Independent combat sheet constructed from current catalog equipment. */
    UColdSteelStatusModel* CreateEquipmentModel(const FColdSteelProfile& Profile);
    /** M2 联机：把外部档案灌进本模型（只发布不落盘）——客户端收权威镜像回写、影子收上行快照都用它。 */
    void AdoptNetMirror(const FColdSteelProfile& External,bool AnnounceGains=false);
    bool ApplyNetworkInventoryReply(const class UColdSteelInventoryReply* Reply,APawn* ExpectedPawn);
    static void StripNetworkContainerView(FColdSteelProfile& Profile);
    bool HasNetworkContainerView() const;
    /** True while a shared transaction owns staging and the eventual durable commit. */
    bool IsStagingNetworkContainer() const { return bStagingNetworkContainer; }
    bool RequestContainerOperation(uint8 Action,const FString& Item=FString(),int32 Place=0,int32 Cell=-1,int32 Orientation=-1,int64 Count=0,const FString& Mode=FString());
    void ApplyNetworkContainerView(const class UColdSteelInventoryReply* Reply,AActor* Anchor);
    const FColdSteelItem& EnhancementItem() const {return Current.EnhancementItem;}
    bool CommitEnhancementState(FColdSteelProfile State);
    const FColdSteelForgeJob& ForgeJob() const {return Current.ForgeJob;}
    const FColdSteelGunAssemblyJob& GunAssemblyJob() const {return Current.GunAssemblyJob;}
    const FColdSteelWoodworkingJob& WoodworkingJob() const {return Current.WoodworkingJob;}
    bool CommitWoodworkingProgress(const FColdSteelWoodworkingJob& Job);
    const FColdSteelAlchemyJob& AlchemyJob() const {return Current.AlchemyJob;}
    const FColdSteelFlourMillJob& FlourMillJob() const {return Current.FlourMillJob;}
    void SyncFlourMillJob(const FColdSteelFlourMillJob& Job,bool bPersist=false);
    bool CommitAlchemyProgress(const FColdSteelAlchemyJob& Job,const FString& GuestSaveSlot=FString());
    void MirrorAlchemyProgress(const FColdSteelAlchemyJob& Job);
    int64 InventoryRevision() const {return Current.CampfireInventoryRevision;}
    void StageGunCalibration(const FString& JobId,float Held,float Time,float Error);
    // Hit feedback cannot run the synchronous checked-save transaction every click.
    void StageForgeContact(const FString& JobId,bool bHit);
    bool CommitWorkshopCheckpoint(FColdSteelProfile State,const FString& GuestSlot);
    // Persist a remote player's checkpoint in its own slot before publishing the shadow.
    bool CommitGuestCheckpoint(FColdSteelProfile State,const FString& GuestSlot);
    bool IsNetShadowProfile() const {return bNetShadowProfile;}
    bool CommitState(FColdSteelProfile State);
    /** Quietly clear smelting intents whose world mutations are confirmed on disk (zero extra disk write / OnChanged). */
    void DropSettledSmeltIntents(const TArray<FColdSteelSmeltIntent>& Confirmed);
    bool CommitMountRoster(FStableMountRoster Roster);
    bool ChangeMountGear(FGuid HorseId,int32 Slot,const FString& ItemId,bool Equip,FString& Reason);
    bool GiveMountPotion(FGuid HorseId,const FString& ItemId,FString& Reason);
    bool ReleaseMount(FGuid HorseId,FString& Reason);
    int32 CountMountBagItems(FGuid HorseId) const;
    FStableHorseAffixBonuses ActiveMountAura() const;
    void StageMountCondition(const FStableMountRecord& Horse);
    void ReceiveMountRoster(FGuid Profile,const FStableMountRoster& Roster);
    bool LearnHolyLightFromTrainer(class AActor* Trainer);
    /** Narrow durable write used by campfire escrow; guest slots belong to PlayerState. */
    bool CommitCampfireState(FColdSteelProfile State,const FString& WorldKey,const FString& GuestSlot=FString());
    bool IsCampfireInventoryPending() const {return bCampfireInventoryPending;}
    bool HasUnconfirmedTransactionSave() const {return bTransactionSaveUnconfirmed;}
    void SetCampfireInventoryPending(bool Pending) { bCampfireInventoryPending=Pending; }
    bool IsAudit() const { return bAudit; }
    bool AuditFailNextSave = false;
    FString ProfileSlot() const { return SaveSlot; }
    const FColdSteelSkillDefinition& FireMagicDefinition(FName Id) const;
    const FColdSteelSkillDefinition& IceArmorDefinition() const{return IceArmorSkill;}
    FIceArmorCast IceArmorStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float IceArmorCooldown() const{return HasNoAbilityCooldown()?0.f:Current.IceArmorCooldown;}
    float IceArmorCooldownDuration() const{return Current.IceArmorCooldownDuration;}
    bool BeginIceArmorCast(const FIceArmorCast& Spell);
    void ApplyIceArmorReflux(float CooldownSeconds);
    void FinishIceArmorTraining(int32 Experience);
    const FColdSteelSkillDefinition& SanctuaryDomainDefinition() const{return SanctuaryDomainSkill;}
    FColdSteelSkillProgress SanctuaryDomainProgress() const;
    FSanctuaryDomainCast SanctuaryDomainStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float SanctuaryDomainCooldown() const{return HasNoAbilityCooldown()?0.f:Current.SanctuaryDomainCooldown;}
    float SanctuaryDomainCooldownDuration() const{return Current.SanctuaryDomainCooldownDuration;}
    bool BeginSanctuaryDomainCast(const FSanctuaryDomainCast& Spell);
    bool ApplySanctuaryDomainHit(APawn* Caster,AActor* Target,const FVector& Origin,const FSanctuaryDomainCast& Spell,float Damage,FSanctuaryDomainRewards& Batch,float BonusToughness=0.f,bool* bOutKilled=nullptr);
    bool ApplySanctuaryDomainHeal(APawn* Caster,AActor* Target,const FSanctuaryDomainCast& Spell,FSanctuaryDomainRewards& Batch);
    void ApplySanctuaryDomainReflux(float CooldownSeconds,float ManaAmount);
    void FinishSanctuaryDomainCast(const FSanctuaryDomainRewards& Batch);
    const FColdSteelSkillDefinition& LightningHasteDefinition() const{return LightningHasteSkill;}
    FLightningHasteCast LightningHasteStats(int32 AtLevel=-1,bool bApplySpecs=true) const;
    float LightningHasteCooldown() const{return HasNoAbilityCooldown()?0.f:Current.LightningHasteCooldown;}
    float LightningHasteCooldownDuration() const{return Current.LightningHasteCooldownDuration;}
    bool BeginLightningHasteCast(const FLightningHasteCast& Spell);
    void CommitLightningHasteCast(const FLightningHasteCast& Spell);
    void ApplyLightningHasteReflux(float CooldownSeconds,float ManaAmount,float StaminaAmount);
    void FinishLightningHasteTraining(int32 Experience);
    bool CommitDragonBreathRelease();
    FColdSteelSkillProgress FireMagicProgress(FName Id) const;
    FFireMagicCast FireMagicStats(FName Id,int32 AtLevel=-1,bool bApplySpecs=true) const;
    float FireMagicCooldown(FName Id) const;
    float FireMagicCooldownDuration(FName Id) const;
    bool BeginFireMagicCast(const FFireMagicCast& Spell);
    bool ApplyFireMagicHit(APawn* Shooter,AActor* Target,const FFireMagicCast& Spell,float Damage,FFireMagicRewards& Rewards,float BonusToughness=0.f);
    void ApplyMeteorReflux(int32 HitCount,const FFireMagicCast& Spell);
    void ApplyDragonBreathCooldownRefund(float RefundSeconds);
    void ApplyFlameArmorReflux(float CooldownSeconds,float ManaAmount);
    void FinishFireMagicCast(FName Id,const FFireMagicRewards& Rewards);
private:
    TWeakObjectPtr<AActor> NetworkContainerAnchor;
    friend class UColdSteelAcquisitionAuditCommandlet;
    int64 NetworkContainerRevision=0;
    bool bStagingNetworkContainer=false;
    friend class UShotgunAmmoIconDiagnosisCommandlet;
    friend class UFPSPotionUseComponent;
    friend class AColdSteelPlayerState;
    friend class USkillNetworkAuditCommandlet;
    friend class UMonsterNetworkHitAuditCommandlet;
    friend class UShotgunAttachmentAuditCommandlet;
    friend class AShotgunWireAuditController;
    friend class AShotgunWireAuditGameMode;
    friend class ASkillWireAuditController;
    friend class ASkillWireAuditGameMode;
    friend class UColdSteelSharedInventorySubsystem;
    bool UseConsumableAtContact(const FString& Id,bool bPotionContact);
    TArray<FColdSteelAmmoType> AmmoTypes;
    UPROPERTY(Transient) TMap<FString,TObjectPtr<UTexture2D>> AmmoIconTextures;
    TMap<FString,TSharedPtr<FSlateBrush>> AmmoIconBrushes;
    TMap<FString,FString> WeaponAmmoGroups;
    void LoadAmmoCatalog();
    bool NormalizeAmmo(FColdSteelProfile& State,bool& Changed) const;
    /** Quick slot whose ice spike preview is currently held, INDEX_NONE when none. */
    int32 AimPreviewIndex = INDEX_NONE;
    TWeakObjectPtr<AFPSGAMECharacter> AimPreviewPawn;
    FName AimPreviewSkill;
    FColdSteelStaminaTuning StaminaTuning;
    FColdSteelSkillDefinition DodgeSkill;
    FColdSteelSkillDefinition DexterousHandsSkill;
    void LoadStaminaTuning();
    bool NormalizeStamina(FColdSteelProfile& State) const;
    bool TickStamina(float Delta, class AFPSGAMECharacter* Pawn,float BowSkillManaPerSecond=0.f);
    FColdSteelSkillDefinition RifleSkill;
    FColdSteelSkillDefinition PistolSkill;
    FColdSteelSkillDefinition CriticalStrikeSkill;
    FColdSteelSkillDefinition FireballSkill;
    FColdSteelSkillDefinition IceSpikeSkill;
    FColdSteelSkillDefinition LightningSkill;
    FColdSteelSkillDefinition StormDomainSkill,ThunderLanceSkill;
    FColdSteelSkillDefinition HolyLightSkill;
    FColdSteelSkillDefinition QuickCombatSkill;
    FColdSteelSkillDefinition RuneBladesSkill;
    FColdSteelSkillDefinition StaffLightSkill;
    FColdSteelSkillDefinition SilentHunterSkill;
    FColdSteelSkillDefinition HK416HeavyPierceSkill;
    struct FFireballRewards { TMap<TWeakObjectPtr<AActor>,int64> Kills; AActor* Victim=nullptr; };
    FFireballRewards* ActiveFireballRewards=nullptr;
    TArray<FColdSteelProgressNotice> ProgressNotices;
    TOptional<FColdSteelProgressNotice> PendingInteractionNotice;
    double InteractionNoticeExpiresAt=0.;
    TArray<int64> ExperienceNotices;
    TArray<FColdSteelAcquisitionNotice> AcquisitionNotices;
    TArray<FColdSteelToastCard> ToastCards;
    bool bAcquisitionFeedEnabled=false;
    uint32 AcquisitionEpoch=0;
    void QueueAcquisitionNotices(const FColdSteelProfile& Before,const FColdSteelProfile& After);
    void EnqueueAcquisition(FColdSteelAcquisitionNotice Notice);
    struct FTrainingHit { AActor* Victim=nullptr; FName SkillId; int32 ExtraExperience=0; bool bEligible=false,bCritical=false,bKillAttempted=false,bMelee=false,bPerfectBowHit=false,bHeartPiercingArrow=false; };
    FTrainingHit* ActiveTrainingHit=nullptr;
    void QueueProgressNotices(const FColdSteelProfile& Before,const FColdSteelProfile& After);
    void QueueSkillTreeNotices(const FColdSteelProfile& Before,const FColdSteelProfile& After);
    FColdSteelProfile Current;
    // Presentation receipts only; not saved and never advanced by ordinary ticking.
    TMap<FName,uint32> CooldownReductionRevisions;
    TMap<FString,FString> Definitions;
    // 开发面板目录：首次读取时按 items.json 的类别归纳并排序，之后只读复用。
    mutable TArray<FColdSteelCatalogEntry> ItemCatalogCache;
    mutable bool bItemCatalogBuilt = false;
    TSet<TWeakObjectPtr<AActor>> RewardedVictims;
    TWeakObjectPtr<class AFPSGAMECharacter> CurrentPawn;
    FString SaveSlot;
    FString Message;
    bool bPersistenceBlocked=false;
    bool bNetShadowProfile=false;
    bool bCampfireInventoryPending=false;
    FString CampfireGuestSaveSlot;
    bool bSavingTransaction=false;
    bool bTransactionSaveUnconfirmed=false;
    bool CreditCombatSouls(FColdSteelProfile& State,int64 Amount) const;
    bool bAudit=false;
    float SaveAccumulator=0;
    TWeakObjectPtr<class AFPSWeatherManager> TreeGrowthWeather;
    float TreeGrowthWeatherSearch=0;
    void Publish(const FColdSteelProfile& State);
    // Runtime capture only persists; gameplay transactions also apply their changes.
    bool PersistState(FColdSteelProfile State, bool bApplyPawn);
    // 进度型事务（命中修炼、击杀奖励、闪避与技能修炼）走这里：实时档案立即更新，
    // 带校验的 A/B 存档交给定时自动存档（fps.Save.AutosaveSeconds）统一写盘。
    bool StageTraining(FColdSteelProfile&& State);
    int64 GainedCharacterExperience(const FColdSteelProfile& After) const;
    FGuid CreditPresentMountExperience(FColdSteelProfile& State,int64 Amount) const;
    void ApplyCommittedMountLevel(FGuid HorseId) const;
    void SettleBurnedTorches();
    double NextTorchSettlement=0.;
    bool bTrainingDirty = false;
    bool bSettlingFood=false;
    double NextFoodSettlement=0.;
    // 2026-09-21 起写盘只由 fps.Save.AutosaveSeconds 驱动，这个累加器不再参与计时。
    // 暂时保留成员：本类的 Current 不是 UPROPERTY，热补丁一旦因类布局变化重实例化本子系统，
    // 内存档案会被清空；删掉它要随一次常规构建发布，不要单独热补丁。
    float TrainingFlushAccumulator = 0.f;
    double LastTrainingPublish = -10.;
    void ApplyToPawn();
    void RefreshDrops();
    void LoadProductionDefinitions();
    // 弓目录与生产工具同一口径：Content/ColdSteelData/bows.json 按 definition 合并进 Definitions。
    void LoadBowDefinitions();
    void LoadStaffDefinitions();
    bool NormalizeStaffState(FColdSteelProfile& State) const;
    bool NormalizeBowState(FColdSteelProfile& State) const;
    void NormalizeProductionState(FColdSteelProfile& State) const;
    /** 落地一份收获；`ToolStats` 提供采集产出倍率与额外产出几率（未改造时为出厂口径）。 */
    bool StageProductionDrops(FColdSteelProfile& State,const FProductionResource& Target,TArray<FString>& Ids,const FProductionToolStats& ToolStats);
    void StampProductionDrop(FColdSteelItem& Item) const;
    friend class AColdSteelPickup;
    FColdSteelSkillDefinition MeteorSkill,FlameArmorSkill,DragonBreathSkill;
    FColdSteelSkillDefinition IceArmorSkill;
    FColdSteelSkillDefinition SanctuaryDomainSkill;
    FColdSteelSkillDefinition LightningHasteSkill;
    FColdSteelSkillDefinition IceWallSkill;
    FColdSteelSkillDefinition BlizzardSkill;
    FColdSteelSkillDefinition AbsoluteZeroSkill;
    FColdSteelSkillDefinition FireTornadoSkill;
    FColdSteelSkillDefinition ThunderJudgmentSkill;
    TSet<TWeakObjectPtr<AActor>> KillStaminaVictims;
    struct FStatCacheKey
    {
        uint64 Version = 0;
        int64 Generation = -1;
        int32 Level = -1;
        int32 ActiveWeaponSlot = -1;
        int32 ItemCount = -1;
        int32 InfectionStage = -1;
        bool bSanityDepleted = false;
        bool operator==(const FStatCacheKey& O) const = default;
    };
    uint64 StatCacheVersion = 0;
    mutable FStatCacheKey CachedStatKey;
    mutable TMap<FName, double> CachedEquipmentBonusMap;
    mutable double CachedMaxHp = -1.0;
    mutable double CachedMaxMp = -1.0;
    mutable double CachedRawMpRegen = -1.0;
    mutable double CachedRawStaminaRegen = -1.0;
    mutable FStatCacheKey CachedManaMultKey;
    mutable int32 CachedManaMultChain[2] = {-1, -1};
    mutable bool CachedManaMultFocus[2] = {false, false};
    mutable double CachedManaMultiplier[2] = {-1.0, -1.0};
    FStatCacheKey MakeStatCacheKey() const;
    void EnsureStatCacheFresh() const;
};
