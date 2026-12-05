# FPSGAME 面板与栏目

法杖六槽改造的格式统一见 [法杖模块化制作](../../ue5-weapon-workflow/references/staff-modular-production.md) 的「改造栏统一格式」：复用共用分类／卡片状态、完整配件说明及四列比较；详情与总览从 `ColdSteelStaffModificationUI.h` 取同名同单位字段，显示实际杖冠激活条件，不通过 Description 的符号猜收益。工程记录为 `Docs/UI/staff-gunsmith-format-plan-20261003.md`，未游戏测试。

## F6 生成物品目录（2026-10-03）

生成物品下拉使用 `UDevelopmentItemPicker` 的 Slate 菜单：类别标题下方分隔线，子标题下方缩进实际物品行。标题不可选，选择事件传 Definition；名称重名不会串项。大类／子类来自 `FColdSteelCatalogEntry` 的 Group／Subgroup，按缓存的目录元数据排序；补充箭矢归入弹药大类。菜单仅在展开时构造，沿用冷钢字体和主题；关闭 F6、换页或 Destruct 都关闭弹层。数量和生成仍调用既有档案事务，不因分类改变物品范围或保存。规划与必要后台构建记录：`Docs/UI/f6-item-groups-plan-20261003.md`；未运行游戏或 UI 测试。

技能文字竖排、修炼方式卡片与底部体力精简见 [技能与体力布局](skill-layout-stamina.md)。

用于这个项目新增／升级面板、页签、栏目、卡片或弹窗，包括改造、强化、附魔、装备背包、仓库与状态 UI。

## 先读取当前规则

工程根为 `D:/FPS3D/FPSGAME`。在当前工程读取 `AGENTS.md`、`UI-WORKFLOW.md`、`Docs/UI/ui-cold-steel-design-system.md`，使用 `Docs/UI/panel-column-plan-template.md` 形成必要规划。个人技能与仓库镜像共用本参考，因此这里的路径均相对于工程根，不相对于个人技能目录。

新面板／栏目必须先明确结构、布局和数据合同，再制作。用户已授权接入时规划后继续执行，不额外设置审批门槛；用户仅要候选、确认后再接入时停在对应阶段。默认不运行检查、测试或截图；用户明确要求的项目检查／预览／测试才执行，必要开发、构建与接入照常进行。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。

## 最小规划内容

- 说明面板目的、入口、交付阶段和复用的现有面板。
- 列出“面板→页签→栏目→卡片／行”及各自可见条件。
- 给出宽屏／紧凑／窄窗／矮窗布局、滚动归属和固定操作区；按实际内容区重排。
- 标注共享主题、字体角色、字号、图标来源；避免另建一套近似主题。
- 每个显示值列真实模型、单位、范围、排序和更新事件；每个动作列业务入口、扣除、事务与保存路径。 原因：持久化需要对应已经完成的业务状态，提前或重复保存会遗漏结果或重复应用收益。
- 明确无数据、未选择、不兼容、资源不足、数据改变、图标异步完成及关闭状态。 原因：这些是业务上不同的可操作状态，界面必须给出对应反馈和提交条件。
- 列文件修改范围、资源来源与已确认退役项。容量／占格／存档改变需要单独迁移规划。

## 视觉落地

先找相邻面板的当前实现。工作台从 `M4GunsmithLayout.cpp`／`M4GunsmithOverview.cpp`／`ColdSteelEnhancementLayout.cpp` 复用结构；背包仓库从 `ColdSteelHUDWidget`／`ColdSteelInventoryWidget`／`ColdSteelInventoryPresentation.cpp` 复用。 原因：相邻面板已经实现相同视觉和交互合同，复用它们可减少新的尺寸、动画和输入分支。

主题只使用 `ColdSteelUIStyle` 的当前公共入口，`GunsmithUIStyle` 为像素字体兼容入口。中性黑灰、银白强调、低透明度玻璃；改变背景 Tint 不降低整个控件 RenderOpacity。保留原枪械库背景和工作台右侧完整详细汇总。子卡片共享模糊，分区用明度、细边和留白建立层级。

中文／普通 UI 为 Noto Sans SC，数字为 JetBrains Mono，工程内加载。字号档位、DPI 换算、玻璃参数和断点只查正式规则，避免在本参考复制数值后漂移。不要把 px 直接当 Slate 点数，也不要重复做 0.75 换算。

标题、页签、页脚和主要操作固定可达；内容独立滚动。平级按钮均分、同高同间隔，下拉标题整体居中并补偿箭头。长文本换行或提供全文入口；属性名与数值分列。仓库在左、背包装备在右，等大并保留开合动画。

## 数据规则不能随样式漂移

附魔卷轴：只使用背包中的正数量堆叠。同类汇总；未持有和仓库独有卷轴不生成卡片。持有但不兼容禁用；无卷轴显示空状态。列表、默认选择、报价、数量和 Apply 扣除同源；移出背包／用尽时取消失效选择。魔法粉尘、金币、强化石仍遵循原背包＋仓库来源。 原因：这些是业务上不同的可操作状态，界面必须给出对应反馈和提交条件。

仓库“存入同类”：操作开始时取得仓库已有 Definition 集合，排除武器和全部装备；沿用合堆、空间容量和一次保存事务。不要把换按钮文字当作完成业务替换。 原因：持久化需要对应已经完成的业务状态，提前或重复保存会遗漏结果或重复应用收益。

空间背包：物品绘制、命中和拖放必须共用几何。拖动期间用源实例快照判定失效，最终提案提交继续核对 Generation；普通自动保存不应使未变化物品的拖动失效。详情见同目录 `fpsgame-inventory-input.md`。 原因：物品转移涉及来源与目标两侧状态，部分成功不能造成物品丢失或重复生成。

数值对比：展示真实聚合结果，缺失值为“—”。收益／代价按指标方向判断，耗时与后坐降低为收益；不只看正负号。空装备槽、未持有卷轴、缺材料功能各自采用业务需要的显示／隐藏／禁用规则。

## 生命周期、图标与输入

- 显示由 OnChanged 等现有事件驱动；Construct 注册，Destruct 解绑。Tick 只处理必要几何和已有实时捕获。
- 模型负责 Quote／Proposal／Apply／Save；控件不能自己重复扣除材料或保存。 原因：同一事件可能经过多个通知或命中分支，重复累计会改变原有奖励与费用。
- 自绘 Slate 数据／画刷更新后使 Paint 缓存失效。动态图标始终保留目录图回退，成功后再替换成真实组合图。
- 图标完成只 SetImage 或更新画刷，不重建正被点击的按钮；保留选择、焦点和滚动位置。
- 复用图标子系统的失败退出和通知：一个任务的材质错误／超时不能阻塞整个队列；失败回退不能被描述为配件外观完全正确。 原因：单个资源失败不应阻塞其他独立任务，回退显示也不能冒充该资源已正确完成。
- 打开／关闭走现有控制器入口，保留输入模式、视角锁定、焦点恢复、拖动取消与菜单关闭顺序；关闭事件不能穿透为攻击。新 Tooltip／菜单按实际视口限位。 原因：显示内容需要完整留在当前视口内，边缘定位反复变化还会造成悬停闪烁。

## 顶部 HUD、折叠与世界时钟

参考 `ColdSteelTopVitals.cpp`、`ColdSteelEventTimeline.cpp` 和 `ColdSteelWorldClock.h/.cpp`：同组顶部控件的外框、DPI重排和下方事件栏起点由HUD统一计算，避免各自读取上一帧几何导致重叠。数值和标签分列，窄窗重排，不缩小整张画布。

旧game-dev太阳相位和UE日内时间的零点不同；移植表盘前分别读取原项目相位定义、数字时间格式和UE实际天空时间。时钟与预报共用权威时间源，只读显示；Slate自绘刻度／指针不依赖符号字体，UWidget释放时同步释放Slate引用。此次完成必要构建，未运行游戏或测试。

