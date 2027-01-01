---
name: ue5-armor-set-workflow
description: FPSGAME 新增护甲、防具、可穿戴五件套及其衍生单件的标准制作流程。按建模、属性与强化、背包图标、背包浮窗、配方与整套学习、裁剪小游戏剪影、设计图册七步交付。调整已发布套装时沿用涉及的步骤与下游依赖。
---

# FPSGAME 护甲套装标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 先从[制作目录与功能索引](../../Docs/Production/README.md)查找正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时把本条保留在正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

用户于 2026-12-16 确定。以后新增套装按下列七步执行。先列出套装 ID、分目、部位顺序、男女体型、单件 ID、图纸 ID 和单独开发的部件。默认顺序为头部、上身、下身、手套、鞋靴。穿戴套装效果、图纸学习组、独立腰带分开定义。沿用相近套装已有规则，尊重用户指定的阶段、待定数值和暂停范围。

遵循 [工程规则](../../AGENTS.md)。默认后台制作和保存，仅按需构建 FPSGAMEEditor。不启动交互编辑器、游戏、PIE、测试或验收，除非用户要求相应步骤。生产图标属于正式资产。用户要求审图时再导出审图拼图和离线版。不得联系其他对话协调。

## 1. 建模、材质与穿戴

分层重铠先按[活动板甲与武器配合](../_shared/ue5-clothing-workflow/references/articulated-plate.md)明确上臂叠甲、肘杯、掌背、锁甲和罩袍的驱动。怪物合模、玩家分件和拾取件分别交接。

- 读取[服装工作流](../ue5-clothing-workflow/SKILL.md)、[衣物母版](../../Docs/Characters/garment-production-pipeline.md)和[腰部衔接](../../Docs/Characters/garment-waist-workflow.md)。沿用男女原生骨架，制作各自权重、内外层、实体厚度、缝线和分区 PBR，保留可编辑源与授权。闭面盔、长袍、手套、靴裤、腰带和背包各按专项流程处理。更新上身或裤腰时同步受影响的配对。
- 在 `Content/ColdSteelData/modular_outfits.json` 同步身体与本人低头网格、远端外观、投影和遮盖。第一人称手臂单独处理。涉及 `player_body.json` 时先读专属工作流，按字段合并。单独保存拾取模型、材质和对应体型的穿戴包，不复用另一体型的整体缩放。
- 按 [Nanite 决策表](../_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md) 分别处理。蒙皮、形变、布料走显式骨骼 LOD。静态掉落件按三角数、物理用途、材质与回退要求决定。记录碰撞、光追和距离场策略。专服跳过纯展示开销。

## 2. 设置属性并接入强化

- 更新 `items.json`、`source-combat-items.json` 的名称、格数、部位、稀有度、价格、拾取包、`armorSet`、`setBonusDesc`、防御、单件词条及强化上限。合并后的战斗定义与物品表不能矛盾。只计算实际穿戴的规定部位，防止重复部件、外观槽或独立腰带误触发效果。
- 同步 `Combat/ColdSteelFormulaBonuses.cpp`、`UI/ColdSteelEnhancementSystem.cpp`、`Building/TailoringQuality.cpp` 和实际属性消费点。物防、魔防、随强化变化的词条、静态词条各按原口径计算。工艺倍率应用一次。强化预览、实付和读档使用相同有效等级。无防御的装备保留独立强化路径。

## 3. 设置背包图标

用最终模型生成透明等比图标，按真实占格、相机、方向和轮廓排版。双手套、成对鞋靴等按同类装备约定表现。更新 `ue_icon`、固定缓存 PNG、UE 贴图及需要的展示网格。图纸缩略、拾取、商店、仓库和图册引用同一版本。改占格时保留旧实例、旋转与容器数据。

## 4. 设置背包浮窗

同步 `UI/ColdSteelItemTooltipData.cpp`、`ColdSteelItemTooltipSummary.cpp`、`ColdSteelTooltipCraftQuality.cpp`。完整和简略浮窗均遵循 [冷钢 UI 正式规则](../../Docs/UI/ui-cold-steel-design-system.md)（Scheme B V2 圆角暗枪钢架构）与 [统一词缀规范](../../Docs/UI/modification-part-copy-standard-20261223.md)（唯一词源 `ColdSteelWeaponText.h`、`<规范术语> <±数值><单位>` 单空格 + ASCII `+`/`-`），以实际角色和装备实例显示部位、品质、物防／魔防、强化前后、正负词条、已穿件数、总件数和整套效果。工艺显示实付材质、保底和裁剪加成。百分比不重复换算，长中文优先横排。套装显示名须与图册一致。

## 5. 制作配方、图纸与解锁

- 每件在 `tailoring-recipes.json` 使用稳定的 `tailor_<物品ID>`。同类选材合并份数，固定消耗写入 `inputs`，动态消耗用 `leather_count` 和 `metal_count`，一匹可选面料由工作台单独追加。无金属配方隐藏锭选项。保底使用本分目的权重，份数只影响消耗。沿用现行保底 10%、裁剪 15% 上限，除非另有设计。
- 在对应 `*-designs.json` 登记分组、顺序与部位。默认只生成一张 `craft_plan_tailor_set_<套装ID>`，列出五个 `craft_outputs`。复用灰白绳卷轴和有效的上身缩略索引。学习前隐藏，右键一次消耗一卷、记录一次、开放五条单件配方。重复图纸保留并可出售。独立件按明确安排处理，暂停项保留兼容定义、配方底稿与装备本身。
- [套装归并](../../Source/FPSGAME/Items/TacticalPlans.cpp)和[学习事务](../../Source/FPSGAME/Items/EquipmentPlans.cpp)同步单机、房主、客机与旧档。已学旧单件归并为整套，未用旧图纸只换卷轴。F6 解锁不得写进永久记录。学习、扣料、质量、产出、领取、取消和返料以服务端同一份交易数据为准，处理重放、断线、满包、跨图和存档回写。

