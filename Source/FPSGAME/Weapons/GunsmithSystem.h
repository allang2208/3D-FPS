#pragma once
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Dom/JsonObject.h"
#include "WeaponHandling.h"
#include "GunsmithSystem.generated.h"

struct FColdSteelItem;
struct FColdSteelProfile;
using FGunsmithParts = TMap<FString,FString>;
struct FMeleeModifiers
{
    double Damage=1, AttackSpeed=1, Range=1, Stamina=1, BlockStamina=1, HitReaction=1, BlockReduction=1;
    // Poise damage is separate from the duration of a successful poise break.
    double ToughnessDamage=1, PhysicalArmorPenetration=0;
    // Guaranteed contact stacks, captured from the attacking weapon only.
    int32 MeleeHitBleedStacks=0;
    float PhysicalAttackMultiplier=1.f;
    double ComboSecond=1, ComboThird=1, NormalAttackStamina=1;
    // Ability cooldowns only; attack cycles and recovery keep their own action clocks.
    double SkillCooldown=1;
    double MartialCooldown=1;
    double MartialDamage=1, MartialRange=1;
    double MartialCooldownMultiplier() const {return SkillCooldown*MartialCooldown;}
    double MagicAttack=1;
    double MagicCooldown=1, MagicDamage=1, MagicCost=1, RuneIntelligence=0, RuneWisdom=0;
    // Orb-specific parts replace the base coefficient; their magic bonus is
    // applied once to the whole magical projectile, outside its weapon input.
    double RuneBladeCountAdd=0, RuneBladeDamageMultiplier=0, RuneBladeMagicDamage=1;
    double RuneBladeCountOverride=0, RuneBladeBlastRadius=0, RuneBladeCooldown=1;
    double InnateErosionMultiplier=1;
    double TimeSandEchoRatio=0,TimeSandEchoDelay=0;
    double HitHealthReturnRatio=0,HitManaReturnRatio=0;
    // Flat additions affect the action multiplier, not the panel damage.
    // Knockback distance is independent of hit-reaction duration.
    double HeavyDamage=1, HeavyDamageAdd=0, Knockback=1;
    double WhirlwindDamageAdd=0;
    double QuickCombatDamageAdd=0, QuickCombatKnockback=1, QuickCombatRange=1;
    // 每次近战出手按武器冷却口径缩减全部魔法技能CD（金色符文强化：0.5s→1.0s）。
    double CooldownReduceSecondsPerHit=0;
    // RuneVulnerability*=剑刃攻击通道（普攻/连段/重击/旋风/冲刺及未来的剑刃攻击）；
    // QuickCombatRuneVulnerability*=配重锤快速近战专属通道，两种改造件触发条件不同。
    double QuickCombatRuneVulnerability=0, QuickCombatRuneVulnerabilitySeconds=0;
    double HeavyMultiplier(double Base) const {return (Base*HeavyDamage+HeavyDamageAdd)*MartialDamage;}
    double RuneVulnerability=0, RuneVulnerabilitySeconds=0;
    double ParryWindow=1, RiposteSpeed=1, RiposteStamina=1, RiposteSeconds=0;
    double ClovenSeconds=0, ClovenPhysical=1, ClovenToughness=1;
    double ComboMultiplier(int32 Stage) const {return Stage==2?ComboSecond:Stage==3?ComboThird:1.;}
    // Applied only to the third-stage thrust snapshot, on top of all-attack poise modifiers.
    double ComboThirdToughness=1;
    double ThirdThrustToughnessMultiplier() const {return ToughnessDamage*ComboThirdToughness;}
    // Pommel-strike modifiers never affect blade attacks or their skill snapshots.
    double QuickCombatToughness=1, QuickCombatBleedChance=0;
    double QuickCombatTigerRoarToughnessBonus=0, QuickCombatTigerRoarSeconds=0;
    double QuickCombatPhysicalVulnerabilityBonus=0, QuickCombatPhysicalVulnerabilitySeconds=0;
    bool bQuickCombatAOE=false;
    bool bQuickCombatUsesWeaponDamage=false;
    double QuickCombatToughnessMultiplier() const {return ToughnessDamage*QuickCombatToughness;}
    // Heavy releases only, including a guard-converted heavy attack.
    double HeavyToughness=1;
    double HeavyToughnessMultiplier() const {return ToughnessDamage*HeavyToughness;}
    // A confirmed owned kill restores this fraction of current maximum stamina.
    double KillStaminaMaxRatio=0;
    // 蓄力速度增量相加：0.15 = +15%，基础蓄力时间除以 (1 + 所有增量)。
    double HeavyChargeSpeedBonus=0;
    double OathHeavyPhysical=1,OathChargeStamina=1;
    // Charged hammer release surcharge; sprint attacks and weapon skills retain their own costs.
    double HeavyReleaseStamina=1;
    double DamageTaken=1, DodgeStamina=1, SprintStamina=1;
    double PhysicalDefenseMultiplier=1.;
    double DragonSeconds=0, DragonCooldown=0, DragonDamage=1, DragonToughness=0;
    double PhoenixSeconds=0, PhoenixCooldown=0, PhoenixSpeed=1, PhoenixHealRatio=0, PhoenixHealHits=0;
    // Multiplies each attack's final knockback, including skill-added distance.
    double AllAttackKnockback=1;
    // Full direct attack damage, including attribute/added damage and quick combat.
    double AllAttackDamage=1;
    double CriticalChanceAdd=0;
    // Weapon-contact bonuses: chance uses percent units, damage uses an added
    // ratio. Keep these out of Derived(crit), which is also consumed by magic.
    double MeleeCriticalChanceAdd=0, MeleeCriticalDamageBonus=0;
    double ZhenmoSeconds=0,ZhenmoRadiusCM=0,ZhenmoDamageTakenBonus=0,ZhenmoSlow=0;
    double JingangBonus=0,JingangHighThreshold=0,JingangLowThreshold=0,JingangLeechSeconds=0,JingangLeechRatio=0;
    double PanChiSeconds=0,PanChiMaxStacks=0,PanChiToughnessPerStack=0,PanChiCooldown=0;
    double PanChiRadiusCM=0,PanChiAngleDegrees=0,PanChiPullCM=0;
    double PanChiMagicDamageScale=1;
    // Blade physical channel, after base/attribute/additional damage is assembled.
    // Separate from Damage (weapon base) and AllAttackDamage (all channels/actions).
    double PhysicalDamage=1;
    // Flat equipped physical attack; separate from weapon base damage and multipliers.
    double PhysicalAttackAdd=0;

};
/**
 * 采集工具（伐木斧、矿镐）改造倍率：倍率相乘、绝对值相加，1／0 = 未改造。
 * 口径唯一权威是 `Content/ColdSteelData/tool-gunsmith.json` 与 `GunsmithSystem.cpp::Calculate`；
 * 采集与自卫两条链路都读同一份结果（见 `Production/ProductionToolStats.h`）。
 * HarvestHitsAdd 为负表示更快采尽；应用端把所需命中夹在 ≥1。
 */