2026-09-13 用户反馈表盘发白、指针不清晰：自绘 `FSlateDrawElement::MakeBox` 必须显式传入最终填充颜色，不能只设置画刷的Tint；可使用白色画刷配合 `Color * WidgetTint`，或按SBorder的方式合并Brush Tint。当前时钟已修正填色，并用不透明昼夜弧线和带暗色轮廓的亮指针建立对比；构建与用户实际视觉体验分别交付。 原因：Slate 绘制时使用实际传入的颜色，只有画刷元数据未必会作用到最终像素。

折叠时同时控制正文、外框、模糊、分隔线和命中区域的生命周期；隐藏正文不会隐藏兄弟层的白色轮廓。展开／收起使用同一个可反向的动画进度，裁剪范围随高度变化，结束后折叠不再占位的内容。参考 `ColdSteelEventTimeline.cpp`，保留原项目的缓动与标记移动节奏。

## 技能成长与升级提示

巧手、换弹时钟与当前技能图标选择规则见 [巧手技能与新版图标](dexterous-hands-skill.md)。

手枪精通、常驻敏捷与持枪移速、子弹训练归属见 [手枪精通](pistol-mastery-skill.md)。

暴击伤害、幸运、枪械／符文剑要害与合并修炼事务见 [暴击技能](critical-strike-skill.md)。

主动魔法 Q 槽、两段施法、扣蓝冷却及范围命中修炼见 [火球技能](fireball-skill.md)。

火球等主动技能现已使用可拖动绑定；七槽混放、交换、解绑和输入优先级见 [技能快捷栏](skill-quickbar.md)。 原因：「技能快捷栏」记录该任务的专属入口和边界，按主题引用可避免另写一套相互冲突的步骤。

参考 `Skills/ColdSteelSkillRules.cpp`、`ColdSteelSkillModel.cpp`、`ColdSteelProgressNotification.cpp`。把技能配置、存档进度、收益计算、命中归属与页面分开。常驻属性加成从等级派生，不重复写入基础属性；武器倍率与角色攻击分别计算，防止刷新模型时叠乘。

飞行子弹在发射时保存技能归属与倍率，换枪不改变已发射子弹。击杀与要害经验并入同一次角色存档事务；通知在提交成功后排队，旧存档补入技能不产生虚假的升级提示。暂停同步冻结提示和声音，页面关闭不撤销已提交成长。

## 资源、归档与交付

右下角武器名称与备弹栏是 `ColdSteelAmmoReadout`，不要与改造台右侧详情混淆。当前布局见正式 UI 规则第 11 节与 `Docs/UI/ammo-readout-expanded-plan-20260914.md`：长名称按整栏可用宽度换行，Canvas 使用内容自适应高度，HUD 统一计算与中央快捷栏／体力条的避让，避免子控件刷新时又写回旧固定尺寸。保持现有弹药数据与输入职责；必要构建与实际测试分别记录。

2026-09-14 近战更新以正式规则 2.14 和 `Docs/UI/melee-stamina-readout-plan-20260914.md` 为准：剑的两列显示当前体力可普攻次数与体力回满时间。状态模型提供 `MeleeStaminaReadout`，次数向下取整，回满时间包含当前恢复延迟和实际恢复倍率；体力 Tick 与估算共用格挡／冲刺活动判断。暂停或零恢复率显示状态文字，零攻击消耗显示 ∞，满体力显示 0.0s；HUD 只读刷新，切回枪械恢复标签、数字字体和弹药语义，不能让无限备弹覆盖近战恢复时间。 原因：文字方向、宽度和字体覆盖决定可读性，窄列逐字换行会破坏信息层级。

图标保持银灰拉丝面、石墨凹槽、细倒角、左上柔光；不烘焙名称、数量或状态。生成图是候选；真实游戏预览必须来自 UE 实际渲染，而且仅在用户要求时制作。工具不能选择模型时不声称使用 image2.5。RGB 经材质去黑不能称作 RGBA 原图。 原因：候选生成、实际 UE 渲染和透明图像格式各有不同来源，交付不能混用这些身份。

有效背景、已接入分类图标、来源／许可和恢复工具保留；`Candidates` 只是路径名，不是废弃依据。确认退役且属于任务范围的文件按 `WORKFLOW.md` 归档到 `trash/<task>/`，记录原／目标路径、大小、SHA-256、原因、替代物并更新链接；不清空 trash 或删除历史证据。

发布按根目录 WORKFLOW 的仓库规则，仅提交授权范围，保留他人暂存和未提交内容。共享规则维护在个人源，工程引用该源并保留项目专属补充。交付分别说明规划、制作、接入、必要构建、用户请求的预览／测试；未测试交由用户测试，不引用旧案例数字声称本轮通过。 原因：单一维护源减少副本漂移，按授权发布和分别记录完成阶段可保留并行工作及真实交付边界。

## 装备浮窗摘要与详情（2026-09-14）

装备、背包和仓库的强化／改造／附魔三角角标共用 `ColdSteelInventoryPresentation.cpp`。卡片底色、冷却覆盖、外框与角标共享实际矩形及像素吸附策略；朝外圆角按当前描边厚度和小幅重叠计算同心内轮廓，外框最后绘制，避免固定内缩及小数取整差异产生细缝。扫光与底色共用弧形边界，小角标须容纳真实圆弧半径，不能任意按尺寸一半截断。窄透明边处理自绘轮廓锯齿。不要只平移直角三角形或把圆角背景画在仍然尖角的扫光下面。当前规范见正式规则第 3 节和 `Docs/UI/item-processing-rounded-corners-plan-20260914.md`；保留原命中、业务标志及动画更新入口。

用户已授权按浮窗审计六项建议改造；当前正式规则第 12 节、`Docs/UI/item-inspector-plan-20260914.md` 替换历史三卡横排及禁止换行。保留白底鉴定卡主题例外；悬停 200ms 的 400px 核心摘要、点击／F1 固定的 520px 纵向详情，头部与操作提示固定，附魔／改造／复杂参数分组展开。标题和正文完整换行，宽高服从视口留边。 原因：文字方向、宽度和字体覆盖决定可读性，窄列逐字换行会破坏信息层级。

伤害、间隔和换弹通过 `Weapons/WeaponStatEvaluation` 与角色共用公式，保留实战各武器基础值来源。对比标明兼容槽位和已装备名称，显示有方向的差值；饰品属性只按物品标注比较，不宣称完整换装模拟。动态武器图标复用 `ColdSteelWeaponIcons`，就绪只更新图片；结构不变只更新改变的文本和颜色，保留展开／滚动位置。不要恢复同格鼠标移动重建浮窗、重复读图或悬停状态的假关闭按钮。必要构建与用户实机测试分别交付。 原因：颜色与样式承担既有信息角色，局部重定义会让相同状态看起来含义不同。

### 冷白鉴定卡的确认版本

2026-09-14 后续覆盖条款以正式规则 2.13 和 `Docs/UI/item-inspector-close-details-plan-20260914.md` 为准：详细参数最前完整镜像 Summary 核心参数，同值行只在后续列表去重；补充理论射速、普通挥砍距离与每次格挡体力，保留两条紧凑公式。关闭按钮清零样式和内容槽内边距，X 用 NativeWidgetHost 承载的静态矢量线按同一 24px 按钮几何居中，不依赖字体基线或手动偏移。必要构建与用户实机测试分别记录。 原因：文字方向、宽度和字体覆盖决定可读性，窄列逐字换行会破坏信息层级。

后续武器信息升级以正式规则 2.11、`Docs/UI/item-inspector-firearm-details-plan-20260914.md` 及 `Docs/UI/item-inspector-melee-formula-plan-20260914.md` 为准：枪械六项核心属性、近战符文剑五项核心属性采用两列布局。近战依次为伤害、攻击间隔、普通攻击体力消耗、最大攻击距离、格挡伤害减免，数据取实战配置，最大距离含突刺判定但不加前踏位移。枪械和近战详情只显示未强化／强化后两条全宽表达式，标题 12px、正文 14px；合并同系数项、省去多余空格、强制换行、“四舍五入”和重复代入说明，实战取整不变。近战详情删除操作、普通连击及其后的操作说明行。每件改造以独立名称、效果列表和末尾虚线分组，静态虚线由 NativeWidgetHost 托管 Slate 绘制，结构签名包含纵排／分隔标记，普通刷新继续保留展开与滚动。下文为已确认的冷白外观基线，其四项摘要上限仅保留于其他物品。

