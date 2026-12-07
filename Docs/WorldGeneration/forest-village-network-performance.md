# R37　林道村庄的联机与帧耗复查

复查对象为 `/Game/GameMaps/L_ForestPathVillage`。地图沿用 R31 的丘陵与道路双主题、R35 露岩和 R36 坡脚碎石。这次修改了运行时代码、联机兼容标识、导航几何和后台检查入口。编辑器目标 `FPSGAMEEditor Win64 Development` 已编译。[构建日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/release.txt)

## 地形和生态

- 原片章节、独立样板、道路真实残差、B full 路面、村内黄土、草被替换、落叶边缘以及水坑选址均有独立制作记录和恢复版本。检查时在正式 Content 复查了 R27 退役的宽叶网格与专用材质，两包均已移除。R20 素材清单记录 35 个花岗岩扫描、山毛榉与黑杨各四个可采伐变体；装饰鹅耳枥和榛灌木有各自的 PCG 生成路径。[历次制作记录](../Production/HillsForestPathStudy.md) · [两主题与组件](hills-landscape-themes.md)
- 正式图运行读回 12 处水坑、12 个局部雾组件、326 个细碎石、146 个较大断片。M 键打开了带村庄和道路的地形图。[运行读回](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestAudit-R37/Profile/review.json) · [M 键实际画面](F:/FPSGAMEData/trash/ForestLandscapeCloseout-20261126/Reviews/ForestAudit-R37/Profile/world-map.png)
- 旧档 A、B 两槽的副本均为 18 级、302077 灵魂、174 条物品记录。用控制台从丘陵切到主场景，再带 `HillsContinue` 返回，三个阶段读回的档案数值一致。丘陵两次启动记录的种子和世界 ID 相同。这一项覆盖换图和恢复逻辑，未操作场景里的传送门交互。[档案原值](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestAudit-R37/Profile/profile-readback.json) · [往返读回](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestAudit-R37/Profile/Travel/travel.json) · [世界 ID 日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/profile/travel.log)
- R34 有落叶边缘同机位对照，R35 有路堑、主山对照及高度采样。R37 没有逐角度复拍所有季候、远坡、独立样板的布光或所有村庄任务，数量读回不能代替这些项目的观感验收。[落叶边缘](../Production/HillsForestPathStudy.md#road-leaf-edges-r34) · [陡坡露岩](../Production/HillsForestPathStudy.md#cliff-exposure-r35)

## 联机修复

- 将正式森林地图、林道副本、采石场、生态和地形数据等加入联机内容签名，同名地图使用不同生成数据时可在入场前拒绝连接。[签名输入](../../Source/FPSGAME/FPSGAME.Build.cs)
- 监听服按本地观察者生成树冠，为远端玩家单独分配权威树干碰撞。客机离房主约 315.6 米时，服务端可以命中客机旁的树干，客机砍伐通过既有库存操作入口，移除、幼树和成熟状态同步。[树木表现与碰撞](../../Source/FPSGAME/Production/ProductionTreeGrowthPresentation.cpp) · [采伐权威](../../Source/FPSGAME/Multiplayer/ColdSteelHarvestAuthority.cpp)
- 正式林图独立复制树龄时钟，批量资源快照比较排除纯时钟变化和种植快照序号变化。实际传输仍保留种植序号以维持接收顺序。重连续接同一档案与世界，按服务器的模拟生长时间观察幼苗及成熟状态。[世界状态传输](../../Source/FPSGAME/Multiplayer/ColdSteelWorldNetwork.cpp) · [地形与时钟](../../Source/FPSGAME/WorldGeneration/TemperateHillsWorld.cpp)
- 发布构建 F 轮共 22 项通过，包含版本错配、三个区域地面与布置摘要、双端碰撞、采石场传送、移动、时间与雨、远端树干、客机砍树、重连及加速再生。主客机正常退出，源世界存档哈希保持一致。同机独立进程走 UDP，注入 60 ms 包延迟与 2% 丢包。范围为监听服和一名客机，真实外网、多客机同屏、打包版与专服承载尚未测量。[F 轮逐项结果](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/net/F/Evidence/result.json) · [构建哈希和退出回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/net/F/summary.json) · [隔离测试入口](../../Tools/WorldGeneration/Run-HillsSceneryNetwork.ps1)
- 主机日志里，调整快照比较前的 D 轮记录 60 次入队、5 次跳过，修正后的 F 轮记录 8 次入队、58 次跳过。该数字用于观察重复发送，未测量整场网络带宽。E 轮受 Windows 提交内存耗尽中断；F 轮限制后台无渲染测试进程的 CPU 与纹理派生并发后完成。[D 轮日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/net/D/host.log) · [F 轮日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/net/F/host.log)
- 22 项回执对应快照 DLL 的 SHA-256 前缀 `F456927F`。正式目录随后于 19:53 写入另一构建，散列前缀 `F281E9FA`；交付时复查了本批登记的源码，内容与归档一致。后一二进制未重跑联机套件。[版本与源码清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/published.json)

## 导航

教堂地基用原结构尺寸导出 37 个简化导航盒，神像按石座占地加入导航障碍，保留玩家实际物理碰撞。两处高模导航导出警告在修复后的采样中消失。七种导航体均通过绕神像八条路线。五种通过入口台阶取样，M10Mawcrawler 和 SpiralPillarM14 未通过；这两种配置半径为 225 和 125 厘米。此次没有改变门洞和大型怪物通行设计。[导航代理](../Publication/HillsForestLandscape20261126/Implementation/Source/FPSGAME/WorldGeneration/ChapelNavigationGeometry.cpp) · [现场寻路数据](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestAudit-R37/Profile/review.json)

## 性能测量

RTX 3080 Ti 12 GB，DX12，1600 × 900 输出，视距、效果及阴影档位 3，启用光追，无垂直同步或帧率上限。独立有图形运行采用晴天 10:45，每个固定机位预热 12 秒并记录 240 帧。列出的帧耗为总帧时间中位数及 P95，单位为毫秒。

- 村内 **15.44 / 16.54**，GPU 中位 14.12，阴影深度中位 2.16。
- 路堑 **15.21 / 16.36**，GPU 中位 13.98，阴影深度中位 4.60。
- 林坡 **17.23 / 18.48**，GPU 中位 15.96，阴影深度中位 4.67。该机位中位帧耗仍超出 60 FPS 对应的 16.67 ms。

三处显存中位用量约 9120–9449 MiB，本地预算约 10983 MiB。截图中的编辑器显存报警仍需按对应 PIE 负载复现。缩短树灌风动距离的试验没有稳定收益，已撤回。以上数据仅对应这三个机位，不含联机渲染负载，也没有测量低显存硬件。后续若继续降低林坡耗时，先同机位比较阴影深度、草叶覆盖与树冠遮挡各自的耗时。[测量设置](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestAudit-R37/Release/settings.json) · [逐项统计](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/Release-stats.json) · [原始 CSV](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestAudit-R37/perf/User/Saved/Profiling/CSV)

<a id="forest-delivery-r47"></a>

## R47 正式林图复核

- 两个主题的 13 张生态子图及其制作入口可用。R43 灌木 17 包、R45 路面 9 包和 R46 材质与回退网格 13 包与发布回执逐包一致。R41 退役的十个带土木料模型均已移除。R42 面包房阁楼灯在当前运行关卡中仍关闭投影。[主题与退役清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestDeliveryAudit-R47/theme-audit.json) · [正式包核对](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestDeliveryAudit-R47/assets.json)
- R47 把此前遗漏的村外路面函数及 GateRoad 目录加入构建期联机内容签名。正式林图的植被资源请求结束后，可用的村内植被继续分批布置；可选空槽不再阻断整片生成。碰撞复查要求实际射线命中，Landscape 高度查询结果单独不能通过。联机用例将原档哈希一致纳入总通过条件。[制作与恢复回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestDeliveryAudit-R47/published.json)
- 三轮均为本机独立监听服与一名客机，60 ms 模拟包延迟、2% 丢包。每轮 22 项通过，包含刻意错配版本被拒、三个区域的地面和布置摘要、采石场、时钟和雨、远端树干碰撞、砍伐、强制断线、同档重连及再生。三轮原世界存档哈希一致。控制台路面 A/B 属于本地外观预览。丘陵在专用服务器的 BeginPlay 中明确拒绝初始化；多人并发压力和公网仍未覆盖。[首轮实测](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestDeliveryAudit-R47/net/A/summary.json) · [后续模块逐项结果](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestDeliveryAudit-R47/net/Final/Evidence/result.json)
- DX12、1600 × 900 输出、晴天、视距和阴影档位 3，三个固定机位每个条件记录 240 帧。正式阴影设置的两轮中位帧耗均值为村内 17.62、路堑 18.68、林坡 20.08 ms。对 22,386 株榛灌木临时改变阴影缓存失效策略，路堑和林坡阴影阶段分别减少约 0.26、0.23 ms，村内无稳定收益；正式图保留原动态阴影。初次快速加载的进程累计记录到 100 次 PSO 创建卡顿。已校正预载纹理清单与预算估算，按当前材质质量和实际请求的非可选 mip 计量。完整预载仍未放行。在本机该次实测中，高清纹理需要 5,904 MiB，预算为 3,894 MiB。地图就绪、可通过脚本移动相机，并不等于加载界面已释放玩家输入。上述采样独立于玩家此前的编辑器 F6。[机位数据、帧耗与显存余量](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestDeliveryAudit-R47/performance.json) · [完整预载运行记录](F:/FPSGAMEData/ArtReviews/HillsForestPath/ForestDeliveryAudit-R47/CompleteReadyFinal/routing.json)

<a id="forest-progressive-entry"></a>

## 正式丘陵快速入场 · 2026-12-01

**目标是缩短从确认传送到能够移动、开门的时间。** 改动用于 `/Game/GameMaps/L_ForestPathVillage`。沿用现有快速、完整两种选择。快速策略由 `fps.Hills.ProgressiveEntry` 控制，默认值为 1，在目的地初始化时读取。在进入前设置为 0 可对照原先的整批加载顺序。村门遍历修正对两档均生效。

### 等待依据与实施顺序

1. **先保住门与存档。** 继续使用原单机和队伍换图入口、世界 ID、生成种子、修复状态及掉落保存流程。村门绑定从关卡原建筑快照取门洞；向关卡生成双开门时，原建筑的遍历顺序稳定。
2. **在同一段等待里读建筑与地面。** 有已制作的村庄基准高度时，快速档按目标位置提前请求建筑子关卡，先隐藏，待原地面装配完成后显示并绑定。旧地形数据缺少基准高度时沿用地面完成后的请求。地面、树干与岩石、教堂、门、酒馆阻挡，以及附近灯具会用到的三个 IES 配光文件留在首批。快速档把地面和建筑阻挡拆为同时发起的两个请求，地面到达即可建碰撞，随后才等门与阻挡接入。单机优先读取地面，联机沿用原有调度优先级。水域高度和判定仍从原地形数据读取。
3. **实际角色与实际落点放行。** 村内建筑与修复态绑定完成后，房主或单机在出生位置沿玩家碰撞通道确认地面，再生成角色。各端等待本地控制器接管角色、输入对象与移动组件可用、脚下可行走或处于游泳状态。普通教堂入口确认本地教堂门已注册；村门入口按修复态核对东门，两类城门均等待本地实例，未修复的缺口直接通行；伐木场和女巫小屋查对应据点，采石场和洞口返程还等所在采石子关卡显示。尚无角色时，采石场可按预定出生点开始流送。持续无法准备时显示失败并保留返回入口。
4. **在玩家控制阶段补环境。** 出生点附近的据点灯先校准，其他据点按玩家位置每帧选最近一处。水面、水花与谷雾、远景灯、无碰撞墙脚装饰、村庄草花按批请求并在完成后交给原消费者；村庄种植等待自己的资源，林地与草原近草继续使用现有视点分格。外围植被组件的风动距离、阴影与光追可见性设置按约 0.6 ms 每帧软预算分摊。单个引擎操作仍可能超过预算。原林道中关系到树石位置和阻挡的实例处理仍在地面阶段完成。世界销毁时由原流送状态取消并释放句柄。完整档仍等待居民、渲染管线、材质和纹理；在启动菜单中由快速改选完整时，先补环境，再收集可见组件。
5. **保留地面和玩法边界。** 教堂、店铺和门洞共享村庄子关卡。当前保留其可见和绑定条件，不提前越过尚未装配的建筑碰撞。主图与常驻林道副本内的硬引用仍随地图读取。这一版不需要迁移地图、减少植被密度或改动光照画质。若此后同条件日志仍显示建筑子关卡主导等待，再单独评估拆出出生区壳体与装饰包。

### 时间口径与用户复测

12 月 1 日改前本机三次快速档 PIE，从 `ScenePortal: Travel` 到 `overlay_removed` 分别为 46.95、35.24、62.41 秒，`LoadMap` 分别为 5.61、5.93、5.97 秒。三次首次恢复输入时 Pawn 均为空。最慢样本包含 Zen 恢复 12.14 秒；三次村门数组断言的处理分别用了 2.45、2.51、2.71 秒。这组日志没有记录用户首次成功移动或交互。源码与历史样本见本页前文和项目 `Saved/Logs`。

新日志的 `FOREST_ENTRY portal_confirm` 标记单机丘陵确认传送，`core_request`、`ground_ready`、`buildings_ready`、`playable` 标记目的地的阶段。后三个标记中的 elapsed 从丘陵 BeginPlay 起算，端到端耗时应对齐同一进程、世界和同次传送的日志时间戳。playable 是程序放行，实际移动和成功交互由玩家确认。

建议同机、同档、同落点比较开关两侧，分别记录冷启动、复进、房主和客机。首轮目标是确认传送到首次有效移动的中位时间缩短 30%，同时对照开门或其他首次交互及入场后 30 秒的 P95 帧耗和超过 100 ms 的帧数。此项是目标，尚无改后实机数据。

[入场资源与玩家就绪](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp) · [地形装配与建筑流送](../../Source/FPSGAME/WorldGeneration/ForestVillage.cpp) · [村门绑定](../../Source/FPSGAME/WorldGeneration/VillageHouseDoors.cpp) · [本批按文件保留的改前源码与材料](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestQuickEntry-20261201-202745/Before)

12 个修改过的 C++ 编译单元已在正式工程以 `FPSGAMEEditor Win64 Development` 单独编译成功。[编译记录](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestQuickEntry-20261201-202745/entry-compiled.log) · [本批源码改动与逐文件恢复清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestQuickEntry-20261201-202745/recovery.json)

正式 `FPSGAMEEditor Win64 Development` 已构建成功并写入 [UnrealEditor-FPSGAME.dll](../../Binaries/Win64/UnrealEditor-FPSGAME.dll)。盾牌旧引用由并行工作修复，本批修改范围为丘陵及其加载界面。未运行 PIE 或游戏，实际加载耗时待用户测量。[整目标构建日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestQuickEntry-20261201-202745/FPSGAMEEditor.log) · [模块版本与 SHA-256](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestQuickEntry-20261201-202745/build-receipt.json)

<a id="forest-entry-tree-index"></a>

## 林道树石替换表、北门找树与远端据点入场 · 2026-12-01

**本轮依据。** 22:54 的单机快速档记录使用 `L_ForestPathVillage?HillsContinue`，从确认传送到 `playable` 为 71.14 秒。地面就绪到村庄建筑可见并绑定为 35.47 秒。这是普通教堂入口的改前样本，包含关卡与实例装配、资源等待和编辑器环境开销。后续可分别对照 `ground_ready`、`structures_ready`、`buildings_ready` 和 `playable`。

- **树石替换。** 从正式林道副本读取 7 组组件、8,654 个源实例，按丘陵主题的 2,049 个采伐点和 21 个岩石点烘焙。生成 588 个替换索引，含树 567、岩石 21。运行时先核对树和岩石各自的规则指纹，再核对组件网格、实例数、世界变换和有序实例矩阵缓冲的整块指纹。匹配时沿用原降序批量替换调用。旧地图、同数量重排、位置改动或主题规则变更可按组件回到原算法。`FOREST_ENTRY replacement_index` 记录命中、回退和林道实例处理耗时；进图前设置 `fps.Hills.BakedReplacements 0` 可对照旧扫描。
- **制作与恢复。** 制作入口为 [烘焙脚本](../../Tools/WorldGeneration/ForestVillage/bake_entry_replacements.py)，目标为 [运行时使用的替换表](../../Source/FPSGAME/WorldGeneration/ForestEntryReplacements.inl)。丘陵主题的标准构建在地图保存后从同一批已加载组件重新生成表；只有美术资产的隔离宿主将表写到自己的 `Saved/ForestEntryBake`。单独更改林道副本后，也可使用 Unreal Python commandlet 运行脚本，将 `FPS_FOREST_ENTRY_TABLE_OUT` 指向批次工作文件，再将生成表随对应版本编译发布。默认使用 `SourceAssets/HillsForestPathThemes/HillsLandscape`；外置源可设 `FPS_FOREST_THEMES_SOURCE`。本轮只读原地图，未重存地图资产。[本轮制作日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryTreeIndex-20261201-230610/matrix-bake.log)
- **北门找树。** 伐木场保留北门外 2.6–24 米、坡高、围栏、树干半径和最近四株的轮选规则。已完整构建且覆盖全部实例的 HISM 使用引擎空间树；普通组件、偏移轴心和未完成聚类的组件按缓冲版本缓存北门候选。工人到达和挥斧前，从实时组件重新确认树仍可见、尺寸有效、原树位 90 厘米内有立木，且工人距目标不超过 175 厘米。实例删除或交换、地块切换和重新生长时会失效或局部重查。[选树与现场确认](../../Source/FPSGAME/WorldGeneration/LumberMillGateTrees.cpp)
- **远端放行。** 只在快速档的已修复伐木场、采石场、矿洞返程或已占领女巫小屋启用。保留地面、必要建筑资源、真实碰撞、角色接管和本地交互条件。启用夜袭的世界先从存档恢复时钟，确认白天、无待恢复的敌人、传送门或波次，正常恢复可保存的夜袭会话，再由房主发布提前入场许可。客机继续走本机资源与按连接准入。小屋还需研究员在工作时段并在当地实际出现。未满足条件的落点继续等整村建筑。
- **提前进入后的活动范围。** `remote_playable` 表示玩家先在据点放行。村庄准备期间，先在落点周围 40 米内移动和互动；试图越界时使用最近可行走位置。村庄绑定完成后解除。房主对远端玩家还使用引擎的按连接子关卡可见性确认；村庄加载失败会关闭提前许可并提示返回。原有世界 `bReady` 和 `bSurfaceReady` 的正式完成时机保留。普通教堂、村门、敌对据点与完整档沿用原放行条件。进图前设 `fps.Hills.ProgressiveEntry 0` 可关闭渐进入场。

[入口装配](../../Source/FPSGAME/WorldGeneration/ForestVillage.cpp) · [据点、角色与交互条件](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp) · [本批逐文件恢复清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryTreeIndex-20261201-230610/recovery.json)

正式 `FPSGAMEEditor Win64 Development` 已编译、链接并落盘。本轮没有运行游戏或新增入场计时，实际放行秒数、边界手感及主客机表现由用户实测。[正式模块与替换表版本](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryTreeIndex-20261201-230610/published.json) · [完整构建日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryTreeIndex-20261201-230610/publish.log)
