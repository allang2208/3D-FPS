# FG-DAO-R01　唐刀与斩马刀三阶段刀胚

以 [author_blank_variants.py](../../../../Forging/author_blank_variants.py) 中的刀胚参数和网格函数重建。仅在独立目录内选择刀胚，不生成战锤。工作轴、刃面及三阶段截面来自同一参数源，三阶段分别 532、500、372 个三角面。唐刀和斩马刀使用 `tang_dao`，瞄准面使用通用 `SM_ForgeRing`。

现役三件 FBX 与正式包均仍在 `BlankVariants20261015` 分支。该分支原始可编辑工程、导入凭据及 profiles.json 同时记录了早期锤胚，读取时只按三个刀胚的精确包名取证。保留这些共用资料。后续刀胚制作不依赖旧锤 FBX 或旧锤 UE 包，不能整目录覆盖或移交。

## 独立重建与正式复取

从 FPSGAME 工程根使用本机 Python 3.11、NumPy、Blender 5.1.2 和 UE 5.8 附带的离线解压库。先读取[输入指纹](inputs.json)及[共用比较程序](../DAO/variants.py)。每轮使用未占用的新批次名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/DAO/rebuild.py'
python -I -B -X utf8 $tool trial LocalA
python -I -B -X utf8 $tool official LocalB
~~~

仅将 `production` 列出的文件复制到 `Work/ForgeVariants-01a2cd38/DAO-<批次>/isolated/`。后台 Blender 由配方生成独立工程、FBX 与参数。流程不运行 UE，也不重放原位发布脚本。生产进程退出后，比对全部 FBX 网格数组、变换、UE 导入摘要和源网格的有向面、逐角 UV、法线与材质槽，再核对各阶段夹持点、击打中心及[正式锻造配方](../../../../../Content/ColdSteelData/forging-recipes.json)。FBX 文件头的版本时间不用于判断几何相同。

结果写入该批次的 `evidence.json`。保留原业务数据和投放资产。长期凭据见[本轮取用目录](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-DAO-R01/)。游戏、画面及联机效果未实测。
