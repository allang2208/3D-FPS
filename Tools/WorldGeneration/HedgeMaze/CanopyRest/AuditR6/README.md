# 树篱迷宫六庭院与 T8 坐卧收尾 R6

2026-12-20。范围为本段新增的 T2、T4、T5、T7、T8 和三路汇聚中庭。前五庭院的历史资产发布和敲钟、转碑、封门专项记录见[上一轮报告](../../Closeout20261220/README.md)。本轮保留 R5 已确认的姿势、镜头、树冠、石床和石凳造型。

## 本轮改动

- [坐卧组件](../../../../../Source/FPSGAME/Movement/FPSFurnitureRestComponent.cpp)中，原来只有移动座位在关闭坐卧状态时由客机立即采用服务器落点。专服初测石凳起身瞬间两端相差约 38.5 cm。现在 T8 也在恢复碰撞和移动之前采用服务器的最终落点。双面凳的提示按观看方向交换左右，服务器仍用原实例和座号判定占用。
- 旧家具销毁后原逻辑会按旧床坐标放人。73109 切至 73113 时旧位置已经在 T5。现由服务器在固定营地玩家出生点附近检查可行走地面和胶囊净空，选择空位并同步退出。仅作用于失去家具的 T8 存活玩家。正常起身仍在家具旁，马车与其他房间的座位规则未变。
- [烘焙配置](../../../../../Config/DefaultGame.ini)补入 Jason 的 CanopyRestFitR5 目录，避免只靠 JSON 软路径导致六条男角色动作可能漏包。Kaitlin 已由父目录覆盖。仅核对配置和源包，没有执行 Cook 或制作 EXE。
- [录像工具](../RestR4/motion.inl)放宽旧的 445 帧上限，容纳 R5 上床、起身及收尾的站立段。没有改动作时长，也没有重录 GIF。
- [正式编辑器构建](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/build.log)已完成。最终两轮联机使用同一份正式模块副本，观察器仅装在 F 盘隔离工程，未写入正式游戏模块。

## 联机实测

[主机](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/listenD/listen.txt) · [晚加入客机](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/listenD/client.txt) · [专服](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/dedicatedD/dedicated.txt) · [专服客机](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/dedicatedD/client.txt) · [完整对照](F:/FPSGAMEData/ArtReviews/HedgeMaze/CanopyAuditR6/audit.json)

| 本机回环，无界面 | 坐稳后 SAN/s | 躺稳后 SAN/s | 换种子后主客机落点 cm |
|---|---:|---:|---|
| 双人主机 | 0.5000，4.322 秒 | 5.0000，4.332 秒 | −840，−40，112.947 |
| 专服和一名客机 | 0.5000，4.370 秒 | 5.0000，4.136 秒 | −840，−40，112.947 |

- 观察器在测试档案中将起始 SAN 置为 32，关闭该玩家受伤，定位后通过真实 E 输入进入、退出。按服务器结算边界计时，核对拥有者数值。主机晚加入客机看到已入睡状态，额外直接发送一次占床 RPC，服务器日志确认已占用并拒绝。两个玩家随后同时坐在同一张长凳的两个槽位，间距 107.16 cm。两种模式起身的客机和服务器坐标均为 17164.928，−2835.054，98.000。换图后输入锁解除。
- 73109、73113 的房间和通道布局一致。双人主机两次分别比对 207、210 个本轮套件的位姿，专服只比较有碰撞的 23、26 个。专服跳过树冠、饰边和两片丝带。事件节点与门由服务器生成并复制，双方本地生成清单里的门、事件和密道运行字段有预期差异，不能将整个 JSON 当成字节一致。没有对每个随机事件逐一做交互测试。
- [500 个种子](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/perfC/seeds.json)从 72900 到 73399，全部求解通过，零重叠、零门洞违规、零事件核心违规。73109 的[门闸检查](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/perfC/gates.json)没有未封闭遭遇房。此项为生成器检查，未逐个进入 500 张图。
- 早期 listenA、dedicatedB 的固定视点瞄到地砖，修正探针为实际相机视点后进入成功。dedicatedC 保存修复前的坐标对照。最终 listenD、dedicatedD 才是修复后结果。
- 巡游守望者复查了提灯挂点存在性判断、迟加入时的一次性装配、专服跳过表现及销毁清理。未发现本轮日志再报该挂点异常。没有重新做逐帧视觉验收。T2 主拱和翡翠泪滴、T5 转碑玩法入口按此前决定暂缓，耳语音效留给用户。

