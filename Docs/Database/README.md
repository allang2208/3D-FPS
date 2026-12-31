# 附魔、换弹、地牢与营地数据入口

当前源码中的物品和卷轴在 `Content/ColdSteelData`。工作簿从本地正式工程的 `Tools/DesignDatabase` 生成，二进制文件不随本次源码提交。见[发布说明](../Publication/OutpostRelease_20261231/README.md)。

## 野外营地修复和升级条件

[桌面主表](%USERPROFILE%/Desktop/FPSGAME_游戏设计数据库.xlsx) 与[工程表](FPSGAME_游戏设计数据库_20261230.xlsx)的 `00A` 第十节列出 9 个营地、37 个升级项目、接取条件、清剿目标与恢复方式。营地名和升级项目取自 [VillageOutpostUpgrades.h](../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h)，两处驻守阵容取自 [OutpostWildlifeRoster.h](../../Source/FPSGAME/Tasks/OutpostWildlifeRoster.h)。

**共同前置**　解锁能源魔晶后，在修女的「村庄建设 → 生活」用木材 ×20、石块 ×20 重建酒馆。探索和击杀可先做。恢复营地及购买新升级时由服务器判断酒馆状态。旧档已经启用的营地、等级和已记入的击杀位置保留，不代扣建造材料。

[首次修复报价](../../Source/FPSGAME/WorldGeneration/VillageOutpostRepairs.h)直接用于修女建设树、服务端和数据库 00A 第十节。[交付规则与源文件](../Production/OutpostRepairCosts_20261231.md)。玩家可先完成清剿与剧情，正式交付成功后才启用营地及后续升级。

| 营地 | 酒馆以外的条件 | 栏目 | 层压木条 | 石材 | 灵魂 |
|---|---|---|---:|---:|---:|
| 林道伐木场 | 森林狼 ×6、精英灰熊 ×1，向修女汇报 | 生产 | 2 | 2 | 0 |
| 白崖采石场 | 森林狼 ×6、精英灰熊 ×1，向修女汇报 | 生产 | 1 | 4 | 0 |
| 赤岭铁矿场 | 巫婆 ×2、感染犬 ×4、手脑 ×1，向修女汇报 | 生产 | 3 | 6 | 0 |
| 硫磺矿场 | 两类矿工各 3 名，顶梁搬运工 ×1 | 生活 | 3 | 6 | 0 |
| 高台狩猎小屋 | 伐木场，感染者 ×3、突变体-3 ×1 | 生活 | 5 | 4 | 300 |
| 翠影湖钓鱼小屋 | 提灯畸偶 ×3、持烛魔偶 ×3、溺亡修女 ×1 | 生活 | 6 | 2 | 300 |
| 女巫小屋研究站 | 击杀毒巫并解救师徒，汇报后修复魔法商店，另需伐木场 | 奥术 | 6 | 6 | 600 |
| 赤岭蒸汽工坊 | 硫磺矿场，矿洞工头、提灯矿工、爆破专家各 1，两类普通矿工各 3 | 生活 | 8 | 10 | 800 |
| 山顶天文台 | 手脑 ×1、巨手 ×2、二楼巫婆 ×1，三楼解救科学家 | 奥术 | 6 | 10 | 1,000 |
| 合计 | 不含酒馆与后续升级 | | **40** | **50** | **3,000** |

采石场、铁矿场的常规委托仍在修复城墙后提供。提前清剿也能汇报。天文台保留魔法商店二楼精灵大法师的委托以及提前探索路径。旧档已救出科学家的天文台保留原有运营资格。

两处驻守复用森林狼、灰熊原生战斗、掉落和联网行为。沿用原七个位置的存档位，0～5 对应森林狼，6 对应精英灰熊。普通野外遭遇、铁矿场和地牢阵容不变。清剿记录存于共享世界，客机只接收状态并刷新显示。

[清单与回执](F:/FPSGAMEData/ArtProduction/OutpostUpgrades/OutpostTavernWildlife_20261230/)中的 `before.json` 记录原始文件摘要。新增文件为 `Tasks/OutpostWildlifeRoster.h` 和 `WorldGeneration/OutpostWildlifeGarrison.h/.cpp`。未运行游戏、联机和旧档实载。

### 硫磺矿场清剿与修复

