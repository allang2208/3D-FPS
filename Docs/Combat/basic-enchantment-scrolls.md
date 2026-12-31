# 基础通用附魔卷轴

统一名称自 2026-12-30 使用。一个系列按稀有度分六档，名称末尾加全角括号和罗马数字，例如「轻便的（Ⅲ）」。每档有独立的附魔 ID 和物品 ID。各系列仍有自己的适用范围。卷轴与同槽位原词缀互斥，换档或换系列后只保留新前缀，后缀不变。

| 稀有度 | 后缀数字 | 锋利的 · 暴击率 | 保养精良的 · 强化公式系数 | 轻便的 · 攻击速度 | 灵活的 · 换弹速度 | 魔法粉尘/次 | 灵魂/张 |
|---|---|---:|---:|---:|---:|---:|---:|
| 普通 | Ⅰ | +5% | ×1.02 | +3% | +3% | 100 | 500 |
| 精良 | Ⅱ | +10% | ×1.04 | +6% | +6% | 200 | 1,000 |
| 稀有 | Ⅲ | +15% | ×1.06 | +9% | +9% | 400 | 2,000 |
| 史诗 | Ⅳ | +20% | ×1.08 | +12% | +12% | 800 | 4,000 |
| 神话 | Ⅴ | +30% | ×1.10 | +15% | +15% | 1,600 | 8,000 |
| 传说 | Ⅵ | +40% | ×1.12 | +18% | +18% | 3,200 | 16,000 |

## 适用范围与数值

- [锋利的](enchant-sharp-ranks-20261230.md) 使用 `sharp`，仅剑类武器。[保养精良的](enchant-well-maintained-20261230.md) 使用 `wellMaintained`，对武器、盾牌和有对应公式的装备生效。
- **轻便的**使用 `lightweight`、限制键 `melee`、效果键 `meleeAttackSpeedBonus`。只提高该近战武器的攻击速度。[普通近战](../../Source/FPSGAME/Weapons/MeleeWeaponStats.cpp) 与 [战锤和破军握把](../../Source/FPSGAME/Production/ProductionToolStats.cpp) 均在已有攻速上限前计算。左右手按各自实例取值。不单独加快重击蓄力、武技、施法、枪械射速或采集动作。沿用[武技独立时钟](../Skills/martial-skill-independent-speed-20261012.md)。
- **灵活的**使用 `nimble`、限制键 `firearm`、效果键 `firearmReloadSpeedBonus`。同时加快普通和空仓换弹，按当前枪械实例结算。双持手枪分手计算，枪塔只继承装上去的枪的附魔。见[换弹来源与计算示例](firearm-reload-speed-20261230.md)。
- 两组卷轴均存储 0.03～0.18 的小数增量。轻便的沿用近战攻速计算。灵活的和敏捷、技能、装备等换弹速度增量相加，配件修正后耗时除以 1 加总增量。单独使用传说档且没有其他加成时，新耗时约为原耗时的 84.75%。

## 鞋子、枪弓与魔法用品

版本 `SwiftSightMana_20261230`。三组共 18 张，均为前缀，名称、售价、消耗、拾取模型、占格、掉落与同级卷轴一致。附魔台、装备详情和图鉴使用相同的限制名称。

| 稀有度 | 极速的 · 移动速度 | 具有远见的 · 有效射程 | 魔力充沛的 · 魔法技能冷却 |
|---|---:|---:|---:|
| 普通（Ⅰ） | +2% | +10% | -4% |
| 精良（Ⅱ） | +4% | +15% | -8% |
| 稀有（Ⅲ） | +6% | +20% | -12% |
| 史诗（Ⅳ） | +8% | +25% | -16% |
| 神话（Ⅴ） | +10% | +30% | -20% |
| 传说（Ⅵ） | +12% | +35% | -24% |