struct FToolModifiers
{
    double Damage=1, AttackSpeed=1, Stamina=1, CombatReach=1, ToughnessDamage=1;
    double HarvestYield=1, HarvestReach=1;
    double HarvestRadiusAddCM=0, BonusHarvestChance=0, CriticalChanceAdd=0;
    int32 HarvestHitsAdd=0;
};
/**
 * 副手盾牌改造倍率：倍率相乘、绝对值相加，1／0 = 未改造。
 * 口径唯一权威是 `Content/ColdSteelData/shield-gunsmith.json` 与 `GunsmithSystem.cpp::Calculate`。
 */
struct FShieldModifiers
{
    double PhysicalDefense=1, PhysicalDefenseAdd=0;
    double MagicDefense=1, MagicDefenseAdd=0;
    double GuardStamina=1, ParryWindow=1, ParryStun=1;
    double BlockReductionAdd=0;
    double SkillDamage=1, NonThrowSkillDamage=1, BashKnockback=1, SkillCooldown=1;
    double SlamDamage=1, SlamBleedChance=0, SlamBleedSeconds=0;
    int32 SlamBleedStacks=0;
    double ThrowDamage=1, ThrowBleedChance=0, ThrowBleedSeconds=0;
    int32 ThrowBleedStacks=0;
    double BashBleedChance=0, BashBleedSeconds=0;
    int32 BashBleedStacks=0;
    double GuardMeleeReflectRatio=0;
    double ActionStamina=1, MartialCooldown=1;
    double RangedDamageReduction=0, PhysicalDamageReduction=0, MagicDamageReduction=0;
    double GuardRangedStamina=1, GuardMagicStamina=1;
    double GuardMoveSpeed=1, GuardRaiseSpeed=1, ShieldThrowCooldown=1;
    double FirearmRecoil=1, FirearmStabilityBonus=0, FirearmReloadSpeed=1;
    bool bNotchedRim=false;
};
struct FGunsmithStats
{
    // Bow factors are independent from firearm handling and magazine rules.
    struct FBowModifiers
    {
        double Damage=1,Draw=1,Speed=1,Stamina=1,Nock=1,ChargeStamina=1,Sway=1,Spread=1,ADS=1;
        // Damage adjusts the base formula; ShotDamage scales the complete arrow panel.
        double ShotDamage=1,PhysicalDamage=1,Range=1,CriticalDamageBonus=0;
        // Additive speed increment; Draw retains the equivalent duration factor.
        double DrawSpeedBonus=0;
        double RhythmWindowBonus=0;
        double PiercingDamage=1;
        double MagicDamage=1, ManaCost=1;
    } Bow;
    FMeleeModifiers Melee;
    FToolModifiers Tool;
    FShieldModifiers Shield;
    FWeaponHandling Handling;
    double ADS=0.3, ADSPercent=0, ADSSeconds=0, Recoil=100, Shake=100, RecoilMultiplier=1, ShakeMultiplier=1, StabilityMultiplier=1;
    // 武器自带的稳定系数（1 = 参考枪）：连点扩散增速/上限、移动与滞空的后坐力放大、水平后坐力缩放。
    double SpreadGrowth=1, RecoilLoad=1, HorizontalRecoil=1;
    // 空仓换弹时长系数（1 = 不调整）。小于 1 时动作按比例加速播放，不裁剪动画。
    double EmptyReloadMult=1;
    double M24BoltDurationScale=1.;
    double FirearmMagicFromPhysical=0.;
    double FirearmShotDamageMultiplier=1., FirearmPhysicalDamageMultiplier=1.;
    double FirearmPhysicalAttackMultiplier=1.;
    double FirearmArmorPenetration=0.;
    bool bSemiAutoOnly=false;
    double FirearmCriticalDamageBonus=0, CriticalStunSeconds=0;
    double Interval=0.13, Reload=1.5, EmptyReload=1.5, Speed=90, Range=40, Spread=1, Damage=25;
    int32 Capacity=30, ActiveParts=0;
    int32 BurstCount=1;
    double BurstDelay=0; // Last shot to next permitted trigger, seconds.
    double BurstCycle(double ShotInterval) const {return (BurstCount-1)*ShotInterval+FMath::Max(ShotInterval,BurstDelay);}
    // Firearm unholster speed: additive bonus, +1 means twice the speed.
    double EquipSpeedBonus=0;
    double EquipRate() const {return FMath::Max(.05,1.+EquipSpeedBonus);}
};
struct FGunsmithOption
{
    FGunsmithStats::FBowModifiers Bow;
    TSharedPtr<FJsonObject> BowVisual;
    FMeleeModifiers Melee;
    FToolModifiers Tool;
    FShieldModifiers Shield;
    TArray<FString> CompatibleWeapons;
    FString Id, Name, Description;
    /** 数值改造先行时如实说明当前外观归属；空串表示沿用本槽 factory 外形。 */
    FString Appearance;
    FString RequiredItem;
    int32 RequiredCount=0;
    TArray<TPair<FString,int32>> Effects;
    // Conditional mechanics are independent of the permanent numeric cards.
    TArray<FString> SpecialEffects;
    void ReadSpecialEffects(const TSharedPtr<FJsonObject>& Data)
    {
        const TArray<TSharedPtr<FJsonValue>>* Lines=nullptr;
        if(Data->TryGetArrayField(TEXT("special_effects"),Lines))
            for(const auto& Line:*Lines)SpecialEffects.Add(Line->AsString());
    }
    // EmptyReload defaults to Reload, so an option only needs the extra catalog
    // key (empty_reload_mult) when normal and empty reload must differ.
    double ADS=0, ADSSeconds=0, Recoil=1, Shake=1, Stability=1, Speed=1, Interval=1, Spread=1, Range=1, Reload=1, EmptyReload=1;
    int32 Magazine=0;
    double FirearmMagicFromPhysical=0.;
    double FirearmShotDamageMultiplier=1., FirearmPhysicalDamageMultiplier=1.;
    double FirearmPhysicalAttackMultiplier=1.;
    double FirearmArmorPenetration=0.;
    bool bSemiAutoOnly=false;
    double FirearmCriticalDamageBonus=0, CriticalStunSeconds=0;
    double EquipSpeedBonus=0;
};
/**
 * 武器特殊性质：工具提示「特殊性质」段的一行。
 * Icon 决定这一行的颜色（见 ColdSteelItemTooltipLayout 的 TraitColor），
 * 所以新增武器只要在目录里写 traits，不必改 UI 代码。
 * 取值：special（特殊攻击）/ magic（魔法）/ mechanic（机制）/ drawback（代价）/ neutral。
 * 数据直接从目录的 FGunsmithWeapon::Source 读，不额外缓存。
 */
