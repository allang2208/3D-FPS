# 第一人称衣袖和裙摆同时工作时的开销

建议保留 JumpSmoothing02 的 120 Hz 平滑。三款法袍低头并做跳跃动作时，可直接计时的双袖、惯性控制、腿靴包络采样和细褶平均增加约 0.0036 ms。更值得关注的是蓝袍本来就有的整裙 Chaos 计算。

## 测试条件与覆盖范围

- UE 5.8.4，Editor Development，i7-13700K，RTX 3080 Ti，D3D12，1920×1080。旧版为用户已经认可蓝袍袖口的 JumpSmoothing01。两组都保留蓝袍 R3 和它的起跳平滑。旧版的星曜、观星用原定制袖口响应，跳过新增裙摆惯性驱动，蓝袍低头细褶走之前的可变步长分支。新版启用推广后的全部平滑。使用同一构建内的旧分支，未重编历史版本。
- 取当前装备表里的 Jason 与 Kaitlin 本人裙摆和 M4 袖型，使用实际 M4A1 起跳片段、绑定材质、袖口驱动、裙摆碰撞与 Chaos 模拟。按同一合成步态和 650 cm/s 起跳速度，模拟一次走动、起跳、腾空、落地与恢复。相机俯视 79°，视场角 96°。两件胸铠只测软布裙摆，硬甲袖未启用动态解算。五款不能同时穿在一名玩家身上，各行独立。
- 两版分别维护模拟状态，按帧交替先后次序，四轮。主测试 24,840 对，涵盖低头 30、60、120、144 FPS 和略向下 15° 的 60 FPS。深俯视 60 FPS 额外每隔一帧绘制同机位两版。均预热后计时。逐帧记录单位为微秒，下表均为毫秒。
- 两种体型均记录到两袖使用的 36 个图元参数、裙摆动态粒子和运动差异。蓝袍低头细褶权重达到 0.999 以上。计时外分别移除衣袖和本人上衣，十套组合均有画面像素变化。未将隐藏衣服当成有负载的样本。
- 在独立的离屏场景中同步执行衣物计算。CPU 合计包括实际双袖更新、裙摆起跳控制、Chaos 上下文准备、同步、解算、数据写回、三件法袍的 64 点包络采样、蓝袍材质细褶。游戏内可并行的 Chaos 在本次逐项计时中串行执行。合计不包含游戏世界、角色移动、全身动画、完整裤靴材质写入、AI、多人同步、加载和主线程等待。不能把它当作游戏整帧时间，也不能将 GPU 和 CPU 毫秒相加换算为掉帧数。

## 主测试结果

按每款两种体型各 360 帧等权汇总。驱动部分含双袖、裙摆速度控制、包络采样和蓝袍细褶，未计整裙 Chaos。胸铠仅有新增的裙摆速度控制。CPU 合计包含上面列出的同步衣物计算。GPU 为 M4、手、袖和本人上衣的整次离屏绘制。

| 低头 60 FPS | 粒子数 | 旧驱动 | 新驱动 | 旧 CPU 合计 | 新 CPU 合计 | 旧 GPU | 新 GPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| 蓝色法师长袍 | 1920 | 0.0862 | 0.0895 | 8.281 | 8.232 | 7.043 | 7.014 |
| 星曜大法师法袍 | 660–664 | 0.0646 | 0.0687 | 1.896 | 1.888 | 5.424 | 5.342 |
| 观星秘学者长袍 | 576 | 0.0675 | 0.0710 | 1.683 | 1.694 | 5.443 | 5.370 |
| 苍穹秘典胸铠 | 578 | 0 | 0.0039 | 2.005 | 2.010 | 5.487 | 5.513 |
| 密陵守卫胸铠 | 572 | 0 | 0.0043 | 4.021 | 4.000 | 6.543 | 6.502 |

三款法袍低头 60 FPS 共 2160 对 CPU。双袖平均 0.06135 → 0.06179 ms。新增裙摆惯性控制平均 0.00337 ms。驱动合计平均 0.07276 → 0.07640 ms，P95 从 0.1035 到 0.1058 ms。只看起跳的前 160 ms，驱动平均增加 0.00467 ms，落地阶段增加 0.00550 ms。

| 三款法袍低头 | 旧驱动均值 | 新驱动均值 | 旧 CPU 合计均值 | 新 CPU 合计均值 | 旧 CPU 合计 P95 | 新 CPU 合计 P95 |
|---|---:|---:|---:|---:|---:|---:|
| 30 FPS | 0.1012 | 0.1045 | 4.621 | 4.575 | 12.099 | 11.974 |
| 60 FPS | 0.0728 | 0.0764 | 3.954 | 3.938 | 12.688 | 12.814 |
| 120 FPS | 0.0468 | 0.0488 | 2.122 | 2.109 | 5.039 | 4.989 |
| 144 FPS | 0.0435 | 0.0457 | 2.175 | 2.170 | 5.111 | 5.055 |

