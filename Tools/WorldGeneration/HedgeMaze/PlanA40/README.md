# 树篱迷宫 · T3 沉陷圣泉迷苑 UE 接入 V40

[上版模型](../PlanA39/README.md) · [同机位审图](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261216-PlanA40/index.html) · [生成与碰撞记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA40/verification.json) · [编辑器构建](../../../../Saved/BuildEditor/build-20261216-210604.log) · [发布记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA40/published.json)

## 正式入口

- 加载树篱迷宫后使用 `fps.HedgeMaze.TeleportRoom T3` 到西门内，或 `fps.HedgeMaze.TeleportRoom T3 center` 到泉台西侧的浅水区。需要单机或联机房主权限。
- [房间生成](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 从当前布局中取 HM_Theme_SunkenFountain，独立于分支、序位和种子。T2 继续使用旧 font。地砖使用世界坐标，裁切与 10 米方池相交的地砖，角部用两条矩形补齐。T3 和 T6 复用 V37 的封顶藤门。两只 V35 火盆及灯火按 UE 平面坐标 ±(409,565) 厘米布置。[积叶](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp) 对池口留空，水边点缀随池体一起生成。
- [正式目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 新增 7 个 spring_ 网格引用。正式资产包位于 /Game/Dungeons/HedgeMaze/PlanA40/ 下的 Meshes 和 Materials。D:/FPS3D/FPSGAME/Content 联接至 F:/FPSGAMEData/Content。没有改动原有地图、T2、项目共用的水、城镇或喷泉资产。
- Steps 的 17 个盒体覆盖四边、齐地压顶、三级踏步和池底，标高依次为 0、−13.5、−27、−40.5、−65 厘米。Font 用 24 个盒体分六段逼近八角石作。池水 −32.1 厘米，泉碗 101.5 厘米。水面、喷流、植被及拼花无阻挡。专用服务器只需要实体。编辑器冷加载只对正在编译的 T3 实体等待静态网格就绪。
- 大池继承项目已认可的 RomanFountain M_FountainWaveWaterV3，在独立父材质上叠加四个落点的动态法线。上层直接复用 MI_HM_A32_ClearwaterFont。两张独立水面注册到 [RiverPilotFXSubsystem](../../../../Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.cpp)，[接触轮廓](../../../../Source/FPSGAME/WorldGeneration/ClearwaterWaterFootprint.cpp) 分别为方形和八角形。四股落水采用 V39 固定曲线与时变透明材质，水花为造型网格。编辑器离屏图不包含角色交互。
- [建模源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA39/HM39_T3_SunkenSpring.blend) → [export.py](export.py) → [FBX 与清单](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA40/) → [author.py](author.py)。保留已批准的空间尺寸，石材复用项目 UnrealNormandy 的 StoneSurface_00A 扫描组。采样逻辑见 [surface.ush](surface.ush)、[ripple.ush](ripple.ush)、[flow.ush](flow.ush)。
- [stage.py](stage.py) 创建 Work/HedgeMazeCamp/A40Stage 隔离宿主，[bind.py](bind.py) 同步编译模块并写入副本目录。[verify.py](verify.py) 做布局及实体碰撞检查，[capture.py](capture.py) 从 V39 的相机参数直接换算，使用 V35 的离屏照明方法并调整主光方位。通过 [publish.py](publish.py) 按清单发布，[review.py](review.py) 输出拖动对照。正式版本只以 [Dusk](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA40/Dusk/capture.json) 为主图，Court 为修正火盆对角之前的过程图。DryProbe 仅用于排查水面可见性。
- 布局求解 73000 起 256 个种子通过。73109 至 73120 和回到 73109 共生成 13 次，覆盖三路前后共 6 个位置。每次 160 次简单、复杂射线与胶囊查询，共 2080 次，含泉台、石阶、池底、地面边界和四角。清理后未残留 T3 组件。未进行角色实走、联机或打包测试。
- 回退时按[接入前副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA40/Before/)合并还原五份源码及生成目录中本批差异，再构建 FPSGAMEEditor。保留新增资产和其他并行修改。本次未创建 NAS 快照。
