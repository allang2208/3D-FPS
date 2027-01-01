---



name: ue5-skill-magic-workflow

description: 开发和迁移 FPSGAME 的主动、被动技能与魔法，贯通技能数据、修炼存档、快捷栏、动作占用、施法手势和 Niagara 特效。火球 V3 是已获用户认可的左手施法基线；手臂蒙皮细节转手臂技能，面板细节转冷钢 UI 技能。

---



## 执行约定

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 以含 `FPSGAME.uproject` 的当前工程根为准，先读 `Docs/Production/README.md` 和 `WORKFLOW.md` 第 4.1 节。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。



弓专属技能的搭箭、持续费用、元素 CD、标记及队友表现，读取 [弓系准备技能](references/bow-prepared-skills.md)。



遵守用户全局规则：后台制作、不主动测试、不跨对话协调。涉及 UE 构建或资产操作时，按需读取[后台开发与接入规则](../ue5-auto-assistant/references/editor-open-development.md)；已读则复用。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。



## FPSGAME 性能开发约束（2026-09-23）



新增技能、被动、属性加成或快捷栏说明时，读取 [性能开发约束](../ue5-performance-packaging/references/fpsgame-performance-development.md) 的高频路径部分。界面只读查询复用解析结果，不递归重复计算整套属性；技能等级、装备、临时状态和时间变化必须继续影响即时结算。 原因：界面高频查询不应反复解析整套属性，但缓存仍需在等级、装备和状态变化时反映真实即时数值。



# UE5 技能与魔法开发



实际工程为 `D:/FPS3D/FPSGAME`。用户于 2026-09-14 确认火球左手 V3「基本达到预期」，指定本工作流为后续技能／魔法标准。此确认针对当前效果，不代表所有武器、联机或异常状态均经过回归。



默认完成必要制作、导出、导入、构建与接入后交由用户测试。仅在用户明确要求时运行检查、测试、预览或验收；发布时执行该次获授权的仓库检查。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。



## 1. 先确定现有入口和完整规则



范围、连锁技能被栏杆或镂空障碍误挡时，读取[范围与连锁遮挡](references/area-skill-occlusion.md)：复用独立栏杆标记与复杂碰撞，多点目标暴露判断，保留实体墙和楼板阻挡。



持杖举起／前挥、右手施法占用、火球／冰锥跟随至接触发射及预览不对线，读取 [持杖施法与瞄准](references/staff-cast-and-aim.md)：手势开始时选分支，同帧杖尖，松手确认与接触发射共用状态。持法杖左键统一发射快捷键／轮盘积蓄魔法、右键纯归副手与预览归属／龙息冷资产防卡死，读取 [持法杖左键统一发射与轮盘防线](references/staff-cast-left-click-and-wheel.md)。

2K 4 通道矢量精细法阵（`never_stream` / 径向分带随层辉光 / 3D 视差实测缩放 / 蓝紫青随机游走 / 暴风雪台风眼云底悬挂定位与无头 D3D12 截帧）、UE 5.8 寒冰晶柱／写实雪尘粒子避坑（`DepthFade` `'Opacity'` 引脚、ISM 标志与无锁新建版本）、写实火焰体积云/热油同源火海/洁净 1P 龙息，以及终极雷狱 4K SDF 符文/顶口云眼衔接/流式显存与专用服短路，读取 [矢量法阵与写实寒冰 VFX 规范](references/arcane-circle-and-frost-vfx.md)。

陨星和灼锋焰甲等火场／武器附魔先读 [陨星与灼锋焰甲](references/fire-magic-migration.md)：原版数值、陨星法杖限定、非魔法附伤隔离、整次修炼与火把特效副本。2026-09-30 用户要求陨星与冰墙仅当前装备法杖可施放，其他技能的范围按明确要求和当前配置执行。





圣光等敌伤友疗的锁定魔法先读 [圣光与敌伤友疗](references/holy-light-migration.md)：同组阵营、Alt 自愈、僵尸分类、治疗与伤害词条分离、续疗，以及现有 Holy Spline 光粒和原版光柱重建。



闪电等锁定连锁法术先读 [闪电与锁定连锁](references/lightning-migration.md)：目标与视线、起手提交、整次修炼、感电／过载以及现有 Spline VFX 的作者入口。当前迁移已接入，未进行实机验收。



