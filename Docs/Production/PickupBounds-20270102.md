# 拾取物专服碰撞与模型接入

本批 `FitDrop-20270102-01a2cd38` 接续 WR-DROP-R01、TF-SHARED-R01 及 [01a2cd38 收尾记录](CloseoutAudit-01a2cd38-20270102/README.md)。旧报告的补丁用于追溯，不要重复应用。当前入口为[拾取物逻辑](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp)、[离线半尺寸表](../../Source/FPSGAME/UI/ColdSteelPickupMeshBounds.inl)和[尺寸母表](../../SourceAssets/ProductionMasters_20261228/PickupBounds/Measured.json)。

## 专服碰撞

专服和客户端仍使用同一个 UBoxComponent，保留交互、物理、交易和存档逻辑。用现役模型的完整对象路径查找未缩放半尺寸，沿用各自的最小半尺寸和药剂高度缩放。只有专服使用表内读数，监听主机和一般客户端仍从已加载的可视模型取尺寸。已登记的模型在专服无需为了算碰撞而读取网格、瓶标和液体材质。

| 物品 | X 半尺寸 cm | Y 半尺寸 cm | Z 半尺寸 cm |
|---|---:|---:|---:|
| 粗亚麻布 | 15.326 | 9.443 | 3.864 |
| 加密帆布 | 15.627 | 8.035 | 4.195 |
| 熟制柔革 | 15.404 | 7.970 | 4.465 |
| 符纹秘丝 | 15.478 | 8.059 | 4.490 |
| 星银织锦 | 15.519 | 8.430 | 4.461 |

现役五种面料先按物品路径解析。旧存档里的空路径和木芯占位仍会重映射。只有未登记的面料使用旧兜底。保留独立的弹药与书册碰撞表、其他物品的原有处理路径、野战水壶的空瓶和剩余次数逻辑，不更改饮品数值、外观或角色握姿。

## 以后更换模型时

1. 从正式工程通过 [V4.2](../../Tools/Build/README.md) 运行[只读尺寸采集](../../Tools/AssetHygiene/SourceConsolidation/PickupBounds/refresh.py)。它只读取母表登记的正式包，写入新建的 `Work/PickupBounds-票号/Measured.json`。
2. 对照本次更换模型、尺寸和原包摘要。其他分支若有变化，先分开查明归属。新尺寸必须来自 UE 保存后的实际包，不能从建模软件的局部坐标推算。
3. 用[生成器](../../Tools/AssetHygiene/SourceConsolidation/PickupBounds/bake.py)写入新候选。下例从 FPSGAME 工程根执行。

```powershell
& ./Tools/Build/Invoke-UEPython.ps1 -ScriptPath ./Tools/AssetHygiene/SourceConsolidation/PickupBounds/refresh.py -Options @('-NullRHI')
# 将 $ticket 设为上一步返回的实际票号
$work = Join-Path $PWD "Work/PickupBounds-$ticket"
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/PickupBounds/bake.py "$work/Measured.json" "$work/ColdSteelPickupMeshBounds.inl" --content Content
```

4. 保留旧输入和恢复凭据后，将母表与生成文件一同切换，按项目队列构建 FPSGAMEEditor。更新登记时同步两个路径。此命令不会自行替换正式源文件或加载用户存档。

[本批恢复凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/FitDrop-20270102-01a2cd38/) · [专服改前备份和现役卷](Y:/备份/FPSGAME_PickupBounds/FitDrop-20270102-01a2cd38/WR-DROP-R02/)。各卷内按 manifest.json、verified.json 核对。项目模型的原始材质、骨架与回退包按各自分支单独保存。未运行 PIE、专服或主客机连线。

## 本轮两条模型分支

- [IT-DRINK-WATER-R02 · 矿泉水](WaterRetopo-20270102.md) 覆盖满瓶、半瓶、瓶壳、盖及液体。沿用 `mineral_water`、22 cm 瓶高、标签、材质、液面分件和动作。旧 IT-DRINK-WATER-R01 是高精度输入与历史发布记录。再次导出游戏模型请用新版四档入口。
- [WR-LEATHER-PANTS-LOD-R01 · 棕色皮革裤](LeatherPantsRetopo-20270102.md) 覆盖 Jason、Kaitlin 的基础、短靴、高靴及各自的长袍内穿裤，另有掉落和图标棚两份静态网格。每个体型保留原来 12 种鞋的选择关系，长袍内衬分别按原衣物的材料分区取用。旧穿戴索引保留高密度模型的历史绑定和原生重建输入。还原此次发布版要用新的制作与回退记录。
- [各网格优化前后面数](FitDrop-Meshes-20270102.csv)按正式包列出。不同姿态和体型互斥，不能将整表相加作为单帧面数。瓶身有透明分件，裤装随骨骼变形，两组沿用传统 LOD。没有改变 Nanite 全局设置，也没有用面数变化替代 GPU 实测。

## 生效记录

- WR-DROP-R02 初版接入 37 条模型尺寸。矿泉水满瓶和半瓶的半尺寸经保存后回读未变，按新包摘要更新母表。再登记棕色皮革裤的世界掉落包，共 38 条。图标棚不进入碰撞表。皮裤的可视网格仍由主机和客户端使用。
- [最终 Editor 构建凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/FitDrop-20270102-01a2cd38/Common/Editor2.published.json)记录合并后的实际源码、包含文件、DLL 和构建票。最后只刷新模型版本摘要，重新生成的 C++ 尺寸表逐字节一致。
- [皮裤换装映射](F:/FPSGAMEData/ArtProduction/StorageLayout/FitDrop-20270102-01a2cd38/Common/RegisteredRoutes.json)覆盖 26 个体型与鞋型入口、52 条长袍内穿关系和两个静态用途，保持原包名和映射。Jason 的六个版本在重新加载时沿用共享 LOD 策略的 1 / 0.51 / 0.19，Kaitlin 为 1 / 0.32 / 0.125。两边都已有新的分区网格。未改共享策略。原批次的比较步骤因候选屏幕尺寸和实际绑定值不同而报错，[逐项差异](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/PolicyDiff.json)与[正式回读](F:/FPSGAMEData/ArtProduction/StorageLayout/LeatherPantsRetopo-20270102/Release.json)一并保留。14 件共 252 个分段的三角面、顶点与材质对应没有该差异。
- 正式 UE 模型与纹理为本机工程资产。已经运行的编辑器可能保留旧网格，保存前先确认版本。各批次备份不作为生产输入。
