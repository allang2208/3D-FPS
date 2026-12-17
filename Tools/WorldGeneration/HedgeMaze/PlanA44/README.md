# V44 · T3 沉陷圣泉样墙

[制作索引](../../../../Docs/Production/README.md) · [原计划](../PlanA43/wall-upgrade.html) · [Blender 可编辑样墙](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA44/HM44_SpringWall.blend) · [正式发布记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA44/published.json)

## 本批范围

按原计划前三阶段制作。随机种子中以 T3 主题和实际门位为定位依据，改动覆盖本房间墙面、两侧门套及接回原墙的第一段走廊。固定入口、营地、其他主题房和走廊后段沿用 V42。全迷宫 V43 调色和堆叶配色不变。新门套的普通开口版作为独立样件保留，第四阶段全量替换尚未执行。

- **接缝。** [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 为 T3 跳过旧墙面、门侧三层回转面和重叠拱顶。SM_HM_A44_Portal 将门肩、拱底、内外表面及走廊方向的转弯做成一体。其前脸左右边界距门心 320 厘米，走廊侧的转弯结束在纵深 200 厘米处，接回原 320 厘米墙段余下的 120 厘米。四个庭院转角的相邻两段各退 52 厘米，仅由一个方向放置圆角。直面、转角和门套保留原始精度，继续使用已有承重墙芯与栅门碰撞。保留原有藤门、门柱和灯。
- **材质和叶幕。** [bake.py](bake.py) 从 [V39 场景](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA39/HM39_T3_SunkenSpring.blend) 的 Dense clipped yew 节点烘焙 2048² 底色、切线法线和 RHM 三图。RHM 依次为粗糙度、基于叶色提取的相对高度和低频变化。对噪声使用周期坐标，保留原扫描纹理在 1 米内重复 0.42 次的尺度。光照、雾与天气由 UE 驱动。[export.py](export.py) 按完整枝叶簇提取 Cascade、Shelf 和 Crest，沿用原有 UV 和枝叶分区。新叶幕和冠部用 Nanite 实例。T3 拱门两面的攀藤保留来自 V39 的原组合。
- **墙冠。** 三种长短垂叶组与两种错层冠部分开抽取。每种冠部含前后主枝和一层后排新梢。前排名义跨度 2.84 米，每 3.2 米墙段约占 89%，另有位置和尺寸扰动。该数值是设计尺度，非实拍覆盖率。装饰随机数按墙段和布局种子独立生成，不参与拓扑求解。专用服务器不加载这些纯视觉组件。

## 工程与恢复

- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA44/) 含 HM44_SpringWall.blend、Meshes、Textures、kit.json 和 bake.json。Blender 5.1 后台使用 bake.py 和 export.py 制作。普通门侧件 SM_HM_A44_OpenJamb 未加入生产随机池。
- [stage.py](stage.py) 创建 Work/HedgeMazeCamp/A44Stage，独立宿主运行 [author.py](author.py) 后用 [bind.py](bind.py) 写入迷宫目录。[publish.py](publish.py) 仅发布九个网格、两份材质、三张贴图及 [hedgemaze_catalog.json](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 中八项运行引用。正式 UE 路径 /Game/Dungeons/HedgeMaze/PlanA44，下设 Meshes、Materials 和 Textures。D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。
- [FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261216-231140.log) 成功。[接入记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA44/bindings.json) · [改前副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA44/Before/)。回退至 V43 时，合并还原生成器和目录的本批差异，保留并行工作和新增资源，再编译编辑器。未创建 NAS 快照。
- 进入迷宫后，单机或房主使用 `fps.HedgeMaze.TeleportRoom T3` 到达样墙所在房间。本批未启动游戏、截图或执行验收。
