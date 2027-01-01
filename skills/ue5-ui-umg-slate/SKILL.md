---

name: ue5-ui-umg-slate

description: Plan and implement UE5.6-UE5.8 panels, tabs, sections, cards and popups using UMG and Slate. Use for new UI or UI upgrades, FPSGAME Cold Steel design rules, panel/column workflows, Widget Blueprint setup, lifecycle binding, data visibility, input/focus, tooltips and viewport layout.

---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**同屏独立进度。** 复用同一画法和母材质时，为共振、主手装填、副手装填分别持有动态材质实例，固定左右槽，避免同帧绘制时互相覆盖。新一轮计数优先于上一轮完成闪光。见[手枪装填与界面](../../Docs/Publication/G18Pulse18_20261230/Integration.md#装填与界面)。

**FPSGAME · 物品浮窗、装备固定详情与 HUD 同名栏**　先读[装备浮窗标准第 12 节](../../Docs/UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情)。「特殊性质」只显示蓝色特质，空栏省略，简介顺延。长说明按滚动区、卡片内边距和实际缩进换行。栏目布局见[固定详情](references/pinned-equipment-and-glyphs.md)。

- **2026-12-26 右下角统一冷钢提示栏（方案 A）、全工作台结构排版、仓库存入脉冲、悬停改造精简段与 8 行拾取堆叠卡（强制基线）**：① 右下角钓鱼/解锁配方/修复建筑/升级城防/升级营地统一收口至 `UColdSteelToastRailWidget`（1:1 物理像素 `SDPIScaler`、FIFO `0.38s` 错峰、最大 3 卡平推 + 队列胶囊、打开抽屉/对话框暂停顺播、晚进独立 `bHasEnergyCrystalActor` 基线防幽灵卡、`CachedToastDialogue` 禁 120Hz `FindComponentByClass`、客机连点解锁用 `TMap<uint32, FName> PendingUnlockRecipes`）；② 全工作台统一走 `ColdSteelWorkbenchTheme`（`BuildDivider`/`BuildInsetFrame` 结构分区、单行材料卡+`库存`文案、自然比例图标槽、竖排 `« 升/级` / `» 收/起` 边缘凸舌、本地控制器 `IsInTownSupply`）；③ 仓库存入自动切页 + 仅最新卡顺时针 3 圈金色脉冲；悬停浮窗改造段采用方案 B（`X/6` + 稀有度分色，含副手盾牌 `0/6`）；改造台标点覆盖全武器原厂/传说枪身且脉冲沿导引线传导；多件地面物品走宽容拾取 + 8 行可滚轮扎堆卡并双端共用 `CanInteractWithPickup`。详见 [右下角提示栏、工作台主题、仓库脉冲与拾取堆叠规范](references/notification-rail-workbench-and-pickup-pile.md)。 为什么：固化提示队列、工作台排版、联机晚进防幽灵与客户端-服务端拾取同源校验，避免各面板样式分叉与多人同步退化。
- **2026-12-24 UE 5.8 `UEditableTextBox::SetWidgetStyle` 悬空栈指针崩溃红线（强制基线）**：UE 5.8 中 `UEditableTextBox::SetWidgetStyle(const FEditableTextBoxStyle& InStyle)` 直接把 `&InStyle` 裸指针传给底层 `SEditableTextBox::SetStyle`（不拷贝到持久结构体）。**严禁**在 `UpdateScale()`、`RebuildWidget()` 等函数内传入栈局部 `FEditableTextBoxStyle` 变量，否则函数返回后指针悬空触发 `Font Material is not valid` 并在 `SlateRHIRenderer` 中引发 `EXCEPTION_ACCESS_VIOLATION` 崩溃；所有调用点必须使用所属 `UUserWidget` 上的 **`UPROPERTY(Transient) FEditableTextBoxStyle`** 持久成员（范例见 `ColdSteelWarehouseWidget::SearchBoxStyle`、`ColdSteelInventoryPopup::QuantityStyle`、`ColdSteelShopWidget::QuantityStyle`）。 为什么：这是 UE 5.8 UMG→Slate 样式桥接的真实内存安全陷阱，仅靠静态编译无法发现，会在打开仓库/商店或窗口缩放时随机必崩。
- **2026-12-23 物品浮窗 Scheme B V2 × 附魔详情按钮 × 改造件三层分离 × 武器组高对比 × 技能树秒开性能红线（强制基线）**：① 物品浮窗统一采用圆角暗枪钢 Scheme B V2（外框 `12px`、子卡 `8px`、12 子类自动标尺双段条 `SColdSteelStatBar`、780px 双翼左翼 1核心→2详参+内嵌公式→3特殊性质→4简介；含投掷物 `EKind::Throwable` 武器级标尺与公式）；② 固定详情右翼 `附魔效果` 卡上半区始终显示常驻数值与实时技能参数，右上角常驻 **`完整规则 +` / `收起规则 -`** 按钮在下方追加展开 `enhancement.json` 完整规则（`短标题｜说明` 分列，绝不隐藏上方实算数值）；**`Noto Sans SC` 禁易缺字实心小三角 `▴`/`▾`/`▸`/`◂`**（一律改用 ASCII `+`/`-` 或已验 `◆`/`✦`/`●`）；③ 改造件三端全面执行 [改造件统一规范与术语标准](../../Docs/UI/modification-part-copy-standard-20261223.md)（`ColdSteelWeaponText.h` + `GunsmithOptionText.h/.cpp`、`常驻数值` 与 `特殊效果` 分列、改表必跑 `validate_modification_copy_standard.py`）；④ 城镇背包自动联动个人主仓库（左缘高炉同款 `收回/打开` 凸舌）、商店/仓库/全部 15 类城镇工作台统一「主背包优先 + 夹层 `Place 5` 兜底」、物品 `bLocked` 锁定（仅个人持有槽）与仓库检索 6 分类筛选；⑤ 随身装备一号/二号武器组采用方案 A 高对比（激活鎏金 `#262117/#E0C076` + 实心角标 `#DCBA6C/#16120C`，备用冷钢白银 `#1B2028/#667284` + `#323A46/#ECF2FA`），实心角标与居中罗马字绘制于 **`Layer+6/7`**（严禁复用硬编码 `Layer+4` 的 `Label` 被实心底盖字，拖拽预览抬升至 `Layer+8`、`NativePaint` 返回 `Layer+9`，锁标左移避让）；⑥ 全屏技能树与运行期 2D PNG 强制走 `GameInstance` 共享缓存 `UColdSteelDataIconCache`（图标统一 `256×256` + 后台 `≤2张/≤2ms` 分帧预热 + 专服零解码）、技能树常驻 `Collapsed` 复用（关闭须退订 `OnChanged`、停 `TreeCanvas`/`SpecCanvas`/`Notices`/`WheelConfig`、取消拖拽）、`UColdSteelSkillPage` 嵌入态须先调 `SetEmbeddedMode()` 禁解旧列表图、`SColdSteelSkillTreeCanvas` 须经 `RebuildSnapshot()` 缓存视图+视口 AABB 裁剪+30Hz 动画节流，且严禁在 `≥95%` 不透明 `GlassTint` 下叠加全屏 `SBackgroundBlur`（详见 [冷钢 UI 正式规则](../../Docs/UI/ui-cold-steel-design-system.md)）。 为什么：固化浮窗双翼、术语三层分离、自绘 Z 层防盖字、字体缺字与 2D 图标/画布性能红线，杜绝重演每开技能树主线程硬解 200 MB PNG 卡顿与视觉回归。
- **2026-10-27 优先规则**：浮窗、改造栏与数值交付统一用 `%` 单位（`暴击率 +10%`、`暴击伤害 +10%`），不用中文百分比单位；按[百分比显示规则](references/percentage-display.md)执行，覆盖旧显示写法，保留实际公式。 为什么：统一显示单位可避免将倍率、百分比加成和百分点误读为不同的实际数值。

共用流程读取仓库发布快照：[ue5-ui-umg-slate](../_shared/ue5-ui-umg-slate/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

- 锻造/炼药成品预览、配方切换和异步进入状态，读取 [成品参数与准备提示](references/product-preview-readiness.md)。 为什么：「成品参数与准备提示」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

物理书本、纸面文字/图片、长按拖动、书签跳转与 3K 超采/骨骼纸页防马赛克/零自造词条规范，读取 [物理书本阅读器](references/physical-book-reader.md)。 为什么：「物理书本阅读器」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

装备缩略摘要的原有分组与细线见[缩略浮窗分组](references/equipment-tooltip-tone.md)。

装备缩略浮窗的套装进度段（件数 `（4/5）`、凑齐后属性、未凑齐降色）及其三个实现坑（分组分支提前 return、行不要进 RowViews、耗时类要显示负号），读取 [装备浮窗套装进度](references/equipment-set-progress.md)。 为什么：「装备浮窗套装进度」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

暴击类词条的三个口径（倍率 `1.80x`／伤害加成 `+25%`／点数 `+10%`）与浮窗映射写法，读取 [暴击相关术语](references/critical-damage-wording.md)。 为什么：「暴击相关术语」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 玻璃容器式能量条顶部补全、上下端帽对称及魔法漂浮光粒，读取 [浮动能量条端帽](references/energy-vessel-caps.md)，使用实际布局反射并保留版本间制作输入。 为什么：「浮动能量条端帽」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 世界工作台拖动卡片、场景命中坐标及四位置种植布局，读取 [工作台拖动与四位置种植](references/world-workbench-drag-and-four-plots.md)。 为什么：「工作台拖动与四位置种植」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 全屏技能树（P）、game-dev 科技树网格连线的 C++ 移植与 game-dev 金色顶部提示，读取 [技能树与子专精](../ue5-skill-magic-workflow/references/skill-tree-and-specializations.md) 与 [接入规划](../../Docs/UI/skill-tree-plan-20261115.md)。 为什么：「技能树与子专精」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

地图系统的实景底图、输入焦点和冷钢标记表现，读取 [实景底图、地图输入与标记表现](references/world-map-navigation.md)。

新增村民对话、货架详情或排查无 RHI 的目录图标时，读[村民对话与商店预览](references/resident-dialogue-and-shop-previews.md)。

名册卡片与并排装备详情参见[名册卡片与并排装备详情](references/roster-cards-and-equipment-detail.md)。

全界面按钮、栏位、下拉与拖拽组件统一交互音效（视口隔离、隐藏焦点防误触与 FPS 战斗 O(1) 零遍历快返）参见[全界面交互音效规范](references/ui-audio-feedback.md)。

使用 `UInvalidationBox` 隔离主 HUD 重绘（`HUDInvalidationBox` 设 `HitTestInvisible` 仅包裹纯展示型 `DisplayRoot`、可交互 HUD 与全屏遮罩直挂 `OuterRoot` 以根治 UE 5.8 慢路径 `FHittestGrid` 残留）、防止文本/颜色/显隐/日晷/时间轴/进度条泄漏缓存以及状态模型版本键缓存，参见[HUD InvalidationBox 缓存与防击穿规范](references/hud-invalidation-caching.md)。

主 HUD 冷钢透玻分级模糊（`fps.HUD.GlassBlur` + `BlurRadius=10` 2×降采样）、`SBackgroundBlur` `++PostFXLayerId` 命中层翻转防坑、`LeftAlt` HUD 按钮 `IsFocusable=false` 与缝隙透传、拖拽透玻恢复及 `-RenderOffScreen` 离屏命中核验，参见[HUD 毛玻璃分级、命中层隔离与无焦点规范](references/hud-glass-blur-and-hittest.md)。为什么：可见模糊层与缓存箱内交互控件会在 UE 5.8 中制造跨层点击拦截，不关焦点或硬编码旧画刷会引发悬停/拖拽回归。

世界地图路线采用 `FRouteSilkCanvas` / `MakeCustomVerts` 7 站高斯羽化鎏金丝带替代硬边 `MakeLines`（含实车分段与局部红警盾），参见[Slate 自定义顶点丝带与冷钢地图路线](references/slate-custom-verts-supply-route.md)。

滚动区统一接入 `ColdSteelScrollBar` 金色脉冲滚动条（Slate `ApplyGoldScroll`／UMG `UColdSteelScrollBox`，专服跳过、祖先链可见性与几何尺寸门控），以及实时数值抽屉的逐项脏检查，参见[冷钢金色脉冲滚动条与实时面板脏检查](references/gold-pulse-scrollbar-and-live-panels.md)。为什么：各面板复制样式会分叉，未门控的 30 Hz 失效会让隐藏面板持续重绘。

装备固定详情的栏目、脉冲箭头和符号字体覆盖（[操作参考](references/pinned-equipment-and-glyphs.md)）。

3D 实时捏脸工作室（单通道 Lit `FColdSteelPreviewScene` 与 360° 哑光背景罩避免双 Capture 破坏 HairStrands、`IsCompiling()/IsRenderStateDirty()` 毛发就绪门控、`UScaleBox(ScaleToFit)` 竖构图肖像防拉伸、`FontDPI=72`、规避 Texture Pool 红条与 `SColdSteelCenterSlider` 零中点双向滑条），参见[3D 实时捏脸工作室与肖像卡片规范](references/face-customizer-3d-studio.md)。为什么：双相机扣底会破坏 UE 5.8 发丝渲染，未控纹理流式预算与纵横比会造成显存红字与人脸拉伸。

全游戏 20+ 面板统一关闭快捷键（优先级 1 窗口隔离 `FColdSteelPanelCloseInputProcessor`：`ESC` 逐级关闭 + 原打开键开关 + 文本框打字守卫 + `CanOpenGameMenu()` 互斥 + `Esc / <原键>` 按钮标注），参见[FPSGAME 面板与栏目 · 统一关闭快捷键](references/fpsgame-panels.md#全游戏面板统一关闭快捷键esc--原打开键2026-12-05)。为什么：统一在顶层 Slate 预处理器收口可彻底消除子控件失焦失效、PIE 截胡 `Escape` 与面板互斥遗漏。

冷钢公共对话框统一外壳（`WrapDialogueShell` / `SColdSteelAdaptiveGrid` / 随机事件四档成功率分色与 `bEnabled` 缺货禁选 `MakeRichChoiceButton`）及地牢 2× SDF 可移动区域剪影战争迷雾地图（外提 `APawn` 列表防逐格遍历、`IsPatchClear` 5 射线贴墙不盲、前沿 BFS 侦察），参见[冷钢公共对话框统一外壳与白崖深窟 2× SDF 战争迷雾地图规范](references/dialogue-overhaul-and-mine-warfog-map.md)。为什么：共享外壳与有界裁剪避免 NPC/事件弹窗样式分叉与 720p 溢出，2× SDF 剪影与外提 Pawn 列表兼顾地形轮廓真实感与探索帧率。

角色状态栏 V2（统一 `88×76` 双徽章、2×2 微雕资源格+常驻生存三项、560 px 响应式双栏、6 类武器动态实值、384 px 三段式浮窗与顶栏净空避让）、宽幅统一顶部提示栏（最高 `1480 px` 合入教程指引、`LeftFree ≥ 780 px` 开抽屉顶栏停靠与 12 Hz 节流）、教程三层同步 sRGB 金色呼吸高亮（末点同帧清零）及三项高频性能红线（套装总数常量缓存去 10 Hz JSON 解析、隐藏页签跳过刷新、悬停浮窗位置/版本缓存去每帧 `ForceLayoutPrepass`），参见[角色状态栏 V2、宽幅统一顶部提示栏与教程三层同步金色呼吸框规范](references/status-panel-v2-and-tutorial-gold-sync.md)。为什么：统一无底板顶栏与三层同相 sRGB 呼吸可消除方框割裂与色偏，三项性能缓存与门控能根治状态页和悬停浮窗的隐性主线程开销。

盾系列装备浮窗缩略显示标准与模块改造台槽位卡片规范：全部 `IsShield` 装备独立归入 `EKind::Shield`（顶部 2×3 中性核心实值网格、上限 6 行 `SummaryPreview` 正向在上且代价绝不截断、固定详情收拢 `EGroup::Defense` + `防御公式` 抽屉 + `shield_opt:` 同品类可选特性零基线对比），模块改造左侧槽位卡片须走 `category_<slot>` 优先并回退原厂部件图标防空白卡，参见[盾系列装备浮窗缩略显示标准](../../Docs/UI/shield-tooltip-summary-standard-20261206.md)。为什么：让盾牌沿用护甲增减益列表会导致核心防御项重复与强加 `+` 号，缺失品类默认图标回退会造成原厂未改槽位卡片空白。

统一世界交互卡片与物理像素 UMG 控件 DPI 缩放防回归规范：`ColdSteelHUDInteractHint.cpp` 严禁在 `Build*()` 中烘焙 `ReferenceUnits(...)` / `MakeReferenceText(...)`，全部控件须以 1:1 物理像素冻结常量（`InteractCardSpec`：`16/14/12px`、`20×20px` 键帽、`14×9px` 内边距、`152/204/224px` 最小宽、`56px` 下偏）外包实时 `UColdSteelPhysicalScaleHost`（`SDPIScaler = 1 / LiveViewportScale`），改动后必跑 `-run=ColdSteelInteractCardAudit -NullRHI`，参见[统一 E 交互卡片规范](references/unified-interaction-hint-popup.md)。为什么：在初始化阶段按当时视口 DPI 静态除法烘焙尺寸，会在内嵌 PIE 切换全屏/F11 或切分辨率时把整张卡片倍增放大且与动态角标失配。

地牢随机事件对话与选项框（`CompactEvent` 卡片尺寸、`NotoSansSC` 四档字号、6 属性/4 档成功率分色、自动追加 ` · <属性>判定`、2 段式开场与 4 行无滚动条文案字数/结构约束）标准规格见 [地牢随机事件对话/选项框 UI 与标准文案规格](../_shared/ue5-dungeon-random-event-workflow/references/event-dialogue-ui-copy-spec.md)，全链路开发入口为 [地牢随机事件标准工作流](../ue5-dungeon-random-event-workflow/SKILL.md)。为什么：将测实卡片参数与标准文案结构固化为唯一基线，后续开发新地牢事件时不再重复校准换行、字号或手写重复标签。

多武器背包动态 3D 图标 4 级动态优先级（`T0 刚改装 > T1 已装备 > T2 当前打开面板 > T3 关闭仓库`、`Pending` 与 `Stage==0` 实时同步 `Place`、零惩罚抢占与 `LastFittingByInstance` 单机/联机自识别）、UE 5.8 着色器全代理并行唤醒与 `6s/10s` 宽限、截断帧时防单帧卡顿误杀 `PreparationSlices` 及复用 `Rig` 零污染规范，参见 [运行时图标准备与定向刷新 · 多武器动态图标调度](references/runtime-icon-pipeline.md#多武器背包动态图标-4-级调度ue-58-着色器并行就绪与脏机位复位2026-12-19)。为什么：2s 切走阈值短于本机 2.1–5.4s 着色器编译窗且离线仓库项长期占队会导致大量改装枪整局卡在静态原厂图。