2026-09-14 用户确认概念图后的现行版本为正式规则 2.8、第 12 节与 `Docs/UI/item-inspector-cold-white-plan-20260914.md`。白底统一为 #EEF0F2，标题区 #E2E6E9，石墨／灰文字替换暖褐色。长武器横向展示，核心属性四项两列，首屏只显示三项对比差值，完整信息归入改造与附魔／详细参数／物品说明。只把数值和单位设为等宽字体；完整文字含数字不应改变字体。深青蓝实心三角首次仅首个收起栏目提示两轮，之后悬停／键盘焦点所在栏目脉冲，展开静止；不恢复所有收起栏目持续闪光。固定详情保持左上角、内部滚动，DPI／视口变化重新限位。概念图数据是示意，实际读取现有业务；默认只必要构建，由用户测试。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。

## 主游戏栏目图标入口与双持资源栏

无底主体、悬停缩放、快捷键动效、弹层输入转发、主副手共用布局和近战实时资源估算见 [栏目入口与武器资源栏](hud-navigation-and-weapon-readouts.md)。具体数值以工程正式 UI 规则为准；历史必要构建与本轮未测试状态分别记录。

## 行内展开子菜单（2026-09-16，建造抽屉「其他构造」）

列表行需要「右侧按钮展开该行子项」时（建造面板材质行 → 其他构造），用**同级兄弟按钮**，不要把披露按钮放进行按钮的 content：Slate 里嵌套按钮的点击归属不可靠，点展开容易顺带触发行本身的动作。 原因：重叠的点击处理会让一次操作触发多个动作，独立按钮需要明确自己的命中区域。

- 结构：`CardList → Border(卡片底＋选中描边) → HorizontalBox[ 主按钮(Fill) , 披露按钮(固定宽) ]`；主按钮用透明常态 + 语义色悬停（`AttributeRow`）画刷，卡片底色与选中边框由外层 `Border` 负责，`RefreshSelection` 只刷这一层。
- 子项不新建浮层：直接插在主行下方（缩进 14px、深一档底色 `Content`、圆角 6px），与主列表同一滚动；展开状态放在 `TSet<FName>` 里，关抽屉再打开仍保持。
- 展开态不用箭头字形（Noto Sans CJK 的 ▲▾ 覆盖不稳定），改用**分类页签同一套「选中」样式**表示已展开，另把文案切成「收起构造」。
- 可见行顺序就是数字键顺序：重建列表时同步维护 `Cards`（控件引用）与 `VisibleCards`（浮窗数据），浮窗按同一个下标取数据，避免再按 ID 反查来源数组。
- 行内子项要携带**归属上下文**：形状条目点击时为「所属行 ID + 形状序号」一起提交（`SelectShape(材质, 形状)`），不要只发形状序号，否则选择会漂到别的行。
- 归属关系放数据（调色板字段 `Material`）而不是代码分支，后续新增构件只需改资产；空值落回通用分类。

## 图标卡片网格与统一取景（2026-09-16，建造抽屉「其他构造」）

2026-09-19 当前建筑面板分类、字体、完整装配与预算统一见 [建筑面板标准](building-panel.md)。以下尺寸与取景条款已同步；后文有日期的故障记录保留其历史现场值。

一组同类条目（可建造的构造、配件、图鉴项）要"每个一张同尺寸卡片、等距横排、满行换行、卡里带图和名称"时：

- 布局用 `UWrapBox` + `SetInnerSlotPadding(间距)`，建筑卡片宽116px、最小高170px、间距8px。14px名称铺满102px内宽，横向排满才换行；长名称自然增高。**间距与卡片尺寸都按 `PixelScale` 反算**，并在 DPI／视口变化时与字号一起重算。
- 卡片结构：`Button → SizeBox → Border(Content/StatusCard, 8px 圆角) → VerticalBox[104²图片与状态占位, 居中14px名称]`；选中态用 `ButtonHover` + 2px `Accent`，和行卡片共用 `RefreshSelection`。
- 缩略图**不要另起渲染方案**：复用工作台的 `FPreviewScene`＋`T_StudioEnvironment`＋正交捕获＋`M_WeaponPreviewResolved`（`PreviewTexture` RGB→自发光、`PreviewCoverage` A→OneMinus→不透明度）双通道合成；`SetBrushFromMaterial(MID)` 直接贴到 `UImage`。 原因：预览的颜色与覆盖通道共同决定最终合成，另建取景路径会改变各处显示比例。
- 固定 `FRotator(-18,-35,0)` 正交视角；逐组件将局部包围盒角点投影到相机坐标后合并，按投影中心居中，较大投影尺寸除以0.84取景；单格减半占幅，即除以0.42。图片用 ScaleToFit 等比例完整显示，不拉伸、不裁切。
- 生成按需排队、去重，每帧最多一对捕获。键含 ID 与资源／装配签名；32项软 LRU 缓存保护当前列表，关闭取消待办和保护键。未就绪／失败有文字占位，就绪仅换图片，不重建卡片或打断滚动。
- 体素类条目没有专用图标网格时，用同一枚体素方块网格按格中心（`格×20 + 10`）摆出形状即可；取景基于**包围盒**而不是 pivot，因此方块 pivot 在角上也不影响构图。

## 让独立面板复用背包抽屉规格（2026-09-16，F6 开发面板）

已有面板要求「跟背包一样大小、一样的弹出收回动画、打开时一样的隐藏界面规则」时，不要复制一份新的动画参数，也不要把它塞进 HUD 控件树；按下面的最小改动做： 原因：共享动作应复用已有基线及适配差异，复制完整分支会让后续修订失去同一来源。

- **尺寸与位置同源**：`Anchors(1,0,1,1)`、`Alignment(1,0)`、`Offsets(-NavigationDrawerInset, 12, Width, 12)`，宽度 `min(视口宽 − RightInset − 12, clamp(视口宽 × 0.48, 720, 1040))`。改用 Canvas 的 `SetOffsets` 之后不要再留旧的 `SetPosition`/`SetSize`，否则锚点不同源，窗口变化时高度会回到旧值。
- **一条进度驱动全部动效**：`DrawerProgress = FInterpConstantTo(Progress, bOpen, Delta, 4.f)`，面板 `RenderTranslation.X = (1 − Progress) × 抽屉宽度`，全屏 40% 黑底与面板 `UBackgroundBlur` 的 `RenderOpacity = Progress`。面板与黑底在 `bOpen || Progress > KINDA_SMALL_NUMBER` 期间保持 `Visible`，进度归零才 `Collapsed`——基础实现里的 `SetPanelOpen` 会立刻收起，必须在覆盖函数里把可见性交还给动画。模糊补 `SetOverrideAutoRadiusCalculation(true)` 与低画质回退画刷，才和背包的玻璃一致。
- **让位规则合并进同一个标志**：HUD 侧新增 `SetExternalDrawerOpen(bool)`，把三处让位条件统一成 `bInventoryOpen || DrawerProgress > KINDA_SMALL_NUMBER || bExternalDrawerOpen`（右侧入口列、世界时钟、右下武器详情）。面板打开时置位，收回动画播完再复位；`NativeDestruct` 必须直接复位，否则销毁路径不会跑完动画，HUD 会一直缺这三块。
- **输入与层级**：打开沿用抽屉的 `FInputModeUIOnly`＋鼠标光标＋忽略移动／视角＋`SuspendWeaponForMenu`，关闭恢复 `GameOnly`。独立控件不在 HUD 控件树里，只能靠视口 ZOrder 决定覆盖关系：要像背包那样压暗 HUD 就必须高于 HUD（本项目 30，HUD 20）；代价是 HUD 内 ZOrder 90 的升级提示会被自己的压暗底盖住，所以这类面板要在面板内自带一行结果反馈。

