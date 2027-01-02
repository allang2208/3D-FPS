# 两本手记共用的翻页骨架

`BK-LEAF-R01` 供《炼金手记》和《主厨手记》使用。背包装订书、展开书壳、书签和纸面分别从各手记入口取用。装备图册由独立的 DesignFolioReader 展卷。

在 FPSGAME 根目录使用 Python 3.11 和 Blender 5.1.2，两个阶段用不同的空批次。

```powershell
$leaf = 'Tools/AssetHygiene/SourceConsolidation/BookCloseout/LEAF/rebuild.py'
python -B -I -X utf8 $leaf trial NewLeaf01
python -B -I -X utf8 $leaf official NewLeaf02
```

[输入清单](inputs.json)限定 FinePress 可编辑工程、修订后的建模脚本和装订 UV 转移程序。先在新的工作目录内以 2,450 个顶点、正反面贴图和 31 节骨链生成蒙皮书页，再由独立进程输出的 FBX 核对骨骼、姿势、权重、UV 和材质。输出目录位于 `Work/BookLeaf-01a2cd38`。仅对照阶段读取定稿导出，工作目录不是正式输入。

- 书页对应 `/Game/Building/PotionWorkbench20261015/ManualV9/Meshes/SK_BookLeafTemplate`。现役包以 [加载修复回执](../../../../../SourceAssets/AlchemyManualLoadRepair20261016/delivery.json) 为准，旧安装清单先于三处材质槽修复。保留 V5 纸张和边缘纹理及 V9 默认材质。
- 同一脚本后来补入了黄铜与皮革的 UV 修复。装订对照用 [V10 修订来源](../../../../../SourceAssets/AlchemyManualBindingTangents20261016/author_binding.py)，V9 原装订作为修订链保留。两本手记使用各自的现役书壳。
- 复原时保留 [正式入口](../../../../../SourceAssets/ProductionMasters_20261228/BookEditions/BK-LEAF-R01.json)、共享代码和 [逐项回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Books-20270101-01a2cd38/BK-LEAF-R01/)。未进行 UE 导入或交互测试。
