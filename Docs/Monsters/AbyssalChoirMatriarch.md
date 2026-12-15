# 深渊鸣母 · 攻击距离、晶翼风暴 V3 与物理倒伏 V2

2026-12-15 现行配置见[收尾 R2](PavelChoirCloseout_20261213.md)。白崖深窟 T1 已使用鸣母。F6 保留首领名称，战斗品阶为领主，8 级、3600 生命、660 经验。以下早期制作批次保留历史设定。

2026-12-12。原生类 `/Script/FPSGAME.AbyssalChoirMatriarch`。F6 → 怪物生成 → 深渊鸣母（首领）。本批只开放主动生成，白崖深窟 R12 随机池、隐藏首领和助战事件沿用原配置。现有 M10 大型地面导航规格为半径 225 cm、高度 450 cm，生成占地半径 250 cm。选择有该导航规格且有足够净空的场地。

## 制作源与输出

- 用户提供的 [Meshy GLB 原件](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RigV1_20261212/Raw/Meshy_AI_Crystalfang_Chiropteran_20261212_animate.glb) 含 66 根蒙皮骨、三张 4096² 贴图，无动画轨。下载原件保留。按原关节层级改名并补地面根骨，翼腕作前支点。头部、下颚、两侧耳链和趾爪沿用供体权重。
- [Blender 5.1.2 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RigV1_20261212/Blender/AbyssalChoirMatriarch.blend) · [FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RigV1_20261212/FBX/) · [贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RigV1_20261212/Textures/) · [软体源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RigV1_20261212/Corpse/)。以厘米为单位，半展翼站姿高 450 cm，三级网格分别为 190,043、87,419、34,207 个三角面。基础色使用 sRGB，法线翻转绿色通道，粗糙度和金属度分别读取 MR 的 G、B 通道。
- 正式包前缀 `/Game/Monsters/MineZombies/AbyssalChoirMatriarch`。活体更新为 `Meshes/SK_Choir_V2`，沿用原骨架、身体材质、25 个查询刚体与 24 个约束。动作路径为 `Animations/A_Choir_*`，物理尸体绑定为 `CorpseV2/DA_Choir_Grounded`。
- [工程类](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp) · [战斗参数](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.h) · [行为树任务](../../Source/FPSGAME/Monsters/MonsterBTNodes.cpp) · [感知](../../Source/FPSGAME/Monsters/MonsterAIController.cpp) · [战斗适配](../../Source/FPSGAME/Monsters/MonsterCombatComponent.cpp) · [属性档案](../../Source/FPSGAME/Monsters/MonsterCoreStats.cpp) · [预加载](../../Source/FPSGAME/Monsters/MonsterPreloadRegistry.cpp) · [F6](../../Source/FPSGAME/Development/DevelopmentSpawnComponent.cpp)。

## 行为与时钟

共享行为树决定追击、调查和返回。服务器维护动作、起始时间、持续时长、动作序号和生命值。客户端按服务器时间取样，状态切换从当前姿势混入。常规移动按水平速度积分，行走和追击共用落脚相位。翼腕与后足在 Blender 中按支撑相解双骨 IK，耳链使用二阶惯性跟随。

| 优先级 | 片段与 60 fps 帧间隔 | 触发、执行与退出 |
|---|---|---|
| 最高 | 当前姿势进入软体，备用 Death_V2 96 | 致命伤立即取消攻击，按当前姿态交接。软体名额不足时由倒地片段和重力处理，找到支撑面且片段结束后定姿。击杀奖励仅结算一次，默认 15 秒回收。 |
| 控制 | Hit 36、Stagger 72、Stun 102 | 接共享韧性条和控制时钟。短硬直与破韧按持续时间取样，眩晕、冻结或石化期间保持控制姿势。解除后由树重新决策。 |
| 攻击 | Bite_V3 62 | 单目标撕咬，前方 470 cm 内可起手，第 12 帧锁向，第 20 帧判定，最大 510 cm，基础物理伤害 66。 |
| 攻击 | Rake_V4 / RakeRight_V4 各 70 | 翼爪横扫，前方 530 cm 内可起手，第 14 帧锁向，第 25 帧判定，最大 570 cm，基础物理伤害 58，两侧共享 5 秒冷却，命中后向外击退 350 cm。 |
| 攻击 | WingVolley_V3 94 | 晶翼风暴，超过当前可用近战的起手距离且不超过 1,500 cm，覆盖正前方左右各 60°。第 30 帧锁向，第 37 帧发射，飞行 30 帧。每个目标每轮最多受一次 48 点基础物理伤害，并在伤害生效后叠加 5 层流血。冷却 8 秒。 |
| 攻击 | Sonic_V1 180 | 裂晶尖啸，目标距角色中心 5 至 27.82 米且正面可见、近战和晶翼风暴均未选中时可用。第 50 帧锁定预测方向，第 66、88、110 帧分别从口部释放一道 25 米声波，每波 30 点基础魔法伤害，冷却 12 秒。 |
| 警觉 | Alert 108 | 首次确认可见对手时抬头张口，归巢复位后可再次触发。 |
| 地面移动 | Walk 84、Run 48、PivotL / PivotR 各 54 | 巡行与返回采用 180 cm 步幅，追击采用 272 cm 步幅，分别按 154.8 / 408 cm/s 设置。低速转向按 48° 一轮取样。 |
| 待机 | Idle 240 | 站立呼吸、扫视、耳廓反应，循环播放。 |