## 开发面板类功能栏目（2026-09-16，基本调参页）

给开发面板加「生成物品／提升等级／提升技能」这类功能时，先确认哪一层是权威数据，再决定控件形态：

- **物品目录来自实际加载的数据**：工程从 `Content/ColdSteelData/items.json` 建定义表，开发面板不要另读一份 JSON 或在代码里写死清单；在模型上加一个只读目录入口（定义 id、显示名、归纳类别与排序键），首次访问时解析并排序，之后复用。下拉用一个 `UComboBoxString` 承载「类别 · 名称」即可满足分类，同类别条目靠排序键连续排列；条目控件 `SetAutoWrapText(false)`，避免长名称把行高撑开。
- **技能目录等于存档键**：可提升技能用 `ColdSteelSkills::Migrate` 建立的同一组键（当前 12 项），名称取 `MasteryDefinition`，等级取 `MasteryProgress`。不要用界面上的卡片顺序或临时表作为可选集合，否则会出现校验拒绝的脏键。
- **等级／技能提升必须满足存档校验**：等级提升沿用 `(20 + Level×20 + Level²×12) × 8` 的经验门槛（经验必须小于当前门槛）、每级 +3 属性点；技能满级必须把修炼值清零。全部走 `SyncRuntime → Snapshot → CommitState`，升级提示由既有 `QueueProgressNotices` 自动发布，控件不自己写存档或发通知。 原因：进度、存档和通知必须通过同一次提交保持一致，显示控件不能自行补写成长结果。
- **开关型开发项要同时守住「扣」和「退」**：像「建造不消耗资源」这种闸门，扣料入口跳过时，失败退回入口也必须跳过，否则放置失败会给玩家凭空补一份材料。判定放在组件内的一个 `IsFreeBuilding()`，让两条路径共用。

## 选项条与数值框：同一面板内字号与高度同源（2026-09-21，F6 开发面板怪物页）

用户反馈「选项条里的字太小」时，先核对它属于哪一档，而不是随手加一两个像素：

- **角色判定**：下拉条目、数值输入框是**控件**，用 14px 档（Noto Sans SC 条目／JetBrains Mono 数值），不是 12px 辅助说明档。10.5px、13px 这类数字属于表外字号，正式规则 §4 只有 24/20/16/14/12/11 六档；同一面板的下拉共用一个条目生成函数，不要为某一页单列一个更小的 `GenerateXxxOption`。
- **高度同源**：控件高度取共享 `ColdSteelUI::ActionHeight`（36px），让同一面板的下拉、数值框与按钮等高。给 UMG 控件定高必须包一层 `USizeBox`，而 **`SBox` 只把子控件排到 `Min(可用空间, 子控件期望尺寸)`**：只设 `HeightOverride` 不设 `WidthOverride` 时，`UComboBoxString`／`USpinBox` 会缩回内容宽度（下拉条突然变窄）。两个 override 都要给。 原因：控件期望尺寸与父槽分配是不同层，未明确对齐和约束时内容会按自己的最小尺寸收缩。
- **宽度用实测值，不要用算式**：`UScrollBox` 的滚动条是否占位取决于内容是否需要滚动（`SScrollBar` 不可滚动时期望尺寸为 0），按「视口宽 − 滚动条宽」推算会算宽，右端箭头被裁。取**同页满宽兄弟控件**的 `GetCachedGeometry().GetLocalSize().X`（本项目直接用同页说明文本行）；它与选项条同在一个竖排，滚动条、抽屉宽度、视口变化都会同步反映。页面未显示时该值为 0，跳过即可，切页后下一帧自动对齐。
- **不要每帧写尺寸**：`SetWidthOverride/SetHeightOverride` 每次调用都让布局失效。写入前比较控件实测尺寸与目标尺寸，只有不一致才写；既避免无谓的每帧失效，也能在 DPI 改变（目标高度变化）后自动重算。
- **只改外观时别动反射数据**：这次改动全部落在 `.cpp` 函数体内（条目生成函数、`StyleChoice` 的 `SetContentPadding`、`StyleCount` 的字号、`NativeTick` 的对齐），不新增 `UPROPERTY`／成员变量、不删 `UFUNCTION`，因此可以直接 Live Coding 热更，不必为了几处字号让用户关编辑器重链。另注意 `SetContentPadding` 只影响收起态按钮的内缩；下拉列表的行距来自 `FComboBoxStyle::MenuRowPadding`，它只在 `SComboBox` 构造时读取一次，运行期 `SetWidgetStyle` 改不动它。

## 运行时缩略图缓存：不能淘汰"正在显示"的键（2026-09-17，建造抽屉）

异步出图的抽屉（建造面板的 `UVoxelBuildIcons`、改造台预览等）出现「部分卡片没有图片」时，先算**一屏需要的键数**，再对照缓存上限，最后检查控件有没有重贴路径：

- **症状与成因**：建造抽屉一屏需要 3 张材质行 ＋ 每材质 5 个体素形状＝**18 个键**，而 LRU 上限是 16。第 17／18 张出图时淘汰循环挑走 `Uses` 最小的键，也就是**最先出图、已经贴在卡片上的那两张**（木制材质行与木制「单格」）；`RefreshIcons` 只对"还没有画刷"的图片贴图，于是这两张被释放 RT 后就一直空白。表现是"某一栏的一部分条目没有图片"，且日志里**没有** `failed` 记录——不是捕获失败。
- **修法一：给显示中的键加保护**。子系统加 `SetVisibleKeys(TSet<FString>)`，抽屉重建卡片后把当前 `Cards` 的键整体声明进去；淘汰循环跳过这些键，全部都在显示时宁可临时超过上限也不让卡片变空图。集合相同时直接 return，避免每帧重建哈希表；用 `bIconPinsDirty` 在重建后置位，由 Tick 一次性提交。
- **修法二：画刷失效要能自愈**。`FCard` 保存建卡时的请求结构，`RefreshIcons` 改成：`Find` 命中但 `GetBrush().GetResourceObject()` 不是同一个材质实例就重贴；没有图且没有画刷时按原参数重新 `Request`（失败键由子系统去重，不会每帧排队）。只判断"有没有画刷"是不够的——被回收后画刷还在，重贴逻辑必须先比较实例。
- 排查顺序也可以是反向的：先看缓存上限是否小于"一屏键数"，再看出图／淘汰／贴图的时序（本例：重建 → 每帧出 1 张 → 淘汰 → 贴图被跳过）。

## 同类构造的取景归一化要留"按内容缩小"的口子（2026-09-17）

第四版定的规则是「所有条目按包围盒最长边归一化到画面 78%，卡里看起来一样大」。用户随后要求**单格 1×1 体素块缩小 50%**，说明"全部一样大"只适用于同一量级的构造：

- 在请求结构或子系统里留一个取景比例参数（`OrthoWidth = MaxDim / (IconFillFraction × FrameScale)`），而不是给不同卡片改图片控件尺寸；卡片网格、图片区、间距与 DPI 反算保持不变，只有画面内的物体变小。
- 按**内容**判定，不按位置判定：本例用 `Cells.Num() == 1` 识别 1×1 体素块，于是材质行左侧 28px 缩略图（键 `shape:<材质>:-1`）与「其他构造」里的「单格」卡片一起减半；1 平方米地块／墙面、1×5 直线与构件预览取景不变。改 `Image` 尺寸会让同一网格里的卡片大小不一致，用户会立刻看出来。

## 子菜单卡片的 ID 属于谁：形状归材质、构件归自己（2026-09-17，建造抽屉）

同一个 `AddGridCard` 同时服务两种行，ID 归属不同，写错就会"点了没反应"：

- **形状卡**（材质行展开出的 5 种体素构造）由所属材质行代持：`CardId = MaterialId`，点击走 `SelectShape(材质, 形状序号)`，一次动作同时设置材质与形状。
- **构件卡**（同材质构件、门）必须始终用**构件自己的 ID**：`CardId = Entry.Id`。建造抽屉曾写成 `CardId = bChild ? MaterialId : Entry.Id`，
  于是子菜单里的门／罗马柱点击变成"选材质 + 把构件清空"，画面表现是"选了还是停在之前的构件上"，且卡片永远不会亮起选中描边。 原因：子菜单构件选择依赖构件身份，材质 ID 只能标识材质，不能定位门或柱的选中状态。
