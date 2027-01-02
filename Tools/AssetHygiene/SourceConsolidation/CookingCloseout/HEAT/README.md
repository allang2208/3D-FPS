# 炒锅、锅铲、火控与菜刀

CK-HEAT-R01 的[输入清单](entry.json)锁定厨具生成器、酒馆基础建模工具和离线执行器。此入口复建现存制作目录的 FBX。[四件厨具与菜刀的导入差异](Audit/README.md)列出保存包三档源网格、材质、碰撞及对应指纹。

在 FPSGAME 工程根用 Python 3.11、NumPy、Blender 5.1.2 执行。每次给出新批次名，已存在的工作目录会被拒绝。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/CookingCloseout/HEAT/rebuild.py'
python -I -B -X utf8 $script trial ToolsA
python -I -B -X utf8 $script official ToolsB
~~~

保留本目录及相邻 BENCH 中的 `rebuild.py`、`worker.py`、`compare.py`。命令从 [author_cooking_props_and_stage.py](../../../../CookingWorkbench/author_cooking_props_and_stage.py) 调用 `--only-stove-controls --no-qa`，不启用渲染。新目录中没有旧模型或回退清单，按原始参数重新创建并导出所有物件。原材料质借用和碰撞盒按 [道具导入器](../../../../CookingWorkbench/import_cooking_props_ue.py) 和当前 `cooking_props_manifest.json` 登记。此批只输出本组子集，不能覆盖共用道具清单或触发整批导入。

|分件|近、中、远三档三角面|
|---|---|
|SM_CookingWok|2844、1572、988|
|SM_CookingSpatula|1508、756、508|
|SM_CookingHeatLever|732、276、236|
|SM_CookingHeatDialBase|1236、592、368|
|SM_CookingKnife|772、308、244|

各物件保留一个碰撞盒及原轴心。正式 FBX 路径见 `F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export`。工作副本在 `Work/CookStove-01a2cd38/<批次>/HEAT`，每次导出后单独解析当前磁盘 FBX 的结构、材质和全部数值数组，在 `evidence.json` 记录输出。15 个 FBX 的 165 组数组应逐值等同。未调用 UE、未覆盖资产。
