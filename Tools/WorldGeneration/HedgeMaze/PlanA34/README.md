# 树篱迷宫 V34 · 酒馆与商店室内的明暗层次

2026-12-15　[室内对照页](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA34/index.html) · [功能索引](../../../../Docs/Production/README.md) · [上一版](../PlanA33/README.md) · [四个正式材质包](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34/published.json)

## 参照怎么选

用户指的是建筑里面的布置、色调和明暗层次。本版参考酒馆一层的吧台与餐桌（本机 `Tools/WorldGeneration/VillageTavern/PolishV2_20261201/install_tavern_polish_v2.py`）、酒馆深木框和旧橡木（本机 `Tools/WorldGeneration/VillageTavern/PolishV2_20261201/import_v2_assets.py`）、[魔法商店的柜面、书架和铜饰](../../VillageMagicShop/apply_magic_shop_r10.py)，以及[商铺室内灯光](../../../../Source/FPSGAME/WorldGeneration/VillageInteriorLighting.cpp)。建筑外墙的反照率仅保留为 V33 的历史记录。

- [酒馆大厅](F:/FPSGAMEData/ArtReviews/HillsVillageTavern/PolishV2_1F_20261201/01_1f_entry_wide.png) 以吧台为视觉中心，左、右桌组有局部暖光，站立区和过道留出连续的空地。[门厅](F:/FPSGAMEData/ArtReviews/HillsVillageTavern/PolishV2_1F_20261201/07_1f_south_entry_console_bench.png) 的长凳和矮柜各自贴边，入口地面留白，柜脚和凳下明显暗于台面。
- [魔法商店](F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R11_ClipZFightFix20261203/Shots/04_1f_credenza_jar_basket_ladder.png) 以深色柜体衬托稍亮的门板，桌沿、泛黄书页、铜把手和烛火只占小面积。借用这种主次关系，保留庭院石材与冷月光。未更改城镇任何包，也未将室内曝光体积放入露天庭院。
- [UE 材质读数](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34/interior.json) 取正式实例的 StyleTint、Desaturate、CreviceDark、EdgeWear 和纹理绑定。酒馆深木框与旧橡木、商店柜体与柜门的 Desaturate 均为 0.16 和 0.14。输入相同单位灰，按对应材质染色与去饱和计算，酒馆主面相对深框约 1.44 倍，商店约 1.53 倍。该值描述同一柜体内的相对主次，不能直接当作整幅画面的对比度系数。

## 庭院接入

1. [落叶](autumn.ush) 使用已有上层高度、叶片翻折遮蔽、压实层高度及缝隙信息，分别控制明暗和色相。保留表层枯黄和暗层赭褐。入口与动态生成的叶丛共用 `PlanA28/Materials/M_HM_A28_DryLeaf`。方案没有重新铺撒，也没有改动几何或 LOD。
2. [石材](stone.ush)、[亭子](pavilion.ush)和[其他石构件](masonry.ush) 以模型各自的底部为基准，降低接地处和深缝的亮度，保留转角面较细的反光。亭灯玻璃保持青绿色。[烛盘](votives.ush) 加深底座，减少氧化铜的亮绿，蜡根偏暗，卷边、融蜡与火苗保留亮色。
3. [地牢生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 沿用原来十盏骸骨庭院局部灯和分流庭院两盏火盆灯。亭灯半径从 940 cm 收至 815 cm，台阶青色补光改为低强度中性冷灰，半径从 640 cm 收至 435 cm。烛盘的光照范围由 94 cm 调至 151 cm，配合更快的边缘衰减，留出照亮附近石阶、叶缘的暖光。四个壁龛火盆与分流火盆同步收色。原有草圃、石凳、灯具摆位、通道、生成种子及玩法保持原样。
4. 沿用原 0.25 秒客户端休眠更新，沿用 HM_GardenHour 的时间段，逆曝光混合夜间 0.78、白天 0.56。没有新增灯或逐帧遍历。控制台 `fps.HedgeMaze.CourtLighting 0` 还原这组灯的 V33 参数，`1` 启用 V34，仅切换灯光。

## 对照与恢复

[室内材质读取](interiors.py)、[表面统计](layers.py) 与 [对照页](board.py) 沿用 V33 提取的 UE 纹理及 16 组模型的 104,000 个 LOD0 表面点。[统计明细](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34/layers.json) 将历史室内截图的显示码值和迷宫线性材质亮度分开记录。日光下表叶与压实层的亮度中位数从 0.0818 / 0.0767 调至 0.0794 / 0.0542，比例约 1.07 → 1.46。黄昏与雨湿约 1.44。结果不含实际灯光、遮挡、雾与后处理，未运行游戏或拍摄新版截图。

[隔离制作](stage.py) 从 V33 原件建立 `Work/HedgeMazeCamp/A34Stage`。后台 [author.py](author.py) 写入 4 个材质，首次增加 LocalCm 输入时应待连线完成后重新编译。以完成连线后的保存和[独立进程读回](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34/readback.json)为准。[bindings.py](bindings.py) 读回四条材质链和源代码签名，[publish.py](publish.py) 保护并行改动并接入。正式 `D:/FPS3D/FPSGAME/Content` 联接 `F:/FPSGAMEData/Content`，包位于 `/Game/Dungeons/HedgeMaze/` 下 PlanA28/Materials、PlanA32/Materials 和 PlanA33。输入复用 [V33 表面样本](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA33/samples.npz) 与 [纹理导出](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/Inputs/)。恢复时按 [V33 备份](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34/Before/) 的相对路径合并四个包和生成器源文件，保留后续改动，重新编译 FPSGAMEEditor。NAS 待备份。

[FPSGAMEEditor 构建记录](D:/FPS3D/FPSGAME/Saved/BuildEditor/build-20261215-223026.log)。