- 自检：卡片点击应产生成对日志——`点击卡片 id=<构件 ID> component=1` 之后紧接 `SelectComponent 请求=<同一个 ID> 生效=<同一个 ID>`；两者不一致就是 ID 归属写错了。
- `FCard` 同时存 `Id／bComponent／ShapeMode`，`RefreshSelection()` 的选中高亮也读同一份，所以 ID 修正同时修好点击与描边。

## 分类：先看材质，没材质才丢「其他」（2026-09-17 用户口径）

构件在抽屉里的归属由调色板 `Material` 字段唯一决定，**不要**再按"是否同时出现在两个列表"实现： 原因：列表归属已经由数据字段定义，反查是否出现在另一列表会形成循环且不稳定的分类。

| `Material` | 出现位置 |
| --- | --- |
| 填了材质 ID（`wood`／`stone`／`marble`…） | **只**出现在该材质行的「其他构造」里 |
| 留空（`None`） | **只**出现在「其他」分类 |

`RebuildCards()` 的「其他」分支据此过滤 `Entry.MaterialId.IsNone()`；实例：三扇材质门分别挂 wood／stone／marble，
铁门留空只进「其他」。空列表要给出明确文案（「暂无未归类的其他构造…」），不要留一张空网格。 原因：无分类构件和空列表都有明确业务含义，缺少状态文案会让正常空结果看起来像加载失败。

## 交互反馈：不要顺手占用提示栏（2026-09-17）

升级提示栏 `UColdSteelProgressNotification` **自带音效**，所以每次 `PostNotice` 都会有声。开关门这类高频、无信息量的操作
不要再往提示栏写文案（否则玩家每次开门都会听到升级音）；失败诊断写 `UE_LOG` 或走面板自己的状态行。
需要玩家看见的反馈（材料不足、背包已满）才用提示栏。

## 行式卡片与网格卡不能共用一套 DPI 重排（2026-09-19，建造抽屉）

一个控件树里同时有「行式条目」（材质行：36px 行高＋28px 缩略图）和「网格卡」（其他构造：116×150＋104² 图标）时，
`RefreshLayout` 里对 `Cards` 的无差别循环会把两类尺寸互相写坏——材质行登记进去的盒子拿到网格尺寸，视口或 DPI 一变
材质行就被撑成 150px 高的大卡片（首次布局不触发：那时 `Cards` 还空，所以只在改窗口后才暴露）。

- 判据放数据不放层级：`FCard` 加显式 `bGridCard` 标志。**不要**用 `bChild`（子菜单）推断——「其他」分类的网格卡也是 `bChild=false`。 原因：菜单层级不代表卡片展示类型，需要独立数据才能正确区分同级的两种控件。
- 重排循环按标志分流：网格卡重算网格尺寸，行式条目只重算自己的行高与缩略图尺寸（常量提成 `MaterialThumbPixels` 一类名字，不留在函数体里当魔法数）。
- 自检：改窗口宽高或 DPI 后，材质行行高、缩略图尺寸应与初始一致；不一致就是这个循环没分流。

## 抽屉的数字键归属要在控件与组件两侧同时收口（2026-09-19，建造抽屉）

抽屉（可见行编号）和建造态（调色板顺序快捷键）是两套数字键语义。只在控件侧做可见行映射是不够的：
控件未命中可见卡时若放行，组件侧 `HandlePanelKey` 会按**调色板顺序**兜底——材质分类只显示 3 行时按 `4`，
会选中一个当前没显示的构件并立刻关抽屉开建。 原因：同一个数字键有抽屉与建造态两种入口，漏消费会让隐藏的调色板项接收输入。

- 控件侧：`NativeOnKeyDown` 数字键只有命中可见卡才 `Pick`，未命中直接 `Handled()` 吞掉。
- 组件侧：`HandleInput` 里 `bPanelOpen` 时数字键完全归控件（组件返回 true 吞掉，不落调色板）；面板收起（建造态）才走调色板顺序。
- 两套语义的按键处理都必须以「面板是否打开」为总开关，不要试图用帧标记（`DrawerKeyFrame`）覆盖全部路径——帧标记只防同帧双发，防不了兜底分支。 原因：文件名与版本标签不能证明正在使用的对象，制作需要对应实际引用的资源身份。

## 独立抽屉要一次接全：位移＋压暗底＋玻璃淡入＋让位＋销毁清让位（2026-09-19，建造面板）

「和背包一样的弹出收回」= 同一条 `FInterpConstantTo(..., 4.f)` 进度驱动**四个**表现，缺一个玩家立刻看得出来：

1. 面板 `RenderTranslation` 滑出距离；
2. 全屏 40% 压暗底 `RenderOpacity = 进度`（`Border`，ZOrder 在面板之下）；
3. 玻璃 `UBackgroundBlur` 的 `RenderOpacity = 进度`（文字保持清晰，别对着外层整体降透明度）；
4. HUD 让位：打开时 `HUD->SetExternalDrawerOpen(true)`，**收回动画播完**（进度归零）才复位。

- 压暗底用 `HitTestInvisible`：建造面板没有「点外部关闭」，不能吞掉回到瞄准后的点击；有外部点击关闭的面板才给 `Visible`。 原因：容器本身和子控件的命中开关不同，错误枚举会屏蔽本来应可点击的按钮。
- 销毁路径不跑动画：`NativeDestruct`（控件）与 `EndPlay`（组件）各留一条直清让位的路径，否则 HUD 三块元素（右侧入口列／世界时钟／右下武器详情）会一直缺位。
- 参照实现：`DevelopmentPanelWidget::TickDrawer`（让位时序）、`ColdSteelHUDWidget::BuildInventory`（压暗底与玻璃层级）。

## 跟随光标的浮窗：关闭按钮要"够得着"（2026-09-19，建造抽屉）

浮窗每帧钉在光标外 10px（防遮挡）时，指针永远在浮窗外——`HideTooltip` 里「指针在浮窗内则保持」的分支几何上不可达，
关闭按钮永远点不到。修法不是删按钮，是给浮窗一个**跟随→钉住**的两段行为：

- 显示后跟随一小段时间（0.7s）自动钉住位置，之后指针可以真的移到浮窗上点 ×。
- 钉住后指针离开浮窗**和来源卡片**（含 44px 余量）才收起，避免浮窗挂在屏幕上不走。
- 换卡片要重置跟随计时（`bSameCard` 判定），不然悬停第二张卡时直接钉住、不再跟随。
- 指针命中判定用控件缓存几何的 `AbsoluteToLocal` 局部坐标＋余量，不要用屏幕矩形手算。 原因：控件缓存几何包含实际 DPI 和布局变换，手算屏幕矩形容易偏离真实命中区域。

## 缩略图尝试计数只记失败，放弃只记一次（2026-09-19，建造图标）

异步出图的"尝试计数"如果成功也累加，被 LRU 回收后需要重建的键会在 3 轮后永久拒绝（卡片永久空白）；
放弃分支放在 `Request()` 里每帧打日志，抽屉打开期间就是逐帧刷屏。正确口径：

- 计数只在**失败**时递增、成功后清零（`GIconAttempts.Remove(Key)`）。 原因：重试预算统计的是连续失败，成功后保留旧计数会提前耗尽后续合法请求。
- 放弃改用一个 `GIconGaveUp` 集合：达到上限时加进去并打**一条**警告，之后 `Request` 静默跳过；`Deinitialize` 清空两者。

## 页签下标与枚举值不是同一套编号：必须显式映射（2026-09-24，图鉴品阶页签）

图鉴怪物页签是「全部／普通／精英／领主／首领」，刻意**不列** `Minor`（当时九只身份没有一只用它）。
过滤却写成 `Category != SortKey + 1`——这等于假设「页签下标」与 `EMonsterRank` 枚举值重合。两者不重合时**每一阶都错位一格**：毒蛆（Elite）显示在「领主」页签、手脑（Lord）显示在「首领」页签，且没有任何怪物能出现在「精英」页签下。

