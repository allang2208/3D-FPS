#pragma once
#include "CoreMinimal.h"
#include "../UI/ColdSteelInventoryTypes.h"

/**
 * 采集工具（伐木斧、矿镐）强化金属材质阶梯目录（`ColdSteelData/tool-enhance.json`）。
 *
 * 与奥术强化系统（`UColdSteelEnhancementSystem`）统一走标准 `enhanceLevel`（0..5，上限 5 级）：
 * - 矿镐（`tool_pickaxe`）：+0 石头 → +1 铁 → +2 铜 → +3 银 → +4 铂金 → +5 金，
 *   并按 `tool_tracks.tool_pickaxe` 读取专属强化消耗（总计为常规武器 +15 的 50%）。
 * - 伐木斧（`tool_axe`）：沿用通用 `levels` 阶梯。
 */
struct FToolEnhanceLevel
{
    int32 Level=0;
    FString Id,Name,Description;
    /** 工具定义 ID（`tool_axe`／`tool_pickaxe`）→ 金属槽材质实例路径。 */
    TMap<FString,FString> Materials;
    /** 专属强化消耗（>0 时覆盖通用公式；0 表示沿用奥术强化默认公式）。 */
    int64 CostStones=0;
    int64 CostSouls=0;
    /** 伐木斧两段式高级木芯掉落：第一段总触发概率（0..1）与第二段阶级权重表（有序）。 */
    double WoodCoreDropChance=0.;
    TArray<TPair<FString,double>> WoodCoreWeights;
};

namespace ColdSteelToolEnhance
{
    /** 通用等级阶梯（0..5）。目录缺失时为空。 */
    const TArray<FToolEnhanceLevel>& Levels();
    /** 按工具定义取专属等级阶梯（如 `tool_pickaxe` 的 石→铁→铜→银→铂金→金）；未配置专属轨时回退 `Levels()`。 */
    const TArray<FToolEnhanceLevel>& LevelsForDefinition(const FString& Definition);
    /** 该工具定义是否纳入外观强化目录（仅伐木斧／矿镐；不含铁铲）。 */
    bool SupportsDefinition(const FString& Definition);
    /** 该物品实例是否支持外观强化。 */
    bool Supports(const FColdSteelItem& Item);
    /** 强化上限＝目录最高等级（5）；目录缺失时回退 5。 */
    int32 MaxLevel();
    /** 目录 `metal_slot`，缺省 `Metal`。按槽名找材质索引，不按固定索引。 */
    FString MetalSlotName();
    /** 按强化等级（0..5）取通用条目；没有该等级返回空。 */
    const FToolEnhanceLevel* Find(int32 Level);
    /** 按工具定义与强化等级（0..5）取条目；优先读专属轨。 */
    const FToolEnhanceLevel* FindForDefinition(const FString& Definition,int32 Level);
    /** 物品当前强化等级：读奥术强化系统的 `enhanceLevel`，夹在 [0,MaxLevel]。 */
    int32 Level(const FColdSteelItem& Item);
    /** 是否仍可继续强化：仅当 `enhanceLevel < MaxLevel` 时为真，OutNextLevel＝enhanceLevel+1。 */
    bool CanEnhance(const FColdSteelItem& Item,int32& OutNextLevel);
    /** 金属槽材质路径；LevelOverride<0 时用实例等级。找不到返回空串＝保持现有材质。 */
    FString MetalMaterialPath(const FColdSteelItem& Item,int32 LevelOverride=-1);
    /** 通用等级中文名；没有该等级返回空。 */
    FString LevelName(int32 Level);
    /** 按工具定义取等级中文名（优先专属轨）。 */
    FString LevelNameForDefinition(const FString& Definition,int32 Level);
    /** 按物品实例取等级中文名；LevelOverride<0 时用实例等级。 */
    FString LevelName(const FColdSteelItem& Item,int32 LevelOverride=-1);
    /** 读取该工具升级到 TargetLevel 的专属强化石与灵魂消耗；未配置专属消耗时返回 false。 */
    bool CustomCostForLevel(const FColdSteelItem& Item,int32 TargetLevel,int64& OutStones,int64& OutSouls);
    /** 读取指定工具与强化等级的第一段高级木芯总掉率（0..1）。 */
    double WoodCoreDropChance(const FString& Definition,int32 Level);
    /** 读取指定工具与强化等级的第二段木芯池内占比摘要（例如「铁木 30% / 赤纹 28% / …」；未解锁返回空）。 */
    FString WoodCorePoolSummary(const FString& Definition,int32 Level);
    /**
     * 服务端权威两段式木芯掉落判定（仅砍倒完整树木调用）：
     *   1) 先以第一段总掉率判定是否掉落木芯；
     *   2) 若命中，再按强化等级对应的第二段权重表抽取具体木芯 ID（基础数量 1）；
     *   3) 若已产出木芯且佩戴幸运挂饰（BonusHarvestChance>0），再以相同概率额外追加 +1 块同款木芯。
     */
    FString RollWoodCoreDrop(const FString& Definition,int32 Level,double BonusHarvestChance,int32& OutCount);
}
