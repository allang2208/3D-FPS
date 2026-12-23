# FPSGAME 性能开发约束

群怪同时进攻村门或城墙时，沿用[夜袭攻城寻路的分帧和候选复用](../../ue5-monster-workflow/references/hills-night-raid-roster.md#已在场怪物的服务器开销)。

适用于 FPSGAME 的新功能、修改和资产接入，尤其是 HUD、角色属性、技能、装备、地牢、灯光与图标。性能在制作时处理；不要等用户发现掉帧才补缓存、更新频率和资源预算。只落实本次改动涉及的条款，不自动扩展为全项目审计。 原因：光源位置与方向决定照明覆盖和成本，仅增加亮度无法替代正确的层次与朝向。

2026-09-23 地牢案例：Trace 将周期性慢帧定位到 Slate 绘制期间的游戏 HUD NativeTick；组合优化完成后，用户反馈“帧数改善了”。这是用户体验反馈，尚无同条件复测数据，不能写出提升百分比或把全部收益归给某一个改动。 原因：高频显示路径会放大重复计算，按变化刷新才能保留同样内容而减少无效工作。

本参考不改变用户的执行约定：默认后台制作、必要构建与保存，不自行启动游戏、性能采集、测试、截图或验收。下面是实现约束，不是自动运行测试的授权。

## 1. 高频路径：先消除重复工作

- 新增 Tick、定时器、UMG 绑定或属性查询前，明确调用者、更新触发、单次工作量和实例数量。沿已有数据源与调度接入；避免同一 UI 更新里父函数和子函数重复刷新同一内容。FPSGAME 的 RefreshAmmo 已调用 RefreshQuickBar，不能再在外层补一次快捷栏刷新。
- 降为每 50 ms 调用，仍可能每次卡住几十毫秒。优先消除同步工作与重复解析，再按显示需要选择事件通知或定频更新；战斗时序、输入、冷却和施法接触时钟保持原合同。 原因：姿态、机械事件与命中必须引用同一进度，分别累计会在变速和停帧时错位。
- 热路径不要为读取几个字段反复反序列化同一份 Item.Data。复用 ColdSteelItemData::Read 和 CombatItemFormula::ReadOnly；缓存键覆盖完整 payload，以及参与合并的物品定义，按大小写精确匹配。不要只用实例 ID 或 Definition 当数据版本。 原因：实例身份不等于数据版本，相同物品的 payload 变化后旧缓存就不能继续代表新值。
- 只读缓存必须有容量上限。FPSGAME 当前每个缓存为 128 项；这是现有参数，不是全项目统一配额。需要修改的 JSON 使用独立对象，不能修改缓存根对象或它指向的嵌套对象。字段缺失、解析失败和默认值行为保持一致。
- 优先缓存解析结果与稳定资源；最终属性仍使用当前装备、技能等级、临时状态和时间。若另外缓存派生数值，失效条件必须覆盖所有这些输入；背包 Generation 不能代替所有战斗状态版本。
- 上限、单一资源值等轻查询应提前返回，不先计算整套伤害／防御／暴击树。同一次刷新能复用的装备加成、属性快照只算一次。
- UI 数据变化后定向刷新相关条目，复用行控件和刷子；内容未变化不反复 SetText、SetMaterial 或重建控件树。图标就绪通知携带配方键，不触发整个背包重建。数据模型变化仍需正常布局和交互更新。
- 热路径不引入同步 LoadObject／磁盘读取、等待流送、FlushRenderingCommands、阻塞 GPU 回读或无限顶点遍历。资源提前异步请求，制作成本分阶段处理；UObject 和组件操作仍留在其要求的线程。初始化或离线作者流程的同步路径不要复用到运行时刷新。 原因：重建需要真实的上游输入及先后顺序，仅保留最终输出无法恢复可编辑制作链。

源码入口（相对 FPSGAME.uproject）：Source/FPSGAME/UI/ColdSteelItemReadCache.*、ColdSteelHUDWidget.cpp、ColdSteelStatusModel.cpp、ColdSteelEnhancementSystem.cpp；Combat/CombatItemFormula.*、ColdSteelFormulaBonuses.cpp。

## 2. 地牢局部灯：新旧来源都接入调度

- 新增房间／模块／固定起始区灯时，同时定义所属区域、角色、阴影用途、距离与生命周期。灯多不等于必须全局关闭阴影；保留必要的近景主灯和遮挡。
- 复用 Source/FPSGAME/Dungeons/AuthoredDungeonLighting 的房间／门洞调度。已有关卡的 Point、Spot、Rect 灯也要覆盖，不能只处理带生成标签的灯。太阳和 SkyLight 不混入局部灯调度。 原因：既有灯与生成灯都参与房间照明，太阳和 SkyLight 则不属于局部门洞裁剪对象。
- 注册在生成／装配阶段完成，不为此每帧遍历全部 Actor。使用实际 cells 和连通关系，保留当前及相邻房间、门洞候选，并使用滞后和渐变，避免转身或过门突然灭灯。
- 为远处局部灯设合理的最大绘制距离和渐隐，尊重作者更严格的限制。保留原始强度、颜色及投影策略；重新生成、取消／清理或退出时，恢复被临时接管的旧灯状态。
- 当前实现限于独立运行；多人或额外视角接入需要明确所有视角的可见性策略，不能把单玩家视角裁剪直接变成全局权威状态。 原因：每个玩家的可见范围不同，本地裁剪只决定表现，不能据此删除共享权威对象。

## 3. 几何与导入：制作脚本不能把优化改回去

- 大面积重复地砖、栏杆、管线、房间装饰，按源几何密度 × 实例数量 × 覆盖范围决定制作方式。布尔切槽残留的大量碎片不应直接铺满地图；结合观察距离选择合理拓扑、材质细节、实例化及 LOD／Nanite。
- 对兼容的高面数刚体优先使用 Nanite；非 Nanite 对象保留合理 LOD。不能因为“有 Nanite”就忽视材质、实例、阴影、碰撞或光追回退几何成本。小网格、流体、薄透明面和变形对象按自身条件处理，不一刀切。
- 保留近景轮廓、真实缝隙、碰撞和交互。此批以显式切线与 100% 回退几何保护现有外观／碰撞；完整回退保留了成本，不把它描述成光追显存减半。以后改变回退比例需单独处理相应外观与碰撞影响。 原因：表面光照依赖有效的局部方向基底，高频或退化方向会放大着色噪声。
- 制作回执只适合续接同一批次与资产版本；源文件重导或后续修改后，旧的 remaining=0 不能证明当前设置与构建数据仍有效。新制作应另存历史回执／备份并使用新批次记录，避免按旧名单跳过必要制作。
- 改资产时同步修改后续导入／重导脚本。不要在通用模板中硬编码 nanite.enabled=False 或强制仅 LOD0；派生新房间、楼梯和雕像时继承有效制作策略。 原因：后续重导会重新应用作者参数，只修改当前资产会在重建时丢失优化结果。
- 启用设置、构建 Nanite 数据、保存网格与依赖材质是不同步骤。必须完成实际制作与保存，并记录产物；只写脚本或只开复选框不算交付。Nanite 用途自动产生的材质修改也属于本批落盘内容；不连带保存归属不明的蓝图、地图。 原因：设置开关、生成数据和保存包分别完成，未经保存的自动材质修改也不会进入磁盘产物。
- 静态附件克隆骨骼母材质时，按实际使用者设置 material usage。七通道接缝 UV 引发 GPUSkin 错误，应处理不适用的 skeletal／morph／cloth 用途；不要以删 UV、丢接缝或隐藏错误代替修复。 原因：静态附件无需承担不适用的骨骼用途，删掉有效 UV 只能掩盖编译错误并破坏接缝。

地牢生产入口是 Dungeons/AuthoredDungeonGenerator（复数目录），不要误用保留兼容引用的旧 Dungeon 生成器。房间合同见 [随机地牢](../../ue5-pcg-building/references/authored-dungeon-generation.md)。 原因：「随机地牢」记录该任务的专属入口和边界，按主题引用可避免另写一套相互冲突的步骤。

## 4. 纹理与图标：预算、等待和失败都有限

- 区分纹理池超预算、光追几何预算与整卡显存耗尽。不要隐藏警告、把 PoolSize 设为 0（无限）或关闭流送来掩盖压力。 原因：材质观察尺度和流送密度相互关联，扩大资源池不能修正错误的纹理坐标比例。
- 为 Lumen／RT、几何、渲染目标和编辑器保留显存余量。当前项目采用 PoolSizeVRAMPercentage=30 与 r.Streaming.PoolSize=-1，并保留显存限制；这些是当前 D3D12 项目策略，不是所有硬件的通用最佳值。新配置不要无意恢复固定 1000 MB 池或占满显存。
- 小尺寸动态图标只请求与最终捕获尺寸相符的 mip，不等待每一张 4K／8K 源贴图完全驻留，也不永久强制所有武器贴图驻留。IsFullyStreamedIn=false 不等于正在加载；optional mip 等条件可能令它持续为 false。
- 运行时资源加载、准备、渲染就绪与回读采用已有异步阶段。等待需要总尝试次数／单次时限、取消与清理，以及可用的目录图回退；资源等待年龄不能冒充 CPU 工作耗时。 原因：动作未正常结束也会离开当前状态，资源占用、费用和待结算结果必须有明确收尾。
- 当前图标以目标尺寸约两倍请求 mip、最长边不超过 2048；最多六次尝试，单次资源加载 20 秒、其余准备 10 秒。新增分支不能绕过这些预算或重新建立无限重试。更大交互预览和离线高质量导出按各自目标处理，不盲套背包图标阈值。 原因：图标显示取决于可见轮廓和容器比例，重复边框或留白会缩小有效识别区域。
- 新武器／配方保留明确缓存键及目录 PNG 回退，配件变化能失效；缓存和资源引用有上限／释放时机。不要为生成图标修改玩家真实装备或存档。 原因：本条限制的是对应对象的规模或更新成本，局部新增表现不应无界累积现有资源开销。

具体装配与通知合同见 [运行时图标准备](../../ue5-ui-umg-slate/references/runtime-icon-pipeline.md)。

## 5. 定位与交付：使用真实证据

- 性能问题先确定 CPU／GPU／加载等待在哪条路径，再决定改变什么。Slate.WindowPaint 可以包含游戏 HUD NativeTick；不能只凭窗口名称把它归为编辑器外壳，也不能从显存／VSM 警告直接推导出整帧瓶颈。 原因：高频显示路径会放大重复计算，按变化刷新才能保留同样内容而减少无效工作。
- 保留 FPSGAME 已恢复的硬件光追、Lumen 和原有昼夜配光。不把再次全局移除光照当成默认优化动作；若确需改变光照方案，说明其视觉／配光成本并按用户授权处理。 原因：既有光照是被保留的视觉基线，全局移除会改变场景外观而非只降低局部成本。
- 用户要求采集或比较时，再在同地图、种子、机位、分辨率、画质、前台状态和运行模式下取得数据。掉出地图、黑屏、加载中、后台帧或不完整 trace 事件不混为稳定游戏样本。比较帧时间及 P95／慢帧比例，不只看 FPS 瞬时值。
- 父子 scope 不重复相加；Game／Draw／GPU 的并行时间不相加。源 LOD0 三角数 × 实例数不是实际绘制面数，灯光候选不等于实际 GPU pass。口径见 [帧预算统计](frame-budget-stat-semantics.md) 和 [性能面板归因](performance-panel-attribution.md)。
- 新增昂贵阶段沿用现有 CPU scope 与按需指标，避免为了观察性能又添加高频全场扫描、日志刷屏或全量 UI 刷新。
- 交付分别报告源码、构建产物、已保存资产、用户反馈和测量结果。用户说更流畅可以如实记录，不能换算成尚未测出的提升比例或承诺以后不会掉帧。没有测试授权就交由用户测试。 原因：源码、磁盘资产、二进制和运行效果属于不同交付阶段，需要各自的完成依据。

## 项目证据

以下路径相对 FPSGAME 工程根；引用历史数据时保留日期与适用范围：
- Docs/Performance/dungeon-hud-stall-20260923.md：已采集的 HUD 慢帧归因与第一批改动。
- Docs/Performance/dungeon-performance-completion-20260923.md：后续五项优化、资产制作和后台构建。
- SourceAssets/DungeonPerformance20260923Batch/Receipts/assets.json、build.json：制作／构建记录；不是性能复测。

### 走动卡顿与进入加载分段（2026-09-27）

地牢性能日志按本次 run 的进入前、释放玩家后分别统计；进入阶段的图标准备或导航警告不能直接解释几分钟后的转视角慢帧。没有对应 CPU/GPU 帧采样时只列候选原因，不把“可能是加载”写成结论。当前案例见工程 `Docs/Performance/dungeon-walking-stutter-20260927.md`；本次未取得有效卡顿 trace，房间组件预算和资源复用不是已测出的帧率改善。

## 武器特效首发懒初始化（2026-10-10）

"只有第一枪顿卡、后续流畅"的既定根因模式：枪口 Niagara 系统（MuzzleFlashV10/SmokeShotV15/SmokeStreamV15）与弹壳/曳光的 MeshComp+MID 全部在首次 `SpawnEpicFX`/`Acquire`/`AcquireTracer` 懒建——`SetAsset`+注册+首次 Activate 同步等待系统编译（日志实测 0.118 s），与射速无关。谁打全局第一发谁付这笔成本（用户曾误判为 HK416 专属——该枪恰好先开火）。
修复口径（`FPSWeaponFXComponent::PrewarmShotFX`，`Initialize()` 装备时调用）：预注册三个 Niagara 池组件并 Activate→DeactivateImmediate 强建实例，预建弹壳/曳光各一条池条目；Deactivate 在首 tick 前完成故无视觉副作用，池上限与复用路径不变。预建的非激活烟流须在 `UpdateSmokeStream` 加休眠早退，否则每 tick 白写十几个 Niagara 变量。构建通过、未实机验收；残留首发卡顿候选方向为 PSO/着色器首次创建、音效首载与武器网格流送——取证用 `fpssyncload [阈值ms]`（`FPSLoadHitchProbe.cpp`，输出 `Saved/Profiling/LoadHitch/`）。
附属教训：逐发 JSON 解析绕过 `ColdSteelItemData` 缓存（`UGunsmithSystem::Installed`）属常驻小税而非首发卡顿根因，不要把两者混谈。

## 怪物倒地与尸体预算（2026-10-03）

身体物理统一受活跃怪物／刚体总数／新尸体准入预算约束；尸体必须真实接地并持续稳定才定姿释放，不能为性能按期限冻结半空姿势。死亡定姿后关闭角色、战斗、移动、网格与布料的剩余计算；现有多 LOD 用共享低频、仅层级变化刷新保留的完整快照。无低 LOD 资产不承诺减面收益，法杖等独立道具另计。实施细节集中在 [怪物接地与收尾](../../ue5-monster-workflow/references/humanoid-knockdown.md)，本次来源为工程 `Docs/Monsters/monster-ragdoll-performance-20261003.md`；普通构建成功与实际性能测量分别报告。 原因：配置中的目标比例不等于实际渲染缓冲，运行选用的档位还受独立策略影响。

## 高倍镜 PiP、ADS 视距防雪崩与 1P/联机零画质损失约束（2026-12-03）

1. **物理高倍镜 PiP 捕获与暗部光照一致守则（`Source/FPSGAME/UI/PhysicalScopeScene.inl`）**：
   - 分辨率按镜型屏幕开口占比 × 主屏 `r.ScreenPercentage` 预算并 64 对齐（默认上限 `fps.Scope.CaptureResolution=640`，观峰上限 `1024`）；**严禁使用 `PF_FloatRGB`（`R11G11B10_FLOAT`）存未预曝光 `SCS_SceneColorHDRNoAlpha`**（5–6 bit 尾数经主相机暗区自动曝光放大 4–32× 会严重截断压黑/出带），统一用异步 `InitCustomFormat(Size, Size, PF_FloatRGBA, true)`（10-bit 尾数，零同步卡顿）。
   - **全动态光照工程（`r.AllowStaticLighting=False`）的普通光学镜默认开启轻量软件 Lumen GI + 轻量反射（`fps.Scope.GI=1`）**：设置 `bInheritMainViewCameraPostProcessSettings=!Thermal`（继承房间/地牢/夜间 `PostProcessVolume`）与 `bUseRayTracingIfEnabled=false`（软件 SDF Lumen，避免重建第二套 HWRT TLAS），在 640×640 视口上压低质量挡位（`LumenSurfaceCacheResolution=0.5`、`LumenSceneLightingQuality=0.25`、`LumenSceneDetail=0.5`、`LumenSceneViewDistance=12000`、`LumenFinalGatherQuality=0.5`、`LumenMaxTraceDistance=8000`、`LumenReflectionQuality=0.25`、`LumenMaxRoughnessToTraceReflections=0.35`、`LumenMaxReflectionBounces=1`），并保留 `VolumetricFog` / `TexturedLightProfiles` / `LightFunctions` / `AmbientOcclusion`；热成像（`Thermal`）仅读 BaseColor/Normal/CustomDepth，显式保持 GI/反射/雾关闭。其余纯后处理/昂贵副通道（MotionBlur/DoF/TAA/AA/Bloom/EyeAdaptation/LocalExposure/LensFlares/Cloud/Hair/ContactShadows/SSR/DFAO/HeterogeneousVolumes/SSS/RTDF/CapsuleShadows）继续关闭。
   - **`Capture->LODDistanceFactor` 默认保持 `1.0`**（严禁随倍率自动抬高至 >1.5，UE 5.8 光源屏幕尺寸剔除按 `LODDistanceFactor²` 衰减，2.75 时会把火把/吊灯/地牢灯提前剔除 `7.56×` 导致暗处一团黑）；同步将村庄室内灯 `MaxDrawDistance` 保持在 `4800/5600 cm` 避免中远距架镜断灯。切枪复用持久化 `Capture`/`Target`，禁止每帧 `FPostProcessSettings` 深拷贝，并保留 `fps.Scope.Mode 0/1` 单相机变焦开关与 `fps.Scope.GI 0/1` 热切开关。
2. **ADS / 倍镜村庄视距防雪崩（`WorldGeneration/VillagePresentationView.*`）**：
   - 物理镜视距增益必须收紧到真实镜口半角 `+5°`（而非固定 `73.7°`），普通 ADS `FovScale` 仅作用于前方视锥。
   - 将视觉 LOD 距离 `Distance()` 与 GPU 预算距离 `BudgetDistance()`（`fps.Hills.BudgetScopeAllowance=1.0`）解耦：路灯/火把 VSM 动态阴影、NPC HWRT BLAS、室内炉火闪烁必须读 `BudgetDistance()`，严禁开镜倍率反向引爆全村阴影灯与光追重建；林冠 `FCanopyView` 加 `FovScale` 滞回，禁止开镜瞬间 360° 全林解除降级。
3. **热像代理与专用服隔离（`Weapons/ThermalTargetSubsystem.cpp`）**：
   - PiP 模式下代理设 `SetVisibleInSceneCaptureOnly(true)` 跳过主视口 CustomDepth 重复蒙皮，并关 RT/DF/组件 Tick；退镜隐藏池化 15 s 复用、开镜优先前方视锥且每刷新限建 `≤12` 具；含 `SetViewer` 在内全部入口守卫 `NM_DedicatedServer`。
4. **UE 5.8 Epic `@3` VSM 与体积雾收敛（`WorldGeneration/TemperateHillsStreaming.cpp`）**：
   - Hills Preset 1/2 显式收敛 UE 5.8 Epic 超采样（`ResolutionLodBiasDirectional -0.5/0.0`、`DirectionalMoving 0.0/0.5`、`LocalMoving 2.0`、`SMRT.RayCountDirectional 4`、`VolumetricFog.GridPixelSize 16`、`GridSizeZ 64`），`Preset 0` 通过 `UnsetQualityPreset()` 无损恢复 Epic，`IsRunningDedicatedServer()` 跳过。
5. **1P 隐藏 3P 阴影体、联机热路径缓存与高模配件 LOD**：
   - 本地 1P 对不可见 3P 阴影体降 `LOD2`（`SetForcedLOD(Min(3, NumLODs))`）并跳过 `WorldSubAttachment` 子附件隐藏阴影时，**必须以 `BodyMesh && BodyMesh->bOwnerNoSee` 为门禁**（防止 1P 骑马 `UsesSaddleHands` 可见身体误降 LOD2）；`FPSOutfitRobeCloth` 停模拟时仅在 `GetForcedLOD()==1` 时复位 `0` 避免覆写；`UpdateWorldOwnerVisibility` 同步对 `GetBodyMesh()`、`WorldParts`、`WorldFloatingBook` 施加 `bVisibleInRayTracing=!bHideFromOwner`。
   - 热路径用 `Owner + ComponentCount` 弱引用槽替代每帧 `FindComponentByClass` 时，**多人 Tick 路径（如 `FPSPlayerBodyComponent::TickComponent`、服务端 `GetMeleeAimTransform`）槽位须 `≥16` 且优先复用失效弱指针**，禁止把服务端查询混入客户端 14 组件相机缓存导致 5+ 人联机局抖动。
   - 高面数（`>50k`）非 Nanite 模块化武器配件（如 120k+ 传说后托）必须在导入脚本生成 4 级 LOD（`100%/35%/12%/4%`，`ScreenSize 1.0/0.30/0.12/0.04`），保 1P/近景全细节同时压低 3P 与联机他人的远距面数。

## 村庄室内模块（音频、墙镜、常驻 NPC 与商店网格）性能与内存边界（2026-12-04）

1. **室内多轨环境音与 BGM 按需流式加载与释放（`WorldGeneration/HillsTavernAudio.*`）**：
   - 严禁在 `BeginPlay` 一次性预载并永久钉死全部环境音与完整 BGM（酒馆 19 份音频合计 `68.37 MB`，其中 5 首 BGM 占 `56.93 MB`），导致未修复或玩家在数公里外仍白占内存与启动 I/O。
   - 建筑未修复前关闭组件 Tick（`SetComponentTickEnabled(false)`）；远距（`>34 m`）将 Tick 间隔降至 `0.50 s`；在听觉区（`24 m`）外预留 `10 m` 缓冲（`≤34 m`）触发异步预载（零入屋卡顿）；玩家离开 `>45 m` 满 `20 s` 且全部声道淡出后，取消 `StreamableHandle`、对所有 `UAudioComponent` 调 `SetSound(nullptr)` 并清空 `TObjectPtr<USoundBase>` 引用归还 GC。
2. **近距墙镜实时反射（`WorldGeneration/TavernMirrorReflection.*`）**：
   - 使用单枚共享 RT（`224×320 RTF_RGBA16f`）+ 按需 `SceneCaptureComponent2D`，仅在玩家位于镜前 `≤3 m`、面向镜面、`WasRecentlyRendered` 且 `ECC_Visibility` 视线无遮挡时以 12 Hz 抓拍（静止时降为 1.5 Hz）；专用服零分配。
   - 收集待隐藏的 1P 原语（含 `bOnlyOwnerSee`、相机挂载件、未挂载 1P 战术激光 `UTacticalDeviceComponent::CollectFirstPersonEffectPrimitives` 与 1P 态长袍布料同步）**严禁使用全图 `TActorIterator<APawn>`**（避免 12 Hz 遍历全图怪物/野生动物/马匹），应改遍历 `World->GetPlayerControllerIterator()`（`O(Players)`）并按 `12 m` 剔除远端玩家；1P 下才触发 `OutfitRobeDrape` 临时刷新，3P 下不重复刷新。
   - 静态墙镜的 `MirrorRT / MirrorCenter / MirrorRight / MirrorSize` 仅在切镜或重建资源时写入 MID，避免每帧无意义刷脏渲染线程；玩家离建筑 `>24 m` 降频至 `0.65 s`，`>45 m` 满 `25 s` 自动清空 MID 纹理参数并释放 `SharedRT` 与 `CaptureComp`。
3. **可卸载 NPC 自定义 AnimInstance 硬引用清理（`NPC/VillageTavernKeeper.cpp`）**：
   - 接入 `UVillageResidentDetail` 动态卸载的 NPC，在 `ReleaseAppearance()` 回调中必须清空自定义 `UAnimInstance` 持有的所有 `UPROPERTY() TObjectPtr<UAnimSequence>`（如 `SetClips(nullptr, {}, INDEX_NONE)`）并调用 `Body->SetAnimInstanceClass(nullptr)`；仅清空弱指针会导致动画序列与骨架长期滞留内存。
   - 室内无阴影 NPC 同步关闭 `SetReceivesDecals(false)`、`bAffectDistanceFieldLighting=false`、`SetVisibleInRayTracing(false)`、`SetCastShadow(false)`，默认从 `LOD1` 起步并启用 `URO + OnlyTickPoseWhenRendered`。
4. **室内分层灯光监测与商店网格防主线程卡顿（`WorldGeneration/HillsTavernSite.*`、`UI/ColdSteelShopGrid.cpp`）**：
   - 检测异步室内摆件是否增补光源时，用 `O(1)` `Actor->GetComponents().Num()` 比对替代周期性 `TInlineComponentArray<UPointLightComponent*>` 全组件遍历。
   - `UColdSteelShopGrid::PreparePageIcons` 严禁在待售栏清空或翻页时将 `CatalogBrushes` 整表覆写为空（否则下次加物品会在主线程触发 `FImageUtils::ImportFileAsTexture2D` 同步读盘解码卡顿）；改用上限 64 项的会话缓存（超限时仅淘汰非当前页项，`NativeDestruct` 清空），并在 `SetItems` 中对未变化的列表短路跳过重排与重绘（`ResetPage` 置位 `bForceRefresh` 保证切店必刷新文案）。
12. **外围据点子系统扫描、交互缓存与非战斗 NPC 网络门禁（2026-12-04，天文台与四营地联机/性能审计沉淀）**：
   - 外围据点 `UTickableWorldSubsystem::ResolveWorldActors()` 必须对缺省重扫做 `≤1 Hz` 节流（`NextActorScanAt`）；`NM_Client` 端跳过仅权威使用的门/怪物/天气/生成体扫描；解救/修复前尚未生成的 Actor（如天文台 2 名助理）在前置条件满足前禁止扫描。
   - 悬停交互提示（`ColdSteelWorldInteraction`）严禁在准星停驻于任务门或 NPC 时逐帧全图 `TActorIterator<ATemperateHillsWorld>`；应按 `UWorld` 弱缓存（缺失 2 s 重试）并对任务锁门用显式 Tag（如 `ObservatoryQuest.LabDoor3F`）收窄匹配；非村庄图的事件栏缺省重扫同步降至 `2 s` 节流。
   - 远离村庄的室内 Groom NPC（`AMountainObservatoryAssistant`）采用 `bAlwaysRelevant=false` + `NetCullDistance=160 m` 及分级剔除（Body 100 m / Head 45 m / Groom 35 m），服务端闲置/科研动画 `ForceNetUpdate()` 按 `140 m` 玩家临近门禁，避免空区周期广播。
13. **程序化软体武器分级 LOD、音效衰减缓存、Buff 零扫描与实例化烟雾节流（2026-12-05，矿工与工头 R9 性能加固）**：
   - `UDynamicMeshComponent` 程序化软体武器（如 `UForemanProceduralWhipComponent`）按距离与可见性分级：`>58 m` 或 `>12 m` 非视锥非挥击态进入休眠、`26–58 m` 降至 `30 Hz / 3 子步`、连续静止 `>0.35 s` 跳过 GPU 顶点重传，同步设置 `SetCullDistance(6500)` 与 `bVisibleInRayTracing = false`，并移除构造期不再使用的旧 `SK_*` 同步加载。
   - 怪物高频攻击/咆哮/撞击音效的 `USoundAttenuation` 改用懒加载静态/成员缓存（`GetCachedSoundAttenuation`），禁止每次挥击 `NewObject<USoundAttenuation>` 制造瞬时 GC 压力。
   - 全场怪物共用的状态组件（`UCombatStatusFormula::TickComponent`）对非受激励目标走 `GActiveInspireAuraOwners` 零扫描快路径，避免每帧无差别遍历组件查找光环。
   - 召唤黑烟与扩散光环等实例化网格特效（`AForemanSummonSmokeVFX`、`AForemanRallyWaveVFX`、`UForemanInspireAuraComponent`）采用 `30 Hz` Tick + `>52 m` 距离跳过，并统一设置 `SetCullDistance`、`bAffectDistanceFieldLighting = false`、`bVisibleInRayTracing = false`。
14. **高模传说枪身 4 级 LOD、3P 武器子附件帧 0 渲染隔离、专属握姿懒加载与远端手电去动态阴影（2026-12-05，AKM 现代战术枪身 R5.7 性能收口）**：
   - `>100k` 面非 Nanite 传说枪身外壳必须在隔离导入脚本生成 4 级 LOD（`1.0 / 0.45 / 0.18 / 0.08`，`ScreenSize 1.0 / 0.35 / 0.14 / 0.05`）并在 `set_lods` 后重锁 LOD0 精度/法线/切线，1P 零画质损失同时令 3P/掉落物远景减面 `55%–92%`。
   - 3P 武器子附件（`WorldSubAttachment`，含高模枪身外壳）在装配注册前即设 `SetReceivesDecals(false)`、`bAffectDynamicIndirectLighting = false`、`bAffectDistanceFieldLighting = false` 与 `bVisibleInRayTracing = !bHideWeaponFromLocalOwner`（F6 3P 仍由 `UpdateWorldOwnerVisibility` 恢复光追），防止 1P 模式下背后隐藏的高模外壳帧 0 混入 HWRT TLAS / Lumen / DF。
   - 枪身专属 `UWeaponGripProfile`（如 `DA_BF_*`）禁止在通用 `InitializeWeaponVisuals` 对全部同族枪械无条件全量同步预载，应在 `SetGunsmithHandstop` 按 `InstalledOn && !WeaponGripProfiles.IsEmpty()` 懒加载当前 1 份，兼顾原厂/其他枪身与 `bPresentationOnly` 图标/掉落物零加载税。
   - `UTacticalDeviceComponent::InitializeEffects()` 仅对本机手电开启动态 VSM 阴影（`Light->SetCastShadows(!bWorldPresentation)`，对齐 `WorldStaffLight`），避免多人局队友同时开手电叠加动态聚光灯阴影风暴。
15. **矿洞家族动态小件 3 级 LOD、HWRT/DF 隔离与非权威 URO 收口（2026-12-06，矿洞怪物扩展与收尾审计沉淀）**：
   - 怪物手持武器、头盔、提灯、断梁、掉落头盔（`ASecurityDroppedHat`）及撞击碎屑/冲击波 ISM（`ASupportBeamDebrisBurst`/`ASupportBeamSlamVFX`）统一关闭 `VisibleInRayTracing`、`AffectDistanceFieldLighting`、`ReceivesDecals` 并设 `CullDistance = 4500~5000 cm`，消除怪群与工头一次召唤 5 小弟时的每帧 HWRT TLAS / MeshDF 抖动。
   - `1k–5.1k` 面动态挂骨/物理掉落小件遵循 [Nanite 决策规范](../../_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md) 保持 Non-Nanite 并统一补齐 **3 级自动 LOD**，避免低面移动件占用 `640 MiB` Nanite 流送池；普通矿工族启用 `bEnableUpdateRateOptimizations = true` + 非权威端 `OnlyTickPoseWhenRendered`（服务端保留 `AlwaysTickPoseAndRefreshBones` 护航爆头判定，工头特例维持 `URO = false` 护航 760 cm XPBD 鞭根）；被复用的退役音效（如 `S_SupportBeam_Thrust`）同步移出预加载表。
16. **模块化 3P 服装/头装 1P 隐藏阴影 LOD2 与 HWRT 同步、贴图流式化及掉落物专服隔离（2026-12-07，暗影重装战术套装收尾审计沉淀）**：
   - `UFPSModularOutfitComponent::FollowVisibility`、`FPSPlayerBodyAppearance::UpdateAppearanceVisibility`、`FPSPlayerBodyComponent::ApplyWorldBodyShadow` 与 `FPSQuiverMotion` 须令全部 3P 模块化服装、头装、头模与箭袋箭矢同步跟随 `BodyMesh` 的 `bVisibleInRayTracing` 及 1P 隐藏阴影 `ForcedLOD=LOD2`（正在模拟布料的 `OutfitRobeDrape` 除外），并统一关闭 `bAffectDistanceFieldLighting`、`bAffectDynamicIndirectLighting`、`bReceivesDecals`——消除 1P 模式下不可见 3P 高模服装（含腰带可达 `700k+` 面）每帧动态 HWRT BLAS 重建与 LOD0 VSM 阴影光栅化，同时 3P/镜面/远端观战自动恢复。
   - 穿戴服装的 2K/4K PBR 贴图严禁成批设置 `NeverStream=True`（实测 36 张贴图白锁 `164.9 MB` 永久显存）；应采用 `NeverStream=False` + `TMGS_SHARPEN2` 兼顾近景锐度与 `0 MB` 常驻显存。
   - 物理掉落物（`AColdSteelPickup`）作为短生命周期 `Movable` 实体保持 Non-Nanite + 紧缩 3 级 LOD（LOD2 压至 `5.5%–10%`）+ `1 Box` 简单碰撞（`CTF_USE_DEFAULT`），`Mesh / Weapon / LootBeam / LootCenter` 统一禁 `RT/DF/GI/Decal` 并设 `8000 cm` 剔除；`NM_DedicatedServer` 跳过 `BuildLootGlow` 材质加载与 `Tick` 内 `FaceLootBeam`。
   - **2D 运行期 PNG 图标预算与全屏树画布防卡顿（2026-12-23）**：① `Content/ColdSteelData/Skills/` 等 UI 2D 小图标（绘制 `≤96 px`）统一规范为 **`256×256` PNG**（严禁留存 `1254×1254` 原图导致主线程同步硬解数百 MB RGBA）；② 跨控件复用的运行期 PNG 必须走 `GameInstance` 级共享子系统 `UColdSteelDataIconCache`（负缓存 + 专服短路 + HUD 构造后 `≤2 张 / ≤2 ms` 后台分帧预热），内嵌旧详情页在 `bEmbedded=true` 下禁止解码未显示的总览图标；③ 大型全屏面板（如 `UColdSteelSkillTreeScreen`）关闭改 `Collapsed` 常驻复用并退订 `OnChanged`/停所有子控件与画布 Tick；自绘画布（`SColdSteelSkillTreeCanvas`）采用 `RebuildSnapshot()` 缓存视图与边界盒、`OnPaint` 做视口 AABB 裁剪并把动画重绘限频至 30 Hz；④ 严禁在 `≥95%` 不透明暗色底板（`GlassTint Alpha=248`）下叠加全屏大半径 `SBackgroundBlur`（`Radius=21` 几乎零可见收益却每帧烧满全屏后处理模糊）。
