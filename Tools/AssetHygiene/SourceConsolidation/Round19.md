# 手枪制作入口和旧版恢复

本批 PistolCloseout-20261231-2333，自 2026-12-31 开始。按物品表中 weaponType 为 pistol 的项目逐枪登记，含四把自动或半自动手枪和两把左轮。仅以各枪完成回执及唯一台账为核销依据。

## 正式制作

从工程根执行 `python -B Tools/AssetHygiene/SourceConsolidation/Round19/export_current.py HG01 M1911_Review_01`，替换编号和新的工作名。需 Python 3.11、NumPy、Pillow、Blender 5.1，部分作者步骤另用 SciPy 和项目音频工具。只生成独立工作副本，不发布或自动导入。

| 编号 | 生产索引 | 分支边界 |
|---|---|---|
| HG01 | M1911.json | N9、智能子弹追踪、死眼赏金。旧通用导入改管钢制扩展匣。聚合物 7 发和 10 发及六个追踪枪身使用 TightRounds 配方与 step11b。旧工序及不再适用的 step3c 只从备份追溯。 |
| HG02 | PitViper2011.json | 每种枪身按单持、左右手、混持和配对七种宿主分开。矢量和蛇咬保留各自检视及刻字来源。不以雕刻近似结果覆盖认可 FBX，旧 SI 基准仍保留。 |
| HG03 | G18.json | 保留 X13 R2 单持与混持、双持 MW19、追猎脉动六种宿主、50 发弹鼓和专属握姿。G18Bases/donor 用于 M1911 手部基准及转枪，不读旧工作副本。 |
| HG04 | DesertEagle.json | R13 单持与 R12 基础动作并存，保留金色子弹、霰弹手炮、左右手及 12 月 30 日瞄具。战术冲刺使用 ContactBasis/PitViper 的标定。 |
| HG05 | DanWesson715.json | 六发。R2 复建入口使用首版原始采样、时间轴、校准和音频，首版展示工程不参与。保留 BasiliskFull 和两手独立装填器资料。 |
| HG06 | RSH12.json | 五发。DW715 提供单持动作和 R2 校准。前握拔枪、五发转轮、四族握姿与加重、快拔等握把单独维护。保留 BeforeAuthored 和 R1 拔枪声音。 |

索引根为 SourceAssets/ProductionMasters_20261228/PistolEditions，主输入位于 F 盘 FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolEditions。FData 表示 FPSGAMEData 下的相对路径。其余相对路径从正式工程根取回。按 UE 包全路径区分同名文件，文件键的短散列只用于消歧，归档和读取都以完整 SHA-256 为准。

Models 保存从定稿 FBX 取回的基础网格场景、骨架、权重、形态键和材质槽。Motion 保存完整采样姿态、时钟、音频 PCM、图标与安装绑定。原包负责原生 LOD、通知、材质、碰撞与特效。不能整目录回灌。第一人称、第三人称与 AI 的装配方式各有区别，AI 经 AssembleWorldGun 按实际已安装部件分流。炮塔受 IsLongGun 限制。V10 以手部基础绑定和当前宿主为准，不按包名判版本，未改动 M4 手套储备。

## 原件与证据

F 盘 FPSGAMEData/RetiredSources/待转存NAS/武器/手枪 下每枪的批次目录包含 Originals、Inputs、Master 和逐项回读清单。先后重建的核对记录保存在 ArtProduction/StorageLayout/PistolCloseout-20261231-2333。归档中 Authors/report.md 是隔离前的分枪交接记录，最终处置见 change-set、move、eligible、completed 和 ledger 回执。各枪重建时需同时保留声明的跨枪输入。全部材料由用户自行转存 NAS。
