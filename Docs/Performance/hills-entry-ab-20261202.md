# 丘陵入场 A、B 实施记录

2026-12-02 · `/Game/GameMaps/L_ForestPathVillage` · [总计划](hills-entry-loading-audit-plan-20261202.md)

## A · 一次旅行如何计时

本轮实际运行结果见下方[单机与联机基线](#ab-results)。

使用 `FPSGAMEEditor -game -HillsEntryTrace` 启用采集。每个 GameInstance 拥有自己的单调时钟和旅行 ID；队伍旅行还记录原有队伍 ID。日志前缀为 `HILLS_ENTRY_AB`，内容为逐条 JSON。没有开关时不创建采集子系统。采集不要求保存资产或更改存档格式。[采集器](../../Source/FPSGAME/WorldGeneration/HillsEntryTrace.cpp)

- **起点与离图**区分实际确认、队伍发起与接收、地图加载开始、直接进入目的地。看 `trip_begin.detail` 确定时间零点；房主和客机分别计算相对于各自起点的秒数。同一队伍的主客机用队伍 ID 关联；直接连入现有世界的客机从自己的加入过程计时。
- **资源与装配**区分提交、异步完成通知、游戏线程观察到就绪、地面构建、教堂装配、村庄显示回调及其结束。资源回调带旅行 ID，世界卸载或旅行变更后不会错记到下一次。嵌套装配的耗时不能相加。
- **移动与交互**区分输入交还、原有移动处理接受方向输入、角色随后出现同向速度与实际位移，以及当地交互的成功事件。推动、切换普通门/两类村门、打开对话或已接入的交互面板均记录实际处理结果。普通门客户端请求没有单独增加网络回执，记录其请求后实际复制的门态变化，并用房主的权威结果对应。交互尝试、控制条件就绪与成功事件分栏。
- **放行后两段帧耗**记录 0–5 秒、5–30 秒。分别汇总相邻采样的实际间隔、游戏线程、渲染线程及有数据的 GPU 时间，输出样本数、中位数、P95、最大值和超过 50 ms 的帧数。真实时间间隔以区间起点分组，跨边界的长帧保留。渲染和 GPU 计数使用引擎最近可用帧，可能滞后一帧。每秒记录流式与非流式纹理内存及纹理池；这组数描述纹理内存，不能代替整卡显存。无图形客机不产生 GPU 样本。
- **同步读取**仅在可归属的单游戏进程订阅引擎游戏线程同步包请求，记录包、所在打点区间、次数与首次/末次时刻。日志在 30 秒采样结束或离图时集中写出。包在阶段中被请求不等于磁盘实际读取相同字节，也不单凭硬引用关系判定调用者。单进程多世界 PIE 不归属此项。

## B · 保持原规则的状态拆分

地面完成时设置 `ForestGroundBuilt`。原丘陵分支在酒馆阻挡、整批建筑以及 `LoadVillageSettlement` 成功后才置真的标记，改用 `ForestStructuresAssembled` 准确表达。远端据点继续要求这两个条件及原有修复态、区域、战况与连接许可。当前批次没有把任何资产移出等待集合。[入口资源与放行](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp) · [地面与建筑装配](../../Source/FPSGAME/WorldGeneration/ForestVillage.cpp)

| 问题 | 采集中的独立证据 |
| --- | --- |
| 地形数据和实际出生地碰撞是否都已可用？ | `GroundBuilt`、按控制器的 `SpawnEntryVisible`、`SpawnCollisionHit` 和 `SpawnCellsReady` |
| 村庄建筑读到、显示、绑定、整村通行是同一时刻吗？ | `StructuresAssetsAvailable`、`StructuresAssembled`、`VillageLevelVisible`、`VillageBuildingsBound`、`VillageSurfaceReady` |
| 谁在等夜袭和网络许可？ | `RemoteRaidSessionRestored`、`RaidHostPrepared`、`RaidLocalAssetsReady`、`RaidLocalAdmission`，以及每个相关连接的 `SpawnConnectionReady` |
| 角色能否在真实落点操作？ | `LocalPawnControlled`、`LocalMovementEnabled`、`LocalWalkableOrSwimming`、`LocalInteractionReady`、`input_released` 和实际移动/交互事件 |

条件按变化记录。若一个前置条件尚未满足，原算法不会执行后续检查，此时后项为“尚未评估”；不会为了打点提前调用有副作用的据点恢复、NPC 准备或碰撞查询。完整档继续走既有的全场景与渲染准备判据。

## 资源消费位置与拆分约束

每个直接软路径记录首次引入它的组、请求时能否解析到现存对象。离线清单按包登记直接硬依赖、可遍历的多层边、同步请求观察和阶段。一个包可同时服务多个系统，首次引入者不能替代全部消费者。后续选择候选项时须连同实际消费位置判断。

本轮实录覆盖 **220 个去重的直接资源**。离线注册表展开为 **919 个包节点、2,053 条运行时硬引用边**，包含作为末端的脚本包；清单中的包均能解析。快速档共享建筑批含 170 个条目，其中教堂组引入 106 个，细分为教堂本体 29、庭院 7、神像选择 6、神像状态 1、村庄周界 63。三端同步包请求与直接资源重合的共有 1 个，即配光资源 `IES_PendantCone`；另有 17 个直接资源在引擎资产准备等待日志中出现。两个监测口径独立，均不代表这些资源各自的磁盘读取时长。[逐资源清单、完整硬引用边与运行观察](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/dependency-inventory.json)

| 直接组 | 主要消费位置 | 以后考虑移出时，最迟何时必须就绪 |
| --- | --- | --- |
| Ground | 地面网格、道路材质与村庄高度/颜色缓存 | 当前实现要求地面批完成才构建地面；局部拆分需保留高度、落点碰撞和边界 |
| Structures.Chapel | 教堂建筑与庭院、周界、神像及游戏状态恢复；另按 Chapel.Building、Courtyard、ShrineSelection、ShrineState、Perimeter 标出首次引入位置 | 门前通路、门与权威神像需要独立证明；仅装饰项可列为后续候选 |
| Structures.HouseDoors | 村庄门扇绑定、开合与通行 | 玩家可达对应门之前，含旧档和不同修复态 |
| Structures.TavernCollision | 酒馆阻挡校验与实例装配 | 当前合批必需；后续如按区域拆，只可在玩家无法进入酒馆范围时推迟 |
| Structures.VillageGround | 村庄地面与通路 | 角色可抵达相关地块前，需与原地面高度一致 |
| Structures.Lighting | 据点/村庄照明所需配光等 | 进入相应照明范围前；夜间入口和日间远景分开判断 |
| Structures.TreesAndTrunks、Structures.Rocks | 林道实例、树干及岩石阻挡、采伐相关位置 | 可达区实物和阻挡先到；不得仅依资产名认定可移出 |
| Water、VillageDressing、WallDetails、Planting | 水域表现、远灯、墙脚与种植分期 | 与地面水域判定和实物碰撞分开；完整档仍需原有完成信号 |

[资源请求与分期](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp) · [教堂](../../Source/FPSGAME/WorldGeneration/TemperateHillsChapel.cpp) · [房门](../../Source/FPSGAME/WorldGeneration/VillageHouseDoors.cpp) · [酒馆](../../Source/FPSGAME/WorldGeneration/HillsTavernInterior.cpp) · [村庄地表](../../Source/FPSGAME/WorldGeneration/TemperateVillageGround.cpp) · [照明](../../Source/FPSGAME/WorldGeneration/VillageDistantGlow.cpp)

## 数据复用

用 [日志汇总工具](../../Tools/WorldGeneration/summarize_hills_entry.py) 读取各进程日志。用 [依赖导出工具](../../Tools/WorldGeneration/export_hills_entry_dependencies.py) 在启用 `-ForceDependsGathering` 的独立 UE Python commandlet 中读取同一内容库的 Asset Registry。输入环境变量为 `FPS_HILLS_ENTRY_SUMMARY`，输出为 `FPS_HILLS_ENTRY_DEPENDENCIES`。工具只读资源注册表，不把离线依赖扫描加入游戏加载流程。


<a id="ab-results"></a>

## 单机与联机基线

**后续权限复核已通过。** 下表保留原始测试结果。51 次拒绝已定位到 Python 测试驱动的同步按键派发。改用原生 Tick 后，房主处理了客机的开门请求，客机也收到了门态变化。[运行证据与修正经过](hills-guest-door-and-quiet-restore-20261202.md)

采集使用正式林道村庄地图、单独的世界与角色档案。第二轮三个进程使用同一份开发测试模块（SHA-256 前缀 `e7c3d27b664d`），均从主场景经正式传送门进入。单机、房主用 D3D12 离屏 1440 × 810，客机通过本机 UDP 以 NullRHI 加入；进程均设置 30 FPS 上限。单机和房主按确认传送计时，客机按收到队伍准备请求计时。下表是每个进程自己的累计时间，显示精度为 0.01 秒。[三端阶段与等待](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/baseline-run05.json) · [测试环境、存档哈希与行为回执](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/baseline-evidence.json)

| 场景 | 输入放行 | 首次有效移动 | 首次成功使用教堂门 | 放行后 0–5 秒 / 5–30 秒帧间隔 P95 |
| --- | ---: | ---: | --- | --- |
| 单机，编辑器网格重建并发生缓存恢复 | 859.60 秒 | 860.73 秒 | 862.64 秒，门已打开 | 823.3 / 116.3 毫秒 |
| 监听服房主 | 146.49 秒 | 147.28 秒 | 148.46 秒，门已打开 | 153.5 / 58.7 毫秒 |
| 远端客机，本机 UDP | 143.46 秒 | 143.57 秒 | 未成功，记录到权限拒绝 | 54.6 / 51.8 毫秒 |

**单机异常区间。** 从目的地 BeginPlay 到地面构建开始约 668.88 秒，地面构建调用本身约 0.08 秒。引擎在其中一个场景帧等待 6 个树网格；白桦 B 报告的编辑器构建耗时为 636.43 秒。同期本机 Zen 缓存服务发起恢复并在约 28.31 秒后报告健康。各项时间有重叠。另一次单机运行的地图预读为 77.82 秒，地面构建完成至建筑装配开始约 52.07 秒，建筑装配调用为 2.19 秒。该次使用第一版离屏输入夹具，已保留为独立诊断样本。两轮有缓存及并行任务差异，不能用于计算提速百分比。[网格构建记录](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/solo-tree-compilation.json) · [首轮计时](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/baseline-run04.json)

**联机缺口。** 同一队伍旅行里，房主和客机都完成了实际移动。房主走近后首次按 E 成功开门；客机走到约 151 厘米处，后续又做了独立的近距复核。客机日志共记录 51 次“无权威”拒绝，房主端没有与客机对应的成功开门记录。因此该路线可区分“当地互动对象已注册”“客机已发起使用”和“权威处理成功”。进入下一批前，宜单独定位客机门操作在哪个实例、哪个网络角色上执行，并以原有校验和真实门态变化验收。当前记录不足以认定故障由加载耗时引起。[房主原始日志](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/listen.log) · [客机原始日志](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/client.log) · [客机近距复核](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/client-driver.json)

本轮只实施 A、B。正式编辑器模块构建成功；同轮三端采集使用隔离链接的同一测试模块，正式发布和隔离模块分别登记哈希。原世界及夜袭档案均通过副本测试。完整档、其他落点、异地网络和打包版未纳入这轮实测。[正式构建日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryAB-20261202-211644/publish-r2.log) · [恢复清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryAB-20261202-211644/recovery.json)