这个缺陷**只看「全部」页签时完全正常**，所以很容易漏过。正确口径：

- 页签一旦省略枚举中的某些取值，就**禁止用 `枚举值 + 偏移` 反推下标**；用「页签 → 枚举值」映射表比对。 原因：过滤后的页签下标不再等于枚举值，偏移推导会把选择映射到错误分类。
- 加 `static_assert` 保证映射表与标签表等长，避免日后加页签忘记同步。
- 校对时逐个取值核对归属，不要只验证默认项（默认项就是会掩盖错位的那一项）。 原因：默认项可能碰巧仍位于正确下标，只有实际选项映射才能暴露筛选后的错位。
- 对照：同一面板的武器页签与 `WeaponCategoryKeys` **同序同长**，按下标取用是安全的——差别就在"是否省略过取值"，判据是这个而不是"用了下标"。

## 提交前扫一遍「悬空 include」：新面板引用的头文件可能还没进版本库（2026-09-25）

并行开发下最容易在本任务留下、又最迟才暴露的一类缺陷：**新写的 `.cpp` 引用了一个只存在于工作区的头文件**。本机因为文件在盘上，编译一切正常；一旦只精确暂存本任务的文件推上去，远端就缺那个头，**别人拉下来直接编译不过**。

图鉴这一轮就中过：`ColdSteelCodexPage.cpp` 引用了 `Production/ProductionToolStats.h`，而该头当时尚未提交，`main` 因此处于无法编译的状态，且**持续了一轮都没被发现**——因为本机永远编得过。

提交前的核对口径（只查本任务触碰的文件，不扫全库）：

- 用户授权发布且需要确认依赖时，区分已跟踪文件、新文件、生成文件与外部依赖，再整理本次所需头文件清单。原因：未被 Git 跟踪不等于文件不存在，生成头与本机新增文件有不同发布归属。
- 悬空时二选一，**不要**只挑一半：要么把头文件（及其 `.cpp` 与它自身的依赖）一起精确暂存，要么改为不依赖它。**只暂存引用方、不暂存被引用方，等于把破损提交上去。** 原因：引用方的可构建性依赖被引用头文件及其实现，发布切片不能留下未包含的必要依赖。
- 反过来，要判断「远端是不是已经坏了」，用 `git grep -l <header> origin/main` 数引用方，再看该头是否在远端存在——两个条件都成立才是真悬空。
- 相关：精确暂存本就会漏掉跨任务的依赖，所以**暂存后要按「这一次要发布的树」而不是「本机工作区」来验证**。

图鉴落地记录：[图鉴栏系统规划](../../../Docs/UI/codex-panel-plan-20260924.md)。

## 窄列里 AutoWrapText 会把中文逐字竖排（2026-09-24，图鉴页签／卡片／返回按钮）

`AutoWrapText(true)` 放进等宽窄列（如页签、卡片战力格、居中按钮）时，中文会被**逐字换行成竖排**。图鉴的页签、返回列表按钮、详情行标题都中过这一条。

口径：**短标签、页签、标题、数值一律 `AutoWrapText(false)`**，只给成段正文和可换行长标题开自动换行。落地时把换行与否做成标签辅助函数的参数（图鉴里 `Label()` 默认换行，`TabLabel`／`LeftLabel`／`ValueLabel` 默认单行），而不是逐个调用点手写设置——漏一处就是一处竖排。

FPSGAME 源码与实施记录：[图鉴栏系统规划](../../../Docs/UI/codex-panel-plan-20260924.md)、`ColdSteelCodexPage.cpp`。

## 工作台制造栏对齐打铁/装配卡式规格（2026-09-28）

采用与背包等宽贴边的制造抽屉、配方/材料/状态/成品卡片与 36px 操作区；字号、语义色和 DPI 使用共享冷钢规则。主抽屉先按双栏夹宽，制造栏 `WB=Width`、`WBDock=Width+RightInset`；关闭动画完成前保持该布局。不能用 `min(Width,Leftover)` 再缩一次，也不能只按打开布尔值布局。 原因：抽屉关闭仍占用动画布局空间，重复夹宽或过早释放宽度会使卡片跳动和压缩。

常规工作台直接制作，枪械工作台由独立 `UColdSteelGunAssemblyWidget` 承接。参数预览读取 `BuildColdSteelItemTooltip`；动态配方标题、窄屏参数滚动、实际可用容量、下拉行生命周期与外部点击判断都属于对齐范围。具体规则见 [工作台面板与结算](crafting-workbenches.md)。
2026-09-29 图鉴新增「状态」主分区（状态栏卡片，整页独占不分栏）：数据=UStatusEffectsComponent::AllDefinitions（status_effects.json 同源，kind=buff/debuff）；分类页签 全部/增益/减益 显式映射表；「状态栏卡片·增益/减益」两张卡平铺（图标+名称 14px+说明 12px 换行）；Entries 路由状态分支必须在怪物分支（条件恒真）之前。正式规则见设计系统 §17。 原因：文字方向、宽度和字体覆盖决定可读性，窄列逐字换行会破坏信息层级。

## UMG 构造与交互五坑（2026-09-29/30 经验条与图鉴状态页实测）

- **画布槽 offsets 语义**：锚点同侧（如底部条 (0,1)-(1,1)）该轴不拉伸，**尺寸=Offset.Right/Bottom**（SConstraintCanvas 的 SlotSize），Top/Left 只定位。底部 6px 条写 `SetOffsets(FMargin(0,-6,0,+6))`；写 `(0,-6,0,0)` 得 0×0 且无报错。诊断控件几何须在布局若干帧后读，构建期 GetCachedGeometry 恒 0。 原因：非拉伸轴用 offsets 表达尺寸，布局前缓存几何尚未计算，错误读取会误判控件大小。
- **SBorder::BorderImage 收 `TAttribute<const FSlateBrush*>`**：传构造临时 FSlateBrush 编不过或悬垂；一律缓存成员画刷（循环里 115 条也不能各建临时值——全条目共享一枚，随 DPI 在重建处重算）。 原因：Slate 属性保存的是画刷指针，临时对象离开作用域后不能继续支撑控件显示。
- **SEditableTextBox**：`HintText` 收 FText 要 `FText::FromString`；`FEditableTextBoxStyle` 无 SetBorderBrush，背景透明化走 SetBackgroundImageNormal/Hovered/Focused 三件套；样式按指针取须成员缓存。搜索框跨分区共用一个缓存实例（文本/焦点保留），提示词用 `SetHintText` 按分区刷新；输入回调只重填卡片区（缓存 SVerticalBox），不重建整页。
- **FString::Printf** 的格式串必须编译期字面量，三目选格式串会报 C7732——拆成两个分支各写字面量。 原因：该格式化接口需要编译期格式串，运行时三目选择不能满足这一类型合同。
- **游戏输入层不感知 Slate 文本焦点**：面板快捷键（走 PlayerController 输入绑定的 Tab/Caps/P/N）要在入口加守卫——`FSlateApplication::Get().GetKeyboardFocusedWidget()->GetTypeAsString()` 为 SEditableText/SEditableTextBox 时放行按键，否则搜索框打字会误切抽屉。
- **TArray 元素不能直接 Add 回自身**：`Points.Add(Points[0])` 在调试构建触发 container-alias 断言（`Array.h:2196`；`ArrayMax 5 / ArrayNum 4 / SizeofElement 16` 正是 `TArray<FVector2D>` 闭合方框）；先把首点复制到局部再 `Add`。 原因：TArray 扩容可移动原存储，直接把自身元素作为新增参数会产生引用别名风险。

## 图鉴附魔分区：档案目录与可用性过滤是两套口径（2026-10-03）

图鉴新增第 5 主分区「附魔」，走状态/祭品同款整页独占（搜索栏 + 稀有度分组卡片）。数据=`UColdSteelEnhancementSystem::Scrolls()`（enhancement.json scrolls 数组，强化台同一入口）。口径：

