# WD-MASTER-R01　木工台的母版与代际关系

从工程根使用 Python 3.11、NumPy、Blender 5.1.2。按 [输入清单](inputs.json) 在独立目录重建。每次指定未使用的名称。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/MASTER/rebuild.py'
python -I -B -X utf8 $tool trial LocalTrial
python -I -B -X utf8 $tool official LocalReadback
~~~

1. [V2 接收目录](../../../../../SourceAssets/WoodworkingBenchV2/Input/)中的核心包于 10 月 8 日由 V4 替换，不能按目录名解压回 V2。10 月 7 日的 V2 原收件摘要见 [历史凭据](../../../../../SourceAssets/WoodworkingBenchV2/ProductionRecords/source_packages.json)。V2 的独立可编辑工程和原有分件仍保留。
2. 三个接收原包与 [V4 版本归档](../../../../../SourceAssets/WoodworkingBenchV4/Input/)相同。旧版 prepare.py 从固定接收位置取件，[V4 交付记录](../../../../../Docs/Building/woodworking-bench-v4-import-20261008.md)指定的归档位置用于追溯。复建从接收位置重取 34 个成员，对照 V4 的源目录和核心包版本，排除 E 审查版和早期 V3。不要在现有源目录重放历史安装程序。
3. 从 V4 已烘焙可编辑工程及布局、原始物件清单重新排布 V5，衔接 V6 红刃与去护罩修订，再由 V6 工程生成水晶驱动版。重建进程只接收清单输入，不取历史归档和对照 FBX。输出写入 `Work/WoodOrigin-01a2cd38/<批次>`。
4. V6 中间版整台和台身的 LOD2 重算分别为 39891 和 39584 面，各比旧回执多一面。水晶版使用的是 V6 可编辑母版，未使用这两份减面文件。六份水晶版导出按各层数组、槽、轴向和碰撞对照，另由 [MODEL](../MODEL/README.md) 从当前母版独立复建并核对 UE 源网格。[动态锯片](../SAW/README.md)保持 V6 的独立来源。