雷暴领域与贯穿雷枪读取 [领域落雷与蓄力贯穿](references/electric-magic-migration.md)：随身雷云、松键释放、原版成长与感电增伤、墙面截断、Profile v19退款预留及电系资产作者。雷枪已于2026-10-05、雷暴领域于2026-10-12加入法杖限定；雷暴当前使用从百目黑烟派生的RollingV1乌云，保留室内净空适配，伤害范围与视觉尺寸分离。



电系光柱的粗细、密度、流动与棋盘格问题读取同一引用的「光束制作的可复用规则」；当前制作与恢复入口为ThunderFluxV3，参数和用户测试边界见工程记录。



冰锥或整组多枚投射物的迁移，先读 [冰锥与多枚投射物](references/ice-spike-migration.md)：源码全链、数量台阶、整组冷却／修炼、法杖联动及共享手势。2026-09-16 起冰锥与火球同口径：不再单独计算智力、总量比旧公式低约 30%、蓝耗随等级增长、基础冷却 12→8 秒；旧的「保留原版魔攻＋智力」条款作废，取数一律以当前 `skills.json` 为准。魔杖乘数接口 `wandSpellMultiplier` 已在火球公式预留。



- 原项目用于读取数值、触发条件、成长、修炼方式、动作意图和存档规则；不因迁移改掉技能身份。记录原单位到 UE 厘米的转换。

- 技能定义与每级效果、成本、伤害、经验和界面说明取同一数据入口；被动效果从当前等级派生，不在加载时反复叠加。

- 先列出主动／被动、解锁、等级上限、冷却起点、资源扣除时点、施法接触点、可打断阶段和动作占用。一个已展示但不能升级、保存或使用的卡片不算接入完成。 原因：冷却的起算时刻和倍率属于施放合同，界面与执行路径不能各自扣减一次。

- 当前入口：`Content/ColdSteelData/skills.json`、`Source/FPSGAME/Skills/ColdSteelSkillRules.*`、`ColdSteelSkillModel.cpp`、`UI/ColdSteelStatusModel.*`。专项参数可独立 JSON，原生数值与面板共用计算结果。



冰墙的凝聚、建筑式预览、R 切高／矮墙与发射成墙，读取 [冰墙迁移](references/ice-wall-migration.md)：原版物理伤害、整次修炼、连续碰撞／导航、脚架顶面和未释放退款。资产已后台保存，实机状态以工程案例为准。



## 2. 玩法、进度和快捷栏一起接入



- 技能组件管理玩家的请求、阶段和生命周期；投射物保留施法参数快照、飞行和命中表现；状态模型提交资源、冷却、修炼与存档。UI 发请求，不直接结算伤害或扣资源。

- 用户于 2026-09-15 指定：有指向的投射物魔法默认支持“实际直击要害必定暴击 + 随机暴击”，单次只结算一份暴击加成，范围波及目标不继承直击要害结果。开发此类魔法时读取 [投射物魔法暴击](references/projectile-magic-critical.md)，保留完整碰撞部位并接入共用暴击／修炼路径。 原因：每个实际命中目标和部位都有对应结算上下文，复用错误命中数据会改变伤害结果。

- 排队不扣费；动作实际开始后一次性提交成本。命中、击杀和多目标奖励按同一次事件合并，由同一状态入口提交经验和升级，再按现有策略持久化并通知界面。旧存档迁移补项，不重置已获得的技能。

- 明确死亡、退出、重载及未结束技能的资源／冷却处理。火球当前已有投射物复制、网络施法与权威伤害入口；修改沿现有网络合同处理，具体运行覆盖仍按证据说明。原因：本地与权威状态共同参与施法，不能再用早期“仅单人”规则指导当前接入。

- 冷钢技能列表、详情效果对照、修炼卡片和图标见 [UI 技能](../ue5-ui-umg-slate/SKILL.md)。拖动交换、技能／物品混放与 E 优先交互沿用项目快捷栏规则，不各写一套输入或持久化路径。 原因：「UI 技能」记录该任务的专属入口和边界，按主题引用可避免另写一套相互冲突的步骤。

- 新技能图标使用当前冷钢风格并接入 `skills.json` 和图标恢复脚本；不要仅生成图片或悄悄回退旧项目图标。 原因：正式图标需要数据引用及恢复链，单独图片不会被运行界面使用。

- 火球图标按 2026-09-14 用户要求改为火红主体，保留银框与石墨暗底；当前图源为 `Skills/fireball_ember_red.png`。元素辨识优先调整主体颜色，冷却／缺资源等状态继续由原 UI 处理；具体配色遵循项目冷钢 UI 正式规则。 原因：颜色与样式承担既有信息角色，局部重定义会让相同状态看起来含义不同。