## 资产与性能

[正式包读回](F:/FPSGAMEData/ArtReviews/HedgeMaze/CanopyAuditR6/assets.json) · [逐网格表](F:/FPSGAMEData/ArtReviews/HedgeMaze/CanopyAuditR6/meshes.csv) · [计时表](F:/FPSGAMEData/ArtReviews/HedgeMaze/CanopyAuditR6/timings.csv) · [逐帧记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/perfC/frames.csv) · [运行环境](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/perfC/system.csv)

- 后台 UE 读回 93 个静态网格，按目录表及原生引用筛出本段 72 个在用网格和可选变体。27 个 Nanite，26 个四档 LOD，8 个三档 LOD，11 个单档。单档为水面、石榻浮雕饰边、丝带、互斥的西侧饰件、气息和花瓣。其他非 Nanite 包括风动植物、钟与钟摆和浮雕顶面。钟架、钟身和钟摆仍保留复杂碰撞用于精确查询，密集武器命中场景未压测。
- 逐档材质槽索引有效。实际驻留的 65 个网格另查渲染缓冲三角数、UV 数和分段数。其余七个变体本轮未驻留，只做源包读回。自动简化的部分 LOD 在源码接口里报告零个 UV，驻留项的渲染缓冲有 UV。44 张贴图都允许流送和 mip，其中 31 张 4K。Jason、Kaitlin 各六条 60 Hz 动作的骨架、动画时长及眼部轨道引用均匹配。
- 石榻与石凳分别为 166037、22416 个 Nanite 三角形，回退 66413、9414，分别有 17 和 3 个凸包。树冠为双面遮罩风动材质，四档 55470、19976、8556、2732，44 米停用顶点风动。石榻饰边 1020 面，与树冠均无碰撞。
- RTX 3080 Ti，D3D12，1920×1080，100% 渲染比例，固定日照时间，离屏预热后每组 180 帧。T8 按正序、倒序各采一遍。场景与 T8 美术版本未变，采样在坐卧逻辑修复编译前完成，角色隐藏且未处于坐卧交互。石榻视角平均 65.15 FPS、帧耗时中位数 12.93 ms、P95 为 17.23 ms，最慢一帧 242.36 ms。石凳平均 83.05 FPS。T7 和汇聚分别为 77.48 和 88.54 FPS，T7 也有 136.40 ms 的单帧长尾。
- 同机位暂时隐藏树冠、隐藏四种 T8 网格后的帧耗时中位数分别为 11.81、11.16 ms，GPU 中位数依次约 9.99、10.12 ms，完整场景约 9.95 ms。存在其他 UE 进程及系统内存压力，不能将帧差或卡顿直接归到树冠、某个着色器或单个渲染通道。暂不再减面或改阴影。低配机、独占 GPU 的长时间测试、弱网丢包和大规模并发未覆盖。
- 隔离工程启动日志仍有 GameFeatureData 规则、UDS 编辑器工具和 Python 编辑器接口报错。专服角色初始化还见到 AKM 第一人称组件无网格时查询枪口的警告。没有证据表明这些由 T8 引入，未改动对应插件和武器。

## 保存与恢复

正式工程 D:/FPS3D/FPSGAME，Content 挂载到 F:/FPSGAMEData/Content。原资产继续使用 [GameR2](../GameR2/)、[BenchR3](../BenchR3/)、[RestR4](../RestR4/) 和 [RestR5](../RestR5/) 的制作源与恢复记录。本次没有重导入、改写原模型或改动数值设计。

[批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyAuditR6/) 的 Before 按工程相对路径保存 R6 修改前版本。依据 audit.json 的哈希和实际差分，仅反向恢复本次改动，再编译 FPSGAMEEditor。不要覆盖其他任务的后续改动。观察器使用本目录 host.py、observer.inl 和上轮 Closeout20261220 中的宿主模板与 exercise.ps1。环境变量 T8_CODES、T8_AUDIT 和 T8_OUTPUT 分别指向本工具目录、F 盘批次、F 盘审查目录。assets.py 在正式工程后台只读运行，report.py 从批次汇总。

[重复缓存清单](F:/FPSGAMEData/ArtReviews/HedgeMaze/CanopyAuditR6/duplicates.json)包含本批 11 个隔离档案的 33 个文件，共 3268950597 字节，与保留源 SHA-256 一致。自动审批拒绝了清退，全部保留在原位。移除 0 字节，另行归档 0 字节，未触碰共享缓存、历史制作源及用户存档。
