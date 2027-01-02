# BRD-SCENE-R01　普通面包与法棍陈列和物品取用

从 FPSGAME 工程根以 Python 3.11、NumPy 和本机 UE 5.8 解压库运行。每次指定新的批次名，程序只写 `Work/BreadScene-01a2cd38/<批次>`，不打开 UE。

~~~powershell
$entry = 'Tools/AssetHygiene/SourceConsolidation/BreadCloseout/SCENE/rebuild.py'
python -I -B -X utf8 $entry trial LocalTrial
python -I -B -X utf8 $entry official LocalReadback
~~~

[输入指纹](inputs.json)将生产资料与正式对照包分开。[陈列配方](../../../../WorldGeneration/VillageBakery/Furnishings/import_props.py)读取物品模型的渲染几何，绕俯仰轴转 90 度，保留材质并取消陈列碰撞。离线复建先由两个已保存物品的源网格生成平放网格，展开每角坐标、法线和半精度 UV。随后读取两个正式陈列包，逐三角面按同向循环排序配对。允许渲染层拆点和法线量化，不允许丢面或翻面。

- 面包房按[现役 R2](../../../../WorldGeneration/VillageBakery/apply_bakery_upgrade_r2.py)和 2026-12-03 升级回执取用。提取冷却板、篮筐和烤炉对应的坐标函数，重放 27 处位置。旧柜台配方和独立烤炉记录用于追溯，不与 R2 累加。未加载地图验收。
- 木工坊、采石场和铁矿场沿用平放圆面包。酒馆取用两款独立食品模型。厨房工作台普通面包沿用 CK-BENCH-R01、CAT-COOKDONORS-R01。面包师人物沿用 NP-BAKER-R01。
- 物品保留各自占格、图标和食用时长，按两款各 8 天腐败设置进入既有转换流程。重建搜索池取用清单，核对商店、拾取、旧档和随机事件入口。地牢事件只核对面包条目，其他会话的改动不进入本项制作依赖。

[正式取用回执](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-SCENE-R01/Official.json)包含陈列数据、物品和搜索池映射。不得从工作副本发布地图或全量重导家具。