struct FGunsmithTrait
{
    FString Icon, Text;
};
struct FGunsmithWeapon
{
    FString Id, Model, Name, Ammo;
    /** 目录显式声明该枪命中会造成硬直；缺省 false = 枪械默认不硬直。 */
    bool bHitStagger = false;
    /** 目录显式声明该枪命中会造成韧性伤害；缺省 false = 枪械默认不削韧（2026-10-19 用户规则）。 */
    bool bToughnessDamage = false;
    /** 目录显式声明该枪只在有效射程内削韧（霰弹枪，2026-10-19 用户规则）；缺省 false = 射程外也照常削韧。 */
    bool bToughnessRangeLimited = false;
    TArray<FString> Allowed;
    TMap<FString,TArray<FGunsmithOption>> Options;
    FGunsmithStats Base;
    TSharedPtr<FJsonObject> Source;
};
DECLARE_MULTICAST_DELEGATE(FGunsmithChanged);
/** Draft is transient. Persistent parts belong exclusively to an inventory instance. */
UCLASS()
class FPSGAME_API UGunsmithSystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()
public:
    virtual void Initialize(FSubsystemCollectionBase&) override;
    virtual void Deinitialize() override;
    const FGunsmithWeapon* Weapon(const FString& Definition) const;
    FString CategoryLabel(const FString& Definition,const FString& Slot) const;
    // Weapon remains the firearm contract used by ammunition and combat callers.
    const FGunsmithWeapon* ModifiableWeapon(const FString& Definition) const;
    static bool UsesFreePartReceipts(const FString& Definition);
    bool IsMelee(const FString& Definition) const {return MeleeWeapons.Contains(Definition);}
    /** 采集工具（伐木斧、矿镐）：走工具四栏目录，不套用剑类连击／格挡口径。 */
    bool IsTool(const FString& Definition) const {return ToolWeapons.Contains(Definition);}
    /** 副手盾牌（小圆盾等）：走盾牌四槽目录，在铁匠改造台改装。 */
    bool IsShield(const FString& Definition) const {return ShieldWeapons.Contains(Definition);}
    bool IsStaff(const FString& Definition) const {return StaffWeapons.Contains(Definition);}
    bool IsBow(const FString& Definition) const {return BowWeapons.Contains(Definition);}
    /** Resolve a transient visual recipe; draft parts never mutate the equipped item. */
    FColdSteelItem ResolveBowVisual(const FColdSteelItem& Item,const FGunsmithParts* Parts=nullptr) const;
    const FGunsmithOption* Option(const FString& Definition,const FString& Slot,const FString& Id) const;
    FGunsmithParts Installed(const FColdSteelItem&) const;
    FGunsmithParts Normalize(const FString& Definition,const FGunsmithParts&) const;
    FGunsmithStats Calculate(const FString& Definition,const FGunsmithParts&,bool bUnsupportedForegrip=false,const FString* ExcludeForComparison=nullptr) const;
    // Shotgun pellet cone only; hip aiming jitter remains a separate attribute.
    double PelletSpreadMultiplier(const FString& Definition,const FGunsmithParts& Parts) const;
    bool HasUnsupportedForegrip(const FColdSteelItem& Item) const;
    FGunsmithStats CalculateItem(const FColdSteelItem& Item,const FGunsmithParts&) const;
    bool Begin(const FString& Instance);
    bool Select(const FString& Slot,const FString& OptionId);
    FString OptionLockReason(const FString& Slot,const FString& OptionId) const;
    bool Apply();
    bool CanApply(FString& Reason) const;
    bool PreparePartMaterials(FColdSteelProfile& State,FString& Reason) const;
    FString ApplyFeedback() const;
    void Undo();
    void Close();
    /**
     * 工具强化草稿等级（阶段 1-C）：0＝无草稿，非 0＝「应用」时要写进物品 Data 的 `tool_enhance_level`。
     * 这是**瞬时草稿**，与 `Preview` 同寿命：不写进 `gunsmith_parts`，不进 `NormalizeProductionState`
     * 的刷新白名单，`Undo`／`Close` 一律丢弃。规则为逐级 +1：只接受 `Current+1`，其余拒绝。
     */
    bool SetDraftEnhanceLevel(int32 Level);
    int32 DraftEnhanceLevel() const {return DraftEnhanceLevelValue;}
    /** 当前实例的出厂／已安装等级；不在工具工作台时返回 0。 */
    int32 CurrentEnhanceLevel() const;
    /** 逐级 +1 检查：OutNextLevel＝当前+1；已满级或无当前实例时为 false。 */
    bool CanEnhanceNow(int32& OutNextLevel) const;
    int32 Pending() const;
    bool IsOpen() const {return bOpen;}
    const FString& Instance() const {return InstanceId;}
    const FString& Definition() const {return DefinitionId;}
    const FGunsmithParts& Draft() const {return Preview;}
    const FString& Message()const{return Status;}
    const TArray<FString>& Slots() const{return SlotKeys;}
    const TArray<FString>& Categories()const{return CategoryNames;}
    const TArray<FString>& Defaults()const{return DefaultNames;}
    const TArray<FString>& Slots(const FString& Definition) const;
    const TArray<FString>& Categories(const FString& Definition) const;
    const TArray<FString>& Defaults(const FString& Definition) const;
    FGunsmithChanged OnChanged;
    TSharedPtr<FJsonObject> Catalog;
