# FG-SINGLE-R01　单手刀剑与战斧三阶段工胚

从 [author_single_handed_blank.py](../../../../Forging/author_single_handed_blank.py) 及[尼泊尔弯刀测量轮廓](../../../../../SourceAssets/Kukri20261020/model.json) 独立重建。三阶段各 646 个三角面。尼泊尔弯刀、碳钢战斧和晶牙匕首使用 `single_handed`。敲击半径按该分支的 1.3 cm，导向面复用 [精修锤胚](../HAMMER/README.md) 的 `SM_ForgeHammerGuide`。

正式制作源和原有凭据保留在 [单手工胚工程](../../../../../SourceAssets/ForgeAllMelee20261024/)。旧导入记录列出的四条补充配方仅供追溯。当前使用关系读取正式配方，不回写旧成本或重放安装器。

## 独立重建与正式复取

从 FPSGAME 工程根使用本机 Python 3.11、NumPy、Blender 5.1.2 和 UE 5.8 附带的离线解压库。先读取[输入指纹](inputs.json)及[共用比较程序](../DAO/variants.py)。每轮使用未占用的新批次名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/SINGLE/rebuild.py'
python -I -B -X utf8 $tool trial LocalA
python -I -B -X utf8 $tool official LocalB
~~~

仅将 `production` 列出的文件复制到 `Work/ForgeVariants-01a2cd38/SINGLE-<批次>/isolated/`。后台 Blender 由配方生成独立工程、FBX 与参数。流程不运行 UE，也不重放原位发布脚本。生产进程退出后，比对全部 FBX 网格数组、变换、UE 导入摘要和源网格的有向面、逐角 UV、法线与材质槽，再核对各阶段夹持点、击打中心及[正式锻造配方](../../../../../Content/ColdSteelData/forging-recipes.json)。FBX 文件头的版本时间不用于判断几何相同。

结果写入该批次的 `evidence.json`。保留原业务数据和投放资产。长期凭据见[本轮取用目录](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-SINGLE-R01/)。游戏、画面及联机效果未实测。
