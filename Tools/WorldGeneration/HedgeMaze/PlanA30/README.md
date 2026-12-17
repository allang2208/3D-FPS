# 树篱迷宫 V30 · 日光积叶与黄昏草圃

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [V29](../PlanA29/README.md) · [26 组同机位对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA30/index.html)

## 作用范围

- [昼夜参数](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 接到迷宫生成器已有的 0.25 秒更新。读取本地 AFPSWeatherManager 的 NormalizedDayTime，换算为游戏小时。管理器尚未出现时降频查找。专服不读取材质、不写参数。使用每个世界独立的 /Game/Dungeons/HedgeMaze/PlanA30/MPC_HM_GardenLight，只有 HM_GardenHour 一个值，不改天气总表、全局曝光或关卡灯。
- [落叶](autumn.ush) 在清晨 6.1 至 8.1 小时之间淡入日光压暗，16 时后平滑减弱，17.95 时恢复原色。表叶和压实层都保留原来的 0.0305 线性底线。优先压高亮叶面，保留赭黄和叶脉，雨湿时收轻压暗幅度。
- [草本](herb.ush) 与[泥床](soil.ush) 只在傍晚提亮。16 至 17.85 时渐入，18.55 至 20 时淡出。优先照顾草根、低叶和泥床凹处，少量放松遮蔽，不加自发光。高亮叶尖受影响小，深夜恢复 V29。固定前庭和随机房间共用草本、落叶两套材质。泥床调整只作用于使用 V24 泥床的生成区。原榛灌木、树篱、砖面和静态地形保持原样。

## 审片

[离屏摄影脚本](warm.py) 从 V29 的 Final、Evening 直接读取坐标、角度目标、视场角、附加暖光及种子。独立副本按同样灯光和曝光连续预热，分别把材质时钟设为 12 和 18。日光 32861 有 17 张，黄昏 73109 有 9 张。最终图为 Noon 与 Evening，工作片 Day 与 Dusk 不参与对照。相机中没有运行实时天气或玩家玩法，不能代替动态昼夜切换验收。

[相同画面区域](framed_areas.py) 从 sRGB PNG 反解线性亮度，按固定矩形求平均，区域包含少量周边石面与泥土。日光三处积叶约降低 7.21% 至 8.57%，黄昏四处草圃约提高 11.63% 至 23.55%。[选区及数据](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30/framed_areas.json) 与[调色估算](grade.py) 口径不同。按 V29 原 263914 个面积采样点估算，干燥积叶线性 P50 从 0.09081 降至 0.08174，P95 从 0.14752 降至 0.11855。湿润线性 P50 从 0.08695 降至 0.08166。未测帧率、联机和实时天气。

## 正式位置及恢复

- 工程入口 D:/FPS3D/FPSGAME/Content/ 联接 F:/FPSGAMEData/Content/。材质使用原路径 /Game/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf、/Game/Dungeons/HedgeMaze/PlanA29/Materials/M_HM_A29_Undergrowth、/Game/Dungeons/HedgeMaze/PlanA24/Materials/M_HM_A24_Nursery。新建 /Game/Dungeons/HedgeMaze/PlanA30/MPC_HM_GardenLight。原场景和网格绑定无需变动。
- [stage.py](stage.py) 私有复制目标包，[author.py](author.py) 在独立宿主中接入参数并保存。正式提交使用 [publish.py](publish.py) 限定目标包、比对基线和保存摘要，保留其他并行改动。[V29 原件与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30/) 的 Before 中含原来三份材质、生成器头文件与实现。回退时按差异还原三份材质和时钟接入，再编译 FPSGAMEEditor，保留后来其他改动。NAS 待备份。