## 3. 按动作实际占用协调输入



- 左手施法只在实际凝聚、发射及收手阶段占用左手。近战、采集、换弹、装备、检视、ADS 等已经开始的冲突动作自然完成，再执行一次等待中的施法请求。 原因：左手仅在实际施法阶段占用，已开始的冲突动作和等待请求需要明确交接以免丢失或重复触发。

- 左手被装备长期占住时（双持手枪的副手，`AFPSGAMECharacter::IsLeftHandHeldForCast()`）不排队等待：请求直接拒绝，快捷槽提示「左手占用」闪烁＋上跳 3 秒后消失，中途转为双持的排队请求同样丢弃。只有会自行结束的冲突动作才排队。提示计时与曲线见 `FPSLeftHandNotice.h`，记录见 `Docs/Skills/left-hand-occupied-notice-20260916.md`。

- 投射物法术统一输入：点按发射；悬浮状态下长按绑定槽显示红色弹道预览（共用 `FPSMagicPreview`），松手才发射。凝聚期间的按下仍是原排队行为，菜单打开会清掉预览；释放分支必须校验该法术的 `IsAimPreviewActive()`，避免预览随投射物消失后仍触发一次施法。记录见 `Docs/Skills/magic-aim-preview-20260917.md`。

- 新增投射物法术时按 [法术弹道预览](references/trajectory-preview.md) 接入：输入契约、解析弹道预测与绘制坑（虚线节奏、勿叠暗色宽线、每帧 Flush）都在那一份里，不要另写一套。 原因：高频显示路径会放大重复计算，按变化刷新才能保留同样内容而减少无效工作。

- 施法期间阻止新的左手冲突动作；枪械可腰射，空仓自动换弹延迟到收手结束。移动、跳跃、滑铲和闪避沿用既有自由移动规则。

- 火球采用脱手悬浮：凝聚后手恢复正常动作；后续发射手势从当时的持握姿态进入，球体从当前悬浮位置发射，不重新拉回手上。其他魔法是否持续占手按其设计决定，不强制套用火球。

- 动作、发射接触和特效交接共享时钟；重定时同步业务接触点。收手从实际退出姿态和进度开始，不跳到最终姿态。



## 4. 动画与特效制作



换用现有火焰包时，先读 [原生火焰材质与 Niagara 适配](references/native-fire-vfx.md)：Cascade 参数读取、图集/动态输入、黑焰曝光及重建依赖的归档边界。



- 动作前实际查看现有参考，读取时长、帧率、接触和左右手职责。自然节奏来自起势、加速、制动、收势与肩肘腕／手指先后，不只对两个姿态作同速插值。

- 制作施法手势或处理手臂变细时，读取 [施法与完整骨段](../ue5-fps-arms-animation/references/casting-arm-volume.md)，再修改现用左臂层；保持当前 Manny 网格、骨长、权重和右手职责。 原因：手部接触、骨段长度和关节弯曲共同决定姿态，单独满足一个数值仍可能破坏人体轮廓。

- 特效资产选择、缓慢燃烧、按速度向后拖尾以及棋盘格修复见 [火球 VFX 制作经验](references/fireball-vfx.md)。先辨认现有资产的输入和依赖，再创建项目专用副本。往现有系统里加**外部包的发射器资产**前，先确认那个资产原本的生命周期与输入口径：把 Vefects 火苗套成主体用的 `Self` 曾让整条火球系统静默失效（2026-09-18，见该引用文末）。

- 同步可编辑源、作者参数和引擎导出。火球游戏内使用程序化左臂层，源 FBX 作为继续编辑的交付；不要误称正在播放整副手臂 FBX。 原因：程序化运行层与可编辑 FBX 承担不同用途，交付源不代表运行时在播放该文件。



## 5. 归档和交付



火球按用户要求调整后的伤害、范围、成长、消耗、冷却与修炼基线见 [火球数值优化](references/fireball-balance.md)。2026-09-15 已改为仅魔攻系数、蓝耗成长和 12→8 秒冷却；不要用旧迁移公式覆盖当前配置。 原因：同一个数值在不同区域重复或换口径展示会产生歧义，详情需要保留明确的数据来源。