- [SulfurMineQuestRules.h](../../Source/FPSGAME/Tasks/SulfurMineQuestRules.h) 提供七个目标的分组数量，共用白崖深窟怪物属性。只统计矿场固定驻守者，队伍按世界共享进度。
- 重建酒馆且完成清剿后，全员离开矿场中心 37 米范围，找修女交付建材修复。保留原四项升级与日结规则。旧世界已修复的矿场不再刷怪，不影响蒸汽工坊的前置条件。

### 赤岭蒸汽工坊独立修复

- 读取 [SteamWorkshopQuestRules.h](../../Source/FPSGAME/Tasks/SteamWorkshopQuestRules.h) 的五组数量，与白崖深窟怪物表共用属性。固定目标共 9 个，援军不计，清剿进度归世界保存。
- 全员离开工坊中心 22 米范围后，在修女处交付建材和灵魂修复。铁矿场未通车时由运硫车代送，切换路线共用当日结算记录。保留四项升级和各人排单。

### 翠影湖钓鱼小屋独立修复

`FishingCabinQuest_20261231` · `00A` 第十节和 `01 怪物总表` 同步湖岸驻守。按[清剿位置定义](../../Source/FPSGAME/Tasks/FishingCabinQuestRules.h)汇总两种普通怪和一名领主。修复无需伐木场。酒馆和清剿分别判定，修复时队友离开小屋中心 23 米范围，全队共享结果。[详细规则与旧档](../UI/fishing-cabin-repair-plan-20261231.md)。


### 高台狩猎小屋独立修复

HunterLodgeQuest_20261231 · 工作簿 00A 第十节、01 和 01B。沿林道上山，击败三只感染者和一只突变体-3。清剿可提前完成，独立于伐木场的七个击杀位置。重建酒馆并收复林道伐木场后，全员离开高台院落，在修女「村庄建设 → 生活 → 修复高台狩猎小屋」中交付建材和灵魂修复。详见[任务与落点](../Production/HunterLodgeQuest_20261231.md)和[编组规则](../../Source/FPSGAME/Tasks/HunterLodgeQuestRules.h)。

- 修复需酒馆、伐木场及四个固定目标全部完成。服务器保存小屋修复状态后，猎人入驻，全村开放狩猎规模、精切制革、林地采集、树脂采集四项升级。升级费用保持原值。
- 猎获从下一班运木马车开始配送到各玩家主仓。16:35 及以后修复从次日开始，修复前的班次不补发。保留主仓满载暂存、车队遇袭与抢运规则。
- 运木任务存档 v4 新增小屋清剿记录。v1、v2 已修好伐木场的世界保留原有小屋，v3 按独立修复标记继承，已运营的小屋无需重打。未修复的旧小屋从零开始。村庄重置时两处一起重置。
- [保存与配送](../../Source/FPSGAME/WorldGeneration/VillageOutpostPersistence.cpp) · [村庄建设](../../Source/FPSGAME/UI/ColdSteelVillageTree.cpp) · [猎人日程](../../Source/FPSGAME/WorldGeneration/HunterLodgeOutpostSubsystem.cpp) · [场景切换](../../Source/FPSGAME/WorldGeneration/ForestVillageGrassCover.cpp) · [清单与回执](F:/FPSGAMEData/ArtProduction/OutpostUpgrades/HunterLodgeRepair_20261231/)。

## 赤岭铁矿场合金坯铸造

`RedridgeAlloyCasting_20261230` · [工程工作簿](FPSGAME_游戏设计数据库_20261230.xlsx) 的 `00A` 第九节列出每级费用、产量和满产用料。`06` 材料表在锻造合金坯的来源和铁锭、铜锭的用途里同时登记。现已合入桌面主表。

完成「重夺赤岭铁矿场」并修复矿场后，和修女交谈，进入「野外营地 → 赤岭铁矿场 → 合金坯铸造」。等级初始为 0。由升级者支付费用，等级全村共享。每位玩家要单独点「开启个人铸造」，也可随时暂停。

| 升至 | 灵魂 | 层压木条 | 石材 | 正常上限（块/日） | 抢运上限（块/批） | 正常满产用料 |
|---|---:|---:|---:|---:|---:|---|
| Lv.1 | 500 | 0 | 0 | 1 | 1 | 铁锭 ×3、铜锭 ×1 |
| Lv.2 | 1,000 | 20 | 10 | 2 | 1 | 铁锭 ×6、铜锭 ×2 |
| Lv.3 | 1,500 | 40 | 20 | 3 | 2 | 铁锭 ×9、铜锭 ×3 |
| Lv.4 | 2,000 | 80 | 30 | 4 | 3 | 铁锭 ×12、铜锭 ×4 |
| Lv.5 | 3,000 | 150 | 50 | 5 | 4 | 铁锭 ×15、铜锭 ×5 |
| 满级累计 | 8,000 | 290 | 110 | 5 | 4 | 每块用料不随等级变化 |

