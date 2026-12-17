# T3 沉陷圣泉迷苑 · V41 实时材质与门顶

[制作入口](../../../../Docs/Production/README.md) · [V39 母版](../PlanA39/README.md) · [V40 原始接入](../PlanA40/README.md) · [同机位对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261216-PlanA41/index.html)

## 范围与入口

- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 使用 HM_Theme_SunkenFountain 标识。T3 在三路的两个主题位置均可使用，不改变门位求解、战斗栅门、T2 石盆、T6 日晷或全局光照。单机或房主在迷宫内输入 `fps.HedgeMaze.TeleportRoom T3` 到西门，`fps.HedgeMaze.TeleportRoom T3 center` 到泉台西侧。
- [模型源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA41/) 从 [V39 庭院](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA39/HM39_T3_SunkenSpring.blend) 读取。四个新 FBX 模块由 [export.py](export.py) 创建。石阶沿用 V40 原网格及 17 个盒体的独立副本，关闭该网格的 Nanite 简化。其它网格仍按各自原方案处理。
- 正式目录 [hedgemaze_catalog.json](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 新增 4 个网格、5 个材质引用，并更新 spring_steps。15 个正式包位于 /Game/Dungeons/HedgeMaze/PlanA41 下。D:/FPS3D/FPSGAME/Content 联接至 F:/FPSGAMEData/Content。保留原 V40 水面网格的接触轮廓与高度注册。
- 门顶和侧墙使用连续的树篱表面，拱底按原 37 版的截面拟合。从门位变换放置 40 组原场景枝叶，内侧不再拼一层 3.2 米高的压缩面板。背面、顶部、门柱、藤弓和原碰撞仍保留。门洞重定位时不移动整间房。
- T3 独立地砖池与其它房间共用基底和碰撞。读取 Blender 所用 V6 缺角、苔斑、法线和高度图，使用相对房间中心的 2 米方形重复坐标。恢复 456 个庭院积叶对象和 48 片池面浮叶。外圈墙脚、植物和火盆脚部仍由生成器随种子布置。
- [石作](limestone.ush) 按高程、法线、粗糙和苔斑区分湿带、雕刻、铜件、马赛克。[水面](glints.ush) 延续 V40 和 V32 两个 SingleLayerWater 父图的独立副本。保留项目原生水体、吸收、频谱和交互逻辑。[反光](highlights.ush) 读取生成后的门位、两侧灯距、火盆位置、视线和实时法线，补充有限范围的高光。它不包括场景完整光线追踪、逐帧遮挡或火焰模拟。浮叶与水花为静态几何，水柱使用时变材质。
- [生成及碰撞记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA41/verification.json) 覆盖 256 个布局、12 个不同种子及一次重复生成，三路各两个位置。每次 160 次射线及胶囊查询，共 2080 次。另含水材质、门顶、积叶和清理检查。UE 5.8 离屏分支使用 V40 黄昏预览灯光，未运行角色实走、联机或打包测试。

## 重建与恢复

1. [stage.py](stage.py) 为本批创建 Work/HedgeMazeCamp/A41Stage，已存在时停止以保护原件。使用 Blender 5.1 在后台执行 [export.py](export.py)。[编辑器构建](../../../../Saved/BuildEditor/build-20261216-212954.log) 为 FPSGAMEEditor。
2. 使用隔离宿主执行 [author.py](author.py)，运行 [bind.py](bind.py) 同步模块和目录。源网格已变化时，设置 HM41_REIMPORT 为对应网格键或 1。使用 [verify.py](verify.py) 与 [capture.py](capture.py) 复现本轮生成与审图。主图目录 HM41_SET=Final 对应 73109，补充机位 HM41_SET=Centered 对应 73116。相机位置与视角读取 V39 的 presentation.py。地图没有保存拍摄灯和相机。
3. [publish.py](publish.py) 仅发布本批目录与对应包。[正式清单及哈希](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA41/published.json) · [绑定和模块](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA41/bindings.json) · [审图脚本](review.py)。
4. 恢复 V40 时用[改前原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA41/Before/)合并还原生成器 cpp 和目录的本批差异，保留并行工作及 V41 资源后重新编译。没有新增 NAS 快照。