在项目根读取 `WORKFLOW.md` 第 4、5、8 节及 `Docs/AssetSetup.md`。只归档确认被替代且无有效调用的本次废案；生成链的中间输入、共享母版和当前源继续保留。按原路径、替代物、大小和 SHA-256 记录 `trash/<task>`，原地保留正式资产路径。



技能与参考文档同步个人目录和工程 `skills/` 镜像。公开 Git 只提交本次合法源码、配置、作者脚本及记录；Manny/Fab 二进制、完整源姿态、私人参考照和缓存保持本机。交付区分用户确认、历史构建、本轮检查和未测试范围。



当前实现与归档边界：项目 `Docs/Skills/fireball-left-hand-20260914.md`、`Docs/Skills/skills-magic-publication-20260914.md`；火球写实效果、要害暴击与冰锥后续整理见 `Docs/Skills/skills-magic-publication-20260915.md`。



## 旋转近战与动作锁定



上挑（2026-10-15）：双手剑／双手锤共用 `ColdSteelSkillModel::ApplySkillWeaponHit`，伤害与削韧结算后对 `swordUppercut` 调用 `ReceiveForcedLaunch`。普通怪物直接可击飞；有韧性条的精英、领主和首领仅 `Broken` 阶段可击飞，当次破韧立即生效。不要在武器局部命中重复追加普通推退。说明同步技能数据与详情页；工程记录 `Docs/Skills/uppercut-forced-launch-20261015.md`，未实机测试。 原因：同一事件可能经过多个通知或命中分支，重复累计会改变原有奖励与费用。



开发大旋风或类似旋转横扫技能时，读取 [大旋风：近战范围技能与动作占用](references/whirlwind-melee.md)。覆盖近战限定、数值/修炼/存档/快捷栏、同目标去重、全阶段移动锁与ALT仅光标交互；自由移动的左手魔法规则不套用到大旋风。



## 蓄力近战与修炼



开发重击等蓄力近战技能时，读取 [蓄力近战与修炼](references/charged-melee-training.md)。





## 怪物施法表现



怪物的全身施法联动与火球／冰锥离身蓄积参考 [M-07 施法位置](../ue5-monster-workflow/references/blind-supplicant-m07.md)：掌骨世界位置加角色前向偏移，骨骼最终变换后同步蓄积组件及 Niagara 世界位置参数，发射和提前量使用同一原点。M-07 的 V24 动作被用户否定，V28 改用成熟左手施法源，整体重定向与调速后按共同边界拆成蓄力／释放；离身偏移保留。未游戏测试，不能将本例 65 cm 偏移或施法节奏直接作为第一人称或其他体型的默认值。 原因：归档存在只说明仍有恢复材料，并不撤销用户对该候选的否决。



## 快速进战（F 键主动技能，2026-09-17）



