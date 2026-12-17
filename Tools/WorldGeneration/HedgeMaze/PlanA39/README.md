# T3 沉陷圣泉迷苑 · 方池 Blender 母版

2026-12-16　[制作目录](../../../../Docs/Production/README.md) · [原概念与六机位](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA39/index.html) · [文件清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA39/delivery.json)

- [完整庭院](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA39/HM39_T3_SunkenSpring.blend) 以 V38 已打包庭院为布景。保留东西两端的 V37 藤门和门顶树篱、V6 砖面、V29 蕨草、V38 积叶。V35 火盆在 (−4.09, 5.65) 与 (4.09, −5.65) 米，火光和根部叶堆随之移动。以房间中心地坪为零点，X 轴为东西方向。
- [独立圣泉](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA39/HM39_Spring.blend) 保留石作、拼花、水面、水流、池边植物和碎石。方形池沿外边长 10 米，水面宽约 7.6 米。齐地压顶以下三层方形踏步，每级宽 40 厘米、下降 13.5 厘米。静水标高 −32.1 厘米，最下一级浸水，拼花基底 −66.1 厘米。中央石碗保留八角轮廓，分五组石作与铜件。水底十二瓣拼花为独立几何。
- [水面配方](spring.py) 按 7.5 秒的静帧生成。使用项目 SourceAssets/ClearwaterWater20260926/waves.json 的 48 条波、ClearwaterNative20260926/T_ClearwaterCausticsAtlas.png 的第 4 帧（从 0 开始）及 [V32 石盆](../PlanA32/water.py)的短波。池水和泉碗分别按 [喷泉](../../../Fluids/native_water_surface.py)与 V32 的每厘米光学系数换算为每米 Cycles 体积系数。水柱单独按重力曲线建模，落点驱动局部环波。Blender 使用固定时刻的折射与反射，未运行 UE SingleLayerWater、动态水花或交互。波谱来源与许可见 SourceAssets/ClearwaterNative20260926/production.json。
- [后台制作入口](build.py) 在 Blender 5.1.2 后台以 `--python build.py -- final` 保存整场与六张静帧，`--python build.py -- model` 单独写圣泉母版。[审图脚本](review.py) 首次接受原概念图路径，后续复用本批 00_Concept.png。沿用 [V36 网格工具](../PlanA36/carve.py)、[材质节点](../PlanA36/materials.py)、[渲染工具](../PlanA36/render.py) 及 V38 的 HM38_T6_Garden.blend。输入位置记录在[来源文件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA39/HM39_T3_SunkenSpring-sources.json)。
- 本批仅 Blender 提案。未写正式 UE 资产、地图或代码，未运行游戏。后续接入应单独区分 T3 与同样使用 font 的 T2，给下沉区预留真实地面开口。未创建 NAS 快照，可由本目录和 V38 母版重建。
