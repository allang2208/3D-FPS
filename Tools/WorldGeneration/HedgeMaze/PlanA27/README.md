# 树篱迷宫 V27 · 实体叶丘

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [V26](../PlanA26/README.md) · [V26 / V27 同机位审片](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA27/index.html)

## 美术处理

借鉴矿洞藏宝库的 [金币丘](../../QuarryCavern/TreasureVault/author_gold_coin_pile_v2_blender.py) 和 [单次高度偏移](../../QuarryCavern/TreasureVault/import_treasure_vault_ue5.py)。沿用本项目已归档的 Quixel Assorted Dried Leaves 与 17 种单叶轮廓。没有引用矿洞的金币模型、金属高光或专属灯光。

- [几何](build.py) 在靠墙侧形成高脊，向砖面收成多段不规则坡脚。静态区落点逐顶点投射，随机区沿用已定位的墙根、石沿和摆件锚点。主叶带参考范围 180 × 70 cm，脚边与转角积叶 91 × 61 cm。静态前庭根据石凳、火盆和内角单独调整高度，随机区由四款主堆变体和原 PCG 点位控制。数值是制作包络，生成结果随种子和视角变化。
- [烘焙](bake.py) 将 1,526 片卷曲干叶压成一组 144 cm 周期纹理，色彩与高度、法线 XY 与粗糙度和遮蔽各占一张 2048 × 2048 贴图。底层沿坡面取样。[材质](autumn.ush) 在近处使用单次高度偏移，3.5 至 10.5 米间渐隐，掠射角压低偏移。形体高度来自实体几何。
- 表面叶片按叶丘实际三角面求支点与切面，单独折脊和卷边。按完成后的几何用多方向短射线计算局部遮挡，写入每个顶点，随风向配置、干湿和叶龄形成颜色层次。外侧的扇形薄叶和零散片保留真实轮廓。V27 第二次修整放缓凳脚两侧的收坡，补充了遮挡变化。
- 使用一个不透明材质槽容纳两层，保留 16 个随机 HISM 池和 14 个固定分区。主堆四级网格按包围球尺寸切换，避免在正常距离直接切换为平面贴片。各款积叶的三角面规模和薄片轮廓与矿洞单座十万面金币山差异明显，本批保留手工 LOD，不启用 Nanite。未增加逐叶 Actor、Tick、导航、碰撞或动态阴影。

## 成本记录

下表按同类网格每款各取一次，固定区为全部分块之和。依据 [V26 制作记录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA26/kit.json) 和 [V27 制作记录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA27/kit.json)，不代表相机视锥内的实际三角面数。

| 网格 | V26 近景 | V27 近景 | V26 最远档 | V27 最远档 |
| --- | ---: | ---: | ---: | ---: |
| 墙边叶带四款 | 23,204 | 17,020 | 3,532 | 3,332 |
| 转角与脚边四款 | 11,316 | 10,044 | 1,628 | 1,988 |
| 固定入口及前庭 | 773,764 | 598,988 | 116,072 | 114,296 |

两类主堆最高精度合计减少约 21.6%。最远档的转角模型保留了承托几何，面数有所增加。材质新增两张贴图和近景额外取样，未测 GPU 时间或帧率，不能据面数估算性能收益。

## 位置和恢复

- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA27/) 收纳 Autumn27.blend、Meshes、kit.json、approach.json、bake.json 和两张压实层贴图。[批次与原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA27/) 中 Before 保存 V26 地图和目录，原网格与材质均留库。NAS 待备份。
- D:/FPS3D/FPSGAME/Content/ 联接 F:/FPSGAMEData/Content/，正式包 /Game/Dungeons/HedgeMaze/PlanA27/。使用者为 /Game/GameMaps/Design/L_HedgeMaze_Subject 和 [hedgemaze_catalog.json](../../../../Content/ColdSteelData/hedgemaze_catalog.json)。恢复时以 Before 为基准合并叶层的网格、目录版本与参数，以及入口地图的 14 个网格绑定，保留其他并行修改。
- [stage.py](stage.py) 生成独立工作目录 Work/HedgeMazeCamp/A27Stage，地图、目录和本批目标包隔离。Blender 5.1 执行 bake.py、build.py。UE 5.8 执行 [author.py](author.py)、[level.py](level.py)，[stage_catalog.py](stage_catalog.py) 合并副本配置。[publish.py](publish.py) 按回执、占用状态和源文件摘要限定正式发布范围。再次制作时使用独立批次和新副本。
- [warm.py](warm.py) 以独立宿主的后台连续帧拍摄 1920 × 1080 原片。黄昏 73109，日光 32861，每组 24 个机位。BeforeDay、BeforeWarm 对应 V26，FinalDay、FinalWarm 对应最终 V27，Day、Warm 为 V27 修整前的工作片。[对比页](album.py) 仅配对相同机位、视场角、照明设置和种子的 V26 及最终 V27。场景使用临时审片灯光，未加载玩家存档，未验证实时游戏、多人或帧率。
