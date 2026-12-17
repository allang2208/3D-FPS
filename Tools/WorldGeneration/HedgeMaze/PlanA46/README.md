# V46 · 连续树篱与近景枝叶

[制作索引](../../../../Docs/Production/README.md) · [上一版 T3](../PlanA45/README.md) · [模型制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA46/) · [发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA46/published.json)

## 墙面和开口

- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 先登记全部门洞，再按可走格子的相邻关系逐面出墙。[FWallCuts](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 用半格坐标索引门肩和第一段回墙，不依赖房号、种子和遍历次序。保留 320 cm 网格、960 cm 高度和墙芯。统一面层沿局部 X 取 −15.7 cm，直墙每格使用一整件，交点只由一侧生成圆角。内角各退 24 cm，外角绕空格转过 90°。
- [门套与转角](build.py) 使用同一端点。普通门在石柱背后收窄，338–425 cm 高度内平滑回到通道墙面。普通门只在柱后保留低矮侧挡，圣泉与日晷保留封闭拱顶、原通行轮廓与碰撞。门套接管通道前 200 cm，首段直墙只铺余下的 120 cm。固定入口单独过渡到 249.3 cm 半宽的旧通道。保留原有藤门、门灯和暗道专用雕花门框。
- 通道装饰柱只出现在转角和门口以外的直段，避开门心 540 cm 范围。柱心沿向外法向置于网格面后 2 cm，两侧各留 62 cm 枝叶净空。路沿按柱脚两侧 52 cm 断开，[落叶](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp) 随分段宽度布置。室内不加通道装饰柱。
- 固定营地和过渡区由 [level.py](level.py) 合并同向旧墙片，裁去相交墙段内部的面。保留原碰撞和独立窗洞。旧墙面及端面 636 个，改为 234 个墙体实例、152 组枝叶和 160 组新梢，另换 83 块顶盖。[地图回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA46/map.json)

## 可见层和开销

| 范围 | 做法 |
|---|---|
| 墙身 | [世界坐标投影](relief.ush) 对齐已有扫描底色、法线及 ARH 高度。[静态顶点位移](offset.ush) 上限 1.58 cm，边界渐收至零。近景视差深度参数 2.45 cm，按距离和视角调整步数，6.3 m 后停止高度搜索，13.5 m 后像素底色只取一次样。 |
| 平视近景 | [三组实体小枝](leaves.py) 使用 V22 叶缘轮廓，分出叶柄、中脉折面、下弯叶尖和不同成熟度。沿墙连续改变疏密，位置随机流与房间布局分开。[叶片材质](spray.ush) 使用既有叶脉贴图和湿度，不用透明整片叠层。 |
| 墙冠和中景 | 两组高低不同的新梢与现有四种垂叶幕形成轮廓。新梢和小枝各含三级几何，近景小枝在 8.8–12.1 m 逐渐收进墙体，14.4 m 剔除。远处继续保留上缘轮廓。 |
| 批次 | 墙身、枝叶和顶冠按网格使用 HISM 实例。新增装饰不参与碰撞和逐叶投影，主阴影交给墙芯。专用服务器跳过装饰。无新增纹理、逐叶组件或逐帧蓝图。 |

[网格和几何层级](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA46/settings.json) 中的三角形数为制作数据。生成数量和剔除距离不代表实测的帧时或显存节省。

## 制作、发布及恢复

- [stage.py](stage.py) 使用独立工程 Work/HedgeMazeCamp/A46Stage 和改动前的 V45 文件。[build.py](build.py) 从 PlanA39 场景、PlanA37 开口与 PlanA22 叶轮廓生成 FBX 及 kit.json。[author.py](author.py) 导入网格与 LOD 并生成材质，[compile_surfaces.py](compile_surfaces.py) 编译两份完整材质。[bind.py](bind.py) 更新目录副本，level.py 保存私有地图。[publish.py](publish.py) 保留并发改动并将包、目录和地图发布。制作进程单独停用 SemanticSearch，不改正式项目插件配置。
- 正式目录为 /Game/Dungeons/HedgeMaze/PlanA46，14 个静态网格和 2 份材质。[目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 中两个旧墙片键共用 Course。成品地图为 /Game/GameMaps/Design/L_HedgeMaze_Subject。
- [V45 回退原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA46/Before/) 按工程相对路径保留目录、地图、生成器、GardenArt 和 LeafLitter。恢复时保留后来的独立改动，按同一版同步恢复上述文件并重新构建 FPSGAMEEditor。V45 资产原件仍在，NAS 待备份。
- [编译记录](../../../../Saved/BuildEditor/build-20261217-094303.log) 为 Win64 Development Editor。没有启动交互编辑器或运行游戏。画面、不同种子下的接缝与通行、帧时及显存由用户实机确认。
