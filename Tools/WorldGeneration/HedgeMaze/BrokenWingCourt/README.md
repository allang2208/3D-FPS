# T7 断翼鸦庭 · R1

当前石座与地面碎石已切到 [Stone R2](StoneR2/README.md)。下文 R1 为雕像、断翼和初版石座的恢复依据，R1 截图早于此次调整。

[制作索引](../../../../Docs/Production/README.md) · [入盘规则](../../../../WORKFLOW.md#41-存储分配与文件操作边界)

## 来源与恢复

- D 盘逻辑入口为 [SourceAssets/HedgeMaze](../../../../SourceAssets/HedgeMaze/README.md)。实际制作源在 [BrokenWingCourtR1](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BrokenWingCourtR1/)。原件为用户提供的 Meshy_AI_Bronze_Sky_Sentinel_20261220_texture_remesh_quad.glb。Raven_Master.blend 留完整双翼，Raven_Split.blend 留肩部和右翼，Altar.blend 留石座和地面碎块。T_BW 三张图集用相对路径。assembly.json 记录切口基点和落翼变换。
- [20261220-BrokenWingCourtR1](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-BrokenWingCourtR1/) 保存制作批次。按 published.json 指定的宿主下 Content/Dungeons/HedgeMaze/BrokenWingCourtR1 恢复该目录，禁止覆盖其余依赖包。Before 保存本轮改动前的生成器和目录，回退时仅合并 T7 差异。NAS 待备份。
- UE 正式目录为 /Game/Dungeons/HedgeMaze/BrokenWingCourtR1。SM_BW_Whole 保留完整模型，未放入随机房。主体 SM_BW_Body、独立落翼 SM_BW_Wing、SM_BW_Plinth 与 SM_BW_Scree 由 [目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 和 [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 动态放置，沿用 T2 R3 的石材和 T4 R2 的金属细节。无需重存地图。
- [UE 取景](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T7_BrokenWingCourt_V1/UE_R1/) 用 Review/Final 下的独立运行宿主。Content 和 Plugins 是联接，禁止递归清理。CourtObserver 只用于本次取景，不随游戏部署。

## 制作

以工程根为当前目录，将制作源目录作为位置参数传给系统 Python 的 prepare.py 和 Blender 5.1 后台的 raven.py、pedestal.py。原 GLB 中喙朝 +Z，右翅位于负 X。Blender 以厘米建模，+X 朝喙。沿肩部一次切开后让相同轮廓在两侧形成厚壁和内凹空腔。切面粗糙度、铜锈、亮边与内腔遮蔽由 UV1 和 break.ush 控制。保留原 UV0，按 T5 铸铜曲线校色并遮掉原眼斑，单独生成眼眶和弧面，用 amber.ush 绘制虹膜。

使用 BC_SOURCE 指向制作源、BC_STAGE 指向独立宿主、BC_RECIPE 指向本目录。以 stage.py 准备 UE 5.8 空宿主和只读依赖的副本，PythonScript commandlet 在 D3D12 SM6 下执行 import_ue.py，使用传统 FBX 厘米导入。publish.py 只按清单发布 T7，已有不同来源的文件会中止。日常目标 FPSGAMEEditor。

## 房间

沿用三条路线的六个战斗房名额，从七个候选中无重复抽取。T7 占 8×8 格，边长 25.6 米。入口沿 +X 方向，左侧石座基点为 (-30, -356) cm，右侧落翼基点为 (-119, 205) cm。双方有各自的简单碰撞体。中央保留通行空间。切换目录和生成器的版本时应同步服务端和客户端，已有种子重新生成时房间顺序可能变化。

运行 raven.py 前用 BW_PYTHON 指向带有 Shapely 2.1 以上版本、NumPy 和 OpenCV 的系统 Python。split.py 调用 fracture.py 按切面内缩距离逐层约束三角化。保留同一圈切边，外翼落地变换独立，完整母版保持原始展翼姿态。

## 取景与版本说明

20261220-BrokenWingCourtR1/Relief 为已发布版本。Casting、Finish 为较早轮次。最新分件调整了翼尖朝向、眼睛亮度、落地高度和断裂面。T7 生成器单元已编译。全工程并行构建期间，Review/Native 下混用中间产物的试链接在角色初始化阶段退出，不可作为恢复游戏模块的来源。

从工程根执行 camera.py，参数依次为制作批次目录、概念图所在目录和 UE5.8 Engine 根目录。依赖此前 BriarCloisterR1 的相机与编译环境，模块仅供本地取景。默认寻找正常生成器放置的 SM_BW_Plinth。旧版游戏模块加 --live-layout 后，仅读取实际抽中的 T7 布局和正式目录，移除旧版未识别主题所生成的两只默认火盆，在该房间执行从生成器源码提取的同一组布置调用。取景未验证新版主工程自动生成、战斗或联机。主工程构建完成后可在不带 --live-layout 的宿主中直接观察。本次工作不覆盖正式游戏 DLL。
