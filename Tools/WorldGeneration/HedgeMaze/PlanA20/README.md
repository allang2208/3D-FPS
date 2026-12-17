# 树篱迷宫 V20 · 方案 A 第三轮

2026-12-15　[工程制作索引](../../../../Docs/Production/README.md)　[迷宫源入口](../../../../SourceAssets/HedgeMaze/README.md)　[V19 基线](../PlanA19/README.md)　[同机位对照和月光原片](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA20-R3/index.html)

## 范围

- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 和 [墙面分层](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 在原墙外沿添加 2 种垂藤、2 种横向叶簇、2 种墙脚植株和 1 种落叶。分流庭院东面按门位固定主体组合，其他段按种子、格坐标、朝向各自选样。独立 HISM 无碰撞、无导航，专服跳过装饰。原房间拓扑、门禁和土床保持不变。地下隐藏通道不加室外绿植。
- [正式目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 七个 `garden_*` 键指向 `/Game/Dungeons/HedgeMaze/PlanA20/Meshes/`。新材质 `/Game/Dungeons/HedgeMaze/PlanA20/Materials/M_HM_A20_Hedera` 共用 V10 英国常春藤的三张 Quixel 派生纹理。UV0 取单叶，UV1 区分枝梗与叶龄。旧黄杨、嫩梢、藤叶、落叶、苗圃、石材和地面七份材质按 [保存回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20/surface_materials.json) 更新。
- V6 地面保留四组高度及视差，调整为 46 cm 行宽与 53–73 cm 变长石板。每块地面实例的自定义数据 0 编码四边邻接，贴墙与邻土床处叠加 Quixel 苔石步道的矿物色、法线和湿苔。水钵环带按 48 段分缝，引导石带两列错缝。均为材质细节，未改变地面高度与碰撞。
- `/Game/GameMaps/Design/L_HedgeMaze_Subject` 使用 `HM_V20_GardenLayers` 的四组 HISM 添加 294 处叶簇及 77 处悬藤，保留原静态装饰。调整 `HM_Camp_FilmicPPV` 阴影色阶和暗角。分流、汇流、主题房和王庭的高处冷色补光沿用距离休眠，无动态阴影和雾散射。[天空桥](../../../../Source/FPSGAME/FPSUDSHillsAtmosphere.cpp) 仅改树篱迷宫分支，默认天空光 0.72，月光 0.43，月光间接照明 1.32，保留原时钟、月相与天气。
- [后台编辑器构建日志](../../../../Saved/BuildEditor/build-20261215-112053.log)。只做场景制作与用户指定的视图拍摄，无游戏、联机和帧率验收。

## 重建与版本

1. [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA20/) 收录单叶坐标、可编辑 Blender 工程、FBX 与 kit.json。先运行 `atlas.py`，再用 Blender 5.1 后台运行 `build_botanicals.py`。保留 V10 图集与 V19 落叶图集。
2. [本批生产回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20/) 内 `graphs19.json` 为 V19 的材质图输入记录，由 `ingredients.py` 在修改前读取。重建时直接使用该记录。UE 后台运行 `author.py` 导入派生网格、LOD 和材质。目录与 `botanicals.json` 的包路径保持一致。用 `entry.py` 更新静态入口与地图调色。
3. `capture.py` 从 V19 的两份相机记录读取种子 73109、视角和补光，生成 19 张 1080p 固定黄昏光截图。独立的 `moon.py` 在临时场景生成 UDS，固定时间 22:40、云量 2.7，拍 8 张 4K 夜景。均采用 D3D12、离屏 SceneCapture2D、近景细节级别，未写回摄影灯光。对照页用 [最终审片目录](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA20-R3/) 下的 Before、Moon 和原图。第一、二轮中间图不作为最终效果。
4. [V19 现场备份](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20/Before/) 以工程根的相对路径保留旧地图、配置、材质和两个 C++ 文件。恢复时只合并本批改动，避免覆盖并行修改。新增的 `HedgeMazeGardenArt.h` 与 PlanA20 资产独立存放。NAS 待备份。
