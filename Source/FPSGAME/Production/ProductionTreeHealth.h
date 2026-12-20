#pragma once
#include "CoreMinimal.h"

struct FProductionResource;
struct FProductionToolStats;

/**
 * 树木生命值（2026-09-25 用户要求：树木像怪物一样有血量，斧头按伤害扣血，血量归零才倒下）。
 *
 * 口径（唯一权威，浮窗、图鉴、提示栏与结算都读这里，不各自换算）：
 *  - 生命上限 ＝ 树种基础生命（A–D）× 实例尺寸系数；尺寸系数由候选点缩放（.68–1.08）映射到 .85–1.25；
 *  - 一次挥砍的伐木伤害 ＝ 工具伤害面板（含改造、附魔与角色物攻）× 「所需有效命中」改造折算倍率。
 *    出厂 3 挥改成 2 挥（`harvest_hits_add=-1`）即 ×1.5，形态上等于多打半次；
 *  - 树不吃暴击与弱点，挥砍数与提示栏一致，不做随机浮动；
 *  - 剩余生命以**比例**存进角色档：调整基础生命不会作废旧档，也不需要迁移遍历。
 *
 * 只有树木与岩块走生命值口径（2026-09-30 起岩块同样按伤害扣血，命中数结算退役；
 * 表土仍按「一挥一层」的固定挖掘）。结算分支按 `MaxHealth>0` 分流。
 *
 * 性能：全部是常量表与一次 CVar 读取，不新增 Actor、Tick、射线、资源加载或存档往返；
 * 调用点只有「一次挥砍」与「0.15 s 一次的瞄准提示」。
 */
namespace ProductionTreeHealth
{
    /** 树种基础生命（TreeVariant：黑杨 0–3，山毛榉 4–7）。 */
    FPSGAME_API double BaseHealth(int32 Variant);
    /** 树木生命上限（≥1，已含尺寸系数与整体倍率）。非树木资源不会调用本函数。 */
    FPSGAME_API double MaxHealth(const FProductionResource& Resource);
    /**
     * 树桩生命上限（2026-09-28 用户要求"树桩也有生命数值，砍尽掉一块木材"）：
     * ＝ 同一棵树立满了生命的一半，出厂斧 A 树桩 2 挥、D 树桩 2–3 挥。
     * 进度按比例存 `FColdSteelTreeGrowth::StumpHealthRatio`，与树一样调参不废旧档。
     */
    FPSGAME_API double StumpMaxHealth(const FProductionResource& Resource);
    /**
     * 一米标准岩生命 60。地表采集使用实例尺寸，矿洞的临时魔晶仍由矿种定义基础生命。
     */
    FPSGAME_API double RockMaxHealth();
    /** 按矿种分级返回岩块/矿脉生命上限（""/"stone"=60, iron/copper=75, silver=95, gold=115）。 */
    FPSGAME_API double RockMaxHealthForOre(const FString& OreDefinition);
    /** 地表实际尺寸（厘米）与矿物硬度共同决定生命值。 */
    FPSGAME_API double RockHealthForSize(const FVector& Size,const FString& OreDefinition);
    /** 采集面板和实际结算共用。矿镐已与自卫伤害共用同一条伤害公式，伐木斧保持原公式。 */
    FPSGAME_API double StrikeDamage(const FProductionToolStats& Stats);
    /** 矿种对应的矿镐推荐强化等级（石块/魔晶矿=0，铁=1，铜=2，银=3，铂金=4，金=5）。 */
    FPSGAME_API int32 OreRequiredPickaxeLevel(const FString& OreDefinition);
    /** 解析目标资源所需的最高矿镐强化等级（石块与魔晶矿为 0，全镐 100% 伤害）。 */
    FPSGAME_API int32 ResourceRequiredPickaxeLevel(const FProductionResource& Resource,FString* OutOreDefinition=nullptr);
    /** 低级矿镐开采高阶矿脉按跨档数逐步减半：OreTier <= ToolEnhanceLevel 为 1.0，否则 0.5^(OreTier-ToolEnhanceLevel)。 */
    FPSGAME_API double PickaxeTierDamageMultiplier(int32 ToolEnhanceLevel,int32 OreTier);
    /** 目标资源实打采矿/伐木伤害（对矿镐自动叠乘越级矿脉减半倍率，最低 1 点）。 */
    FPSGAME_API double StrikeDamageForResource(const FProductionToolStats& Stats,const FProductionResource& Resource,double* OutTierMultiplier=nullptr,int32* OutRequiredLevel=nullptr);
    /** Legacy hit-count adjustment expressed as its actual harvest damage multiplier. */
    FPSGAME_API double HitCountDamageMultiplier(int32 HitsAdd);
    /** 剩余生命还要几挥（向上取整，至少 1；生命已归零返回 0）。 */
    FPSGAME_API int32 SwingsToFell(double RemainingHealth,double Damage);
    /** 树木生命值整体倍率（CVar `fps.Harvest.TreeHealthScale`，默认 1）：调平衡不用重编译。 */
    FPSGAME_API double HealthScale();
    /** 岩块生命值整体倍率（CVar `fps.Harvest.RockHealthScale`，默认 1）：调平衡不用重编译。 */
    FPSGAME_API double RockHealthScale();
}