- **目录 ≠ 可用性**：强化台卷轴列表「只计背包正数量堆叠、未持有直接隐藏」是可用性合同（UI-WORKFLOW §4）；图鉴是档案页，收录全量卷轴。复用同一 `Scrolls()` 入口但**不复制它的过滤**，也不要在图鉴里另读一遍 items.json 自立目录——两处清单必然漂移。 原因：空间扩散、运动和淡出是不同时间过程，联动缩放会改变原定可见时长与覆盖范围。
- **效果文案取 enhancement.json 的 `description` 字段**，不是 items.json 的 `desc`——后者 6 条只有「可以给XX附魔…」的引导句，没有效果正文；enhancement.json description 才是强化台悬停展示的同一字段。稀有度/字形才从物品 Data 读（`CreateItem` + `icon_fallback`/`rarity`）。
- **页签→slot 显式映射**（全部/前缀/后缀 ↔ all/prefix/suffix）+ `static_assert`，与怪物品阶页签同一纪律；主分区页签数组从 4 项扩到 5 项时，把硬编码 `Index < 4` 改成 `UE_ARRAY_COUNT(SectionLabels)`，页签数再变时循环上限不会漏改。
- **稀有度分组复用祭品组序表**；物品缺 rarity 或表外值落末尾「其他」兜底组（组序表末位放 -1 哨兵），条目不因字段缺失整条消失。restriction 键→中文用八键映射表（weapon/firearm/melee/meleeOrBow/sword/pistol/machineGun/sniper，与 `CanEnchant` 一一对应），未知键如实显示原文不伪造兼容范围。
- **路由位置**：`Entries()`/`Categories()` 的附魔分支必须排在「怪物登记表」分支（条件恒真）之前，与状态/祭品分支同一条纪律。 原因：可选表现资源不足不能中断主业务，复用对象还需要清除上一使用者留下的状态。

规划：`Docs/UI/codex-enchant-plan-20261003.md`；未实机测试，由用户测试。

## 经验到账提示（2026-10-17）

- 击杀或角色经验到账后，屏幕水平中心、首条文字顶部在准星下方 96px（1080p 基准，按 PixelScale 反算）显示单行「+N 经验」；无玻璃卡、不占焦点、不拦截鼠标。
- 数量 `HUDGoldLight`／JetBrains Mono 24px Medium，单位「经验」`HUDGold`／Noto Sans SC 16px Medium，约 1.5px 黑色投影；不另建金色或字体档位。
- **每条经验独立套一个贴合文字的直角金框**：透明底、约 1.5px `HUDGold` 细线，左右约 4px、上下约 3px 内边距，并叠加一像素深色描边；框随各自行的堆叠、上浮和淡出移动，不再使用整组大正方形框。
- 0.12 秒淡入、向上漂浮 9px，停留 1.65 秒后 0.38 秒淡出；最多 3 行、行距 38px，新条目最靠近准星；同一帧批量击杀合并为一条，满行时排队等待。
- 数据取 `StageTraining` 前后真实角色经验增量，升级扣除的门槛逐级补回；`GainExperience` 提交成功也入队。读档和 HUD 销毁清空；面板打开、鼠标模式或弹药／魔法轮盘时隐藏并冻结消费，游戏暂停时保持当前帧并冻结动画。
- 实现：`ColdSteelExperienceFeed.h/.cpp`、`ColdSteelExperienceNotices.cpp`、`ColdSteelProfileRuntime.cpp`、`ColdSteelHUDWidget.cpp`；规划 [经验到账提示](../../../Docs/UI/experience-gain-feed-plan-20261017.md)。每条经验独立贴合金框版本已通过后台 `FPSGAME` 与 `FPSGAMEEditor` 构建（23:05），Editor DLL 已重链；未运行游戏或测试。

## 食物腐败条（2026-10-17）

- 背包、夹层、仓库、共享储物格与物品浮窗共用 4px 食物条；**满条绿色**表示新鲜，随时间缩短，颜色仍按 `ColdSteelFoodUI::Color` 的已消耗寿命阶段转 `Warning` 黄、`Danger` 红，最低保留 2px 可见填充。
- 数据字段 `SpoilProgress`／`FoodProgress` 仍表示已消耗寿命；绘制统一取 `ColdSteelFoodUI::Remaining()` 反转，不改食物时钟、存档、堆叠、使用或腐败转换。卡片与浮窗同向。
- 实现：`ColdSteelFoodPresentation.h`、`ColdSteelInventoryPresentation.cpp`、`ColdSteelItemTooltipLayout.cpp`；规划 [食物腐败条改为剩余鲜度](../../../Docs/UI/food-spoilage-bar-remaining-20261017.md)。已编译并链接 Editor DLL（22:44）；未运行游戏或测试。

## 怪物伤害跳字（2026-10-17）

- 玩家对怪物／训练靶的有效伤害由 `UColdSteelDamageNumberSubsystem` 排队，HUD `UColdSteelDamageNumbers` 固定池绘制；同目标 0.12s 内命中合并为累加数字，自动射击不会叠成一列。
- 世界锚点投影到屏幕；数字 24px JetBrains Mono Medium，普通 `HUDGoldLight`，重击 `DamageHeavy` #FF9A46，暴击 `DamageCritical` #FF4D3D + 12px「暴击」；击杀标签、`×N`；四向约 1.25px 描边，无背景。数字水平居中在锚点正上方、底边约 6px；怪物每帧取 `head`／`cranium` 骨骼上方 20cm（无头骨退回骨骼网格资产包围盒，避开 `BoundsScale` 放大），训练靶用命中点。
- 只给攻击者 HUD 显示；训练靶只在服务器生成并复制，伤害数字走攻击者 `AFPSGAMEPlayerController::ClientPracticeHit`（靶面晃动仍走组播），怪物沿用 `NotifyConfirmedWeaponHit` 的 owner 回执；魔法/符文刃把 `bCritical`/`bKilled` 纳入 `FWeaponDamageResult`，客户端击杀用回执 OR 本地死亡态；不新增复制 Actor。 原因：客户端表现与服务器结算可能重复经过入口，权威路径必须保持一次有效事务。
- 性能：事件队列 128、HUD 64 条固定池，不在命中路径创建 UObject；训练靶移除 TextRender 跳字，保留 DPS 牌和靶面晃动。
- 实现：`ColdSteelDamageNumberSubsystem.*`、`ColdSteelDamageNumbers.*`、`FPSGAMECharacterCombatFeedback.cpp`、`FPSGAMEPlayerController.*`、`FPSPracticeTarget.*`、`ColdSteelHUDWidget.*`、六个魔法技能与符文刃回执；规划 [怪物伤害跳字](../../../Docs/UI/damage-numbers-plan-20261017.md)。怪物锚点优先 `head`／`cranium` 骨骼上方 20cm（无头骨退回资产包围盒，避开 `BoundsScale`），数字水平居中在正上方；Game 已编译并链接（FPSGAME.exe 10:27:11，含符文刃回执修复），Editor DLL 10:23:00 已含主要联机修复、符文刃回执待空闲批次重链；未运行游戏或测试。 原因：渲染防剔除范围可大于真实几何，直接用于命中会让可点击区域偏离可见物体。

## 消耗品浮窗标准（2026-10-18）

