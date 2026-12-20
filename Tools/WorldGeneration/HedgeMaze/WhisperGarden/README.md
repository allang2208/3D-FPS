# T5 低语界碑花园 · R1

## R2 花园扩建

现行 T5 为 8×8 格（25.6×25.6 米）。`Content/ColdSteelData/hedgemaze_catalog.json` 的 T5 与 `Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp` 的内建规格同步。生成器按三路弹性间距排布，门位在相邻房间合法范围内靠近中央轴线。四座界碑的轴心在房心两侧各一格（X、Y 分别为 ±320 cm），承座、烛群、灯光与根部植被跟随同一基准点。保留 V3.2 承座、碑身和中心拼花的实物尺寸。联机各端应使用同版生成器和目录，同种子下相邻房间位置可能变化。

批次根为 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-WhisperGardenR2/，Before/ 存放原生成器、目录和说明快照。回退时只合并 T5 的尺寸、门位和轴心改动，保留并行修改。下方 R1 尺寸与此前实拍均为扩建前记录。

## 入盘与恢复

- 入口见 [制作索引](../../../../Docs/Production/README.md) 与 [入盘规则](../../../../WORKFLOW.md#41-存储分配与文件操作边界)。D 盘制作入口为 SourceAssets/HedgeMaze/，外置源根为 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR1/。保留用户提供的 Meshy GLB、分层制作文件 VeiledOracle.blend、FBX、两套贴图与摩擦声 WAV。
- 主工程包根 /Game/Dungeons/HedgeMaze/WhisperGardenR1/。批次根 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-WhisperGardenR1/，从 Finish/Content/Dungeons/HedgeMaze/WhisperGardenR1/ 恢复网格、音频、材质和纹理。Before/ 为修改前的生成器及目录快照，只合并对应功能的修改，勿覆盖其他工作。Review/ 为独立取景宿主，Content、Plugins 目录引用正式工程，禁止通过联接清理。
- 生成步骤为系统 Python 运行 prepare.py，再用 Blender 5.1 后台运行 author.py，两者末参数均为外置源根。Blender 已按厘米写入顶点，UE 传统 FBX 导入倍率 1。禁用 Interchange FBX 的 UE5.8 独立宿主使用 TB_SOURCE 指向外置源根、TB_HOST 指向独立宿主，PythonScript commandlet 执行 import_ue.py。使用 WORKFLOW 4.1 共享缓存参数。

## 碑阵与转动

- 低语界碑花园保留 T5 的 7×6 格与现有迷宫拓扑。四个轴心相对房心为 X ±250、Y ±245 cm。石身按基底中心重新设轴，原网格前方转至本地 +X，使用 4K 法线与按高度映射的铜箍区域。固定承座包含嵌砖、金属磨环及贴地碎石。中央四叶拼花和路缘碎砾共用承座的材质与图集。
- 运行时由生成器在服务端创建 AHedgeWhisperStele 并在重建时一并回收。每座独立调用 TurnQuarter(bClockwise)，旋转 90 度用时 2.8 秒，运动中重复调用忽略。服务端同步起始时刻、方向与初始象限。未绑定玩家输入、交互判定、奖励或谜题，也不保存跨局朝向。
- NS_FPS_MuzzleSmokeStreamV15 在各实例上覆写粉尘色、速度、漂移、扩散和生成率。四处发射点沿铜环移动，停止时让余尘自行消散。SW_WG_StoneTurn 为独立合成的 48 kHz 24 bit 单声道声音，含起动、磨石、颗粒和停稳声，无外部采样。时间曲线与转角共用同一缓入缓出节奏。
- 正式运行不自动旋转。Review/CourtObserver.cpp 仅用于用户要求的截图，调用其中一座碑的服务端动作拍摄转动中画面。图像根 F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T5_WhisperGarden_V1/UE_R1/。

固定底座自 [Socket V3.2](SocketV32/README.md) 起独立引用，R1 图集为优化前版本。