- **极速的**使用 `swift` 和 `enchant_scroll_swift`，限 `boots` 鞋子。通过 `moveSpeedPercent` 与其他装备移动速度增量相加，随[角色移动倍率](../../Source/FPSGAME/Combat/ColdSteelFormulaBonuses.cpp)作用于步行、冲刺、开镜移动及蹲行。放在背包内不生效。
- **具有远见的**使用 `farsighted` 和 `enchant_scroll_farsighted`，限 `firearmOrBow` 枪械或弓。`effectiveRangeBonus` 乘在本件有效射程上，保持原配件、弹药、弹速和伤害规则。射程 100 m 的武器单独使用传说档时有效射程为 135 m。沿用[枪械实例](../../Source/FPSGAME/Weapons/GunsmithSystem.cpp)、[双持](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp)、[服务端发射快照](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp)、[弓箭数值](../../Source/FPSGAME/Weapons/Bow/BowStats.cpp)与[实际弓箭装备](../../Source/FPSGAME/Weapons/Bow/BowEquipment.cpp)的计算路径。弓箭的下坠起点与伤害衰减距离共用射程。枪塔按装入的枪械取值。
- **魔力充沛的**使用 `manaRich` 和 `enchant_scroll_mana_rich`，限 `staffOrSpellbook` 法杖或魔法书。`equippedSpellCooldownPercent` 按负数记录。当前法杖与有效副手魔法书的加成在装备冷却项相加，备用组与锁定副手不计。两件传说档合计 -48%，单独作用于 10 s 基础冷却时为 5.2 s。其他冷却修正与[原冷却下限](../../Source/FPSGAME/Skills/ColdSteelSpellCrafting.h)沿用原规则，不影响武技冷却、魔法消耗或施法速度。
- [工作台限制](../../Source/FPSGAME/UI/ColdSteelEnhancementSystem.cpp)、[公共效果字段](../../Source/FPSGAME/Combat/BasicScrollEffects.h)、[中文词表](../../Source/FPSGAME/Items/ItemDisplayTerms.h)和[游戏设计数据库](../Database/README.md)为维护入口。[改前清单](F:/FPSGAMEData/ArtProduction/Enchantments/SwiftSightMana_20261230/before.json) 和 [阶段文件处理记录](../Publication/OutpostRelease_20261231/README.md)。新增头文件为 `Source/FPSGAME/Combat/BasicScrollEffects.h`。未进行游戏或联机测试。

## 新增系列的工作流

1. 在 [enhancement.json](../../Content/ColdSteelData/enhancement.json) 的各档写入稳定的 `series`、数字 `rank`（1～6）、独立 `id`、`item`、`slot`、`restriction`、`dust`、结构化 `description` 和 `effects`。系列首档保留基础 ID，Ⅱ～Ⅵ 的附魔 ID 追加 2～6，物品 ID 追加 `_2`～`_6`。例如 `nimble3` 对应 `enchant_scroll_nimble_3`。
2. 在 [items.json](../../Content/ColdSteelData/items.json) 同步名称、说明、`rarity`、`grade`、`scroll_id`、`price` 和 `sell_souls`。按[稀有度和经济标准](../Database/README.md#附魔卷轴出售所得与附魔消耗)消耗 1 张卷轴及魔法粉尘，出售获得灵魂。沿用编绳卷轴 `/Game/Items/MagicScroll/Woven/SM_WovenScroll`、1×2 占格、99 叠放和既有图标。
3. 登记 [提示索引](../../Content/ColdSteelData/tooltip-reference.json) 和 [地牢掉落](../../Content/ColdSteelData/dungeon_loot.json)。深度 4～7 仅普通档，权重 2。深度 8 起六档权重 2、3、2、1、1、1，每次 1 张。[矿工](../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)含六档，[天文台](../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h)按等级含Ⅰ～Ⅴ。保留女巫小屋独立旧池。
4. 将效果接入对应实例的实算、强化台对比和装备浮窗。沿用现有服务器重报价、扣料、保存与镜像流程。避免把武器专属的速度增量写入全身装备累加键。
5. 在[设计库生成脚本](../../Tools/DesignDatabase/build_game_database_xlsx.py)登记新效果的中文名称和单位。03 总表的 T、U 列筛选卷轴类型与系列键，03E 保留原始值和标准显示值。更新[制作索引](../Production/README.md)并依项目规则运行改造件与附魔文案门禁。

本批 `BasicSpeed_20261230` 的 D 盘工程入口 `Content/ColdSteelData` 指向 `F:/FPSGAMEData/Content/ColdSteelData/`。[恢复清单](F:/FPSGAMEData/ArtProduction/Enchantments/BasicSpeed_20261230/before.json) 和 [阶段文件处理记录](../Publication/OutpostRelease_20261231/README.md)。新增头文件为 [WeaponSpeedEnchantments.h](../../Source/FPSGAME/Weapons/WeaponSpeedEnchantments.h) 和 [FirearmReloadFactors.h](../../Source/FPSGAME/Weapons/FirearmReloadFactors.h)。恢复时只合并本系列改动，保留共享文件后续编辑。
