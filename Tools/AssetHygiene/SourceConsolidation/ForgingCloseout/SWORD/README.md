# FG-SWORD-R01　双手剑三阶段工胚

使用本机 Python 3.11、NumPy、Blender 5.1 和 UE 5.8 附带的离线数据解压库。从 FPSGAME 根目录运行，每次指定新的批次名。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/SWORD/rebuild.py'
python -I -B -X utf8 $script trial LocalTrial
python -I -B -X utf8 $script official LocalReadback
~~~

[输入清单](inputs.json)分别记录作者配方和对照基线。生成进程只读取 [author_forge.py](../../../../Forging/author_forge.py) 的几何函数和剑胚段，不接触任何正式 FBX、手型或 UE 包。在 `Work/ForgeTools-01a2cd38/SWORD-<批次>/isolated/SourceAssets/ForgeInteraction20260927` 生成三段独立锻胚。随后从 [正式工程](../../../../../SourceAssets/ForgeInteraction20260927/) 和 UE 保存的源网格读取每档，检查所有 FBX 数组、逐面有向索引、材质槽、顶点位置、颜色、UV 和法线。各批次根目录的 `evidence.json` 记录原导入来源、现行文件、复建件与几何摘要。

三件 UE 包记录 2026-09-27 10:40:57 的导入，现存三个 FBX 的时间为 11:02:00。保留两组摘要。三阶段分别为 550、550 和 562 个三角面，均使用 HotBlank 槽。未取得早期原始字节，不能将差异直接归因于 FBX 头部。保留作者脚本、导出件和正式包的导入记录。

[三阶段截面](../../../../../Content/ColdSteelData/forge-blanks.json)与[锻造配方](../../../../../Content/ColdSteelData/forging-recipes.json)共同确认高地双手剑、锻钢双手剑、苍蓝星辉、魔晶双手剑与玄螭镇岳。默认剑胚由 ForgingSystem.h 定义。保持夹持点 (-24, 0, 0.475) cm、热区 -19 至 25 cm 和八个锻点。淬火水面与摄像沿用 SMT-QUENCH-R01，武器和模具图沿用各自的 WP-SW 分组。未发布配置、重导 UE 或进行玩法验收。
