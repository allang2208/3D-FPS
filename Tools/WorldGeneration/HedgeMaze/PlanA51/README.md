# V51　树篱垂藤色调、枝梢厚度与贴墙遮蔽

[制作索引](../../../../Docs/Production/README.md) · [上一版布置](../PlanA50/README.md) · [正式发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA51/published.json) · [编辑器构建](../../../../Saved/BuildEditor/build-20261217-184926.log)

## 美术范围

- 保留 V50 的植株位置、16 种剪枝组合、随机选择、叶片数量、四级几何、横向轮廓和根部。沿墙外法线局部推开枝梢。常规主藤和横枝最多增加 13.5 cm，窄枝最多增加 4 cm，已经突出较多的叶尖不再继续外移。原墙芯、门柱、灯笼、碰撞和全局曝光不变。
- [枝叶着色](ivy.ush) 将成熟内叶压向冷深绿，外翻叶尖偏黄绿，叶片透光和湿润响应继续保留。藤叶与背衬相互遮挡的估算参与顶点明暗计算。
- [建模脚本](build.py) 按高细节网格的叶片投影范围和离墙深度离线烘焙 16 个遮蔽区域到一张 512 × 512 贴图。遮蔽属于接触暗部，跟随生成时的藤蔓位置，不模拟随太阳方向移动的实时阴影。

## 接入和预算

[生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 与 [FVineRuns](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 生成藤蔓时记录各束的宽度、高度与位置。每段不透明树篱墙根据同一墙面上的重叠面积保留最多 3 个投影。门套、柱身和石质拱腹沿用原有材质。每个接收墙段 15 个实例浮点数，未增加独立投影组件或逐帧扫描。[墙面着色](relief.ush) 在顶点阶段映射坐标，像素阶段仅在相应区域采样，随藤蔓剔除距离提前淡出。

[固定区](level.py) 使用原有 310 组藤蔓的变换，在原地图的 234 段墙面中给 156 段与藤蔓重合的墙面写入投影数据。[地图回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA51/map.json)

## 文件与恢复

- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA51/) 包含 HM51_EnglishIvy_Cuttings.blend、Meshes、T_HM_A51_Shade.tga、kit.json、origins.json。
- 使用 [stage.py](stage.py)、[author.py](author.py)、[bind.py](bind.py)、[level.py](level.py) 和 [publish.py](publish.py) 在私有宿主制作后发布。正式包在 /Game/Dungeons/HedgeMaze/PlanA51，配置为[迷宫目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)，固定区为 /Game/GameMaps/Design/L_HedgeMaze_Subject。沿用 ivy50_0 至 ivy50_15 资源键，新增 wall51_receiver。
- [V50 回退原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA51/Before/) 按相对路径保存地图、目录、生成器和 HedgeMazeGardenArt.h。回退时仅合并本次改动，保留后续并行工作，再构建 FPSGAMEEditor。NAS 待备份。
- 本次按开发范围完成制作、材质与模块编译和发布，未启动游戏、截图或采样。V50 的旧图不代表 V51 的效果。
