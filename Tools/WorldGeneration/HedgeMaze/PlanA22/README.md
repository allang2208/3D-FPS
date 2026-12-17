# 树篱迷宫 V22 · 老藤拱与石雕

2026-12-15　[制作索引](../../../../Docs/Production/README.md) · [制作源索引](../../../../SourceAssets/HedgeMaze/README.md) · [V21 基线](../PlanA21/README.md) · [原片与可拖动对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA22-R2/index.html)

## 美术决策

- 藤门恢复为 `SM_HM_V11_BotanicalVineArch` 与 `SM_HM_V11_BotanicalVineArch_Ivy` 配对。保留木藤原曲线、门净空、灯笼与地下铁栅。移除分流庭院额外的回钩、交股、扇枝层和三门定制材质参数，保留地面分流线。旧版资产留库，现役配置和静态地图均切换。
- 近景墙面回到原有 V18 加密修剪面与 V7 顶盖。V19 加在墙上的整束贴片退出现役。常春藤依照 V10 Quixel 英国常春藤的不透明区域取 17 个单叶轮廓，叶脉和叶缘在同一区域内采样，几何叶柄连到同一条分叉轴。枝叶采用有厚度的枝梗、弯曲双面叶轮廓和 4 级专门制作的 LOD。稀疏落叶仅 16 个三角形，单级。
- 按 V8 门柱和壁柱的原始轮廓与灯座制作两款雕刻石柱。增加尖拱肋、柱脚压线、环带、四叶纹与局部磨损。两种原石材派生独立材质，沿用原 V8 的简化碰撞。其余共享石材不随柱饰改写。
- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 和 [墙面布置](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 以分流到汇流区的真实距离控制垂藤、攀藤和贴地积叶。生长程度与随机主题分配解耦。地砖实例数据低四位表示实际边缘，高三位带入生长阶段，石缝贴边积苔由此加深。转角与侧向通道相接时将可见叶面向外修正 9 cm，保留原墙芯碰撞。未改布局、门禁、战斗或奖励。
- 枝梢风动与零散飘落使用顶点位移，无单叶 Actor 或逐叶 Tick。落叶限近景，按不同相位间歇释放，保留原有静态残叶。[迷宫气氛](../../../../Source/FPSGAME/FPSUDSHillsAtmosphere.cpp) 调整第二层低雾，雾向地面集中。沿用 V21 动态天空及高云。室外植物不进入地下隐藏通道。

## 生产与恢复

[可编辑源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA22/) 含 `HM22_BotanicalLofts.blend`、`HM22_Masonry.blend`、FBX、单叶轮廓、`sweeps.json` 和 `masonry.json`。V8 的几何函数、V10 叶片图集、V11 藤拱和 V19/V20 导入公共函数是重建依赖。

1. `inputs.py` 为制作前读取，原始材质输入和现场文件已保留在 [V22 批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22/)，有快照时不重跑。先用 `trace_leaf.py` 读取 UV 轮廓，再通过 Blender 5.1 后台执行 `build.py` 与 `masonry.py`。
2. [FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261215-132739.log)。在引擎中执行 `author.py` 导入新资产，`publish.py` 按精确键切换 [目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)，`level.py` 写入 `/Game/GameMaps/Design/L_HedgeMaze_Subject`。新增包在 `/Game/Dungeons/HedgeMaze/PlanA22/`，另存既有地面、黄杨和 V11 藤拱使用的树皮及常春藤材质。索引见 [包路径](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22/bindings.json)、[材质](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22/surfaces.json) 与 [静态入口](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22/map.json)。
3. [V21 旧件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22/Before/) 以工程相对路径保存，恢复时只合入本批改动。正式 UE 包由 F 盘 Content 联接承载。旧版藤门装饰层及旧苗木均未删除。NAS 待备份。
4. `capture.py` 和 `moon.py` 以种子 73109 复用 V21 的 19 个固定黄昏机位及 8 个 4K 夜间机位。新增 23–25 号特写使用模拟手持光。所有图片来自离屏 SceneCapture2D，未进行游戏、多人或性能测试。静帧不能验证风动、飘落节奏或移动中的 LOD 切换。
