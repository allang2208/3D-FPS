# 蓝袍 R3 与软衣推广开销 · StockR3_01

**推荐先推广本地可见的第一人称软袖。** 对已有动态袖口，单套 R3 的 CPU 更新比原版平均多 0.021 ms。新增一套原本只有蒙皮的动态部位，应参考这次测得的完整开销，不能只按升级差值估算。全身和同屏人群应先确定动态部位、距离分级与预算。

## 实测条件

i7-13700K、RTX 3080 Ti，UE 5.8 Editor Development，D3D12，1920×1080。固定 60 Hz 姿势推进，R3 内部 120 Hz。M4A1 换弹 110 个姿势与符文剑挥砍 108 个姿势，预热后各四轮，逐姿势交替原版与 R3 的顺序，同一姿势在下一轮反序。每组 872 对，共 4,360 对 CPU，3,488 对 GPU。每四个姿势额外绘制一次刚测过的同版本画面，作为波动参照。没有在计时区间读回像素、录制视频或编码。

- 原版使用现役 SleeveR1 网格、原动态材质与双袖惯性。R3 使用 R2 收短内袖的网格、R3 织物材质与实际双臂驱动，含控制点求解、材质参数及图元数据写入。计时不含完整换装、异步载入、骨骼动画评估、渲染线程耗时或游戏主线程的其他工作。
- 单套全景和跟腕近景沿用 R2 机位。4 套和 16 套另用固定网格排列，每套独立骨架组件、左右袖、材质实例与求解状态，动作错开，锁定近景 LOD，只绘制衣袖。隐藏组测停止模拟后的持续调用，不含首次隐藏和恢复。压力组不代表四名或十六名完整角色，也未模拟多层躯干、裙摆、膝盖或人与人接触。
- [换装入口](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp) 限定本地玩家的第一人称装备，专用服务器禁用此组件的 Tick。当前 R3 只在蓝法袍武器视模路径下使用。隐藏后 [袖口驱动](../../Source/FPSGAME/Characters/FPSOutfitSecondaryMotion.cpp) 会清状态并跳过后续求解。武器预载、双持或动作过渡可能使组件数与衣服件数不同。

## 结果

单位为毫秒。CPU 是每组全部双袖的一次更新，GPU 是围住整次离屏绘制的时间戳之差。只在同一行比较两版。CPU 与 GPU 可并行，不能相加推算帧率。

| 负载 | 原版 CPU 均值 | R3 CPU 均值 | CPU 增量 | R3 CPU P95 | 原版 GPU 均值 | R3 GPU 均值 | GPU 均值差 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 单套固定全景 | 0.0448 | 0.0659 | +0.0211 | 0.0883 | 5.647 | 5.719 | +0.073 |
| 单套腕口近景 | 0.0487 | 0.0681 | +0.0194 | 0.0935 | 7.523 | 7.498 | −0.024 |
| 4 套活动 | 0.1651 | 0.2303 | +0.0652 | 0.3376 | 5.228 | 5.335 | +0.107 |
| 16 套活动 | 0.6634 | 0.8128 | +0.1494 | 0.9440 | 5.459 | 5.458 | −0.001 |
| 16 套隐藏 | 0.00050 | 0.00057 | +0.00007 | 0.00080 | 未绘制 | 未绘制 | — |

单套全景 CPU 增量约占 60 FPS 单帧预算的 0.13%，16 套 R3 完整 CPU 更新约占 4.88%。这两个比例仅用于对照帧预算，不是整机 CPU 使用率。单套 R3 的 CPU 均值在换弹和挥臂中分别为 0.0657、0.0660 ms。16 套不是当前默认的激活数量。

## 对 GPU 的判断

单套全景 GPU 均值差在四轮中分别为 −0.175、+0.047、+0.238、+0.181 ms。重复同版本同姿势的两次绘制，绝对差值中位数为 1.063 ms。全景 GPU P95 从 7.910 到 7.813 ms，P99 从 9.065 到 9.497 ms。没有发现持续的大幅增加，不能据此判定精确的 GPU 增量或排除偶发尖峰。

全景超过 16.67 ms 的绘制为原版 1 次、R3 6 次。合并四组可见测试与重复绘制，32 次超过该阈值，30 次集中在各动作内部按绘制序号每 255 次重复的位置，两版皆有。这一规律是采集后观察到的，原因未定位。主表保留全部样本。仅用于判断敏感性时，去除这些周期位置涉及的配对，固定全景均值差从 +0.073 变为 −0.017 ms。不能将离屏结果折算为地牢或丘陵实战帧率。

## 推广边界

- 先用其他两件同类法袍，保留可见性门控。不同装备复用材质逻辑和求解器，按实际穿用、持械与预载需求载入。23 套 R2 网格的未打包磁盘大小约 116 MiB，R3 另存三份材质约 0.19 MiB。这些是资产文件大小，不能作为显存驻留值。
- 全身优先限制同时更新的部位数量。只给近处可见且松垂明显的区域完整解算，普通远景回退简化形变与蒙皮。转向 NPC 与怪物前，需要使用实际全身样衣以及相同地图、人数、画质、镜头和战斗阶段测量。此处未实测生产地图、换装冷加载、低配硬件或第三人称人群。

## 证据和复作

[汇总 CSV](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/cost-summary.csv) · [各轮统计](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/cost-summary.json) · [换弹原始配对](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/reload/stock-vs-r3.csv) · [挥砍原始配对](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/swing/stock-vs-r3.csv) · [慢采样](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/spikes.csv) · [启动参数](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/capture.json)

[编辑器采集入口](../../Source/FPSGAME/Development/BlueCuffReviewCommandlet.cpp)与[计时分支](../../Source/FPSGAME/Development/BlueCuffCost.inl)仅在明确指定 `-PerfOnly -CuffPerfR3` 时启用新模式。构建队列复用已完成的兼容编译，见[回执](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/BlueMageCuffR3/StockR3_01/cost-build.json)。原始控制台日志已[归档](SoftClothRelease.md)。

用户要求复测时，从工程根使用 [measure.ps1](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/Performance/measure.ps1) 并传入新的 `-Take` 目录名与 `-Rounds 4`。运行 [summarize.py](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/Performance/summarize.py) 和 [spikes.py](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/Performance/spikes.py)，参数均为该轮输出目录。