## 6. 制作小游戏剪影

从步骤 3 的最终透明图标提取真实轮廓，复用 [extract_true_silhouette](../../Tools/TailoringWorkbench/generate_tailoring_data.py)。保持宽高比和图标同一变换，写入单件的 `patternType`、`outline`、`iconBox`、裁剪时间、容差及难度。分离的多岛图标要指定可连续裁剪的主轮廓，禁止以无关模板补齐。图标更新必须同步剪影。已有策划输入只做逐条合并，不用旧全量生成器覆盖现有配方。练习不扣料、不产物。

## 7. 制作图册并交付

- 复用[阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp)、[目录](../../Source/FPSGAME/UI/DesignFolioDirectory.cpp)和[共用排版](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs)。新套装在所属分目按作者顺序插入一条目录。总览左侧五件和套装加成，右侧分件导航与总用量。五张单件页左侧图标、手写介绍、部位页签，右侧用料、档位保底、强化公式和特性。正文从正式表读取。保留金框、直接跳转、返回、动态页码、滚轮翻页及 Esc 优先合书。
- 生成 1 张总览与 5 张分件跨页，保存到 `/Game/Items/EquipmentBlueprint/Pages/<分目>/T_Workshop_*`，同步图集索引和 Cook 范围。新增图集格位不能覆盖旧索引。导入工具已有首发保护，更新既有分目时只发布有归属的新增或变更图版。学习记录决定收录范围，打开图册时按需加载。
- 一次交付七步完成情况、实际包与制作源、恢复入口、编译结果、未做项目。用户要求审图时一并提供 6 张清晰跨页、总拼图、PDF 和可点击版本。用户要求收尾时执行[收尾审计](../fpsgame-task-closeout-audit/SKILL.md)，区别代码取证、保存后回读和实机联机结果。

- 分开登记穿戴蒙皮、刚性包体、拾取模型和图标棚独立展示源，先检查是否共用资产。图标棚固定第一级时，单独减少远景面数不会降低展示开销。保留可编辑高模，从实际生成的第一级重新计算后续档位的减面比例。遇到空分段合并，按宝石、扣件、缝线实际对应的面片找回材质，逐级看有效区段，不能只比较材质槽总数。
- 按体型与当前上衣选取穿戴资源，备用背包仅请求展示所需资源。静态老配方保留挂件回退。监听主机评估远端挂件距离时用最近的实际渲染视角，专服跳过纯视觉预载。用户要求联机检查时区分组件受力、晚加入、换装、重生和同档重连，不能用单机组件结果代替多人结果。

## 独立背包与套装的差异

- 背包按单款学习。保留 `tailor_<物品ID>`、`craft_plan_tailor_<物品ID>` 和原图集格号，卷五按新增格数排序。新增款式同时维护 [印刷顺序和文案](../../Tools/Items/EquipmentBlueprint/Pages/Backpacks/copy.json)、阅读器的 `Editions` 与发布白名单。独立腰带仍按所属防具分组规则处理。
- [背包配方](../../Tools/Items/EquipmentBlueprint/Pages/Backpacks/catalog.py)去掉木材、层压木条，合并同类皮革，保留树脂胶包等固定材料。原本用锭的款式才开放选锭。面料由 `InputsFor` 追加一匹。现行背包只记裁剪评级，材料与分数均不改变容量。预览、选材、试裁、正式结算、旧档读取、浮窗和图页应一致。
- [收纳图](../../Tools/Items/EquipmentBlueprint/Pages/Backpacks/print.cjs)只画主包新增行和独立夹层，格子比例一致。主包每行 18 格，夹层按物品表列数和行数，缺省值取库存规则。图号固定，页码按收录进度动态计算，页码和返回入口只在审图中模拟。
- 新配方按选择后的完整账单扣料。已付旧工单恢复时核对原实付、面料及旧保底，不能用新清单重扣或放开新工单的必选项。角色图册授予、仓库存取与旧档兼容见[唯一图册](../ue5-save-load-replication/references/unique-equipment-folio.md)。

## 当前可复用工具

- [裁剪剪影工具](../../Tools/Items/EquipmentBlueprint/armor_patterns.py) 传入 F 盘制作批次及本套物品 ID，使用 `--write` 仅重排注册部件的轮廓和图标位置。以整张透明画布的等比变换对齐，保留成对部件的轮廓。未传 ID 时作用于已登记全组，仅在明确要求整批操作时使用。旧五件 ST6 的编号补全是专用迁移参数。
- [组别示例](../../Tools/Items/EquipmentBlueprint/Pages/Work/work-designs.json) · [学习目录与旧档兼容](../../Source/FPSGAME/Items/TacticalPlans.cpp) · [工单结算](../../Source/FPSGAME/Building/TailoringOrders.cpp) · [浮窗](../../Source/FPSGAME/UI/ColdSteelItemTooltipSummary.cpp) · [图册流程](../../Docs/UI/design-folio-plan-20261212.md)。新增部件先编入正式单件目录与配方，再运行对应分目的写表脚本。新增整套时更新图纸映射、图集和生成脚本中该分目的白名单，不复用另一套的图号。
- 仅在用户要求检查时使用[分类与图版核对](../../Tools/Items/EquipmentBlueprint/Closeout20261216/catalog.py)和[工单隔离检查](../../Source/FPSGAME/Development/ArmorSetAuditCommandlet.cpp)。版本样本数随新套装调整。工单检查不覆盖真实网络收发。
