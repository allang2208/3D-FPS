# V50 · 树篱上沿与垂藤组合

[制作索引](../../../../Docs/Production/README.md) · [V49 墙体](../PlanA49/README.md) · [正式资产发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA50/published.json) · [编译状态](../../../../Saved/BuildEditor/HedgeMaze-V50-build.txt)

## 布置

[墙线算法](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 在同朝向、同高度和同类型的相邻墙面上累计沿线距离，按迷宫种子、墙线、起点建立独立的随机流。中间密集点与留白沿墙变化，主枝、侧枝分别抽样，偏移根部与下垂高度，避免相邻重复长藤。门洞、转角和壁柱打断墙线。每根通道石柱中心两侧各保留 62 cm。普通门只在侧面挂短梢。封顶藤门在拱顶上方补横枝和叶梢。原门柱、灯位、主藤拱、墙芯、碰撞与迷宫布局随机流均保留。

[生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 仅在非专用服务器上创建 V50 的装饰 HISM。启用新组合时跳过旧的四种 V42 垂叶幕，缺件时回退。固定入口、过渡区和营地使用 [level.py](level.py) 合并 V49 斜墙与短墙的上沿，按墙线取样，将 107 组旧件换为 310 个大小不一的枝组，保留墙顶嫩梢。固定区烘焙到 /Game/GameMaps/Design/L_HedgeMaze_Subject，随机区每次生成时布置。

## 制作与成本

- [build.py](build.py) 从 V22 的常春藤生成配方中抽取 11 条主藤曲线、186 段连叶侧枝和原有单叶轮廓。长垂枝、横向叶幕、分叉叶群、窄短梢各四款。[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA50/) 保留 HM50_EnglishIvy_Cuttings.blend、Meshes、origins.json 与 kit.json。
- 16 个独立静态网格共用 [一份双面叶材质](ivy.ush)，复用 V10 底色及法线图集。每个部件有 4 级几何，固定根部和主脉，逐级省略遮挡较多的小叶和细梗。无独立碰撞、枝组动态投影、逐叶 Tick 或新增纹理。小枝组与其他枝组分别在 32.2 m 和 43.6 m 剔除。[制作面数及尺寸](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA50/settings.json) 是输入几何记录，未测量本版 GPU 帧时或显存。
- [stage.py](stage.py)、[author.py](author.py)、[bind.py](bind.py) 在 Work/HedgeMazeCamp/A50Stage 隔离制作。仅该导入宿主停用语义索引工具。正式资产路径为 /Game/Dungeons/HedgeMaze/PlanA50，依赖登记在 [迷宫目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)。[publish.py](publish.py) 可在空闲时直接执行或由 [编辑器互斥桥](install_idle_map.py) 在地图未加载时调用。
- 编辑器处于 PIE 时，[独立模块构建](build_private.ps1) 的输出位于 Work/HedgeMazeCamp/A50Stage/Linked，未替换使用中的正式 DLL。[后台正式构建入口](build_on_idle.ps1) 调用 Tools/Build/Build-Editor.ps1 并记录结果。正式生效时间以构建状态文件为准。首批制作时没有启动游戏。后续自动构建于 2026-12-17 15:40 完成，见下方实拍记录。

## 2026-12-17 实机截图

[可拖动的墙顶对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261217-PlanA50/index.html) · [构建日志](../../../../Saved/BuildEditor/build-20261217-153422.log) · [镜头记录](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA50/cameras.json) · [截图模块](Review/CourtObserver.cpp)

使用当前正式 DLL 和 Content，在 Work/HedgeMazeCamp/A50Play/Final 内运行独立游戏，使用私有存档和时钟。种子 9496338 分别在游戏 14:00、17:00 各拍 13 张。九个机位的位置、旋转和水平视角与 V49 的对应记录匹配。墙顶对照图取远景同一范围。种子 73109 另拍 16 张，其中最后一张仅在测试进程临时隐藏上层垂藤作为诊断。没有保存任何地图改动。两局都使用 16 种新植株，旧整束叶幕在随机生成部分已退场。原等距亮条减弱，远处藤叶与墙面明度仍过近，近景沿墙观察更易分辨。未进行本版性能测试。
- [V49 原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA50/Before/) 保存旧地图、目录、HedgeMazeGardenArt.h 和 HedgeMazeDungeonGenerator.cpp。恢复时保留后来的独立修改，同步合并本批改动并重新编译。NAS 待备份。
