# 树篱迷宫五庭院收尾 R1 · 2026-12-20

覆盖本轮新增的 T2、T4、T5、T7 与三路汇聚中庭。T8、T2 主拱与翡翠泪滴、T5 玩家谜题入口仍按美术与玩法决定暂缓。T5 只有呼吸视觉与转动摩擦声。原有三条试制耳语不再批量导入，没有接入播放，旧包保留。

## 正式资产与恢复

- 正式工程位于 D:/FPS3D/FPSGAME。通过 Content 访问 F:/FPSGAMEData/Content 的 Dungeons/HedgeMaze 与 ColdSteelData/hedgemaze_catalog.json。资源路径沿用 /Game/Dungeons/HedgeMaze。
- [T7 分体底座制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CourtCloseoutR1) 包含 SplitPlinth.blend、SM_HC_RavenBedding.fbx、SM_HC_RavenPaving.fbx。前代 BrokenWingCourtR2 的 SM_BW_Plinth 完整保留，旧目录表仍可用。新的两个包在 CourtCloseoutR1，沿用 R2 的石材和浮雕材质。仅承重石座保留凸包，盖面无第二层碰撞。
- [批次现场](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout) 下 Before 保存修改前文件，[发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/published.json) 记录 37 个包的前后 SHA-256 与字节数。局部恢复应核对当前哈希，再按相对路径取回相应原件。恢复 T7 时配套还原目录表的两个键与生成器的摆放分支。不要覆盖并行编辑，也不要将测试宿主或私有 DLL 拷入工程。
- 重新制作时用空白批次执行 stage.py，隔离工程 AssetHost 使用 UE 5.8 Python commandlet。COURT_REPORT 指向批次，COURT_PASS 为 before 或 after，COURT_CAP 指向上述分体源。执行 read_assets.py、optimize.py，再另开进程执行 read_assets.py 读回，按收据发布选中的包。policy.py 是后续导入共用策略。旧 R2 母版更新后需用 split_cap.py 重新拆分并导入。
- [模型逐项读回](F:/FPSGAMEData/ArtReviews/HedgeMaze/Closeout20261220/Meshes.csv) · [贴图](F:/FPSGAMEData/ArtReviews/HedgeMaze/Closeout20261220/tex.csv) · [材质](F:/FPSGAMEData/ArtReviews/HedgeMaze/Closeout20261220/mat.csv) · [机器可读汇总](F:/FPSGAMEData/ArtReviews/HedgeMaze/Closeout20261220/summary.json)

## 静态网格

共读回 89 个网格，其中 68 个是当前生成器、动态 Actor 和可选变体用到的资产，21 个为母版或历史资产。下表统计独立资产，不能当作同屏实例数。

| 范围 | 当前 | Nanite | 四级 LOD | 三级 LOD | 单级 |
| --- | ---: | ---: | ---: | ---: | ---: |
| T2 回廊 | 21 | 14 | 6 | 0 | 1 |
| T4 荆棘钟 | 4 | 2 | 0 | 2 | 0 |
| T5 蒙纱界碑 | 27 | 2 | 19 | 4 | 2 |
| T7 断翼 | 5 | 4 | 0 | 1 | 0 |
| 汇聚中庭 | 11 | 3 | 0 | 1 | 7 |
| 合计 | 68 | 25 | 25 | 8 | 10 |

- 25 个 Nanite 包均读到非零三角面数据、显式切线和可用材质。钟架为复杂碰撞保留 128,951 面的完整回退，低端非 Nanite 路径仍有成本。T7 石座 150,452 面走 Nanite，浮雕盖面独立采用 64,736 / 40,137 / 23,304 面的三级 LOD。
- 动态钟与钟舌保留原碰撞并增加 LOD。密集花叶保留分级，近景仍有遮罩和重叠绘制压力。单级例外为水面、呼吸雾、花瓣、两片依赖 UV2 驱动的黑纱与五选一的铜线。黑纱为本地表现，服务端无需逐顶点复制。
- 39 张贴图中有 28 张 4K，均未强制常驻。贴图与 Nanite 压缩尺寸不能用来推算实际显存。旧母版和试音仍可能随整目录烘焙，本轮未删除历史资源。

## 运行记录

使用原工程 FPSGAMEEditor 模块与独立观察模块。exercise.ps1 按角色隔离存档和日志，网络使用回环地址。listen 房主使用项目 Audit 档，客机使用新档。所有联机轮次关闭声音输出。测试调用服务器 TurnQuarter，钟分别测试无组件命中重建与有组件点伤害。没有覆盖玩家实际持枪输入、音频听感、公网弱网或打包版。

