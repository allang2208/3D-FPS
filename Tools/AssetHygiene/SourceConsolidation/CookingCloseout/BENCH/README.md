# 烹饪工作台 V2 与酒馆空台面

CK-BENCH-R01 的[生产清单](entry.json)限定 V2 参数脚本、3 份酒馆建模程序、11 份实际引用的共用道具 FBX、定稿装配母版及 Blender 版本。程序在 FPSGAME 根运行，使用 Python 3.11、NumPy 和 Blender 5.1.2。取用时保留各自相对位置，在另一台机器上需要按项目根和配置盘位重新核对清单。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/CookingCloseout/BENCH/rebuild.py'
python -I -B -X utf8 $script trial BenchA
python -I -B -X utf8 $script official BenchB
~~~

两次都从 [工作台参数脚本](../../../../CookingWorkbench/author_cooking_workbench_v2.py) 开始。保留牛排三档、胡萝卜三档、面包和酒馆的碟、水壶、碗、木勺，分件按原来的厘米位置、朝向和比例加入，实际使用的材质按槽位归入工作台。仅在工作副本里移除这些共用道具自带的绝对图像及建模记录路径，保持原嵌入字符串长度。关闭外部图像搜索，正式共享源不变。两分支均重新生成三档模块、碰撞尺寸和材质清单。V1 的早期宿主、出图、旧清单及旧 FBX 不参与制作。

|分支|LOD0 三角面|LOD1|LOD2|包围盒，厘米|
|---|---:|---:|---:|---|
|SM_CookingWorkbench_V2|58,370|24,138|11,068|220.28 × 99.5 × 177.2|
|SM_CookingWorkbench_V2_CleanStage|42,316|17,880|8,768|220.28 × 99.5 × 177.2|

正式复取还会在另一离线进程中，从 [可编辑工作台](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/Blends/CookingWorkbench_V2.blend) 单独生成 LOD0，核对四只 UCX 助手盒。正式 FBX 和发布清单见 [ExportV2](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/ExportV2/)，仅供生产关闭后的对照。工作输出和 `evidence.json` 在 `Work/CookStove-01a2cd38/<批次>/BENCH`。

比较器核对全部数值数组、单位、相对纹理名、物件连接、材质槽、顶点、面序与碰撞记录。保留新版 Blender 计算中的微小舍入及报告。对仅有工作台分支的 UV 重索引按每个面角展开，最大允许单分量差 0.00000025，切线和副切线允许 0.0001。其他数组须逐值一致。保留定稿，不回盖 FBX 或 UE 包。工作台近景母版与参数生成用途不同。项目入口 `/Game/Building/CookingWorkbench20261207/Meshes` 保持原样。

[炉具](../HEAT/README.md)和[锅具、计时器](../POTS/README.md)共用本目录的 `rebuild.py`、`worker.py`、`compare.py`，保留三者的相对目录。只在后台制作网格，不触发图标渲染、编辑器、游戏或联机验收。
