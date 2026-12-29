# 玩家写实衣物 · 定稿与恢复

[制作索引](../../Docs/Production/README.md) · [标准工作流](../../skills/_shared/ue5-clothing-workflow/references/first-person-soft-cloth.md) · [联机与模型审计](SoftClothCloseout02.md) · [制作脚本](../../Tools/GarmentLab/Wardrobe20261226/)

## 当前版本

| 部位 | 选择与依赖 |
|---|---|
| 蓝袍武器袖口 | [R3](BlueMageCuffR3.md)，复用 R2 短内袖 23 套，保留原袖型和按版本选择的兼容材质 |
| 星曜、观星袖口 | [SoftRobeViewR1](SoftRobeViewR1.md)，每款 23 套。与蓝袍共用腕部约束，各自调色并分开控制材料参数 |
| 本人可见裙摆 | 上述三款与苍穹秘典、密陵守卫共五款。沿用原 Chaos 裙面。非布料甲片及独立垂带不参加这次软袖与跳跃控制 |
| 女性蓝袍与密陵守卫 | 本人、世界共四个 [R01 骨骼网格](PanelRetopo.md)。[Cover46](KaitlinHem01.md)、Hip02 和原守卫仍用于重建、回退与同版复测 |

武器袖口及本地细褶继续用 120 Hz 固定步长，保留旧动画、材质代码、世界衣物的可见性和距离策略。蓝袍袖口的[起跳诊断](BlueMageCuffR3-Takeoff.md)、[单件成本](BlueMageCuffR3-Cost.md)、[多款联合计时](JumpSmoothing02-Cost.md)和 R01 的[性能记录](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/PanelRetopo01/jump/times-ms.csv)适用于各自所注明的测量条件。实际客户端仍需结合实景检查贴身遮挡和同屏人数。

## 接入

- [正式装备表](../../Content/ColdSteelData/modular_outfits.json)中四个字段在[选择回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/PanelRetopo01/Selection/selection.json)分列，回退使用 [choose.py](../../Tools/GarmentLab/Wardrobe20261226/PanelRetopo/choose.py) 的归档模式，不用旧表覆盖当前配置。
- 正式包从 `/Game/Characters/ModularOutfit20260924/Wardrobe20261226` 加载。D 盘工程的 [Content](../../Content/) 映射至 F 盘正式库。Git 提供源码、着色器、制作工具、标准与装备配置。换机还需还原有使用许可的 Content、裁片源和[制作记录](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/)。[逐件路径、散列与 LOD](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/all-meshes.csv)用于对照本机恢复结果。
- 重建用的编织与缝制输入、分区补丁、运行时依赖及最终证据留在相应制作目录。检测截图、GIF、视频、测试档、单次采集、Cover42 试件和已替代的阶段说明转入下述隔离区。对照页面依赖同目录图像，恢复时按批次取回。
- 联机采集使用带 `Assert-FpsEditorRelease` 的正式构建队列，本机复测使用 V4.0。仅含 V3.5 队列的源码副本缺少这个放行入口，复测前需补齐兼容的构建工具与本机资产。不要绕过版本核对启动主客机。

## 可逆归档

2026-12-29，本批从 D、F 盘工作位置分别移出 15,209,277,291 和 1,637,707,439 字节，共 2,849 个文件、16,846,984,730 字节。此值为移走的文件逻辑大小，不含原位保留的成品或共享缓存。先前同盘暂存的 96 份读数已计入，未重复相加。

- [NAS 隔离批次](Y:/备份/trash/FPSGAME-SoftCloth-20261229-1454/)保留 `files.zip`、`manifest.json`、`verified.json`、`transfer.json` 及 `restore.py`。2,809 个原路径按 SHA-256 去重为 2,189 个文件内容，压缩后逐项读回。其余 40 份旧说明、联机记录和回执位于同批 `superseded`，映射见 `notes.json`。
- [归档回执副本](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/SoftClothRelease01/)放在隔离区外。要恢复一批，先在 NAS 批次目录执行 `python restore.py` 列出原路径，再将所需文件或目录的原始绝对路径作为唯一参数传入。已有文件跳过。恢复 `superseded` 中的单个文件按 `notes.json` 核对散列后复制到空闲的原位置。不要还原整张旧装备表。
