# 城防和采集排查 · DefenseHarvestCloseout_20261220

[正式工程网格清单](F:/FPSGAMEData/ArtReviews/DefenseHarvestCloseout_20261220/index.html) · [CSV](F:/FPSGAMEData/ArtReviews/DefenseHarvestCloseout_20261220/meshes.csv) · [本批记录](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/) · [编辑器构建](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Editor-143854.log)

## 模型

按游戏包路径去重，从正式 Content 提取 132 个网格及依赖。包括前次导入和已有的复用、预览及破碎件，范围见 [stage.py](stage.py)。隔离命令行执行 [read_meshes.py](read_meshes.py)，[原始回读](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/meshes.json) 为本次修改前数据。

- [granite_nanite.py](granite_nanite.py) 只在批次目录 Host 运行。环境变量 FPS_CLOSEOUT 指向批次根，FPS_REPORT 取 author 时制作，取 readback 时在新进程中读取已保存的结果。后续重导使用[正式花岗岩配方](../RiverHarvest/import_granite.py)。[发布回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/published.json) 记录旧文件、替换后的散列和备份。限四个 SM_LS_Rock_0{0..3}A_Stone 包。回退须先比对当前散列，保留后续版本。
- [report.py](report.py) 按批次根、输出目录、工程根三个参数运行，生成清单前逐项核对正式文件。新版本 69 个 Nanite、32 个常规多级 LOD、31 个单级常规网格。11 个可采集岩石包均为 Nanite。4 个高精度花岗岩保留原材质槽、1.25 倍几何和既有 3、4、4、3 个凸包，底部最低点为 −45 cm。水岸小型装饰物仍受 100 cm 水平跨度门槛限制。
- 探照灯灯头和建造预览带透明罩，使用四级 LOD。投石机和探照灯的建造预览从 LOD1 开始，近处上限从 151,605 和 258,587 三角面降至 68,222 和 74,991。实物与交互碰撞不使用预览的 LOD 限制。机枪塔、投石机等活动机构按现有分件处理。动态地基由地形生成，不属于静态模型清单。实机 GPU 耗时与帧率未采样。

## 权威结算与表现

- [主机再生](../../../Source/FPSGAME/Multiplayer/ColdSteelHarvestAuthority.cpp) 在时间和全员距离均满足时清理共享采尽记录。客户端按服务器快照恢复已采尽的地表实例，旧点可从候选编号恢复 XY。保留残余生命，单机沿用本地时钟。迟加入收到多处移除时按组件归并，倒序移除实例。普通碰撞不可查询的水岸大石头分入可查询批次。
- [探照灯](../../../Source/FPSGAME/WorldGeneration/VillageSearchlight.cpp) 的群体计数与标记均允许穿过同束中的其他怪物，仍检测墙和地形。多灯取最大增伤。灯头、转架和机枪塔的活动模型关闭不必要的光追可见性及距离场照明。
- [机枪塔](../../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp) 空闲时按扫描周期更新，移动、跟踪、换弹、回弹和待播机械音期间保持快速更新。进入跟踪时提前唤醒复制。枪声保留最多四个待加载事件，按经过时间播放，仍放弃超过 180 毫秒的过期枪声，断电和换枪会清空。开火特效仍是非可靠事件，弱网下远端可能缺个别瞬态表现，命中由服务器结算。
- 地表采石的两类事件仍用可靠多播。工坊、近距离拆除、连带掉枪、热油锅冷却、门墙交互卡及补基清理均沿用现有功能入口。

## 证据和边界

[离线检查记录](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Checks/) 中的三个小程序使用当前 C++ 片段和模拟输入。[check_defense.py](check_defense.py) 检查升级、取油和枪械转移守恒。[check_respawn.py](check_respawn.py) 检查冷却、多人距离及旧坐标。receiver_audit.py 复查接收事件的播放次数与选曲。它们不建立真实网络连接。模型数据来自 UE 文件回读，不能从 LOD 面数直接换算实机帧率。

## 2026-12-20 检查结果

[最终编辑器构建](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Editor-145238.log) 成功。[汇总](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Checks/result.json) 中的 UE 检查使用独立宿主和独立存档。

- [工坊 41 项](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Checks/payments.txt) 包含两名模拟客机竞争同一级、重复请求、旧库存回传、档案回滚、重连和等级恢复。
- [交互卡片 32 项](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Checks/ColdSteelInteractCardAudit.log) 包括六档缩放下 320 像素总宽。
- [城防建造 215 项](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Checks/DefenseBlocksR2.json) 包含吸附、放置、破坏、修复、失去承重及读档。首次 211 项中有两条过时预期。[石门检查](../../../Source/FPSGAME/WorldGeneration/VillageDefensePlacementCheck.cpp) 现分别断言铁闸与放闸手柄的资源和相对位置、墙面替换保护墙向、墙端滚轮换向和反向恢复。未改石门操作。
- [采集点核对](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/Checks/points.json) 基于原先种子 122 的采集点导出，11 种岩石共 419 个独立编号。没有重新生成地图。
- [第一批临时文件](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/archived.json) 与[第二批临时文件](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/authority-archive.json) 共 72 项、56,855,887 字节，均同盘隔离，未释放空间。制作源、旧包、隔离测试存档与回执保留。Authority 和 Placement 下的 [6 个目录联接](F:/FPSGAMEData/ArtProduction/HillsForestPath/DefenseHarvestCloseout_20261220/dependencies.json) 仍指向共享的正式 Content、Plugins、Shaders，严禁穿透清理。NAS 待备份。