- 每块消耗铁锭 ×3 和铜锭 ×1，免燃料。运铁马车交付时先入矿、再冶炼、再铸造，之后才轮到已开放的蒸汽工坊加工。只取个人主仓材料，按整份扣除，材料不足则减产，成品放不下时暂存，腾位后补发。
- 重装运铁车队满级且满足夜袭后次日午前抢运条件时，按该批产能的 70% 四舍五入，至少 1 块，仍受材料限制。等级取抢运放行时的记录。暂存补领不会再扣材料。
- [升级表](../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h)中 `IronMineCasting` 为第 33 项，编号 32。营地存档 v6 单独保存 `IronCastingRank`，旧等级字段保持原布局，旧档缺省 0 级。开关按玩家、世界和铁矿场代次保存，没有记录时关闭。
- [村庄购买与抢运](../../Source/FPSGAME/WorldGeneration/VillageOutpostPersistence.cpp)和[修女对话](../../Source/FPSGAME/NPC/ChapelDialogueComponent.cpp)由服务器核对升级、会话和玩家。铸造扣料与成品随[个人铁矿交付](../../Source/FPSGAME/UI/ColdSteelWarehouseModel.cpp)一次提交。联机需主客机使用同一版。
- [清单与回执](F:/FPSGAMEData/ArtProduction/OutpostUpgrades/RedridgeAlloyCasting_20261230/)保留构建结果与改前文件散列。未进行游戏、联机、旧档实载或工作簿回归测试。

## 白崖深窟 R12 最终宝箱

00A 第七节列出两种首领奖励、每档概率和候选卷轴。数据来自 [R12 发奖配置](../../Source/FPSGAME/Dungeons/MineCavernVaultLoot.h) 与 [卷轴目录](../../Content/ColdSteelData/enhancement.json)，物品稀有度取自 [items.json](../../Content/ColdSteelData/items.json)。该章节只涉及矿洞最终宝箱，独立于随机事件和其他地牢。

| 击败的首领 | 强化石 | 魔法粉尘 | 卷轴 | 普通 | 精良 | 稀有 | 史诗 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 侵蚀骑士·安娜或侵蚀魔法师·帕维尔 | 5 | 200 | 1 张 | 50% | 30% | 20% | 0% |
| 魔晶构造体 | 10 | 400 | 1 张 | 20% | 30% | 40% | 10% |

- 两档均不掉落锻造合金坯或灵魂。没有首通领取记录的开箱者额外获得魔晶双手剑制作图纸 1 张。每次开箱独立有 50% 概率再出苍蓝星辉·双手符文剑或符文战锤制作图纸 1 张，优先未学习的图纸。两种奖励可同时获得。
- 先选稀有度，再从本档全部有效附魔卷轴中等概率抽 1 张。普通、精良、稀有、史诗目前分别为 8、8、10、13 张。神话和传说不入池。图纸和卷轴使用独立的种子派生序列。
- [魔晶构造体死亡](../../Source/FPSGAME/Monsters/MagicCrystalConstructBoss.cpp)时由[矿洞进度系统](../../Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.cpp)记录本局 R12 击败状态，清场后在解锁前为[领主宝箱](../../Source/FPSGAME/Dungeons/MineCavernRewardChest.cpp)设置隐藏档。沿用服务器开箱、领取记录和单份地面掉落。联机队伍共用该箱。
- `R12ScrollRewards_20261230` 的[清单与回执](F:/FPSGAMEData/ArtProduction/QuarryCavern/R12ScrollRewards_20261230/)按工程相对路径保留。新增 `MineCavernVaultLoot.h` 在改前版本中不存在。恢复时保留共享文件后续编辑。未运行游戏或联机测试。

## 树篱迷宫领主宝箱

2026-12-30 起，工作簿 `00A` 第八节从[两座地牢的奖励配置](../../Source/FPSGAME/Dungeons/MineCavernVaultLoot.h)读取以下数值。`04 随机事件总表` 的 `hiddenPassageVaultChest` 对应[随机事件主表](%USERPROFILE%/Desktop/矿洞随机事件_判定与奖励模型_20261211.xlsx)的「08 树篱迷宫」O11。

