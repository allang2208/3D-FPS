---
name: ue5-item-asset-workflow
description: 为 FPSGAME 制作非枪械物品：写实图标、按形态分流的模型制作、PBR 材质、稀有度掉落光效与接入验收。用于药水、材料、弹药包装、卷轴，以及背包的容量、贴身适配、背带动态和联机接入；枪体、配件和手臂走专用技能。
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**FPSGAME · 物品接入涉及武器、工具、投掷物或附魔详情时**　先读[装备浮窗标准第 12 节](../../Docs/UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情)。「特殊性质」允许为空，只展示非空蓝色 `special`。简介、悬停亮点和独立规则各自保留。

共用流程读取仓库发布快照：[ue5-item-asset-workflow](../_shared/ue5-item-asset-workflow/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

制作文件、检修材料、服务器硬件或调整收集物图标时，读取本项目镜像 [搜索收集物资产](references/search-collectible-assets.md)。个人维护源保留同名参考。 为什么：「搜索收集物资产」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

护甲/手套/鞋靴/裤装的 `bonusStats`、套装、百分比语义与联机目标取值，读取 [装备属性词条、套装与联机取值](references/equipment-stat-effects.md)。 为什么：统一显示单位可避免将倍率、百分比加成和百分点误读为不同的实际数值。

- **2026-12-23 装备/改造件/附魔卷轴/投掷物统一文案与仓储规则**：① 任何装备、生产工具、盾牌、弓、法杖的改造件词缀均遵守 [改造件统一规范与术语标准](../../Docs/UI/modification-part-copy-standard-20261223.md)（`ColdSteelWeaponText.h` 单一词源、`<规范术语> <±数值><单位>`、`special_effects` 强制 `标题｜说明` 分列，改表后跑 `python Tools/UI/validate_modification_copy_standard.py`）；② 新增附魔卷轴须在 `Content/ColdSteelData/enhancement.json` 写全 `restriction` 与玩家可读的完整 `description`（支持 `标题｜说明` 自动分段），固定详情浮窗「完整规则 + / 收起规则 -」按钮直接读取该字段（上半区常驻实算数值、下方追加展开完整规则，禁易缺字 `▴`/`▾`）；③ 投掷物沿用非装备稀有度规则并接入 Scheme B V2 武器级标尺与公式浮窗；④ 全部背包/商店/仓库及 15 类城镇工作台统一遵循「主背包 `Place 0` 优先 + 夹层 `Place 5` 兜底 + `bLocked` 锁定保护 + 城镇主仓全局调用」。 为什么：确保新装备、新卷轴、新投掷物接入即符合统一词缀、浮窗展开与城镇仓储契约。

- 头部装备、第一人称视野层与背包图标完整接入：[头部装备、第一人称视野层与背包图标完整接入](references/head-equipment-and-inventory-icons.md)。按问题读取，历史证据不授权自动重测。 为什么：「头部装备、第一人称视野层与背包图标完整接入」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 背包新增、容量、重力与背带动态及联机，读取[背包工作流](references/backpack-equipment.md)；该引用随仓库发布，可在维护源不可用时使用。 为什么：「背包工作流」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 背包模型正反、全款统一方向及背包栏正面展示，读取[统一朝向与正面图标标准](references/backpack-facing-standard.md)：外侧正面、规范坐标、统一机位、同源出图及旧实例回退。 为什么：「统一朝向与正面图标标准」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 新上衣/身体的背包配对，以及贴合投影压薄背带：[厚衣物背带制作](references/jacket-harness-fitting.md)。 为什么：「厚衣物背带制作」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 腰带插槽、男女腰围、右侧箭袋小幅摆动及装饰箭接入，读取 [腰带与箭袋](references/belts-and-quivers.md)。 为什么：「腰带与箭袋」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

装备近战体力／施法法力减耗、强化与聚能叠加，读取 [资源费用乘区与最低费用](references/resource-cost-multipliers.md)；同件加法、跨件乘法，最终保留正基础费用的 20%，执行与预览共用。 为什么：「资源费用乘区与最低费用」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 食物、食材、烹饪菜肴（`2×1` 横向碗碟 `704×320` 俯拍特写图标、1P/3P 进食动画与《主厨手记》食谱入书），直接转用专职技能 [FPSGAME 食物与烹饪菜肴全链路标准工作流](../ue5-food-cooking-workflow/SKILL.md)。 为什么：食物涉及 2×1 占格、厨台工序、双端持勺/端碗进食与 3D 翻页手册联动，须走完整七阶段标准闭环。

制作鲜鱼、风干鱼或扩展鱼种时，沿用竖向图标与占格迁移约定。 见[鱼类背包图标与旧存档](references/fish-inventory-grid.md)。

- 药品设计图体系（`AlchemyPlans` / 绿绳 `MI_AlchemyGreen` / `requiresUnlock` 锁态）、多效 SAN 药水与写实可采植物（`MSM_TWO_SIDED_FOLIAGE` + 3-LOD 描边与专服隔离），见 [药品设计图体系、配方锁态与多效 SAN 药水闭环](references/alchemy-blueprint-and-san-potion-workflow.md)。

- **2026-12-26 新增 `world_mesh` 地面掉落模型必注册红线与 2:1 布匹面料管线**：凡在 `Content/ColdSteelData/items.json` 为非装备/材料类物品新增或替换 `world_mesh`（如 6 档裁缝面料 `tailor_fabric_*`），**必须在 `Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp` 的 `BuildConsumable()` 中显式放行并加载对应 3D 静态网格**（附专用服无网格物理盒早退与旧网格兜底），否则地面掉落会静默退化为 `/Engine/BasicShapes/Cube` 白色方块；2:1 占格布匹/材料采用 `768×384` AgX Base Contrast 无底影棚图 + Non-Nanite E 类 3-LOD（`1.00/0.22/0.08`）+ 单凸包 `CTF_USE_DEFAULT` + 1K `NeverStream=False` 共享母材管线，并按配置边界保持普通工作台禁直造面料、服装店仅售 Lv1–2 且回收全 6 阶（Lv3–6 走探索搜刮）。 为什么：`ColdSteelPickupConsumable` 采用品类白名单分发 3D 掉落网格，仅改 `items.json` 不补 C++ 白名单会在实机丢弃或探索掉落时出现白方块退化。