两种近战在各自发力时锁向。结算时重新取当前朝向、距离、脚底高差和遮挡。丢失有效攻击目标、强控、破韧或死亡会取消后续近战命中，多目标横扫每个对象只结算一次。动作结束后默认间隔 0.85 秒。首版按同矿洞 8 级首领规模配置 4,200 生命值和 120 经验，前摇较长的横扫采用较低单体伤害。技能值与移动参数均可继续调节。

## 2026-12-13 攻击距离 Reach V1

- 距离以双方中心的水平间距计算。按[矿工规则](../../Source/FPSGAME/Monsters/MinerZombie.cpp)，撕咬与横扫基距 320 / 360 cm 各经过一次 [AttackDistance](../../Source/FPSGAME/Monsters/MonsterCombatTuning.h) 的 1.5 倍换算。起手提前留 10 cm，命中允许额外 30 cm，命中余量不能用来发动。以鸣母和站立玩家 225 / 42 cm 胶囊半径计算，起手时可相隔 203 / 263 cm。
- 在可用的近战范围内优先转身出招。两招都能打时，生命值低于 75% 或公共冷却已结束超过 2 秒时优先横扫，其他情况优先撕咬。横扫冷却时，470 cm 外可改用晶翼风暴或尖啸，均不可用时继续追到撕咬范围。近战起手前向点积至少 0.64，撕咬锁向前转速为 105°/秒，命中点积分别至少 0.81 / 0.18。
- 追击每帧使用可见目标当前位置尝试攻击。能横扫时预定停距 500 cm，仅可撕咬时 440 cm。公共冷却时分别为 505 / 445 cm，已停步可多保持 30 cm，冷却结束即撤销。起手与近战结算采用脚底高差 ≤145 cm，近战视线取离地 140 / 168 cm 两条射线。高差超限或实体遮住两条射线时继续寻路。两种远程技能按各自发射高度及垂直范围筛选，保持原飞行距离。

- FPSGAMEEditor 编链（本机记录） · [专项检查源码](../../Source/FPSGAME/Monsters/ChoirReachCommandlet.cpp) · 无界面检查回执（本机记录）。使用 `-run=ChoirReach -nullrhi -unattended -nosound` 在临时物理场景加载五段正式动画，调用战斗组件、追击停步条件和服务器动作时钟。52 项通过，覆盖起手和命中边界、冷却衔接、锁向、脚底高差、受控和实体遮挡。靶子是按玩家尺寸配置的可受伤角色，未跑完整地图导航、玩家实战或联机。沿用原地动作，实际牙爪与判定边缘的视觉距离待实机确认。
- 最终增量构建（本机记录）显示已是最新，无需重新编链。第二次独立复测（本机记录）仍为 52 项通过、0 项失败。恢复版本为 Reach V1。恢复本节引用的鸣母角色、风暴、尖啸、行为树、战斗组件和检查命令源码，保留现有动作包后编译 `FPSGAMEEditor`。正式资产与 F 盘制作源无变更，待 NAS 备份。

## 2026-12-13 晶翼风暴 V3

