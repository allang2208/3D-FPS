# FG-HAMMER-R01　精修战锤三阶段锤胚及导向面

从 [author_blank_variants.py](../../../../Forging/author_blank_variants.py) 取 `--warhammer-only` 分支，重新生成精修胚型及导向面。三阶段分别 2096、2112、2068 个三角面。锻钢战锤、符文战锤和雷神之锤使用 `warhammer`。锤头贯穿孔以 (1, 0) cm 为中心，半径 1.8、1.5 cm。保留精修截面、8 个敲击点和独立淬火落差。

现役来源为 [锤胚精修工程](../../../../../SourceAssets/ForgeHammerRefine20261024/) 与 `/Game/Props/ForgeInteraction20260927/HammerRefine20261024`。导向面为 3.7 × 3.7 cm 的四角 UV 载体，UE 上覆盖 `M_ForgeHammerGuide`，也供单手工胚使用。`BlankVariants20261015` 的旧战锤只作历史记录，此入口不读其任何文件。旧锤退役依据由同编号统一登记。

## 独立重建与正式复取

从 FPSGAME 工程根使用本机 Python 3.11、NumPy、Blender 5.1.2 和 UE 5.8 附带的离线解压库。先读取[输入指纹](inputs.json)及[共用比较程序](../DAO/variants.py)。每轮使用未占用的新批次名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/HAMMER/rebuild.py'
python -I -B -X utf8 $tool trial LocalA
python -I -B -X utf8 $tool official LocalB
~~~

仅将 `production` 列出的文件复制到 `Work/ForgeVariants-01a2cd38/HAMMER-<批次>/isolated/`。后台 Blender 由配方生成独立工程、FBX 与参数。流程不运行 UE，也不重放原位发布脚本。生产进程退出后，比对全部 FBX 网格数组、变换、UE 导入摘要和源网格的有向面、逐角 UV、法线与材质槽，再核对各阶段夹持点、击打中心及[正式锻造配方](../../../../../Content/ColdSteelData/forging-recipes.json)。FBX 文件头的版本时间不用于判断几何相同。

结果写入该批次的 `evidence.json`。保留原业务数据和投放资产。长期凭据见[本轮取用目录](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-HAMMER-R01/)。游戏、画面及联机效果未实测。
