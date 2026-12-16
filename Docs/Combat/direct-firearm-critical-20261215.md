# 枪械与弓箭直击暴击 · 20261215

## 弓系更新 · 20261215-BowCrit

猎手长弓、高地长弓、边境复合弓的固有暴击伤害均为 +100%。移除三条旧要害伤害和 5% 随机暴击率下限。游戏中的箭矢直击仅命中弱点时暴击，玩家的暴击率、目标的暴击抵抗与易暴击状态均不改变此判定。每次穿透接触各自取命中结果。

玩家的直击暴击倍率为 1 ＋ 角色暴击伤害加成 ＋ 1.00 ＋ 弓改造暴击伤害加成 ＋ 其他当次有效加成。以原伤害 100、技能 +150%、改造 +25% 为例，普通直击为 100，弱点暴击为 375。此例不计防御及其他加成。

- [本地发射](../../Source/FPSGAME/Weapons/Bow/BowRelease.cpp)和[服务端发射](../../Source/FPSGAME/Multiplayer/ColdSteelBowAuthority.cpp)共用攻击快照。[箭矢直击](../../Source/FPSGAME/Weapons/Bow/BowArrow.cpp)与联机结算使用同一判定。人形 AI 取消箭矢随机暴击，保留原怪物伤害限制。
- 光柱回响的弦影箭沿用原箭暴击结果，不再次判定或叠乘。持弓近战保留原有随机暴击规则和 +50% 固有贡献。独立法术、元素附加效果、其他独立特效沿用原规则。
- [弓目录](../../Content/ColdSteelData/bows.json)的 `bow_traits_revision` 升至 5。[本地迁移](../../Source/FPSGAME/UI/ColdSteelBows.cpp)与[联机镜像](../../Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp)去除旧字段，[物品读取](../../Source/FPSGAME/UI/ColdSteelItemProperties.cpp)对旧工件与未刷新的实例使用当前目录的固有数值。保留强化、工艺、改造和学习记录。
- [配置入口](../../Tools/Items/EquipmentBlueprint/Pages/Bows/critical_tuning.py) 接收 ArtProduction 根目录。更新 [弓改造特性](../../Content/ColdSteelData/bow-gunsmith.json)、[技能文本](../../Content/ColdSteelData/skills.json)及弓目录。[原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-BowCrit/Before-20261215-221621-739456/) · [图册修订与恢复](../UI/design-folio-plan-20261212.md)。回退只合并本次调整的条目及相应规则，避免覆盖其他改动。

[共享增量链接](../../Saved/BuildEditor/build-20261215-222948-BowCrit-shared.log)完成 FPSGAME 与 ColdSteelNet 模块链接。[后台构建](../../Saved/BuildEditor/build-20261215-223010.log)成功。未启动游戏，单机、旧档及联机表现待实机测试。

## 枪械适用范围

当前物品表有 21 款枪械，包含 7 款自动步枪、3 款狙击枪、5 款手枪及左轮、3 款散弹枪和 3 款机枪。判定跟随实际攻击来源。仅当本次直接命中通过原有弱点判定时，枪械直击才产生暴击。暴击率、暴击抵抗、目标易暴击状态均不能改变这项判定。多弹丸与穿透接触逐条计算。

- [攻击快照](../../Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp) 保留暴击技能、装备和改造数值。[统一结算](../../Source/FPSGAME/Skills/ColdSteelSkillModel.cpp) 在计算随机率之前区分攻击来源。暴击反馈、修炼和依赖暴击的命中效果使用同一次命中结果。
- [联机结算](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitSettlement.cpp) 用服务端确认的物品和攻击类型复原直击标记。枪械按实例和射击序号记录已扣弹的事件，重复上报不重复扣弹，序号不携带暴击结果。
- [人形 AI](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) 的直接命中取消随机暴击，保留怪物平衡上限。[村庄自动防御](../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp) 沿用独立的基础倍率与实际弱点判定，叠加装载物品的固有和改造数值，不借用玩家技能。
- 弹射仍继承首次结算后的防御前伤害，跳过再次判定和倍率。持枪近战保留原判定与原 M24 加成。独立附带效果、近战与法术不套用直击规则。

## 数值口径

玩家暴击倍率为 1 加上角色暴击伤害加成、物品固有暴击伤害、改造暴击伤害与本次生效的条件暴击伤害之和。角色加成沿用原暴击技能、装备套装和有效增益。步枪精通及其他物品原有的独立要害效果继续按原规则结算，三款狙击枪取消旧固有要害字段。

| 技能 | 固有 | 改造 | 合计额外暴击伤害 | 倍率 |
|---|---|---|---|---|
| +150% | 无 | +25% | +175% | 2.75× |
| +150% | SVD、SVCh +100% | +25% | +275% | 3.75× |
| +150% | M24 +150% | +25% | +325% | 4.25× |

以上为计算示例，省略精通、条件效果和防御。角色页的暴击率仍表示允许随机暴击的攻击，暴击倍率浮窗另列当前枪械的固有和改造项。

## 数据与恢复

正式数据为 [物品](../../Content/ColdSteelData/items.json)、[改造特性](../../Content/ColdSteelData/gunsmith.json) 和[技能](../../Content/ColdSteelData/skills.json)。[本地读档](../../Source/FPSGAME/UI/ColdSteelProfileLoading.cpp)、[联机镜像](../../Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp) 按目录清除旧固有要害值。[物品读取](../../Source/FPSGAME/UI/ColdSteelItemProperties.cpp) 也以当前目录覆盖旧实例的这两项数值，不改物品强化或改造记录。

[配置脚本](../../Tools/Items/EquipmentBlueprint/Pages/Snipers/critical_tuning.py) 以 F 盘 ArtProduction 根目录为参数。[第一批备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-SniperCrit/catalog-20261215-202136-701573.json) 记录三张表原件和旧数值，[技能文字增补](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-SniperCrit/catalog-20261215-202641-544072.json) 记录精通说明更新。回退只合并受影响的字段并配套恢复源码和图版，不整表覆盖其他改动。

图册使用 [原排版脚本](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/print.cjs) 的 `--snipers` 模式读取已发布数据。[新源件](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-SniperCrit/) · [修订版 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-SniperCrit/SniperFolio.pdf) · [安装脚本](../../Tools/Items/EquipmentBlueprint/Pages/Snipers/publish_crit.ps1)。只更新三张既有图版，不改分组、学习条件、缩略图集或工坊小游戏。

三张图版由现有编辑器经[导入脚本](../../Tools/Items/EquipmentBlueprint/Pages/Snipers/update_open_editor.py)保存，见[正式回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-SniperCrit/import.json)与[前一版备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-SniperCrit/PreviousContent/)。[首轮编译链接](../../Saved/BuildEditor/build-20261215-202005.log)成功。首轮编译期间补充了 M24 近战沿用旧加成、技能页举例和精通要害项标签，见[后续构建状态](../../Work/SniperCrit20261215/final-build.status)。未运行游戏或联机测试，NAS 待备份。