- [出手修订](../../Tools/Monsters/AbyssalChoirMatriarch/wing_storm_v3.py)以 [V2 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/WingAndFallV2_20261213/Blender/Choir_WingFall_V2.blend)为输入。第 25 帧起局部加速，锁向至发射由 12 帧缩短到 7 帧。发力时胸腔前压，随后胸肩回震、翼腕减速，尾段沿用原回收节奏。动作时长 94/60 秒，离翼时刻 37/60 秒。碎片飞行仍为 0.5 秒，120°、15 米、单次伤害、5 层流血和冷却不变。
- [独立着色](../../Tools/Monsters/AbyssalChoirMatriarch/storm_emission.hlsl)保留蓝晶的切面、折射、裂纹和法线，关闭母岩结霜，蓝色透光底色不乘岩皮与环境遮蔽，发光输出按曝光补偿。[发射组件](../../Source/FPSGAME/Monsters/AbyssalChoirVolley.cpp)预载专属网格及材质实例。120 枚晶体共用一个动态材质实例，发射时提高 `FlightGain`，并在离翼后 0.14 秒内回落到飞行亮度。矿石蜘蛛与场景矿石的共享资产保持原样。
- [母版与 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/WingStormV3_20261213/) · [导入脚本](../../Tools/Monsters/AbyssalChoirMatriarch/import_storm_v3.py) · [动作时钟](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingStormV3_20261213/volley.json) · [材质和动画回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingStormV3_20261213/storm_v3.json) · 正式构建（本机记录）。保留 V2 动作和网格版本以便回退。未实机测试，暗场外观待用户体验，待 NAS 备份。

## 2026-12-13 晶翼风暴与物理倒伏 V2

- [翼根权重](../../Tools/Monsters/AbyssalChoirMatriarch/wing_skin.py)在三个 LOD 按原网格邻接和实际翼骨影响平滑，UV 缝同坐标点共用结果。新网格由所有动作共用，撕咬、左右横扫、尖啸的动作片段未改。V1 网格和尸体保留。
- [挥翅与备用倒地](../../Tools/Monsters/AbyssalChoirMatriarch/wing_and_fall.py)在离地时由肩、肘、腕依次带动，支撑阶段切回锁地。保留第 32 帧锁向、第 44 帧发射和原攻击范围。按同一采样口径（本机记录）比较，翼部边长超过静止两倍的单帧峰值由 2,066 降至 260，局部拉伸仍在。UE 压缩姿态左肩最大单帧转角从 29.59° 降至 6.05°。[回读记录](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingAndFallV2_20261213/wing_readback.json) · 正面及后侧对照（本机记录）。
- [碎片制作](../../Tools/Monsters/AbyssalChoirMatriarch/choir_shard.py)从矿石蜘蛛的源件提取单块主晶，去掉宿主岩和副晶，保留两套 UV 与顶点色，正 Z 对准飞行方向。新网格 `Volley/SM_Choir_Shard` 只有 `MI_BlueCrystalSpider_CrystalShard` 一个材质槽，原矿石蜘蛛资产不变。[投射物表现和命中](../../Source/FPSGAME/Monsters/AbyssalChoirVolley.cpp)。
- [代理制作](../../Tools/Monsters/AbyssalChoirMatriarch/wing_cage.py)按真实 V2 表面重建 636 个节点、2,040 个四面体。按骨骼权重释放 377 个翼肢与后腿支撑节点，背晶局部加强 125 条短边。使用 [M‑14 V19 求解器](../../Source/FPSGAME/Monsters/M14SoftBodyDeath.cpp)，巨蝠使用现场重力和零回弹接触，达到接地与低能量要求方可休眠。仅新数据开启 `bRequireGroundedSleep`，进入模拟前申请预算。共享池满时保持活体网格可用，由备用动作落地，避免悬空等待。
- 恢复顺序为加载 [V1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/WingVolleyV1_20261213/Blender/Choir_WingVolley_V1.blend)，依次运行权重和动作脚本。另行导出晶体，使用 [UE 导入](../../Tools/Monsters/AbyssalChoirMatriarch/import_wing_fall.py)导出表面，运行代理制作和[软体安装](../../Tools/Monsters/AbyssalChoirMatriarch/install_grounded.py)。[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/WingAndFallV2_20261213/) · [导入记录](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingAndFallV2_20261213/import.json) · [软体绑定](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingAndFallV2_20261213/physics.json) · 正式编链（本机记录）。对比视频使用 Blender 蒙皮，不代表 UE 实机或布娃娃验收，未运行游戏，待 NAS 备份。

