# SMT-SULFUR-R01　硫磺矿石与横放硫磺饼

沿用 V6 的横向双饼和碎屑。由 SM_SulfurCake.blend 导出主网格和 0.45 减面分支，比对定稿 FBX 的全部网格数组、变换、单位和材质。硫磺矿石沿用强化石共用网格和 MI_sulfurOre，硫磺饼使用独立网格、MI_sulfurCake 与横向图标。保留 V5 早期脚本作为矿场岩石制作来源。勿用旧竖版脚本覆盖定稿。

从 FPSGAME 工程根运行 [复建入口](../CRYSTAL/rebuild.py)，使用本机 Python 3.11 和 Blender 5.1。按[输入清单](sources.json)校验文件后在独立目录生产，每次使用未占用的批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/CRYSTAL/rebuild.py SULFUR official Local01
~~~

产物与本次记录在 `Work/SmeltProducts-01a2cd38/SULFUR-Local01`。原始工程和图像按清单保留，生产进程不接收对照 FBX。正式对照在 Blender 退出后进行。无需启动 UE、重新渲染图标或加载归档。[本轮完整凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-SULFUR-R01/)。
