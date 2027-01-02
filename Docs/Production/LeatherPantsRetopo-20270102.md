# 棕色皮革裤 · 2027-01-02 分区重拓扑

物品 `ue_leather_pants`，制作版 `LeatherPantsRetopo-20270102`。沿用 RealisticCutV3 款型和当前 Wardrobe 的腰线、法袍内穿轮廓、靴型与材料。收束台账 `WR-LEATHER-PANTS-SRC/FIT/USE-R01` 及 WearableEditions 的 2027-01-01 读数保留为改前记录。本次 14 个包的当前身份、等级、来源散列改查[现役清单](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/Edition.json)。

## 生效范围

- Jason、Kaitlin 各有普通、短靴、高靴三件外穿和三件法袍内穿，共 12 个蒙皮网格。依据 [modular_outfits.json](../../Content/ColdSteelData/modular_outfits.json) 的实际出参，每个角色的 12 种鞋靴映射继续共用两种靴口。[穿戴组件](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp)按实穿裤型选择下身和法袍内层。本人及世界视角共享这条选择路径，不改上衣或其他装备。旧配对字典中仅作索引键的 12 个高模包原位保留，未覆盖历史主体。
- [物品表](../../Content/ColdSteelData/items.json)另取掉落和背包陈列两个静态网格。正式路径、图标、骨架、六槽材质、碰撞设置和已有穿戴配置保持不变。未修改玩法、库存、RPC、人物配置或游戏数值。
- [逐包前后明细](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/Levels.csv)按每个变体分别列出。下表为每件三角面数的范围，互斥穿法不累加。

| 版本 | 改前 LOD0 | 改后 LOD0 | 改后 LOD1 | 改后 LOD2 |
|---|---:|---:|---:|---:|
| 12 个穿戴变体 | 614,590–614,594 | 208,433–219,370 | 75,307–75,964 | 30,517–32,501 |
| 掉落 | 614,594 | 201,640 | 75,322 | 30,606 |
| 背包陈列 | 115,999 | 100,825 | 38,811 | 16,532 |

13 个原高密度主体的近景减少约 64%–67%。14 份正式包从 4,022,436,915 字节降至 958,461,375 字节。此处为正式包体积，未计制作源、恢复卷和 Trash。没有用包体变化推算帧耗。沿用传统三档细节，未改 Nanite 设置。

## 保形方式与保存结果

[分区解算](../../Tools/AssetHygiene/SourceConsolidation/LeatherPantsRetopo/panels.mjs)按胡桃棕皮、加强皮、斜纹布、里衬、蜡线与扣件分别处理，保护材质分界和轮廓极值。裤腰与裤脚保护带按每份网格原有形状锁点。[原生组装](../../Source/FPSGAME/Development/LeatherPantsRetopoCommandlet.cpp)从原角点复制 UV、切线框架和完整权重，避免向新身体投射。可分辨的 32 面针脚在近景保留两组线脊环和两端中心，重建埋入皮面的尖端。非标准端缝保留。三档均保留针位。扣件的近景三角形保留。

[保护带记录](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/ContactBands.json)按分区统计，12 个蒙皮网格共 237,627 个接触位置点无缺失，14 件的源坐标边界极值差为 0。背包与上衣的接触边界未改，未重写相关配对。未进行交互渲染、动作或游戏验收。

[正式回读](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/Release.json)记录 14 个包、42 个层级和 252 个分段。首张发布票中的 UE 保存与重新加载均成功，随后 Python 比较误将 Jason 的共享 LOD 阈值当成独立设置，票据以 WorkerError 结束。保留[差异原始记录](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/PolicyDiff.json)。按原包与新包实际绑定及共享策略散列重新核对，只有六个 Jason 的中、远级分别读取 `0.51 / 0.19`，与其旧版一致。其余穿戴分支读取 `0.32 / 0.125`，掉落和陈列分别读取 `0.25 / 0.085`、`0.30 / 0.11`。未重放发布。

## 制作与恢复

- [高精母体及解算输入](F:/FPSGAMEData/ArtProduction/SourceAssets/LeatherPantsRetopo-20270102/)中的 NativeHighSurface.zip 是含原生角点、骨架、蒙皮和材质的高模输入。PanelSources.zip 是独立配方输入和三档索引。二者均在 Content 外，仅供本地制作。后续配方须从上述母体分支，不可对已减面的正式包重复简化。
- 在 FPSGAME 工程根执行 `python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/LeatherPantsRetopo/restore.py restore LeatherPantsReplayR2`，需 Node.js 与工程内 meshoptimizer 1.3.0。工作名每次选未占用的新名称。该入口在空工作目录重做 14 套三档角点索引，不写正式资产。[独立复取](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/IndependentReplay.json)与原产出散列逐份吻合。
- [改前与定稿恢复卷](Y:/备份/FPSGAME_LeatherPantsRetopo-20270102/)按 Baseline、Inputs、SurfaceDependencies、Approved、Edition 分卷。取回审批版时按 Approved 清单中 Bake 下的 14 个完整包与 Edition.json 的实际包路径、散列逐件对应。仅在独立目录复取，需接入时按 V4.2 保护现场。Approved 中的旧版比较器只留历史依据，以 Edition 的修订及[当前工具](../../Tools/AssetHygiene/SourceConsolidation/LeatherPantsRetopo/)为准。
