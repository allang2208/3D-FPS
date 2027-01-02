# SMT-CRYSTAL-R01　魔晶矿与高密度魔晶锭

从 MagicCrystalOre_Master.blend 取原矿，按作者的 export_ore_lods 函数导出 3240、1554、712 个三角面的三档网格。保留原始 BC、N、ORM、Emissive 四张 2K 图和矿、锭两张图标，逐件比对 UE 导入摘要。高密度魔晶锭使用 [通用锭](../INGOT/README.md) 和 MI_magicCrystalIngot，独立的蓝色预览锭仅供制作图标。排除金色能源中枢、采集点和碎裂特效。

从 FPSGAME 工程根运行 [复建入口](../CRYSTAL/rebuild.py)，使用本机 Python 3.11 和 Blender 5.1。按[输入清单](sources.json)校验文件后在独立目录生产，每次使用未占用的批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/CRYSTAL/rebuild.py CRYSTAL official Local01
~~~

产物与本次记录在 `Work/SmeltProducts-01a2cd38/CRYSTAL-Local01`。原始工程和图像按清单保留，生产进程不接收对照 FBX。正式对照在 Blender 退出后进行。无需启动 UE、重新渲染图标或加载归档。[本轮完整凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-CRYSTAL-R01/)。
