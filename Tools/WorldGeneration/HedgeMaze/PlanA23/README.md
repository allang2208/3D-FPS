# 树篱迷宫 V23 · 方案 A 庭院积叶

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [源文件索引](../../../../SourceAssets/HedgeMaze/README.md) · [V22](../PlanA22/README.md) · [参考图](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA23/LeafBorder_Reference.png)

## 构图与材质

- 墙边的落叶形状随墙、矮石沿和风向改变。凹角与凳脚堆厚，外沿少量单叶飘出。两只凳脚独立取点。火盆、柱础和石碑沿底座转角收尾，圆形水钵采用间断弧段。露天庭院与地表通道参与铺撒，地下通道不参与。
- [色样和单叶轮廓](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA23/palette.json)记录参考图五个区域的暖色像素，去除了红线。近处凳脚的显示色中值约为 RGB 68、54、45，远处墙下约为 51、40、32。材质保留引擎现场光照，不把图上的阴影烘进底色。
- 取用 V19 的 [Quixel Assorted Dried Leaves](https://www.fab.com/listings/4480baf1-31dd-4f70-b3be-f955c54af19e) 和项目 [ForestLitter-R29](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/ForestLitter-R29/selection.json) 中的三组 Fallen Leaves 及一组 Fallen Leaves And Twigs。使用已有本地扫描，源图与丘陵正式包保持原样。17 个叶片轮廓构成弯曲表层，扫描薄层使用淡出的不规则边界。材质按各扫描的线性亮度中值统一对比度，使用暗褐、赭黄与少量浅蜜色，随 WeatherWetness 改变反射与明度。
- [入口点表](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA23/approach.json)共 351 组。顶点投射到 V18 地形与 V6 铺石，取二者上表面。沿用关卡原有 HM_A19_EntryDrift 实例，换用 SM_HM_A23_Entry。每个模型有三级手工生成的 LOD。
- 随机区由 [HedgeMazeDungeonGenerator](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 的地表布置完成后调用 [HedgeMazeLeafLitter](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp)。读取实际的道具变换、地面格、泥床、墙芯和路沿，以布局种子和独立随机流生成候选点。避开门口、分流庭院石环和三路镶边，按优先级与距离过滤后写入最多 16 个 HISM 池。泥地按三块 V18 高程网格及实际旋转贴合，起伏大的区域只保留小簇或跳过。新增装饰不参与碰撞、导航和投影，专用服务器跳过。无逐叶 Actor 或 Tick。路沿恢复 V13 同源素石，停用 A20 静态散叶池，保留 V22 空中飘叶与 V11 老藤拱。

## 调整与重制

[recipe.json](recipe.json) 管理随机区的 4 类形态，各有 4 款。Edge 贴边，Pocket 积堆，Fan 薄散，Crumb 零星。默认每次生成上限 4200 组，实际取决于地图。wind_xy、scale、seed_salt 控制风向、尺度和局部抽取。edge_chance、wall_chance、corner_chance、object_chance 和 sparse_chance 分别调节石沿、墙根、凹角、配角物件和散叶。shapes.feet 采用局部中心 XY 和底座半宽半深，单位 cm。主题庭院底座按 [提取值](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA23/t1_bases.json) 合并到正式配置。主凳、火盆等优先尝试，保留路径避让。正式 catalog 的 leaf_litter 由 publish.py 同步，静态入口另需重制网格。

1. 源目录为 [PlanA23](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA23/)，含 Autumn.blend、Meshes、kit.json、palette.json、soil-grid.bin、t1_bases.json 与 approach.json。新一轮先换独立批次并保存改动前原件。UE 无界面运行 [inputs.py](inputs.py) 取得正式关卡锚点。系统 Python 运行 [palette.py](palette.py)，Blender 5.1 后台依次运行 [support.py](support.py) 与 [build.py](build.py)。
2. UE 5.8 Python commandlet 运行 [author.py](author.py) 导入专用贴图与网格并创建 [秋叶材质](autumn.ush)，再以 [level.py](level.py) 更新入口。编译 FPSGAMEEditor。[publish.py](publish.py) 仅合并本功能相关的目录字段。工程入口 D:/FPS3D/FPSGAME/Content/ 联接至 F:/FPSGAMEData/Content/。正式包 /Game/Dungeons/HedgeMaze/PlanA23/，使用者为 /Game/GameMaps/Design/L_HedgeMaze_Subject 和 [hedgemaze_catalog.json](../../../../Content/ColdSteelData/hedgemaze_catalog.json)。
3. [批次与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA23/)含 meshes.json、texture_import.json、map.json、bindings.json 和 static_input.json。[Before](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA23/Before/) 保留 V22 地图、目录及生成器三份源文件。如需恢复，按差异还原 V22 对应字段、入口绑定和生成器调用，保留此后其他改动。新增 HedgeMazeLeafLitter.h/.cpp 与 V23 资源为独立文件，可留库。NAS 待备份。
4. [FPSGAMEEditor 构建记录](../../../../Saved/BuildEditor/build-20261215-135757.log) 返回成功。本轮未启动游戏，未拍摄、测试或验收。