法杖主手的 F 快速近战按 [长杖模块化制作与接入](../ue5-weapon-workflow/references/staff-modular-production.md#法杖快速进战2026-10-01)：空副手左拳，副手手枪固定复用双持左手近战。当前数值以 `skills.json` 为准；2026-09-26 起已取消独立冷却与眩晕，完整动作结束即可再用，下文 2026-09-17 的 12 秒冷却／眩晕及旧伤害数字仅为历史记录。



`quickCombat`：触发键 F（武器检视已让位到 L）。剑类走符文剑第四连击配重锤（`BeginQuickCombatStrike`，复用第四击节奏与单目标窄走廊）；单持手枪走程序化握把砸击（**V5 关键帧化候选，等 Dan Wesson 715 实机验收**；V1–V4 被否，根因与教训见 [手枪握把砸击尝试](../ue5-fps-arms-animation/references/pistol-grip-bash-attempt.md)）。命中 2m 单目标：伤害 25+5×等级+力量×(5+0.1×等级)，击退 1m、眩晕 (2.5+0.1×等级) 秒（怪物 `ReceiveStun`）；基础冷却 12s（预留-结束起跳合同）；修炼释放 +1、技能击杀 +15。数据入口 `skills.json:quickCombat`；动作参数集中在 `QuickCombatPistolMotion.h` 的 7 键表（0.60s 六段节奏、肘极/肩线/左手松握/相机语言、命中探针方向），组件 `FPSQuickCombatComponent.*`，姿态层 `FPSCastingMeshComponent::ApplyQuickCombatPose`，打击探针 `GetQuickCombatStrikeProbe()`；案例与未测范围 `Docs/Skills/quick-combat-placeholder-20260917.md`。



## 手枪快速近战（握把砸击）现状修正 2026-09-18



本节替代上文 `quickCombat` 段落里"单持手枪走程序化握把砸击（V5 关键帧化候选）"与"姿态层 `FPSCastingMeshComponent::ApplyQuickCombatPose`"的说法——程序化姿态层已在 V9 整段删除：



- 动作走**作者源单发 clip**：`/Game/Weapons/DanWesson715/QuickCombat20260918/Animations/A_DW715_quickcombat`（0.55s、接触 0.26s、接触后 3 帧顿帧），由 `FPSGAMECharacter.cpp` 的 `TriggerPistolQuickCombat` 播放。

- 组件 `FPSQuickCombatComponent` 只负责阶段时钟（按 clip 长度换算 `ConfigureForClipLength`）、握把底打击探针 `GetQuickCombatStrikeProbe()`、命中确认 `NotifyConfirmedWeaponHit`、击退/眩晕、镜头语言与音效；伤害/冷却/修炼口径不变。

- 音效：起手音 `/Game/Audio/QuickCombat20260918/S_QuickCombatSwing`（用户指定的 quickhit2.mp3），命中音回退到 `S_MeleeHit_Quick`。

- 状态：代码与资产已就位并编译（Game + Editor），待用户实机手感判定；案例 `Docs/Skills/quick-combat-placeholder-20260917.md`、音频 `Docs/Audio/quick-combat-swing-20260918.md`。



## 武器改造对法术与近战技能的覆盖



处理法杖吊坠跨法术漏用、重复眩晕、混合寒冷或近战技能漏掉装备倍率时，读取 [改造效果合同](../ue5-weapon-workflow/references/attachment-effect-contracts.md)。额外状态进入施法快照并由共同权威命中施加，表现层不得重复结算；无伤害光环与次生伤害按各自语义处理。 原因：客户端表现与服务器结算可能重复经过入口，权威路径必须保持一次有效事务。



- 涉及技能数值审计与修炼项接入(2026-09-17/18)时，读取[技能数值审计与修炼项接入(2026-09-17/18)](references/skill-balance-training.md)。



## 魔法书专注与施法快照



- 法杖＋副手书的施法加速、减耗、受击扣魔及影子档案事务，读取[副手魔法书](../ue5-weapon-workflow/references/spellbook-focus-and-publication.md)。派生电系法术只应用一次专注；客户端反应与服务器扣魔通过轮次和累计记录衔接。



## 持续魔法联机



暴风雪自 2026-10-14 起是必须当前装备法杖的高级魔法；施法门槛、切杖退蓝及快捷槽提示读取 [暴风雪迁移](references/blizzard-migration.md) 顶部规则，覆盖历史“无需法杖”。 原因：界面高频查询不应反复解析整套属性，但缓存仍需在等级、装备和状态变化时反映真实即时数值。



龙息、雷暴领域和暴风雪的施法编号、预测回执、异步表现、奖励档案及离场结算，读取 [持续魔法的联机状态与收尾](references/persistent-magic-network.md)。



## 已学技能进入预载（2026-10-15）



新增或替换战技／魔法运行资产时，同步维护 `Source/FPSGAME/Skills/PlayerSkillAssets.cpp` 的资源入口（暴风雪复用原路径表）。进入准备顺序为存档与场景就绪、已学战技、已学魔法、释放输入；同类按 `SkillCatalog()`，不按快捷槽筛选。`FPlayerSkillPreparation` 顺序异步加载并保留句柄，轮询 Niagara 编译／渲染可用状态，不实际施法。保留快速进入、换图、取消重试与客户端路径。制作记录见 `Docs/Skills/learned-skill-entry-preparation-20261015.md`；未实机测试，不能宣称所有首次施法卡顿已消除。 原因：文件名与版本标签不能证明正在使用的对象，制作需要对应实际引用的资源身份。



### 进入预载等待陷阱（2026-10-15 用户实测）



技能队列曾卡在冰锥引用的世界级附加 `NS_IceImpactMist`，包加载已经完成但 `IsReadyToRun()` 一直为 false。它原本由 `UFluidPresentationSubsystem` 在世界开始时异步加载和建池，不应重复作为所有技能进入的硬门槛。大旋风前景替换表也只能按随身武器、握柄和部件实际引用筛选，不能整张预载。已就绪资源按小时间预算批量推进，避免“每帧一个”叠加编辑器后台 3 FPS 的人为等待；新编译/PSO 请求仍让出当帧。详情与用户重试日志见工程 `Docs/Skills/learned-skill-entry-preparation-20261015.md`。



### 当前方案覆盖：进入后后台加载（2026-10-15）



用户因继续卡在 94% / 冰锥而要求回退。撤销此前“技能全部准备好才进入”的门槛；场景完成即恢复操作，加载遮罩淡出后由 TransitLoadingSubsystem 顺序推进已学战技、魔法。每次一个异步资源请求，保留引用/去重，取消换图安全，结束停止额外 Tick。不得再用 Niagara IsReadyToRun、材质 ShaderMap 或 PSO/强制编译作为进场条件；单项失败只记日志并继续。以上覆盖本技能此前的进入预载放行条款；记录仍见 Docs/Skills/learned-skill-entry-preparation-20261015.md。默认不自动测试。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。





### 全已学技能的后台准备补全（2026-10-15）



用户进一步要求排查其他战技/魔法的首用加载。继续先放行场景，再按目录顺序准备已学战技、魔法；当前实现允许在后台逐资产进行非强制 Niagara 编译、PSO、隐藏预备实例、音效 Prime 和组件绑定，每帧一个新操作、等待有上限，绝不作为进入条件。玩家技能 BeginPlay 使用 PlayerSkillAssets::Defer 注册资源回调，由同一队列接入；新增/覆写软引用同时列入 Gather/ExtraPaths。新学技能自动追加，普通属性变化不复制全背包或重复预载。龙息复用自己的实际流体实例，战锤分帧预建实际撞击池；普通 Niagara 使用隐藏代表实例提前准备共享脚本/管线，不宣称每次施法的组件分配都消失。参见 Docs/Skills/learned-skill-background-audit-20261015.md 与 PlayerSkillRenderPreparation.*。该规则覆盖旧的“后台队列完全不做渲染准备”；进场非阻塞规则不变。



### 冷资源的待提交编译不能当作已在编译（2026-10-15）



龙息用户实测持续“火焰准备中”，原因是 UE 5.8 的 `HasOutstandingCompilationRequests(true)` 包含 `NeedsRequestCompile()`；不能因此只执行 `PollForCompilationComplete(false)`，否则请求从未真正提交。技能后台准备改用 `PollForCompilationComplete(true)`，只提交待处理的非强制请求，并按帧轮询，不能改成运行时 `WaitForCompilationComplete` 或进场等待。适用于龙息拥有者实例和通用技能渲染准备；后台顺序、逐项超时与场景放行保持。直接证据及会话接入记录见工程 `Docs/Skills/dragon-first-cast-preparation-20261015.md` 顶部。本次不更改 R6 火焰外观。



### 首次火焰必须包含实际绘制材质准备（2026-10-15 实测）



重新进入游戏的真实画面曾出现：Niagara/GPU 实例已就绪且扣蓝正常，但首次火焰仍缺失。龙息预热使用可参与渲染的组件，同时将 Strength 置零，使发光、密度和温度消光均不可见；按帧等待实际 MI/MID 对应的 ShaderMap、编译与 PSO 可用，再暂停隐藏驻留。不能只看系统实例，也不能拿未使用的基材 ShaderMap 当作实例材质状态。准备不得加入进场放行条件或同步等待。R6 外观与玩法保持；本轮验证源和截图见 `Docs/Skills/dragon-first-cast-regression-20261015.md`。 原因：资源加载与可绘制状态不是同一步，可选准备必须避免把场景进入条件无限延长。



- [坚冰铠甲表现与联机](references/ice-armor-presentation.md)：2026-10-18 本轮实现经验与恢复边界，按问题读取；不授权自动测试。



## 地面魔法的范围合同



陨星准备卡住、范围预览拖动、斜坡判定、起手锁点及提前销毁结算，读取 [地面魔法的预览、范围与锁点](references/meteor-ground-contract.md)。



装备近战体力／施法法力减耗、强化与聚能叠加，读取 [资源费用乘区与最低费用](../ue5-item-asset-workflow/references/resource-cost-multipliers.md)；同件加法、跨件乘法，最终保留正基础费用的 20%，执行与预览共用。

涉及武器附着火焰与迅捷电环时，读取 [武器附着火焰与迅捷电环](references/weapon-attached-buffs.md)。

## 连段武技与跳跃落地时钟

连斩分段、命中停帧、第三人称同步，以及跃击标准腾空与深落差衔接，读取 [武技动作与权威时钟](references/martial-action-clocks.md)。
