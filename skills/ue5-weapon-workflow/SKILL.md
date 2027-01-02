---

name: ue5-weapon-workflow

description: 开发和维护 UE5 枪械与近战武器，包括双手剑、轻重攻击、连击、突刺、格挡、第一人称弓与可替换部件表（弓体／弓弦／箭台按槽名改造），以及新枪与手模接入、枪匠配件、ADS、机械部件、音效、武器数据与装备存档闭环。用于 FPSGAME 的武器标准工作流；手臂姿态与换弹精修转 ue5-fps-arms-animation。

---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**可切换弹种的手枪挂件。** 选择状态、枪内已入座弹、击发回执分别维护。双持按枪械实例保留已装弹，服务端扣共用备弹，合并库存镜像和回执时避免重复预扣。手炮保留原有模式，霰弹轨迹按实际弹丸数生成。见[手枪与双持](../../Docs/Publication/G18Pulse18_20261230/Integration.md#手枪与双持)。

**换弹与切枪。** 参照[弹鼓动作与跨枪残件](../ue5-fps-arms-animation/references/drum-contact-and-rebind.md)，把独立道具交接、重新绑定时的显示、持枪状态及装填时钟分开处理。

**FPSGAME · 新增武器或修改武器特质、简介与浮窗**　先读[装备浮窗标准第 12 节](../../Docs/UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情)。武器「特殊性质」只列非空蓝色 `special`，不凑条数，不列常规参数和改造槽位。字段分工见[武器说明与特殊性质](references/weapon-copy-and-traits.md)。

**传说枪身、双持与弹射。** 从[枪身取值和联机命中](references/receiver-contact-and-replay.md)区分开火快照、伤害结算、命中特效与击杀奖励。枪械派生变体沿用[整枪减面与切枪加载](references/receiver-detail-and-switch-loading.md)。

折开式散弹枪、通用 QR 后托配枪、握把与左手随动、开镜耗时和齐射扣弹见 [725 与通用后托](references/over-under-and-common-stock.md)。新的 QR 配枪从 Competition_R1 的独立低模主体开始。

### 模式切换与手炮装配

多弹丸枪身的状态、导轨让位、扩容匣与保真减面见[霰弹手炮制作与接入](references/ferro-mode-and-assembly.md)。

[整枪减面、独立附件与切枪冷加载](references/receiver-detail-and-switch-loading.md)

### 导轨与战术挂件 · R3 一体式夹爪

枪身换装、两款镭射、手电、单双挂迁移、前握把或联机落点，先读[导轨与战术挂件 R3](references/tactical-devices.md)，再按需要读[配件标准](references/attachment-standard.md)。保留受控枪身与现有动作时钟。

### 手枪换弹、双持和联机表现

- 接住旧匣的双手动作不再生成物理落匣。独立手允许同时换弹，以枪械实例、左右手和本次换弹记录释放。第一、第三人称共用记录，独立控制器运行时跳过通用单持掉匣。切枪后丢弃旧实例事件，晚加入只还原当前姿势。落匣只作本地表现，专服跳过物理与声音加载，弹药由服务端结算。
- 快速近战的接触探针和命中物品必须指向同一只手，同型号也按实例区分。客户端可预测接触表现，服务端按动作序号和目标去重。远端沿用原动作倍率，装配与开火消息乱序时只对同实例做有时限的重试。收尾与震动结束后停止额外镜头刷新。
- 每发读取当前槽位时用 ProfileView()，仅在确实需要独立历史数据时复制 Snapshot()。换弹开始时缓存当前弹匣，动作开始和结束时更新片段标志。以实际装备切换为失效边界。

处理此类功能时，参见 [模块化枪身、动态附件和背包图的衔接检查](references/modular-receiver-state.md)。

[传说枪身与独立挂件、跳弹结算](references/legendary-body-fit-and-ricochets.md) 记录 ASH-12 双传说制作中可复用的处理方式。

弓的节拍/穿心箭、元素箭与箭雨准备、照明箭以及队友搭箭特效，读取 [弓系准备技能](../ue5-skill-magic-workflow/references/bow-prepared-skills.md)。 为什么：「弓系准备技能」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- **2026-12-23 改造件统一规范与术语标准（强制基线）**：新增或修改任意武器/盾牌/法杖/工具改造件（枪械、弓、剑/刀/斧、战锤、盾、长杖、工具）时，必须严格遵守 [改造件统一规范与术语标准](../../Docs/UI/modification-part-copy-standard-20261223.md) 与 [配件详情与介绍编写标准](references/attachment-detail-presentation.md)：① **三层分离**（`effects` 只放常驻量化修正、禁塞长文与括号说明；`special_effects` 强制 `效果标题｜规则说明` 独立分列；`description` 只写外观不冒充数值）；② **统一术语与格式**（唯一词源 `ColdSteelWeaponText.h`，统一 `<规范术语> <±数值><单位>` 单空格 + ASCII `+`/`-`，如 `暴击率 +10%`、`最大攻击距离 +15%`、`攻击速度 +15%`、`韧性伤害 +15%`、`枪械稳定性 +15%`、`子弹速度 +10%`、`物理护甲穿透 +15%`，严禁近战写 `有效射程`、工具写 `挥击速度` 或使用 `削韧倍率 / 稳定性 / 弹容量 / 子弹初速 / 近战暴伤 / 盾牌防御力` 等旧词）；③ **加载归一化与校验**（目录加载器统一调 `ColdSteelGunsmithText::NormalizeOption`，弓等有 `stats` 部件严禁缺失 `effects`，修改目录 JSON 后必跑 `python Tools/UI/validate_modification_copy_standard.py` 过门禁）。 为什么：三层分离、单一词汇表与自动门禁能根治弓件缺数值、术语分裂和特殊效果与数值混排问题。
- **2026-10-27 优先规则**：浮窗、改造栏与数值交付统一用 `%` 单位（`暴击率 +10%`、`暴击伤害 +10%`），不用中文百分比单位；按[百分比显示规则](../ue5-ui-umg-slate/references/percentage-display.md)执行，覆盖旧显示写法，保留实际公式。 为什么：统一显示单位可避免将倍率、百分比加成和百分点误读为不同的实际数值。

- 双手剑、锤的通用与专属材质，剑火随装备复制，以及握把轨迹检查，见 [模块剑接口与材质](references/modular-sword-materials.md)。 为什么：「模块剑接口与材质」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 锻钢双手剑的剑身与护手衔接、配重、点按与长按分流、横扫折射和主客机结算，读取[锻钢双手剑的剑身、配重与横扫](../_shared/ue5-weapon-workflow/references/forged-greatsword-blades-and-pommels.md)。

共用流程读取仓库发布快照：[ue5-weapon-workflow](../_shared/ue5-weapon-workflow/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

## 副手魔法书

- 魔法书属性、强化、浮窗、专注与联机打断，读取[副手魔法书：属性、专注与恢复](references/spellbook-focus-and-publication.md)。区分单件／总魔攻、瞬时动画／权威结算及活动源输入／废案。 为什么：「副手魔法书：属性、专注与恢复」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 霰弹枪弹药与联机收尾

- 伸缩后托/幻影握把表面、M16/ASH 瞄具座、SUPER90 枪口与加长弹仓组合及改造导航记忆，读取 [配件表面与霰弹枪组合](references/attachment-surface-and-shotgun-combinations.md)。保护有效恢复输入，区分视觉草稿与已应用玩法配方。 为什么：「配件表面与霰弹枪组合」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- SUPER90 弹药快照、权威装填回执、远端道具／枪口和轮盘缺图处理，读取 [霰弹枪权威与表现](references/shotgun-authority-and-presentation.md)。记录实际构建与尚未进行的联机体验，避免用保存或编译替代运行验收。 为什么：发布目标与本地历史可能变化，明确目标可避免把其他历史推到错误分支。

- 腰射／ADS 出光轴、联机光点一致及架枪确认交互，读取 [战术灯与镭射](references/tactical-devices.md) 的最新规则；枪声、火光、退壳与每手机械事件见 [武器音效](references/weapon-audio.md)。 为什么：「战术灯与镭射」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 木工成品评分、弓物理伤害与法杖魔攻通道：[工件品质契约](../ue5-cpp-gameplay/references/paid-workpiece-quality.md)。 为什么：「工件品质契约」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M870 的泵动中断、ADS 保持、枪托近战权威、通用配件衔接及图标手臂剔除：[M870 泵动枪接入](references/m870-pump-integration.md)。按武器实例维护机械状态，区分离线权威检查与真实联机。 为什么：「M870 泵动枪接入」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- S12K 低模封闭、材质、前向弹鼓与专属后托：[S12K 低模封闭、材质、前向弹鼓与专属后托](references/saiga12k-production.md)。按问题读取；历史检查不授权自动重测。 为什么：「S12K 低模封闭、材质、前向弹鼓与专属后托」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 长刀符文、赤霄双斩、逐风前进旋风与三色剑气：读取 [斩马刀改造](references/zhanmadao-legendary-blades.md)。保留独立攻击时钟、改造配方和仍有效的旧版制作输入。 为什么：「斩马刀改造」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 枪械数值审计、优势条件化调参、改一个字段的连带检查（`mag_delta`、旧档硬编码基数、静态 `stats`）以及目录调校字段的实例快照与联机影子问题，读取 [枪械审计与联机／存档连带检查](references/firearm-balance-audit.md)。 为什么：「枪械审计与联机／存档连带检查」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 共享 SVD 动作后换枪体、准星/枪口/弹匣接口与 KV 镜、狙击消音器：读取 [SVCH 换模与实际接口](references/svch-replacement-interfaces.md)。区分目录、数值和真实外观适配。 为什么：「SVCH 换模与实际接口」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 符文战锤、专属锤头、命中苏醒与双重重击，读取 [模块战锤与持续触发](references/runebound-modular-procs.md)；按攻击与目标分别去重，持续刻印通过复制状态恢复。 为什么：「模块战锤与持续触发」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 弓的装备加速、手动／快速／连续搭箭快照与远端阶段时钟，读取 [装备目录迁移与远端动作时钟](../ue5-save-load-replication/references/equipment-tuning-and-clocks.md)。 为什么：发布目标与本地历史可能变化，明确目标可避免把其他历史推到错误分支。

装备近战体力／施法法力减耗、强化与聚能叠加，读取 [资源费用乘区与最低费用](../ue5-item-asset-workflow/references/resource-cost-multipliers.md)；同件加法、跨件乘法，最终保留正基础费用的 20%，执行与预览共用。 为什么：「资源费用乘区与最低费用」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M24 的独立枪托/后握把、原厂分区、局部表面修订与恢复链：[M24 模块化与恢复](references/m24-modular-recovery.md)。 为什么：「M24 模块化与恢复」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 雷神之锤、贯雷留场召回、疾雷及多改造攻击入口：读取[雷神之锤、贯雷留场召回、疾雷及多改造攻击入口](references/thunder-hammer-lifecycle.md)。 为什么：「雷神之锤、贯雷留场召回、疾雷及多改造攻击入口」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M24、PKM、LMG201 的支撑判定、镜头限位与展开／收架交接，读取 [共用脚架部署](references/shared-bipod-deployment.md)；保持显示约束与权威资格分离。 为什么：「共用脚架部署」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 单手斧拆分、连续刃厚、原厂 PBR、图标留白与斧面符文：[单手斧模块与符文](references/hatchet-modules-and-runes.md)。 为什么：「单手斧模块与符文」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 强化突刺替换、固定停帧、镜头至剑尖汇聚和配重被动：[强化突刺与剑气跟随](references/highland-thrust-follow.md)。第一／第三人称都使用当前可见剑尖，属性与服务器同算。 为什么：「强化突刺与剑气跟随」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M24 后托平滑拼接、瞄具导轨座、止鸣及消音声：读取 [M24 后托平滑拼接、瞄具导轨座、止鸣及消音声](references/sniper-stock-and-zhiming.md)。 为什么：「M24 后托平滑拼接、瞄具导轨座、止鸣及消音声」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

涉及快速近战改造、伤害通道及检视声音时，读取 [快速近战改造、伤害通道及检视声音](references/quick-combat-variants.md)。 为什么：「快速近战改造、伤害通道及检视声音」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M249 六槽改造、侧插供弹、脚架、瞄具瞳距和逐件材质，读取[M249 模块化接入](references/m249-modular-integration.md)。区分当前资产与已退役方案，手部精修转对应手臂参考。 为什么：「M249 模块化接入」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 武器放到工作台后散架、配件错位或展示未就绪，读取 [工作台冻结姿态](references/workbench-frozen-pose.md)。 为什么：「工作台冻结姿态」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 副手盾牌（建模/动画/主手避让/猛击与冲撞专精/4 阶段池化特效/3P 姿态步态、手枪盾 V2 垂直盾墙架枪与双臂 IK、复仇飞盾零碰撞归手/滑铲牛仔换弹/多重弹射反贴脚 2.2 m 门禁及盾冲高低差续冲）、`UMeleeGuardComponent` 统一多武器格挡弹反及脚架稳定拉栓换弹，读取 [副手盾牌与统一近战格挡](references/offhand-shield-and-universal-guard.md)；盾战多人空间音频见 [近战与副手盾牌战斗音频](../ue5-audio-workflow/references/melee-shield-combat-audio.md)。注意 `UMeleeGuardComponent::SyncRuneSwordMirrors()` 仅允许镜像 `TwoHandedSword`/`Warhammer`，禁止把盾/弯刀/手枪盾格挡态写到未装备的 `RuneSwordComponent` 上（否则 `RuneSword->IsBusy()` 会持续打断手枪+盾架盾 ADS）。 为什么：集中约束格挡扇区、避让信封、归手防卡死与联机多播边界可避免各近战武器重复造轮子与双播漏播。
- 大范围多表武器/枪匠数值重平衡与数据审计，走 [DSH 桌面端协同工作流](../dsh-delegate-workflow/SKILL.md)（事实提取 + 定制 L0 校验器 + L2 精修与 C++ 硬编码核查）；高面数（`>50k`）非 Nanite 模块化配件导入时同步生成 4 级 LOD（`100%/35%/12%/4%`，见 `Tools/Weapons/LegendaryStock20261006/add_stock_lods.py`）。 为什么：确定性 L0 校验配合多级 LOD 可同时防数值漂移与 3P/联机远距面数暴涨。
- 传说/战术枪身前置解锁双战术槽、跨家族平导轨夹座与图标材质预载、量化坐标连通分量剥离木护木转接座、`ArmHinge55` 非破坏左手整臂 `DA_BF_*` 懒加载及高模枪身 4 级 LOD 隔离发布，读取 [传说枪身导轨门控、贴轨握把拆分与非破坏整臂适配](references/akm-modern-chassis-rail-and-grips.md)。 为什么：集中规范枪身门禁、转接座去留、整臂淡出窗与 LOD 发布可避免改坏原厂握把/动画并根除远距满面渲染与首装卡顿。
- 武器传说符文、通用 3D+POM 混合符文与立体珠宝徽章需按「CAD 珠宝浮雕工艺 / V5 精雕标准 / 混合 V4 通用符文」（全刃型实体 3D 浮雕、CNC 双阶斜切、多孔对称闭环、v3.2 微 POM 与 `blade_2` 模块化挂接）制作时，转读 [武器 CAD 贴面珠宝浮雕工艺](../ue5-weapon-cad-relief-workflow/SKILL.md)（子章节见 [Blender CAD 放样与 AO 烘焙](../_shared/ue5-weapon-cad-relief-workflow/references/cad-geometry-and-ao-baking.md)、[UE 5.8 导入与模块挂接](../_shared/ue5-weapon-cad-relief-workflow/references/ue5-import-shader-and-wiring.md) 与 [混合 V4 CAD×v3.2 POM 与联机防雷](../_shared/ue5-weapon-cad-relief-workflow/references/hybrid-v4-streamline-pom-and-mp-guard.md)）。 为什么：避免与通用 2D POM 表面符文混用，防止底层刀面与 3D 浮雕重影、多孔错位或 3P 阴影/星屑失效。
- 传说枪身零残留切换（清武器覆写槽仅保 1P 手臂、重置预览全 LOD、过滤 `WeaponTransientFX`、枪身专属去挂片后托路由）、标准装备栏图标与改枪实时同步、全自动开火 8 项零卡顿门禁（预热池/零每发分配/弹壳子步 `≤4`/MID 脏缓存/6 声道）及高模非 Nanite 专用配件 4 级 LOD 持久化核验，读取 [传说枪身零残留切换、标准图标同步与全自动开火零卡顿规范](references/legendary-receiver-swap-and-fullauto-stutter.md)。 为什么：集中固化换模残留、全自动卡顿雪崩与单 LOD 克隆件回退的排查基准，避免新枪身或全自动枪械重复踩坑。
- Meshy 重拓扑 GLB 零减面原生精修、全系 12 支枪械模块化后握统一适配（`(J⁻¹)ᵀ` 解析法线、共享 4K PBR 零显存增量、独立哑光接口材质、3 级远距 LOD、`Normalize()` 老档迁移及辅件 `NAME_None, RF_Transient` 防 1P/3P 撞名与专服早退），读取 [Meshy 重拓扑零减面精修与全系枪械模块化后握统一适配规范](references/meshy-native-pbr-and-modular-reargrip-fitting.md)。 为什么：防止对已重拓扑网格误减面破洞、跨枪改坏法线或 Listen Server 主机 1P/3P 辅件同名覆盖。
- 全 11 平台长枪 **UGR-2 / V6.3 零转接件通用后握把与护圈/月牙扳机标准化**（彻底取代已退役的 `SRGI-1` 外挂转接座；11 平台 22 SK + 2 外壳 + 4 M24 底盘原位统一接口、纯 CAD `SM_UGR2_PhantomSL` V3.1、真实 `idle` 弹匣与手势门禁、M24 独立托 2-Bone IK `FM24ModStockRightHandNode`、M870/Super90 方案 B）、写实军工 CNC 4K 烘焙（ESR-24M / AEGIS-74MC 弧面过渡与零贴花铭文）、RSh-12 前握把倒放切枪 R2 首帧防瞬移及 3P 外壳标签/非专服隐槽/复用渲染旗标/自湿/4-LOD 联机硬防线，读取 [全 11 平台 UGR-2/V6.3 零转接件后握把、写实 CNC 枪身（ESR-24M / AEGIS-74MC）与 RSh-12 前握把切枪工程契约](references/ugr2-reargrip-esr24m-aegis-and-rsh12-contracts.md)。 为什么：枪侧一次统一接口彻底消除外挂转接座的拼缝与突出，固化 3P 标签/隐槽/湿态/4-LOD 防线可杜绝远端重影、红晶失联与切枪瞬移。
- 物理双渲染（PiP）高倍镜连发稳镜（按 `1/DisplayZoom` 修复 `ScopeConvergence`、不对称过阻尼 `ScopeSettledAxialCM` + `WPN_root` 轴向反向稳定）、镜内光学眼盒月牙脉冲（`r ≤ 0.69` 全亮）与 3D 镜框近焦 12-Tap 边缘柔化（`r ≤ 0.965` 镜内零开销直通、实时 CVar 调参），读取 [物理双渲染（PiP）高倍镜连发稳镜、眼盒光学脉冲与 3D 镜框近焦柔化规范](references/scope-ads-recoil-stabilize-and-bezel-softness.md)。 为什么：物理 PiP 主相机 FOV 恒为 1:1 且 7 cm 出瞳对轴向抽动极端敏感，固化方案 A 与孔径直通柔化可彻底根治连发镜环抽搐而不降镜内清晰度。
- 传说枪械长按蓄力齐射（先验蓄力再扣发射令牌/破隐、0.45s 单次 Timer 50% 空枪容错、零瞄漂抖动、远端 `bHaveMuzzle` 音效护栏）、概率冰片抛体联机最大射程宽限/晚进幽灵拦截/瞬态光照隔离、下沉寒气复用预载及步枪快慢机零扭腕拇指拨片与 AR-15 音频，读取 [传说枪械蓄力齐射、触发式抛体特效与步枪快慢机拨片联机契约](references/charge-discharge-and-fire-selector-contracts.md)。 为什么：统一蓄力权威序、远端抛体碎裂竞态与快慢机轻幅拨动标准，避免令牌泄漏、客机丢特效与手部扭曲。
- HK416 传说枪身系统（3 层 `BLEND_Additive+MSM_Unlit` 叠加脉冲光带与传说后托去衔接块同轴直连、1P/3P 拟态隐身 `ResolveUncloakedMaterial` 捕获解包、长枪管 `+8.5 cm` 枪口偏移与 `M4MuzzleVisual` 禁同款早退、Pass-5 4K OptiX CNC 微珠喷砂/DX UV 热区校准/WPO 限位活塞及与 `runeBlades` 共享 G 槽的主动武器技），读取 [HK416 传说枪身改造：纯叠加脉冲光带、长枪管扩展契约、Pass-5 4K CNC 烘焙与共享 G 槽主动技](references/hk416-legendary-chassis-stealth-and-hydraulic.md)。 为什么：固化长枪管外挂消音器切身错位、隐身原材误捕获与非 Nanite 专用后托单 LOD 回退等高频坑点。
- M16A2 传说枪身改造（活体 `SK_M16_Manny` `RefSkeleton` `bone_diffs=0` 防 1P 五指拉爆与 `BVHTree` 法线锁防提把漏空、下导轨单战术位与 5 款去环 3-LOD 前握把、骨挂旋转陀螺环 `bUseAttachParentBound=false` + `BoundsScale=14` 防视锥剔除、`physical_damage_mult` 防死字段、不进弹药带核心弹药 `astral_orrery_core` 全图必耗与服务端客机扣核 `CampfireInventoryRevision++` 防 2s `TickUpload` 刷弹、Blender 5.1 `FBX_SCALE_NONE` 与 UE 5.8 无头命令列门禁、日夜可读 3A 体积电浆 VFX 与重低音音频），读取 [M16A2 传说枪身改造、旋转子件防剔除、非弹药带核心弹药与 UE 5.8 无头门禁](references/m16-legendary-chassis-and-core-ammo.md)。 为什么：集中规避活体 RefPose 错配、0 范围枢轴剔除、沙盒无限弹药误放行、客机周期上传回滚扣弹及无头截图死锁等高频隐性缺陷。
- COD 快速投掷物系统（`XM-108` 破片 / `M-440` 铝热燃烧 / `M-84X` 震撼弹统一 `EThrowableKind` 扩展、快捷栏速投/长按红线 vs 背包右键未拔销手持与占手动作自动放下、预览与实弹统一 `RangedAttackQuery::SweepSingle(ECC_Visibility)` 防撞隐形触发体、碰炸火海解耦 `IgnitionOrigin/GroundOrigin` 防半空悬空、Non-Nanite 3-LOD `[1.0, 0.34, 0.14]` + `2K/2K/1K` 贴图池与 GC 根 3D 音频衰减），读取 [COD 快速投掷物系统扩展、弹道一致与 3A 特效契约](references/throwables-cod-quickthrow-and-fx-contracts.md)。 为什么：统一投掷物双模式交互、弹道通道、地面火海贴落与显存/阴影门禁可避免新增弹种漏接子系统或复发近距凭空挡弹与悬空火海。
- 全枪械换弹物理残留弹匣（`WeaponMagazineDrop`：脱骨无缩放提取 `SM_DropMag_*`、运行时实时继承枪身与传说涂装 `+0.0 MB` 显存、纯客户端 `WorldStatic`-only 碰撞/24 件环形池/3P 手枪互斥）与跨 6 支步枪共享双 4K PBR 弹鼓（`DrumV2_MW19` 分枪弹匣井竖直衔接 + 枪匠时长 `1.00×` 对齐），读取 [全枪械物理残留弹匣与共享双 4K PBR 跨步枪弹鼓规范](references/dropped-magazines-and-4k-drum-pbr.md)。 为什么：集中约束零显存材质继承、无阻塞客户端落匣物理与跨步枪弹匣井衔接，避免新枪漏接残留弹匣或引入额外贴图显存与卡人碰撞。
- 通用配件 4K PBR 翻新（多样化工业型号、3–4 级 Non-Nanite LOD、母材质 `used_with_static_lighting=True`、1P 组件 HWRT/DF/Decal 隔离与重导贴图禁跳过）、机枪哑光写实标准（PKM/M249/QJB-201 Float16 微菱格与原厂机瞄/脚架拆件）、击杀触发型改造件权威闭环（`UVexHeavySuppressorComponent` fail-closed/生产工具防呆/单左手回退）及专服 `-NullRHI` 3P 枪声与隐藏槽逻辑兜底，读取 [4K PBR 通用配件升级、三挺机枪写实翻新与专服 3P 契约](references/attachment-and-lmg-4k-pbr-upgrade-contracts.md)。 为什么：集中固化重导跳过旧贴图、专服 3P 枪声静默与原厂重影、配件缺静态光照标志及高面数附属件卡在 1 LOD 等高频实战坑点。
- MW19 GMod 五类武器移植规范（核准 `M4` 103 骨 Manny 整臂嫁接替代短臂 IK 与 `modular_outfits.json` `M4` 26/26 衣袖兼容、双持 4×4/6×6 混搭与首装、PKM 混合换弹 `+1.0 s` 联动与 M249 拆除衔接块直连侧匣/ADS 零散步与切态防跳变、单持左轮 `SingleCOD`/`SpeedCOD` 与 6→5 发 `BoreAxisRSH` 同轴输运、M870 快装器 R5 `≤0.002 cm` 同轴锁 + `bUseAttachParentBound`/`SetBoundsScale(5.f)` 防视锥剔除与 UE 5.8 Python `Rotator` 命名参数防坑），读取 [MW19 GMod 多武器移植、混合换弹、Manny 103 骨换臂与 UE 5.8 D3D12 工程契约](references/mw19-gmod-port-and-manny-arm-contracts.md)。 为什么：集中固化短臂硬修扭腕、混合换弹时钟失步、左轮 5/6 发翻腕与快装器视锥裁切等高频返工根因。
- 三弓 Apex Bocek R6 重定向与出厂 1× 机械环瞄规范（93 骨 `M4` Manny 共享视模与原生 `grasp_native.json` 替代 V9 裸手 SDF、前臂 `twist_02=0.48 / twist_01=0.94` 去 `172°` 钳位与 `pelvis..spine_05` 防长袖黑块穿模、常量平移 `TargetAnchor - AdsHoldSightBaseCM()` 保留 9 轨动态 ADS 与多弓架 `BVHTree` 共形适配、PCHIP 裁尾拉弓与专服余量/`DrawAnchorCM` 偏心轮联动、`V11d` 锁肩纯铰链肘鞭快近与 `bBowAuthoredTiming` 单时钟、3P `LetDown` 反向相位/专服裁剪 `Ads*` 轨道与 UE 5.8 `VertexColor("")` 材质断线防坑），读取 [三弓 Apex Bocek R6 重定向、93 骨 Manny 抓握精修、1× 动态原厂环瞄与联机专服契约](references/bow-apex-bocek-retarget-and-factory-sights.md)。 为什么：集中固化长袖腋下拉爆、V9 SDF 压扁握拳指节、ADS 旋转锁死、拉弓死区失步与 `VertexColor("RGB")` 静默黑材等跨弓高频坑点。
- 全系 5 款瞄具（`PX-20` / `HX-10` / `PSO-1` / `TX-800R` / `EOTech 552` / `VX-16`）、止鸣消音器（`ZM-762S`）与 M870/Super90 方案 B 升级规范（直锁 `Z=0.000 mm` 1913 夹具去冗余垫块与手枪三道禁装门禁、72 段正圆窄边目镜与水密后镜盘、`WeightedNormal`+`TRIANGULATE`+`TC_BC7`+`1:1` 米制导出防 100× 缩放与枪口冠防 Z-Fighting、M24 凸台 `-16.2 mm` 包覆与 SVD/SVCh 共享 5° 滚转归零、霰弹枪方案 B 单手冲刺/MatchSaverZ/物理快装管双守卫交接、原生 `WeaponWetness` 湿态与重导 4-LOD 防退化），读取 [瞄具直锁导轨、止鸣消音器与霰弹枪方案 B 升级工程契约](references/optics-zhiming-and-shotgun-upgrade-contracts.md)。 为什么：集中固化直锁去垫块、正圆薄框、三狙枪口实测包覆、原生湿态与重导 1-LOD 退化等跨配件高频工程防坑基准。
- 镂空传说枪身精简宿主骨架与高速自转核心（`SK_AKM_FireLance_Base` 双表登记 + `UAKMFireLanceRotorComponent` 三重专服拦截/`bUseAttachParentBound=false`/本地相机遍历）、UE 5.8 Interchange FBX 塌缩绕行（GeometryScript UE-cm `.bin` 直写）、`UAnimSequence` 骨轨大小写映射、D3D12 12 帧着色器预热防灰马赛克、全 3 枪身 Direct R3 3P `bFittedRail` 排序与 Body 0 防木件重影，以及轻机枪 QJB-201 三供弹/PKM 方案 B 运行时上臂避镜/M249 弹箱消闪，读取 [AKM 火长矛 V4、全 3 枪身 Direct R3 战术件、4 后握把抓握与三挺机枪动画/音效工程契约](references/firelance-tactical-lmg201-and-grip-contracts.md)。 为什么：集中固化 UE 5.8 FBX 缩崩、精简骨架漏登衣袖表、3P 原厂件重影及不改左手关键帧消除上臂入镜等高频实战解法。
- MW19 狙击步枪（SVD / SVCh / M24）动作与音频库、RSh-12 前握把低位 COD 切枪、SVCh 非破坏原厂消焰器拆分与全 14 枪传说战术枪托升级规范（Blender↔UE 1:1 零篡改蒙皮红线、未缩指尖 V9 × 实时 UE LOD0 3D `BVHTree` 多后托纯位移落位法、近战空挥↔命中定格 `f0..f14` 101 骨逐位一致与 `!UsesMW19*Motion()` 防闪回守卫、`ClientQuickCombatRejected` 同步中止步枪 `EAKMWeaponState::QuickCombat`、`FittedGunReports` + `LongGunAudio::Asset` 专服 3P 音轨白名单及 M24 `m24_cheekrest` 专服原托防误隐），读取 [MW19 狙击枪 GMod 移植、Blender↔UE 1:1 蒙皮红线、多后托 BVH 落位与专服 3P 契约](references/sniper-mw19-gmod-contacts-and-ds-contracts.md)。 为什么：集中固化 UE 端二次扭臂错位、多后托抓握悬空、近战命中闪回、拒单假动作卡死与专服 3P 静音/误隐原厂托等高发返工根因。
- 原位枪械 4K PBR 全流程精修规范（开放管状 360° 跨槽一体件禁 `recalc_face_normals` + `svol > 0` 与自定义拆分法线锁、1:1 比例锁与水平顶线/共轴机瞄/Legacy 握柄与扳机净空包络、D3D12 实拍防冻结 Ref Pose、骨骼武器绑定真实 `/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD` + LOD0 高精度切线、同步刷新并冷启预热 `Icons/<id>.uasset`、`FPSPlayerBodyEquipment` 专服 `-NullRHI` `Scope` 隐槽防双镜重影、`SVDAttachments`/`M4DrumVisual` 1P 创建即关 RT/DF/GI 及 `WeaponMagazineDrop::AppendPreloadPaths` 专服短路），读取 [原位枪械 4K PBR 精修：360° 一体化法线锁、共轴机瞄与 Manny V9 抓握/专服契约](references/svd-4k-pbr-cad-monobloc-and-contact-contracts.md)。 为什么：集中规避开放管件反面破洞、旧版图标 `.uasset` 残留、写错 `DA_FactoryWeapon_LOD` 路径与专服装镜双镜重影等原位升级高发坑点。
- 发光短胶囊弹道 V15.6（Non-Nanite 1-LOD 解析 `UV.y` 端帽 WPO、缩尾吸收淡出、等距外晕与随弹点光居中）、保色相共池 `M_ImpactSparkV2` 与硬表面 4 阶火花、双持左手手枪战术挂件 `DefinitionForTacticalFamily()` 纠偏与 3P 同步、装备槽 Buff 客机卸下即刻 RPC 关闭 2s `TickUpload` 竞态，以及不改原动画的非线性快装器四端单时钟（`Super90LoaderPushTiming.h`），读取 [发光短胶囊弹道 V15.6、保色相 4 阶火花、手枪双持战术挂件与 Buff/快装联机契约](references/ballistic-capsule-sparks-and-pistol-fixes.md)。 为什么：集中沉淀短胶囊接缝保护、共池火花防偏色、双持混搭 90° 错转根因与客机卸装 2s 同步漏洞，防止同类武器与特效反复踩坑。
- 传说枪身 CNC 机械瞄具精造与 UGR-2 共享骨架双保合并（`LegendaryIronSightAssets.h` 共轴零阻塞 + 4 级 Non-Nanite LOD + 保留 72–76 MorphTarget/活体臂槽）、QBZ-191 过热 V3/V4.2 无泄压线性提速自动过载（20 发满热 `+50%` 射速、过载后坐力 `+30%`/稳定 `-25%`/穿甲 `+25%`、枪口断层修补、与体力条等宽 HUD 进度条及 3A 气刃热浪）、AKM 火长矛 V4 烈焰螺旋锥与威龙喷气突刺（全自动 30 发蓄热、遇阻 `3.5 m × 90°` 伞形爆发双向击退与击杀重置 CD/返还 50% 热量、单调序号与 `0.85 s` RTT 多播去重）、附魔「感电的」环绕刃弧（Ribbon `Activate` 序防穿模丢弧、缓动细腻紫蓝电弧与四重专服守卫）及 UE 5.8 无头 3A 武器 VFX 铁律（禁 Custom 内 `Texture2DSample`、`TemporalResponsivenessOutput` 删后新建、`UPointLightComponent` 禁 `SetOnlyOwnerSee` 改本地分支门控、120 Hz 脏缓存/冷态 `Deactivate()`、`WeaponTransientFX` 防 1P→3P 漏拷与退役状态图鉴清退），读取 [传说枪身机械瞄具精造、QBZ-191 过热 V3/V4.2、AKM 火长矛 V4 喷气突刺、感电刃弧与 UE 5.8 3A 武器特效工程契约](references/legendary-irons-overheat-firelance-v2-aaa-vfx.md)。 为什么：集中固化 HWRT 材质编译雷区、TSR 自定义输出重影、1P 瞬态特效拷到 3P 队友、点光 C2039 误用、Ribbon 重置吞弧及多播/晚进竞态等高隐蔽性缺陷。
- UE 5.8 骨骼 FBX 重导根骨 `_001` 解包门禁（剥离 `EMPTY(0.01)` 包装并冷启验证 `bad001==[]` 与 `*_Skeleton` 零改）、蒙皮枪身共面 Z-Fighting 严格全覆盖删面 + 纯 X 轴 `-1.05 mm` 内缩（Pit Viper 2011×7）、零拼缝 UGR-2 弧面过渡与三狙水平顶脊 CAD 后托（`BPG-18M` / `SSS-26M` / `M24 玄脊` $+4.104^\circ$ `(J⁻¹)ᵀ` 法线校平）、共享动画轨按 `Definition` 分流的左轮/RSh-12 后坐力校准（`RevolverSingleRecoil.inl`）与 MW19 R8 原味空仓拍枪还原，读取 [骨骼 FBX 根骨 `_001` 防坑、共面穿模根治、三狙水平后托与左轮后坐力校准工程契约](references/sniper-stock-revolver-recoil-and-zfight-contracts.md)。 为什么：集中规避重导 FBX 污染公共骨架、沿法线盲推撕出锯齿、三狙后托下垂/长颈突兀及共享动画轨导致减后坐力改装失效等高频返工根因。
- 沙漠之鹰「金色子弹 Golden bullet」与手枪专属改造工程契约（弯曲机匣 `BVHTree` 实心内嵌 `45°` CNC 嵌金倒角禁悬空圆管、原厂同轴三阶沉孔钟表紧固件、`-61.9%` 零失真 `WeightedNormal` 程序化 CAD 减面、握把上下水平 `0.000°`/左右平行真实斜率防滑纹、全枪原生 `WeaponWetness` 批量注入、离线图标 Rig 切枪防导轨残留、直插大弹鼓 `f45` 零差交接，以及目标侧 `ServerMarks` 清空前先快照射手防 HUD/Tick 泄漏、单/双持空弹自动换弹连招门控与后台补满闭环），读取 [沙漠之鹰「金色子弹」、手枪专属枪口/客制化防滑纹、全枪雨湿与直插弹鼓工程契约](references/de50-golden-bullet-and-pistol-cad-contracts.md)。 为什么：集中固化弯曲机匣嵌金浮空、离线图标串件、目标印记清空泄漏射手状态与空弹自动换弹打断切枪连招等高频隐蔽缺陷。
- M1911「死眼赏金Deadeye Bounty」与专属消音音频工程契约（Blender 5.1 `5 µm` 退化倒角焊除 + `split_edges` / `index_update()` / `PIN_B` 内部零撕裂减面 + `0.15 mm` 内缩同向 BVH 法线传递消除 ADS 掠射炫光与 `pip_uvx` 编码通道断言、全系 `19.20°` 握把轴共轴弹匣与圆弧覆面透弹视窗、双持规范化共享 7 发进度条 + `8` 槽 `RecentFireSeqs` 去重 + 单 DrawCall `MD_UI` GPU 计数栏 + 远端 `OnRep_State` 异步音效预载，以及按 `Definition` 隔离的 1P/3P/专服手枪消音音频路由与竞态重试），读取 [M1911「死眼赏金Deadeye Bounty」无损分件 CAD 减面、19.20° 共轴弹匣、双持共享计数条与专属消音音频工程契约](references/m1911-deadeye-opt-coaxial-mag-and-audio-contracts.md)。 为什么：集中固化无重烘 4K 贴图拓扑减面防 UV 撕裂/ADS 炫光、双持共享条交错序号冲突与单武器消音音频 3P/专服竞态漏播等高频坑点。
- M1911「智能子弹追踪系统」（SB2 无框微反 `MTP_AFTER_MOTION_BLUR` + `ddx/ddy` 抗拖影与箭头尖端归零、权威命中后 50% 弱点弧线追踪与专服空骨守卫、Option-B 原厂态 `+2.95 cm` 三端枪口对齐、纯四边形对称环减面与透明弹匣 `90.0°` 垂直握把 `.45 ACP` 零缝堆叠）、跨 6 枪统一 QJB-201 展开脚架与 240 Hz 双自由度物理阻尼、三款机枪弹药箱 C1 连续非线性换弹时钟（`LMGBoxReloadTiming.h`）及沙鹰金弹远端 `OnRep` 异步预热，读取 [M1911「智能子弹追踪系统」、无框微反抗拖影、6 枪统一脚架与机枪箱弹 C1 换弹时钟工程契约](references/m1911-splitbolt-optic-bipod-and-lmg-clock-contracts.md)。 为什么：集中固化 TSR 透明全息重影、专服空骨退化瞄脚底、扩展前罩无枪口件火光缩膛、统一脚架漏 AlwaysCook 及非持有队友观战同步卡顿等高频隐蔽坑点。
- 武器下机匣与弹匣实心水密封补（禁对开放壳体盲跑 `recalc_face_normals`、UE 5.8 GeometryScript `.bin` 左手外向绕序 `≥ 98%` 硬门禁）、沙漠之鹰三构型 `WPN_Slide` 后置瞄具与 CNC 过渡底座（11 骨架 `Seat_Optic` + `FerroSeats` 复制 + 无镜跳过预载）、G18 50 发磷化精钢弹鼓 V4（Ø58 mm 轮毂环去穿模、低饱和哑光发黑钢、单不透明自湿 4K PBR 槽 + 工匠台/独立改枪台双形态图标）、M4 枪族站立右甩物理隔离与零扭曲原味 GMod 手势贴合，以及专服 `-NullRHI` 3P 原厂 G18/HK416 弹匣隐槽兜底与 `HK416Attachments` 复用 7 项渲染锁，读取 [武器实心封补、沙鹰后置瞄具、G18 磷化精钢弹鼓、M4 零扭曲换弹与专服 3P 契约](references/weapon-seal-rear-optic-drum-and-reload-contracts.md)。 为什么：防止开放武器壳体翻面整侧镂空、重捏手势导致手腕反折、站立换弹弹匣撞角色垂落、独立改枪台缺无框图标与专服 3P 双弹匣重影。

## 本领域的收束

按武器实例与握持侧区分共享供体、改造件的专用网格、源动作和导出件，保留明确在用的旧名控制轨。 具体做法见[分支核对方法](../fpsgame-storage-cleanup/references/branch-checks.md)。专项测试只按用户要求执行。

## 共用后握把与专用包的换版范围

先查实装、预览和回退路径的优先级，再把三角形预算归到实际使用的包。共用网格仍要保留逐枪的安装变换、握姿和适配约束。专用包换版只更新该分件的取用记录。整枪旧指纹保留作历史基线，禁止整组旧导入器盖回新分件。汇报区分源模型减面与实际装备路径的收益。
