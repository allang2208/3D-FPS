#pragma once
#include "CoreMinimal.h"

// Shared player-facing vocabulary for tooltip summaries, details and workbenches.
// Labels describe the statistic; attack/charge conditions belong in the scope text.
// Do not merge different measurements (flight limit vs full-damage range, angle vs multiplier).
namespace ColdSteelWeaponText
{
inline constexpr const TCHAR* CombatParameters=TEXT("战斗参数");
inline constexpr const TCHAR* TotalDamage=TEXT("武器总伤害");
inline constexpr const TCHAR* BasePhysical=TEXT("基础物理伤害");
inline constexpr const TCHAR* AddedPhysical=TEXT("附加物理伤害");
inline constexpr const TCHAR* AddedMagic=TEXT("附加魔法伤害");
inline constexpr const TCHAR* BaseDamageModifier=TEXT("基础伤害");
inline constexpr const TCHAR* ForgeQuality=TEXT("锻造品质");
inline constexpr const TCHAR* ForgeDamageModifier=TEXT("锻造伤害修正");
inline constexpr const TCHAR* AttackInterval=TEXT("攻击间隔");
inline constexpr const TCHAR* AttackSpeed=TEXT("攻击速度");
inline constexpr const TCHAR* AttackSpeedMultiplier=TEXT("攻击速度倍率");
inline constexpr const TCHAR* StaminaCost=TEXT("体力消耗");
inline constexpr const TCHAR* BlockStaminaCost=TEXT("格挡体力消耗");
inline constexpr const TCHAR* AttackDistance=TEXT("最大攻击距离");
inline constexpr const TCHAR* ADS=TEXT("开镜耗时");
inline constexpr const TCHAR* EquipSpeedBonus=TEXT("拔出速度加成");
inline constexpr const TCHAR* ProjectileSpeed=TEXT("子弹速度");
inline constexpr const TCHAR* Capacity=TEXT("弹匣容量");
inline constexpr const TCHAR* Ammo=TEXT("弹药");
inline constexpr const TCHAR* AmmoEffect=TEXT("弹种效果");
inline constexpr const TCHAR* AmmoAdjustedDamage=TEXT("弹药修正后伤害");
inline constexpr const TCHAR* DrawTime=TEXT("拉弓耗时");
inline constexpr const TCHAR* RhythmWindow=TEXT("节拍判定窗口");
inline constexpr const TCHAR* NockTime=TEXT("搭箭耗时");
inline constexpr const TCHAR* BowChargeStamina=TEXT("持续拉弓耗体");
inline constexpr const TCHAR* Sway=TEXT("瞄准晃动强度");
inline constexpr const TCHAR* HipSpreadAngle=TEXT("腰射散布半角");
inline constexpr const TCHAR* HipSpreadMultiplier=TEXT("腰射散布倍率");
inline constexpr const TCHAR* PelletSpreadMultiplier=TEXT("弹丸散布倍率");
inline constexpr const TCHAR* EffectiveRange=TEXT("有效射程");
inline constexpr const TCHAR* Reload=TEXT("普通换弹");
inline constexpr const TCHAR* EmptyReload=TEXT("空仓换弹");
inline constexpr const TCHAR* CriticalChance=TEXT("暴击率");
inline constexpr const TCHAR* CriticalBonus=TEXT("暴击伤害");
// 同一数值在主卡、改造合计卡和核心属性摘要三处共用一个名字；改措辞只改这里。
inline constexpr const TCHAR* RecoilIndex=TEXT("后坐力指数");
inline constexpr const TCHAR* Stability=TEXT("枪械稳定性");
inline constexpr const TCHAR* ToughnessMultiplier=TEXT("韧性伤害倍率");
inline constexpr const TCHAR* MagicCostMultiplier=TEXT("魔法值消耗倍率");
inline constexpr const TCHAR* EquipmentMagicAttack=TEXT("装备魔攻");
inline constexpr const TCHAR* MagicAttackFormula=TEXT("魔攻计算公式");
inline constexpr const TCHAR* EnhancedMagicAttackFormula=TEXT("强化后魔攻公式 · L=强化等级");
inline constexpr const TCHAR* CastSpeed=TEXT("施法速度");
inline constexpr const TCHAR* ManaCost=TEXT("魔法消耗");
inline constexpr const TCHAR* Focus=TEXT("专注");
inline constexpr const TCHAR* EnhancementLimit=TEXT("强化上限");
inline constexpr const TCHAR* PhysicalDefense=TEXT("物理防御");
inline constexpr const TCHAR* MagicDefense=TEXT("魔法防御");
inline constexpr const TCHAR* ShieldBlockReduction=TEXT("防御时伤害减免");
inline constexpr const TCHAR* ParrySeconds=TEXT("弹反判定时间");
inline constexpr const TCHAR* ParryStunSeconds=TEXT("弹反眩晕时间");
inline constexpr const TCHAR* ShieldGuardMoveSpeed=TEXT("防御时移动速度");
inline constexpr const TCHAR* ShieldGuardRaiseSpeed=TEXT("举盾与收盾速度");
inline constexpr const TCHAR* ShieldGuardStamina=TEXT("防御体力消耗");
inline constexpr const TCHAR* ShieldParryWindow=TEXT("弹反窗口时间");
inline constexpr const TCHAR* PhysicalDefenseFormula=TEXT("物理防御公式 · L=强化等级");
inline constexpr const TCHAR* MagicDefenseFormula=TEXT("魔法防御公式 · L=强化等级");
inline constexpr const TCHAR* RuneVulnerability=TEXT("剑刃攻击命中魔法易伤");
inline constexpr const TCHAR* CooldownReducePerHit=TEXT("近战命中额外减少魔法冷却");
inline constexpr const TCHAR* QuickCombatHitMode=TEXT("快速近战命中方式");
inline constexpr const TCHAR* QuickCombatBleed=TEXT("快速近战流血");
inline constexpr const TCHAR* TigerRoarToughnessTaken=TEXT("虎啸·目标受到韧性伤害");
inline constexpr const TCHAR* TigerRoarDuration=TEXT("虎啸持续时间");
inline constexpr const TCHAR* QuickCombatPhysicalVulnerability=TEXT("快速近战·目标物理易伤");
inline constexpr const TCHAR* PhysicalVulnerabilityDuration=TEXT("物理易伤持续时间");
inline constexpr const TCHAR* ClovenPhysicalDamage=TEXT("承锋重击物理伤害");
inline constexpr const TCHAR* ClovenToughnessDamage=TEXT("承锋重击韧性伤害");
inline constexpr const TCHAR* ParryClovenKeep=TEXT("成功弹反保留时间");
inline constexpr const TCHAR* HarvestYieldMultiplier=TEXT("采集产出倍率");
inline constexpr const TCHAR* HarvestDistance=TEXT("采集距离");
inline constexpr const TCHAR* HarvestRadius=TEXT("命中宽容半径");
inline constexpr const TCHAR* BowScope=TEXT("按当前角色、强化和改造计算；弓以满弓单箭为准，武器总伤害已计满弓蓄力倍率。普通拉弓与穿心箭共用拉弓速度。体力分别显示单次出箭与每秒持续拉弓消耗；拉弓暂停自然回体，耗尽收弓不射箭。未计弹种倍率、穿心箭倍率、暴击和目标防御；腰射散布取站立静止值。");
}