## 2026-12-13 挥翅碎晶、尖啸提前量与移速更新

- [挥翅碎晶](../../Source/FPSGAME/Monsters/AbyssalChoirVolley.cpp)在中距离可用时优先于尖啸，近距离保留原两种近战。双翼先后展再向前扇出，发射点前可打断。服务器以锁定时的角色中心为水平原点，在 0.5 秒内向外推进 120° 扇形，最远 15 米。逐目标处理实体遮挡、闪避、格挡和伤害回执。同一轮重叠碎片不能重复结算，免疫状态和完全免伤均不叠流血。
- 显示端复用蓝晶矿石蜘蛛的 `SM_BlueCrystalSpider_Shard` 与晶石撞击声。40 个方向各 3 枚晶片，复用一个实例化网格组件，发射时按各方向的掩体距离截断显示。两翼挥动和扇面进度共用服务器动作时钟。默认伤害与冷却属于本轮可调初值。
- [尖啸](../../Source/FPSGAME/Monsters/AbyssalChoirSonic.cpp)在可见目标上采用项目的 `MonsterSpellAim::InterceptPoint2D`。按首波剩余准备时间、目标水平速度和声波飞行时间计算提前量，预测位移上限 8.5 米，受墙体与视线限制。第 50 帧锁向，之后不追踪。保留 25 米/秒传播速度和三波节奏。
- [移动和动作采样](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp)将行走与追击基础速度同时提高 20%。直接按当前速度积分步态、按实际片长取样，走跑切换阈值随追击速度调整。攻击、受击和死亡动画不叠加移速倍率。
- [挥翅母版和 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/WingVolleyV1_20261213/) · [Blender 动作配方](../../Tools/Monsters/AbyssalChoirMatriarch/wing_volley.py) · UE 导入脚本（本机记录） · [骨骼发射点与时序](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingVolleyV1_20261213/volley.json) · [保存回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/WingVolleyV1_20261213/import_volley.json) · 正式编链（本机记录）。沿用上一版骨架和材质。未实机或联机测试，待 NAS 备份。

## 2026-12-13 横扫击退与裂晶尖啸

- [近战结算](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp)沿用 `UEnemyMeleeDamage`，物理防御、闪避和格挡只结算一次。服务器按实际接受的伤害决定是否触发横扫击退，死亡、未受伤或免控目标不推。左右爪分别沿挥出方向混入 0.35 倍切向分量。默认 350 cm，可由 `RakePushCM` 调整，碰撞或抗性可缩短实际位移。撕咬不附带位移。
- [尖啸战斗和表现](../../Source/FPSGAME/Monsters/AbyssalChoirSonic.cpp)采用 66° 前方扇形，从口部传播 25 米，每道波飞行 1 秒，基础魔法伤害 32，整招冷却 12 秒。每个目标每道波只处理一次。锁定后原目标移动不能改变传播方向。胸口至口部、口部至目标均受实体遮挡。死亡、破韧或强控取消剩余波次。临时复用项目 M10 吼声。原 GIF 和 MP4 展示初版 15 米传播效果。
- Blender 载入[右爪 V4 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RakeRightV4_20261212/Blender/Choir_Strikes_V4.blend)，通过[动作配方](../../Tools/Monsters/AbyssalChoirMatriarch/sonic.py)输出 60 Hz 骨骼片段与逐帧口部坐标。[演示场景](../../Tools/Monsters/AbyssalChoirMatriarch/sonic_stage.py)和 [UE 导入](../../Tools/Monsters/AbyssalChoirMatriarch/import_sonic.py)使用同一[波前几何](../../Tools/Monsters/AbyssalChoirMatriarch/sonic_wave.py)。[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/SonicV1_20261212/) · [时序](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/SonicV1_20261212/sonic.json) · 编链（本机记录） · GIF（本机记录） · MP4（本机记录）。
- 本批沿用 12 月 12 日开工的制作目录。预览为 Blender 演示灯光与材质，未在游戏内试听或进行实战、联机测试，待用户审看动作及 NAS 备份。

## 2026-12-12 左右选爪

服务器在决定横扫后、起手转向前，将目标相对首领的位置投影到首领自身的右轴。左侧使用晶化左翼，右侧使用膜翼右爪。距正中线 5 cm 以内，使用上次横扫的另一侧，首次或归巢后从左侧开始。选定的动作随 `FChoirActionClock` 同步，起手后目标横穿不会换边。转向、判定、打断与冷却使用同一套逻辑。撕咬仍用 V3。

