# 枪械换弹速度与配件耗时

2026-12-30 起，换弹速度统一加算，每点有效敏捷增加 0.2%。普通换弹和空仓换弹各自使用改造后的基础耗时。数值已写入 [03C 规则表和 00A 第六节](../Database/README.md#枪械换弹加算)。[打开交互式换弹对比表](reload-speed-comparison-20261230.html)

## 现行公式

1. [枪械配件](../../Source/FPSGAME/Weapons/GunsmithSystem.cpp)仍独立修正普通与空仓耗时。对应的 `reload_mult`、`empty_reload_mult` 不参与速度加算。
2. [换弹速度](../../Source/FPSGAME/Weapons/WeaponStatEvaluation.cpp)读取 [角色有效敏捷](../../Source/FPSGAME/UI/ColdSteelStatusModel.cpp)一次。速度倍率为 `max(0.05, 1 + max(0, 总敏捷) × 0.002 + 其余速度增量之和)`。
3. 其余速度增量包括巧手、雷电迅捷、飞盾协战、地牢效果、装备、套装、盾牌、紫水晶、附魔与工艺。已存为倍率的字段先减 1，减速按负数计入。[技能与临时增益](../../Source/FPSGAME/Skills/ColdSteelSkillModel.cpp)分别提取，其他动作的速度不变。
4. 通用换弹耗时为 `max(0.01 s, 配件修正后耗时 ÷ 速度倍率)`。双持和分段装填沿用原动作规则。[角色属性浮窗](../../Source/FPSGAME/UI/ColdSteelStatusTooltipData.cpp)与实战使用同一份[加成明细](../../Source/FPSGAME/Weapons/FirearmReloadFactors.h)。

## 同配装调整前后

下表以配件修正后 3.00 秒为共同基准，旧版为已经去除装备敏捷重复计入的乘算版本。全部为公式换算，未采集实机时长。

| 场景 | 旧版乘算，每点 +0.30% | 现行加算，每点 +0.20% |
|---|---:|---:|
| 敏捷 10，无其他加成 | 2.913 s | 2.941 s |
| 敏捷 80，含装备 +10，巧手 20 级 | 2.016 s | 2.206 s |
| 敏捷 70，巧手 20 级、ST6、战术弹匣腰带 +15 | 1.653 s | 1.887 s |
| 上行加灵活的（Ⅵ），下称常规配装 | 1.401 s | 1.695 s |
| 常规配装，敏捷 150 | 1.169 s | 1.554 s |
| 常规配装，手枪配凹槽盾牌和单手协战 | 0.904 s | 1.327 s |
| 常规配装，A762 满层、雷电迅捷满增益、宁静 | 0.530 s | 1.024 s |

常规配装的换弹速度倍率为 `1 + 70 × 0.002 + 0.20 + 0.15 + 0.10 + 0.18 = 1.77`。巧手的敏捷已计入总敏捷，腰带不计额外工艺。手枪示例再加 25% 和 24%，A762 示例再加 50%、41% 和 25%。临时效果仅按同时激活时换算。

以聚合物透明弹匣为例，3 秒基础耗时先乘 0.80，得到 2.40 秒。采用常规配装时再除以 1.77，结果为 1.356 秒。配件仍先改变耗时。

## 属性和技能

| 来源 | 对换弹的影响 |
|---|---|
| 敏捷 | 每点 +0.2%，取非负值。基础、已分配、装备及被动技能提供的敏捷均参与。感染与理智耗尽会降低有效属性。 |
| 巧手 | 每级敏捷 +1，另有换弹速度 +1%。20 级为敏捷 +20、换弹速度 +20%。 |
| 手枪精通、弓精通 | 各每级敏捷 +1，20 级各 +20。经角色敏捷影响换弹，不要求当前枪是手枪。 |
| 雷电迅捷 | 1 级动作速度 +5%，每升一级增加 0.5%，20 级 +14.5%。电驰疾影每级另加 3%，最高 +9%。奔雷连势每层 +2% 或 +3.5%，最多 5 层。三项在雷电迅捷内相加，满级且满足满层条件时合计 +41%。 |
| 复仇飞盾的单手协战 | 生效期间动作速度 +14% 或 +24%，接盾后延续 3.5 s。接盾补弹的 30% / 60% 是另一项效果。 |
| 竖琴事件「宁静」 | 换弹速度 +25%，持续 600 s。 |

**装备敏捷只计算一次。** [角色属性](../../Source/FPSGAME/UI/ColdSteelStatusModel.cpp)已合并基础、装备和技能敏捷，[换弹速度](../../Source/FPSGAME/Weapons/WeaponStatEvaluation.cpp)直接使用该结果。荒原盗贼蒙面巾、短袖皮猎衣和修身猎行裤合计敏捷 +10，在属性倍率为 1 时，当前贡献换弹速度 +2%。

技能来源见[等级表](../../Content/ColdSteelData/skills.json)、[专精表](../../Content/ColdSteelData/skill-tree.json)、[技能效果](../../Source/FPSGAME/Skills/ColdSteelSkillProgression.cpp)、[换弹技能倍率](../../Source/FPSGAME/Skills/ColdSteelSkillModel.cpp)、[迅捷与协战](../../Source/FPSGAME/Skills/FPSLightningHasteComponent.cpp)、[飞盾专精](../../Source/FPSGAME/Skills/ColdSteelShieldThrowModel.cpp)和[地牢事件](../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)。

## 装备和枪械

- [装备目录](../../Content/ColdSteelData/items.json)及[战斗补充表](../../Content/ColdSteelData/source-combat-items.json)中，星象革护手套 +8%，现代战术手套、暗影重装战术手套各 +6%，黑色皮革手套 +5%。苍穹秘银护手 -6%，密陵守卫护手 -8%，骑士板甲护手、蓝色法师手套、钢甲护手各 -10%。同一手套槽不能同时装备多件。
- 战术弹匣腰带 +2.5%，每级强化增加 0.5%，+15 时为 +10%。正向裁剪工艺还可影响腰带加成。[ST6 五件套](../../Source/FPSGAME/Combat/ColdSteelFormulaBonuses.cpp)另加 15%，与装备词条相加。
- [盾牌凹槽轻量包边](../../Content/ColdSteelData/shield-gunsmith.json)使可与当前盾牌搭配的枪械换弹速度 +25%。[A762 魔力紫水晶](../../Source/FPSGAME/Weapons/A762Amethyst.h)达到 15 层时换弹速度 +50%。
- [枪械配件](../../Content/ColdSteelData/gunsmith.json)先改变普通、空仓基础耗时。聚合物透明弹匣将耗时乘 0.80，等效速度 +25%。常见大弹鼓将耗时乘 1.75。M1911 有独立的空仓耗时系数 0.78。不同枪械的可装组合与动作片段各异，不能把这些数值全部叠在一把枪上。
- [灵活的](basic-enchantment-scrolls.md)使本枪速度 +3%～+18%，普通和空仓均生效。旧附魔和制作字段 `reloadSpeedPercent` 按倍率读取，缺省为 1。牛仔的滑铲补弹跳过部分换弹需求，本身不增加换弹速度。
- [双持手枪](../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp)按左右枪实例分别计算，双持动作另有 ×1.33 的耗时系数。[联机手枪](../../Source/FPSGAME/Multiplayer/ColdSteelPistolAuthority.cpp)在服务器独立结算。[枪塔](../../Source/FPSGAME/WorldGeneration/VillageTurretWeaponStats.cpp)只继承枪械自身的换弹附魔和工艺，不套用玩家敏捷、巧手或套装。

角色面板「换弹加速」显示改造后基础耗时所用的速度倍率。[详情](../../Source/FPSGAME/UI/ColdSteelStatusTooltipData.cpp)分列巧手、雷电迅捷、飞盾协战、地牢、装备与套装、盾牌、魔力紫水晶、附魔和工艺。双持时该栏显示主手。普通与空仓具体耗时需查看对应武器。

## 版本与恢复

现行 `AdditiveReload_20261230` 经 V4.2 完成 52 个 C++ 编译动作并实际链接，发布至 blue。[构建回执](F:/FPSGAMEData/ArtProduction/Combat/AdditiveReload_20261230/build.json) · [改前清单](F:/FPSGAMEData/ArtProduction/Combat/AdditiveReload_20261230/before.json) · [阶段文件处理记录](../Publication/OutpostRelease_20261231/README.md)。改前工程与桌面数据库内容相同。未做实机、联机或额外工作簿复核。