- [布局批次](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CourtCloseout/perfA/seeds.json) 覆盖 72900 至 73399，共 500 个种子全部通过。房间 27 至 36 个，最小间距 3 格，重叠、门洞违规、事件核心违规均为 0。[73112 闸门记录](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CourtCloseout/perfA/gates.json) 中未封闭遭遇房为 0。
- listenA 使用新建房主档，按项目规则被新手教程挡住。listenB 复现反转中间帧为 0 与碰撞组件寻址告警。后续以修复后批次为准。
- [listenC 房主](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/listenC/listen.txt) 与 [客机](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/listenC/client.txt) 使用修复后的隔离构建。T5 晚加入见 4 根界碑，目标为 90°，反转记录 43 个中间帧，最终约 0°。T4 客机观测到 14.324° 摆幅和 T7 解锁。主客机 73112、73113 的房间与通道清单相同，分别对齐 213 和 208 个场景实例的网格名、碰撞标记、位置与旋转，每次含 23 个碰撞实例。此统计仅含生成器持有的五庭院场景组件，独立复制的钟与界碑另测。
- 旋转直接使用服务端绝对时钟时，新客机首轮校时可能冻结或跳帧。现在用服务端给定的起始相位、客机本地时间推进、权威静止朝向收尾。生成器的共用碰撞池按稳定名称注册，主客机 HISM 不受支持告警由 187 条降为 0。未给每个装饰实例增加复制。
- 仍有风险。listenC 首次进图时出现 19.70 秒收包间隔，伴随地图资源编译。此为开发环境一次加载期告警，不能等同于线上延迟。地图还记录了 UltraDynamicSky 的 UDS_OpenEditorUtility 编辑器工具蓝图在游戏模式编译报错，以及 WanderingWatcherMesh 尚无骨骼时查询 lantern_grip_r 的警告，两处均在本轮庭院资产之外。

## 性能记录

RTX 3080 Ti，UE 5.8 WindowsEditor 后台 -game、D3D12、1920×1080、屏幕比例 100%、种子 73112，眼高 164 cm，视场角 80°。每机位预热后记录 180 帧。FPS 按样本总用时计算。P95 为第 95 百分位耗时，单位为毫秒。整帧数据包含场景、角色和系统开销。共享工作站存在其它渲染与资源编译，不能把帧耗时全部归因于庭院，亦无改前对照来推算性能提升百分比。

[首次到达各房间的原始采样](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CourtCloseout/perfA/frames.csv)

| 机位 | 平均 FPS | 帧中位数 | 帧 P95 | GPU 中位数 | GPU P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| T2 | 50.7 | 12.91 | 51.96 | 11.22 | 22.14 |
| T4 | 55.4 | 11.82 | 58.56 | 10.08 | 45.18 |
| T5 | 55.8 | 16.98 | 26.85 | 15.9 | 19.32 |
| T7 | 35.4 | 30.21 | 62.92 | 27.1 | 37.87 |
| HM_HubConv | 30.2 | 30.92 | 36.38 | 25.59 | 29.62 |
- [dedicatedB 服务端](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/dedicatedB/dedicated.txt) 与 [客机](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/dedicatedB/client.txt) 的 73112、73113 房间与通道清单及 23 个实体碰撞实例均一致。服务端不生成黑纱，客机生成两片驱动网格。反转 51 个中间帧，钟摆幅 14.271°，门锁和换种子正常。网络错误与 HISM 寻址告警均为零。dedicatedA 因内存压力在入客前中止，仅保留中断记录。
- [专服日志](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/dedicatedB/dedicated.log) 的 1,020 条提灯挂点告警来自原有 DungeonRandomEventNode.cpp 约 1505 行。建议灯初始挂在无插槽的父节点，只在约 3748 行实际加载骨骼后再绑定 lantern_grip_r。该通用事件不在五个庭院的改动范围，保留现状。

第二轮 perfB 完成五处预热后，整机 GPU 在一段时间内持续约 96% 至 97%，首个机位约 82 秒仍未采满。为避免进一步挤占并行作业主动中止，未纳入平均值。详见[系统记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/perfB/system.csv) 和[采样状态](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/perfB/perf.txt)。尚无依据确认稳定 60 FPS。优先在独占显卡时重测 T7、汇聚中庭和首次进图。当前数据无法将开销归因到具体渲染通道。

## 交付版本

资产已发布，源码已保存。首轮 [FPSGAMEEditor 构建](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/final-build.log) 成功。随后新增的界碑客机时钟修正和碰撞池寻址修正以[隔离链接版本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtCloseout/Native/built.json)完成联机复测。正式工程的编辑器在用，未覆盖其 DLL，也没有开启 Live Coding 或重启。编辑器释放后按日常目标重编 FPSGAMEEditor 即可纳入最后两项修正。没有制作独立 EXE 或执行打包。