基于 [左爪 V4 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RakeV4_20261212/Blender/Choir_Strikes_V4.blend) 镜像髋、脊柱、颈部和下颚各自的相对旋转。按右侧骨长重解翼腕，左侧晶体与翼膜仍留在原模型位置。右爪尖横移约 505.8 cm，胸部横移约 179.9 cm，收势时两爪表面采样点最小间距约 11.3 cm。

[制作配方](../../Tools/Monsters/AbyssalChoirMatriarch/strike_right_v4.py) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RakeRightV4_20261212/) · [时序与回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RakeRightV4_20261212/) · 编链（本机记录） · 双侧同机位 GIF（本机记录） · 60 fps 视频（本机记录）。本批仅新增右爪动作，未做实机或联机测试，待 NAS 备份。

## 2026-12-12 翼爪横扫 V4

保留已认可的撕咬 V3。横扫蓄势先向左翼侧移重心，随后髋部先转，胸廓与出爪侧肩部依次转向右爪，背部晶簇跟随躯干。支撑侧翼腕固定，右肘在压身前抬起，让翼膜离地。左爪过中线后继续扫向右爪前方，低位折回。保持伤害、距离、扇形角度和冷却。

| 60 Hz 动作取样 | 横扫 V3 | 横扫 V4 |
|---|---:|---:|
| 锁向 / 命中 / 结束帧 | 22 / 35 / 84 | 14 / 25 / 70 |
| 胸骨横向总幅度 | 83.3 cm | 179.5 cm |
| 左肩横向总幅度 | 126.6 cm | 219.5 cm |
| 左爪尖横向总幅度 | 475.3 cm | 507.8 cm |
| 命中前一帧到命中帧的爪尖平均速度 | 21.86 m/s | 33.94 m/s |

从 [V3 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/StrikesV3_20261212/Blender/Choir_Strikes_V3.blend) 执行 [V4 横扫配方](../../Tools/Monsters/AbyssalChoirMatriarch/strike_v4.py)，仅导出 `A_Choir_Rake_V4`。本轮 [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RakeV4_20261212/) 与 [回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RakeV4_20261212/) 分别对应 `CHOIR_SOURCE`、`CHOIR_BATCH`。[时钟](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp) · [蒙皮轨迹](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RakeV4_20261212/revised.json) · [两爪间距](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RakeV4_20261212/claw_clearance.json) · [正式导入](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RakeV4_20261212/import.json)。同机位 GIF（本机记录） · 60 fps 视频（本机记录）。保留横扫 V3 便于回退，未进行实机或联机测试，待 NAS 备份。

## 2026-12-12 双招 V3

撕咬由后坐转为后足蹬伸，前翼腕分别向前落地约 88、71 cm，合颚后回扯并分步退回。右腕支撑时保持左翼向前、向对侧爪前方的连续弧线。横扫末端先制动，随后低位折翼回收。两招仍原地播放，角色胶囊和伤害距离不随蒙皮外伸量变化。

| 60 Hz 取样项目 | V2 | V3 |
|---|---:|---:|
| 撕咬起手至命中 | 27 帧 | 20 帧 |
| 口鼻前缘前后总幅度 | 110.0 cm | 189.8 cm |
| 口鼻前缘最远前探位置，相对根骨 | 307.9 cm | 364.7 cm |
| 横扫起手至命中 | 36 帧 | 35 帧 |
| 左爪尖横向总幅度 | 350.8 cm | 475.3 cm |
| 横扫两爪表面采样点最近间距 | 56.2 cm | 9.4 cm |

- 使用 [V2 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/StrikesV2_20261212/Blender/Choir_Strikes_V2.blend) 在 Blender 运行 [V3 动作配方](../../Tools/Monsters/AbyssalChoirMatriarch/strike_v3.py)。共用 V2 的双骨求解及导出，V2 资产保留。V3 的 [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/StrikesV3_20261212/) 和 [回执目录](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV3_20261212/) 分别对应 `CHOIR_SOURCE` 和 `CHOIR_BATCH`。
- [地面与收爪间距](../../Tools/Monsters/AbyssalChoirMatriarch/strike_clearance.py) · [参考姿态测量](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV3_20261212/claw_clearance.json) · [60 Hz 轨迹](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV3_20261212/revised.json) · [动作时序](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV3_20261212/timing.json) · [UE 导入](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV3_20261212/import.json) · 正式编链（本机记录）。
- V2 / V3 同机位 GIF（本机记录） · 60 fps MP4（本机记录）。由 Blender 母版同步起手，亮条标示判定。未进行 PIE 或联机测试，待 NAS 备份。