| 卷轴稀有度 | 矿洞普通 | 矿洞隐藏 | 负碑刑徒 | 魔眼菌丝树精 | 黑暗大祭司 |
|---|---:|---:|---:|---:|---:|
| 普通 | 50% | 20% | 20% | 10% | — |
| 精良 | 30% | 30% | 30% | 25% | 10% |
| 稀有 | 20% | 40% | 40% | 40% | 35% |
| 史诗 | — | 10% | 10% | 20% | 35% |
| 神话 | — | — | — | 5% | 15% |
| 传说 | — | — | — | — | 5% |

[领主宝箱](../../Source/FPSGAME/Dungeons/MineCavernRewardChest.cpp)每箱必出 1 张附魔卷轴。破折号代表该档概率为零。先抽稀有度，再从本档所有有效卷轴中等概率抽取 1 张。隐藏通道和通关宝箱分别抽取，联机时每箱掉落由全队共享。

| 树篱迷宫首领 | 强化石 | 魔法粉尘 | 附魔卷轴 | 其他奖励 |
|---|---:|---:|---:|---|
| 负碑刑徒 | 6 | 300 | 1 | 无 |
| 魔眼菌丝树精 | 5 | 200 | 1 | 乌檀木芯 ×2、金锭 ×5，另有 50% 概率获得「A762·魔力紫水晶能量系统」改造设计图 ×1 |
| 黑暗大祭司 | 10 | 500 | 1 | 随机传说改造设计图 ×1，必得 |

- 负碑刑徒与黑暗大祭司两条通关路线均移除锻造合金坯、层压木条、树脂胶包和圣泉白鸢尾。沙漏倒计时内开通关宝箱，仍额外获得 1 张传说改造设计图，优先匹配已装备武器。隐藏通道宝箱不触发沙漏加赠。
- 黑暗大祭司的保底设计图目录未就绪时，宝箱保留未开启状态，允许重试。取消原有合金坯替代奖励。圣泉采集、配方和其他掉落来源沿用原规则。
- [清单与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/BossScrollRewards_20261230/)保留结算规则修改前的文件散列。工程数据库已重生成。现已合入桌面主表。未做游戏或联机测试。

## 枪械换弹加算

[换弹规则与对照](../Combat/firearm-reload-speed-20261230.md) · [交互式对比表](../Combat/reload-speed-comparison-20261230.html)。03C 第 15～18 行列出每点敏捷 +0.2%、巧手每级直接加成、速度加算和枪械配件的独立耗时系数。00A 第六节给出 3 秒基础耗时的四种配装示例。

生成脚本从 [WeaponStatEvaluation.h](../../Source/FPSGAME/Weapons/WeaponStatEvaluation.h) 读取 `DexReloadSpeedPerPoint`，从 [skills.json](../../Content/ColdSteelData/skills.json) 读取 `dexterousHands.reloadSpeedPerLevel`，从 [enhancement.json](../../Content/ColdSteelData/enhancement.json) 读取灵活的（Ⅵ）的速度增量。示例的总敏捷包含装备和技能敏捷。普通、空仓换弹耗时分别为配件修正后的耗时 ÷（1 + 全部速度增量之和）。

## 附魔卷轴出售所得与附魔消耗

`ScrollEconomy_20261230`。03 总表 F 列为每张出售所得灵魂，G 列为每次附魔消耗的魔法粉尘，原适用说明移至 S 列。00A 第五节分稀有度列出全部卷轴。附魔每次还要消耗对应卷轴 1 张。

| 稀有度 | 卷轴种类数 | 出售所得（灵魂/张） | 附魔消耗（魔法粉尘/次） |
|---|---:|---:|---:|
| 普通 | 8 | 500 | 100 |
| 精良 | 8 | 1,000 | 200 |
| 稀有 | 10 | 2,000 | 400 |
| 史诗 | 13 | 4,000 | 800 |
| 神话 | 9 | 8,000 | 1,600 |
| 传说 | 11 | 16,000 | 3,200 |

