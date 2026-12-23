#pragma once
#include "CoreMinimal.h"

struct FGunsmithOption;

/**
 * 全游戏改造件统一文案与术语格式化引擎（Docs/UI/modification-part-copy-standard-20261223.md）。
 *
 * 职责：
 * 1. 自动从真实 stats 补齐缺失的常驻数值行（弓全 25 项、近战常驻数值符文等）；
 * 2. 统一术语、正负号（ASCII +/-）、空格（<术语> <±数值><单位>）与收益色方向；
 * 3. 提供统一的 `Effects` 键值拆分与 `SpecialEffects`（标题｜说明）解析接口，
 *    确保物品浮窗、改造台详情、改造台选件卡三端 100% 同源同构。
 */
namespace ColdSteelGunsmithText
{
enum class EOptionDomain : uint8
{
    Firearm,
    Bow,
    Melee,
    Shield,
    Staff,
    Tool
};

/** 将数字格式化为无多余 .0 的紧凑文本（最多保留 MaxDecimals 位小数）。 */
FPSGAME_API FString FormatCompactNumber(double Value, int32 MaxDecimals = 1);

/** 生成标准百分比修正词条：`<规范术语> <±数值>%` + 收益方向 (+1 / -1)。 */
FPSGAME_API TPair<FString, int32> FormatPercent(const TCHAR* Label, double DeltaPercent, bool bLowerBetter = false);

/** 从倍率（1.0 = 不变）生成标准百分比修正词条；若变化小于 0.05% 则返回空串。 */
FPSGAME_API TPair<FString, int32> FormatMultiplier(const TCHAR* Label, double Multiplier, bool bLowerBetter = false);

/** 生成标准绝对值/增量修正词条：`<规范术语> <±数值><单位>` + 收益方向。 */
FPSGAME_API TPair<FString, int32> FormatFlat(const TCHAR* Label, double DeltaValue, const TCHAR* Unit, bool bLowerBetter = false, int32 MaxDecimals = 1);

/** 按 bow-gunsmith 实算字段为弓改造件生成完整标准化的 Effects 列表。 */
FPSGAME_API void PopulateBowEffects(FGunsmithOption& Option);

/** 为缺少 Effects 但含有常驻数值的近战/战锤部件补齐标准化 Effects。 */
FPSGAME_API void PopulateMissingMeleeEffects(FGunsmithOption& Option);

/** 在目录加载阶段归一化单个改造件的 Effects 与 SpecialEffects（兜底防漂移）。 */
FPSGAME_API void NormalizeOption(FGunsmithOption& Option, EOptionDomain Domain);

/**
 * 将标准词条 `"物理伤害 +12%"` / `"弹匣容量 +10 发"` / `"射击间隔 430 ms"` 拆分为
 * `{OutLabel, OutValue}` 供两列对齐渲染；无法拆出数值尾时返回 false。
 */
FPSGAME_API bool SplitEffectPair(const FString& EffectText, FString& OutLabel, FString& OutValue);

/**
 * 将特殊效果条目拆分为 `{OutTitle, OutBody}`。
 * 优先按标准全角竖线 `｜`（兼容半角 `|`）拆分；若缺竖线但有短前缀 `：`（≤12 字），自动回退拆分。
 */
FPSGAME_API bool SplitSpecialEffect(const FString& Raw, FString& OutTitle, FString& OutBody);
}