- 食物／饮料／药水的简略浮窗与详细浮窗由 `ColdSteelConsumablePresentation` 统一生成；目录只填 `useEffect`（hp/mp/hunger/hydration/sanity + `maxHpPercent`/`maxMpPercent`/`maxHungerPercent`）、`spoilDays`、`useDuration`、`useCooldown`、`maxUses`、`buffs`；消耗品不再填 `stats`，浮窗会忽略它，避免与 `useEffect` 重复。
- 简略浮窗 4 行优先级：食物＝恢复饱腹→恢复/消耗水分→体力上限/体力恢复速度→新鲜度；饮料＝水分→SAN→剩余次数→使用时长；药水＝恢复生命/魔法→冷却→剩余次数→次数；生食材＝新鲜度→用途。 原因：持续资源与状态变化依赖既有时间和叠加规则，重复应用会改变玩家实际收益或损耗。
- 详细浮窗顺序：使用效果（固定值+%上限合并）→持续增益（每条 buff、增益持续、buff note 整行）→新鲜度（剩余/共 X 天，≥50% 绿、20–50% 中性、<20% 与已腐败 红；食物附腐败提示，生食材附需烤熟）→使用（时长/冷却/剩余次数/瓶内水量/右键提示）→物品信息。
- `buffs[]` 是展示与机制的同一份声明；烤香肠、大份烤羊排的机制常量在 `FFPSSurvivalState`，两处数值必须一致（展示优先读 `buffs`，缺省退回常量表）。旧存档由 `ColdSteelProfileRuntime` 的消耗品目录同步键刷新，键列表已含 `buffs`。 原因：显示和持续效果必须使用同一数值声明，旧档刷新键还需包含相应数据字段。
- 实现：`ColdSteelConsumablePresentation.*`、`ColdSteelItemTooltipData.cpp`、`ColdSteelItemTooltipSummary.cpp`、`ColdSteelProfileRuntime.cpp`、`Content/ColdSteelData/items.json`；标准 [消耗品浮窗标准](../../../Docs/Items/consumable-tooltip-standard-20261018.md)。Game 与 Editor 已编译并链接（FPSGAME.exe 10:48:19、Editor DLL 10:48:44）；未运行游戏或测试。

## 装备浮窗数值（2026-10-18）

- 装备数值分两层：`defense {base, perEnhance}` 写在 items.json；战斗/手感 `bonusStats` 写在 `Content/ColdSteelData/source-combat-items.json`（`CombatItemFormula::Read` 对实例缺失的顶层字段做覆盖，皮手套 +10% 换弹、钢护手 −10% 都在此表）。`UColdSteelEnhancementSystem::Defense`＝`floor(base + perEnhance×enhanceLevel)`（强化上限 10），`Derived("def")` 把所有装备槽防御相加，减免公式 `max(Damage×(1−Def/(Def+60)), Damage×10%)`。
- 简略浮窗已自动输出「防御力 + bonusStats」；详细浮窗输出「防御参数」（防御力/防御基础/每级强化防御）与「属性加成」；新增装备不必改 UI。
- `bonusStats` 真实生效键：`str/dex/int/con/wis/luck`、`maxHp/maxMp`、`atk/matk/crit`、`meleeAttackSpeed`、`meleeStaminaCost`、`moveSpeedPercent`、`reloadSpeed`、`bowDrawSpeed`、`adsPercent`、`sprintStaminaCost`；百分比用小数。
- ADS 开镜耗时本来就是武器属性（配件 `ads_percent`/`ads_seconds`、弓 `ads_mult`、`FGunsmithStats::ADS`）；装备层键 `adsPercent` 与 `ads_percent` 同语义（负值更快），经 `UColdSteelStatusModel::ADSTimeMultiplier()` 作用于枪械 `ADSInDuration`、弓 `AimIn/AimOut` 与武器浮窗开镜耗时；`sprintStaminaCost` 作用于 `SprintStaminaPerSecond()`。`defense.damageReduction`／`staminaCost` 仅盾牌有消费端；`armorSet` 需要头盔(1)+铠甲(7)+鞋靴(13) 三件同 ID 并在 `SetEffect` 注册才生效。
- 本次：硬壳手套 8/+1（items.json）＋换弹+5%、开镜−5%（source-combat-items）；ST6 上衣 12/+2＋奔跑体力−10%、换弹+5%。装备标准 [硬壳手套/ST6 数值](../../../Docs/Items/tactical-gear-values-20261018.md)。修正后 Game 11:45:43 / Editor 11:54:22 均已编入；未测试。

## 弓节拍器（2026-10-18）

- `UI/ColdSteelCrosshair.cpp::PaintBowRhythm`：准星中心下方 `+96px`（原 50px）；圆角框填充改全透明、只留描边（`RoundedBrush(FLinearColor(0,0,0,0), radius, 描边色, S)` 后以白色 tint 绘制，避免透明度被乘两次）；轨道/进度/金色窗口/亮标不变。
- 完美节拍奖励改为**下一次拉弓速度 +25%**：`ColdSteelBow::PerfectNextDrawSpeedBonus`、`DrawSpeedScale()`；满拉耗时 = 基础 / (1+0.25)，与装备/附魔/改造/巧手同一乘区。原 ×1.25 本箭伤害已移除。
- 触发与消耗：手动满拉且 0.20s 窗口内松手并成功放箭 → 置位；下一次成功放箭后按本次是否完美重设（完美保留、非完美清除）；收弓/取消不消耗。
- 联机：`AColdSteelPlayerState::bBowPerfectSpeedBonus`（`UPROPERTY(Replicated)`，`COND_OwnerOnly`，只读 `BowPerfectSpeedBonusPending()`）；客户端 `bPerfectSpeedPending` 即时置位；`ServerSetBowDraw` 用同一 `DrawSpeedScale` 计算 `BowDrawSeconds`，两端满拉窗口一致。
- 文案：节拍条“松手/完美释放 · 下次拉弓 +25%”；武器详情「完美节拍」同步。记录 [弓节拍器改动](../../../Docs/Weapons/bow-rhythm-perfect-draw-speed-20261018.md)；未运行游戏/联机测试。

## 实体强化台布局与光点（2026-11-08）

实体强化／附魔台保留背包普通抽屉大小，不增加专项压缩。面板与相机复用 ColdSteelEnhancementLayoutMetrics 的实际剩余像素区域，宽屏并排、紧凑上台面下操作；单层玻璃、自然内容高度、固定页签与操作，空状态不预留整块汇总。仅成功事务后调用 EnhancementWorldView::PlayRitual，在刷新展示副本之后触发；更换副本及关闭必须取消效果。粒子由真实可见网格轮廓采样、有界准备和有限寿命驱动，不改变真实装备材质。当前实现与未测试状态见工程 Docs/UI/enhancement-world-panel-plan-20261108.md。 原因：图像描述只能提供观察线索，精确尺寸和接触关系需要原始像素或几何数据。

## 全游戏面板统一关闭快捷键（`ESC` + 原打开键，2026-12-05）

- 在本地 `AFPSGAMEPlayerController::BeginPlay`（严格 `IsLocalController()`，并在 `EndPlay` 注销）向 `FSlateApplication` 注册优先级 `1` 的窗口隔离 `IInputProcessor`（`FColdSteelPanelCloseInputProcessor`，紧随世界地图优先级 `0` 之后、早于 PIE `Escape` 退出与子控件失焦吞键），统一接管全游戏 20+ 面板/菜单/对话/工坊/抽屉的关闭路由。
- **路由契约**：任一面板开启时按 `ESC` 优先收起展开下拉菜单（`DismissAllMenus`）与子浮窗/确认弹窗，再逐级返回或关闭当前面板，无面板时零拦截；同时保留各面板原打开键开关（状态 `P/Caps`、背包 `I/Tab`、技能树 `T`、图鉴 `N`、任务 `Q`、马匹 `U`、商店 `O`、地图 `M`、开发 `F6`、强化 `K`、非工匠改造工坊 `J`、建造 `B`、炮塔/天文台 `E`），剔除非背包面板上多余的 `Tab` 误关，并统一守卫文本框打字态（`IsTypingText`）。
- **新增面板接入清单**：必须在 `FColdSteelPanelCloseInputProcessor`、`AFPSGAMEPlayerController` 与 `CanOpenGameMenu()`（`FPSGAMEGameMenu.cpp`）三处补齐关闭与互斥检查，且关闭按钮文案统一标注 `Esc / <原键>`（无原键时标 `Esc`）。入口：`Source/FPSGAME/FPSGAMEPlayerController.cpp`、`FPSGAMEGameMenu.cpp`、`UI/ColdSteelHUDWidget.cpp`、`UI/ColdSteelSkillTreeScreen.cpp`。