## 2026-12-12 双招 V2

撕咬先屈腿后坐，随后蹬伸、压颈、合颚并短促回扯。横扫固定右侧翼腕和双后足，左翼高抬蓄势，由髋、胸、肩依次带动爪尖掠过正前方，越过中线再收回。仅两段攻击的混入缩至 0.075 秒。保留原伤害、距离、角度、冷却和打断规则。首轮出招到判定从 44/57 帧提前至 27/36 帧，两段总时长由 88/108 帧调整到 69/84 帧。V1 动作资产仍保留。

- [V2 母版及 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/StrikesV2_20261212/) · [动作制作](../../Tools/Monsters/AbyssalChoirMatriarch/strike_v2.py) · [时钟](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV2_20261212/timing.json) · [导入与回读脚本](../../Tools/Monsters/AbyssalChoirMatriarch/import_strikes.py)。从 RigV1 母版运行 Blender 脚本，V2 设置独立的 `CHOIR_SOURCE` 和 `CHOIR_BATCH`，保留 V1 网格、骨架和物理绑定。导入后另启后台 commandlet 以 `CHOIR_READBACK=1` 读取压缩动画。
- [原版轨迹](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV2_20261212/baseline.json) · [新版轨迹](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV2_20261212/revised.json) · [取样脚本](../../Tools/Monsters/AbyssalChoirMatriarch/measure_strikes.py)。按 60 Hz 蒙皮表面固定点组计算，口鼻前缘前后总幅度 46.6 → 110.0 cm，左翼爪尖横向总幅度 171.0 → 350.8 cm。数据描述动画位移，游戏有效距离仍按战斗参数计算。
- [UE 导入](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV2_20261212/import.json) · [压缩姿态回读](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/StrikesV2_20261212/readback.json) · 正式链接（本机记录） · 增量构建（本机记录）。两个片段各 67 轨，逐帧比较 7 个骨骼位置，最大偏差小于 0.18 cm。
- [Blender 同机位预览脚本](../../Tools/Monsters/AbyssalChoirMatriarch/strike_review.py) · GIF（本机记录） · 60 fps MP4（本机记录）。左右同步起手，亮条表示判定，早结束的一侧停在尾帧。未进行 PIE 实战或联机验收，待 NAS 备份。

## 恢复顺序

`CHOIR_SOURCE` 指向 [RigV1_20261212 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/RigV1_20261212/)，`CHOIR_BATCH` 指向[本批回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RigV1_20261212/)。以下是本批制作顺序，重建时保留旧版本，将新一批导入到空白目标或隔离宿主。导入脚本沿用已经存在的包，不能用替换 FBX 文件的方式更新旧动作。

1. Blender 后台执行 [author.py](../../Tools/Monsters/AbyssalChoirMatriarch/author.py)，生成母版和导出文件。[骨名表与时间表](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RigV1_20261212/author.json)
2. UE 无界面 Python commandlet 使用 FBX 旧导入器运行 [import_choir.py](../../Tools/Monsters/AbyssalChoirMatriarch/import_choir.py)，导入活体、动作和材质并导出死亡表面。[导入回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RigV1_20261212/import.json)
3. 使用带 NumPy 和 SciPy 的 Python 运行 [cage.py](../../Tools/Monsters/AbyssalChoirMatriarch/cage.py)，按项目 M14 V19 流程制作本物种的连续场。
4. 编译 FPSGAMEEditor（本机记录），再使用 UE 无界面 Python commandlet 运行 [install_physics.py](../../Tools/Monsters/AbyssalChoirMatriarch/install_physics.py)，保存活体物理资产、尸体骨架、网格、变形法线材质及绑定。[物理回执](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/RigV1_20261212/physics.json)

本批未启动 PIE、未做视觉、联机或游戏验收。洞顶倒悬、飞行、声波、撞柱、二阶段和专属音效留待后续设计。待 NAS 备份。

[收尾、归档和恢复](../Publication/PavelChoirMineEyeR10_20261215/README.md)。