- [附魔台](../../Source/FPSGAME/UI/ColdSteelEnhancementSystem.cpp) 从 [enhancement.json](../../Content/ColdSteelData/enhancement.json) 的 `scrolls[].dust` 读取 `magic_dust` 消耗。
- [商店](../../Source/FPSGAME/UI/ColdSteelShopModel.cpp) 从本机或服务端的 [items.json](../../Content/ColdSteelData/items.json) 读取 `sell_souls`，按单价乘数量发放灵魂。卷轴不再打五折。`price` 同步为同额目录价，供价格排序与缺字段时回退。商店原有收购范围保持不变。
- [旧档与联机目录同步](../../Source/FPSGAME/Items/ScrollEconomy.h) 只刷新卷轴的名称、说明和两个价格字段。新增卷轴按稀有度填写以上两种独立数值。[生成脚本](../../Tools/DesignDatabase/build_game_database_xlsx.py) 从两份目录直接汇总，同档金额不一致时提示冲突。
- [清单与回执](F:/FPSGAMEData/ArtProduction/Enchantments/ScrollEconomy_20261230/) 记录改前文件散列，新增 `Source/FPSGAME/Items/ScrollEconomy.h` 在旧版不存在。[构建回执](F:/FPSGAMEData/ArtProduction/Enchantments/ScrollEconomy_20261230/build.json) 记录 V4.2 合批实编实链。未运行交易、附魔、联机测试或额外工作簿复核。

## 物品稀有度与附魔术语

`ItemRarity_20261230` 使用[游戏共用词表](../../Source/FPSGAME/Items/ItemDisplayTerms.h)。工作簿的 `00A` 第四节列出每档名称、数据键、颜色、游戏界面色值与卷轴数量。名称和颜色按字段转换，物品专名、材料等级、改造品阶、怪物阶级、装备强化等级和锻造品质独立保留。

| 档位 | 稀有度 | rarity | 颜色 | 游戏界面 sRGB |
|---:|---|---|---|---|
| 1 | 普通 | `common` | 灰 | `#B9C2D5` |
| 2 | 精良 | `uncommon` | 绿 | `#8BC8AC` |
| 3 | 稀有 | `rare` | 蓝 | `#85B4E8` |
| 4 | 史诗 | `epic` | 紫 | `#B695DE` |
| 5 | 神话 | `mythic` | 金 | `#E3B278` |
| 6 | 传说 | `legendary` | 红 | `#FF3030` |

- 卷轴以 `items.json` 的 `rarity` 为准。旧 `grade` 若存在，应与其一致。按 `enhancement.json` 的 `item` 关联物品，`scroll_id` 对应附魔 ID。武器和装备本体不设置稀有度。
- 03 的 H 列显示稀有度，P～R 列依次为数字档位、稀有度键和适用限制键。03D、03E 的 I～K 列均可按名称、档位和键筛选。卷轴的两种金额见上方六档标准。
- 03E 的 E 列保留原始值与数据类型，L 列显示统一的量值。暴击率 `critRate = 0.05` 和 `frostHawkCriticalChanceAdd = 20` 分别显示为 +5% 和 +20%。后坐力减免用负号，倍率用 ×，时间、距离和速度分别用 s、m 和 m/s。属性 `wis` 对应精神，`magic_dust` 对应魔法粉尘。
- 维护游戏和数据库共用的稀有度或附魔适用限制时，更新词表对应行，按队列构建 Editor 并重生成工作簿。新增效果的名称和单位在生成脚本 `PARAMETERS` 中登记，其他参数保留原始键值。
- [清单与回执](F:/FPSGAMEData/ArtProduction/DesignDatabase/ItemRarity_20261230/)按工程相对路径保存。桌面文件与正式表已同步，未运行额外的工作簿复核或游戏测试。

### 极速的、具有远见的与魔力充沛的
| 03 总表行 | 前缀 | 适用范围 | 参数键 | 普通至传说 |
|---|---|---|---|---|
| 40～45 | 极速的 | 鞋子 | `moveSpeedPercent` | 移动速度 +2%～+12%，每档 +2% |
| 46～51 | 具有远见的 | 枪械或弓 | `effectiveRangeBonus` | 有效射程 +10%～+35%，每档 +5% |
| 52～57 | 魔力充沛的 | 法杖或魔法书 | `equippedSpellCooldownPercent` | 魔法技能冷却 -4%～-24%，每档 -4% |

03E 使用带符号的百分比。例如最后一档冷却原始值为 -0.24，显示为 -24%。仅当前武器组的法杖和魔法书参与冷却加算。详见[基础通用附魔卷轴](../Combat/basic-enchantment-scrolls.md#鞋子枪弓与魔法用品)。