上述帧率是喂给解算的动作时钟。120 Hz 是袖口固定步长、裙摆平滑与蓝袍细褶控制频率。整裙按各自的 Chaos 设置计算，未强制全裙每秒执行 120 次完整模拟。

- 主测试里，蓝袍 Jason 的 CPU 合计均值从 5.231 到 5.142 ms，Kaitlin 从 11.331 到 11.322 ms。两款体型的直接驱动分别只增加 0.00331 ms。三袍合并的 P95 主要反映蓝袍较慢的样本，不能代表星曜或观星的单独表现。
- 低头 60 FPS 三袍共 1080 对 GPU，平均从 5.970 到 5.909 ms，P95 从 8.499 到 8.649 ms。两版交替绘制时标记相机切换，避免相互使用时间历史。各套同一画面立即重绘的时间差绝对值中位数为 0.216–0.934 ms。新旧差异没有超出这一波动量级，不能认定 GPU 变快或变慢。此项不测连续时序拖影。

## 交换组件和平视对照

第二轮不执行场景捕获。用相同的三款法袍、两种体型和动作，以 60 FPS 分别做旧版对旧版、交换组件后的新旧版低头对照，以及真正平视 0° 的新旧版对照。每项六轮各 3240 对，共 9720 对。其中旧版对旧版用于估算测量波动。平视时本人身体保持可见，蓝袍细褶权重为零。下面的时间仍是毫秒。

| 条件 | A 驱动 | B 驱动 | A CPU 合计 | B CPU 合计 | A 合计 P95 | B 合计 P95 |
|---|---:|---:|---:|---:|---:|---:|
| 低头，旧版 / 旧版 | 0.0667 | 0.0669 | 3.624 | 3.627 | 9.572 | 9.525 |
| 低头，旧版 / 新版 | 0.0676 | 0.0694 | 3.753 | 3.737 | 10.931 | 10.927 |
| 平视，旧版 / 新版 | 0.0623 | 0.0648 | 3.798 | 3.777 | 11.676 | 11.558 |

- 单看蓝袍，新版的细褶更新从平视 0.00199 到低头 0.01460 ms，增量 0.01261 ms。旧版从 0.00200 到 0.01422 ms。低头主要打开细褶，整裙在本人身体可见时已经运行，见[显示与调度](../../Source/FPSGAME/Characters/FPSOutfitRobeCloth.cpp)。两组使用相同轨迹，平视与低头按场次先后采集，不能把两个场次整裙时间的差全部归因于相机角度。
- 交换组件后，蓝袍 Jason 的低头衣物同步计算从 4.855 到 4.830 ms，Kaitlin 从 10.273 到 10.235 ms。两轮都显示 Kaitlin 负载较高。两者都有 1920 个粒子，粒子数不能解释这一差距。两版的计算主要都在原有 Chaos 模拟。未用这次数据推定具体碰撞约束或显卡渲染通道有故障。
- 保留现有 120 Hz。若要优化，先在正式场景区分蓝袍 Chaos 工作线程耗时、游戏线程等待和当帧写回，再讨论代理碰撞与解算预算。没有证据表明降低双袖频率能解决这部分大头。暂不更改材质、碰撞、频率或运行逻辑。

## 数据与复作

- [主测试统计](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together02/jump/cost_us.csv) · [逐帧数据](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together02/jump/combined.csv) · [活动参数与重复计时](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together02/jump/active.csv) · [日志](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together02/render.log) · [构建](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together02/CombinedCost02.json)
- [对照统计](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together03/jump/cost_us.csv) · [逐帧数据](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together03/jump/combined.csv) · [日志](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together03/render.log) · [构建](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftRobeViewR1/JumpSmoothing02-Cost/Together03/CombinedCost03.json)
- [队列入口](../../Tools/GarmentLab/Wardrobe20261226/SoftRobeViewR1/CombinedCost/run.ps1) · [离屏场景与计时](../../Source/FPSGAME/Development/ViewClothTiming.inl) · [统计脚本](../../Tools/GarmentLab/Wardrobe20261226/SoftRobeViewR1/CombinedCost/summarize.py)。通过 BlueCuffReview 的显式 ViewClothCost 参数运行，默认游戏不调用。主测试用 `-Rounds 4`，对照用 `-Counter -Rounds 6`，每次提供新的 `-Take`。输出在 `Work/BlueMageCuffR3/<Take>/jump`，将这个目录传给统计脚本。原始 CSV 中 down 为 1 表示深俯视，0 表示各场次的对照视角，2 表示旧对旧。按 item、body、hz、down、run、frame 匹配，version 0/1 区分先前与当前逻辑，旧对旧时仅区分实例。未抽样的 GPU 列为 −1。主测试与对照均完成编译及模块链接。未发布新衣物资产。
- [JumpSmoothing02 的范围与恢复](SoftRobeViewR1.md#起跳平滑-jumpsmoothing02)。分析不改变游戏开关默认值。
