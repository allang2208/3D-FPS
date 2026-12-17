# 树篱迷宫 V32 · 石盆清水与月光骸骨庭院

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) · [编译记录](D:/FPS3D/FPSGAME/Saved/BuildEditor/build-20261215-214917.log) · [发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA32/published.json)

## 场景与资源

- 入口关卡 `/Game/GameMaps/Design/L_HedgeMaze_Subject` 的 `HM_T1_GothicFont_SE` 与随机房间 `cloister_font` 共用 V12 石盆的独立副本。只换第 2 号水面材质槽，沿用原浮雕、石材、碰撞。按[已认可的 Clearwater 方案](../../../../Docs/Fluids/native-all-water-20260926.md)，从 `M_FountainWaveWaterV3` 和 `MIC_FountainWaveWater` 派生支持实例化的迷宫专用 SingleLayerWater 材质。保留谱波和浅水折射，去掉射流落点波，WaveHeight 设为 0.23，保留两组短波。未改罗马喷泉、主神空间或全局水体。
- 月光骸骨庭院按 `ossuary_pavilion` 选择房间，不依赖种子或房号。取消通道两侧各一张凳子，保留三路分流庭院的四张石凳。动态落叶仍从当前摆件取样。九处祭烛使用 `ossuary_court_votives`，暗道沿用 `ossuary_votive_candles`。每组九支，含青铜盘、蜡池、挂蜡、焦芯、独立相位火苗。一组共用一个材质，手工三级网格 20,100 / 6,816 / 1,596 三角面。石亭四角各用一个无阴影近场灯，随原有灯光管理休眠。原吊灯光源升至 351 cm，收低石台青色补光。
- [Meshy 组合原件](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshyTheme01/Meshy_AI_Gothic_Crypt_Ruins_20261214_texture_remesh_quad.glb) 已带 `remesh_quad` 后缀，当前素材目录未找到更早未重拓扑高模。按原索引提取亭子，不焊接、不减面、不重展 UV。原始顶点法线和 UV0 随模型导入，UV1 仅标记灯具。原图三张 4096² PNG 保留，底色 BC7、法线 BC5 在 UE 翻绿、线性 MR 按 G 粗糙度和 B 金属度读取。石面局部叠加本迷宫石门柱微法线，吊灯以原贴图明度和灯罩区域控制发光。
- `SM_HM_A32_PavilionOriginal` 保留原件比例，按原布局占地统一换算至 5.8 m 宽并将轴心归至底部中心。`SM_HM_A32_MoonCourtPavilion` 是生成器所用版本，保留同一套 62,570 三角面、原台阶与四拱，只把吊灯上移 103 cm 并缩短吊杆，按源坐标估算台面上方净高约 2.1 m。两版均保留完整 Nanite 输入与回退比例，使用与各自网格相符的复杂碰撞。没有改动其他墓园模型。

## 制作与恢复

- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA32/) 包括 `Pavilion.npz`、`original.json`、`MoonCourt.blend`、`Textures`、`Meshes` 和 `models.json`。本目录的 [extract.py](extract.py) 直接读取 GLB 数据块，[build.py](build.py) 供 Blender 5.1 后台导出。原版与庭院版仅有灯具摆位区别。
- [stage.py](stage.py) 建独立工作副本 `Work/HedgeMazeCamp/A32Stage` 并保留修改前原件。[water.py](water.py) 和 [author.py](author.py) 用该副本的 UE Python commandlet 制作水材质、4K 资产、[石亭](pavilion.ush) 和[祭烛](votives.ush)。[level.py](level.py) 写入口关卡，[stage_catalog.py](stage_catalog.py) 写生成器目录。[publish.py](publish.py) 只发布清单内的包和对应地图、目录。
- 正式 `D:/FPS3D/FPSGAME/Content/` 联接 `F:/FPSGAMEData/Content/`。新增 `/Game/Dungeons/HedgeMaze/PlanA32/` 下 11 个包。配方在 `Content/ColdSteelData/hedgemaze_catalog.json`。恢复 V31 可按[原件目录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA32/Before/)的相对路径合并还原地图、生成目录与 `HedgeMazeDungeonGenerator.cpp` 并重编 FPSGAMEEditor。若有后续工作先合并相应差异，保留新增资产。未运行实机、截图或联机测试。NAS 待备份。
