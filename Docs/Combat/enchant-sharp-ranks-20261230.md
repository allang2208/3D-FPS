# 剑类前缀「锋利的」Ⅰ～Ⅵ

版本 `SharpRanks_20261230`。六档均为 `sword` 限制的 `prefix`。每件武器只保留一个前缀，换档替换原前缀，后缀独立。卷轴使用[物品稀有度](../Database/README.md#物品稀有度与附魔术语)，武器本身不增加稀有度。

| 名称 | 稀有度 | 暴击率 | 附魔 ID | 卷轴 ID | 附魔消耗（魔法粉尘/次） | 出售所得（灵魂/张） | 深度 4～7 权重 | 深度 8 起权重 |
|---|---|---:|---|---|---:|---:|---:|---:|
| 锋利的（Ⅰ） | 普通 | +5% | `sharp` | `enchant_scroll_sharp` | 100 | 500 | 2 | 2 |
| 锋利的（Ⅱ） | 精良 | +10% | `sharp2` | `enchant_scroll_sharp_2` | 200 | 1000 | — | 3 |
| 锋利的（Ⅲ） | 稀有 | +15% | `sharp3` | `enchant_scroll_sharp_3` | 400 | 2000 | — | 2 |
| 锋利的（Ⅳ） | 史诗 | +20% | `sharp4` | `enchant_scroll_sharp_4` | 800 | 4000 | — | 1 |
| 锋利的（Ⅴ） | 神话 | +30% | `sharp5` | `enchant_scroll_sharp_5` | 1600 | 8000 | — | 1 |
| 锋利的（Ⅵ） | 传说 | +40% | `sharp6` | `enchant_scroll_sharp_6` | 3200 | 16000 | — | 1 |

按[全部卷轴的统一标准](../Database/README.md#附魔卷轴出售所得与附魔消耗)，附魔消耗魔法粉尘和 1 张卷轴，出售卷轴获得灵魂。每次掉落 1 张。权重仅用于各深度的相对抽取。

## 数据与接入

- 从 D 盘工程的 [ColdSteelData](../../Content/ColdSteelData/) 进入 F 盘 `F:/FPSGAMEData/Content/ColdSteelData/`。编辑 [附魔](../../Content/ColdSteelData/enhancement.json)、[物品](../../Content/ColdSteelData/items.json)、[地牢掉落](../../Content/ColdSteelData/dungeon_loot.json) 和 [提示索引](../../Content/ColdSteelData/tooltip-reference.json)。沿用 1×2 占格、99 叠放、`Icons/WovenScroll/magic_scroll_realistic_v1.png` 和 `/Game/Items/MagicScroll/Woven/SM_WovenScroll`。
- [强化系统](../../Source/FPSGAME/UI/ColdSteelEnhancementSystem.cpp) 按旧 ID 将旧剑的「锋利的」识别为Ⅰ，按当前目录读名称和暴击率，保留后缀加成。重新附魔时按存续槽位重建效果。[战斗](../../Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp)、[附魔比较](../../Source/FPSGAME/UI/ColdSteelEnhancementComparison.cpp) 与 [详情](../../Source/FPSGAME/UI/ColdSteelItemTooltipData.cpp) 取同一 `critRate`，以小数记录，乘 100 加入暴击率。未直接改写玩家存档。旧卷轴名称和说明在 [本地读档](../../Source/FPSGAME/UI/ColdSteelProfileLoading.cpp) 与 [客机物品接收](../../Source/FPSGAME/UI/ColdSteelProfileItems.cpp) 时更新。
- [卷轴奖励](../../Source/FPSGAME/Items/EnchantmentScrolls.h)与[稀有度和适用限制](../../Source/FPSGAME/Items/ItemDisplayTerms.h)供 [矿工随机卷轴](../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)、[据点](../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h)、[图鉴](../../Source/FPSGAME/UI/ColdSteelCodexPage.cpp)、[浮窗](../../Source/FPSGAME/UI/ColdSteelItemTooltipLayout.cpp) 和 [探险奖励](../../Source/FPSGAME/UI/ColdSteelExpeditionDetails.cpp) 使用。矿工可抽到全部六档，天文台仅按等级发Ⅰ～Ⅴ，女巫小屋旧池保留Ⅰ。沿用既有服务器结算、槽位及扣料逻辑。
- [游戏设计数据库](../Database/README.md) 的 03～03E 和首页、修改指南由正式生成脚本汇总。共 23 张卷轴、49 条条款、64 个效果参数。桌面副本与工程版同步更新。

## 构建与恢复

- V4.2 [构建回执](F:/FPSGAMEData/ArtProduction/Enchantments/SharpRanks_20261230/build.json) 记录 `FPSGAMEEditor` 实编实链，29 个 C++ 编译动作，40 个总动作，发布到 green。项目指定文案门禁五项均为 0。未运行游戏、联机、数据库复核或画面验收。
- [改前清单](F:/FPSGAMEData/ArtProduction/Enchantments/SharpRanks_20261230/before.json) 与 [阶段文件处理记录](../Publication/OutpostRelease_20261231/README.md)。改前桌面表与工程表相同。恢复时按 ID 合并本次变动，保留共享文件中的后续编辑。新增的 `Items/EnchantmentScrolls.h` 与本页在改前版本中不存在。