private:
    TMap<FString,FGunsmithWeapon> Weapons;
    TMap<FString,FGunsmithWeapon> MeleeWeapons;
    // 采集工具独立成表：四栏目录、数值口径与剑类不同，避免 IsMelee 的剑类分支误覆盖工具。
    TMap<FString,FGunsmithWeapon> ToolWeapons;
    TMap<FString,FGunsmithWeapon> BowWeapons;
    TArray<FString> BowSlotKeys,BowCategoryNames,BowDefaultNames;
    void LoadBowCatalog();
    void LoadStaffCatalog();
    TMap<FString,FGunsmithWeapon> StaffWeapons;
    TArray<FString> StaffSlotKeys,StaffCategoryNames,StaffDefaultNames;
    TArray<FString> MeleeSlotKeys,MeleeCategoryNames,MeleeDefaultNames;
    void LoadMeleeCatalog();
    void LoadWarhammerCatalog();
    TArray<FString> ToolSlotKeys,ToolCategoryNames,ToolDefaultNames;
    void LoadToolCatalog();
    TMap<FString,FGunsmithWeapon> ShieldWeapons;
    TArray<FString> ShieldSlotKeys,ShieldCategoryNames,ShieldDefaultNames;
    void LoadShieldCatalog();
    TArray<FString> SlotKeys,CategoryNames,DefaultNames;
    TArray<FString> RSHSlotKeys,RSHCategoryNames,RSHDefaultNames;
    FGunsmithParts Preview, Original;
    int32 DraftEnhanceLevelValue=0;
    FString InstanceId, DefinitionId, Status;
    bool bOpen=false;
};
