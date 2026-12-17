# 树篱迷宫 V21 · 枝冠、地缘和薄云

2026-12-15　[制作索引](../../../../Docs/Production/README.md)　[迷宫源入口](../../../../SourceAssets/HedgeMaze/README.md)　[V20 基线](../PlanA20/README.md)　[同机位对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA21-R2/index.html)

## 场景

- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 和 [墙面分层](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 通过 [正式迷宫目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 加载 `garden_crest0/1`、`garden_climber0/1`、`garden_skirt`。以两个墙段为一组挑选探出剪口的树冠。攀藤从墙根向上分叉，分流庭院按东面墙段固定主体，土床向石板方向增加一层低矮叶丛。门边保留净空。静态入场段保留 V20 原件，另由 `HM21_WildLayer` 添加 50 组枝冠、25 组攀藤。
- 新建五种 Non-Nanite、四级 LOD 的装饰网格，沿用 V20 常春藤图集分区和 V11 树皮。只给新树冠和攀藤投影，实例剔除距离分别为 54 m 和 46 m。低矮叶丛无投影。初入回廊增设两处高位反射补光，半径 11.4 m 和 11.9 m，最远绘制距离 43.5 m，均无阴影和体积散射。装饰不参与碰撞、导航及距离场，随机区专服跳过，植被分布独立于关卡与事件种子流。
- 保留 V6 的 4 组视差高度和 V20 的石带、边缘标记。按两行共用 94 cm 铺装宽度分缝，单排宽 34–60 cm，每对石块在 114–157 cm 长度内随机切分。四套 PBR 通道共用采样位置，缝口限制偏移。墙边与土床外沿换为小块压边，修饰磨损、潮痕和残叶。分流石环与过门线优先，未改变行走面。
- [迷宫 UDS 分支](../../../../Source/FPSGAME/FPSUDSHillsAtmosphere.cpp) 保持游戏时钟、降雨、云量和月相的控制权。柔化月光及云影。地图内的 `HM21_HighCloud` 只显示无碰撞、高空半透明薄云。3 通道周期密度场随时间平移、随天气调整密度，按月光方向计算亮边。该层不投影，不参与实时天空捕捉，不修改 UDS 原包或其他地图。

## 生产与恢复

1. [V21 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA21/) 包含 `HM21_WildGrowth.blend`、`Meshes/*.fbx`、`kit.json` 和 `T_HM_A21_CirrusField.png`。用 Blender 5.1 后台运行 `build.py`，用 Python 3.11 和 NumPy 运行 `weather_field.py`。保留 V19 与 V20 旧版原件及材质图。
2. [批次回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21/) 内的 `graphs20.json` 保存 V20 的着色器输入，首次动工前由 `inputs.py` 提取。已有记录无需再次生成。用 UE 5.8 无界面命令行运行 `author.py`，再按 `botanicals.json` 接入五个目录键。用 `level.py` 保存 `/Game/GameMaps/Design/L_HedgeMaze_Subject`。正式网格、材质和数据纹理都在 `/Game/Dungeons/HedgeMaze/PlanA21/`，另有四个既有材质更新，见 [材质回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21/surface_materials.json)。
3. [V20 版本前副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21/Before/) 以工程相对路径保留地图、目录、源码与材质。恢复时仅合入本批片段，保留其他新增工作。NAS 待备份。
4. [FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261215-123715.log)。读取 V20 两份原相机清单，`capture.py` 生成 19 张 1080p 固定黄昏预览光原片，`moon.py` 以 UDS 22:40、云量 2.7 生成 8 张 4K 夜景。最终审片使用 PlanA21-R2 批次，首轮审片供制作对照。种子均为 73109。两版均为 SceneCapture2D 离屏近景级别，手持补光的机位保持不变。对照页的旧图直接取自 V20-R3。未启动游戏，未测试帧率、网络同步或动态天气过渡。
