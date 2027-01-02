# 成品菜、单饺与餐盘

对应 `CK-DISH-R01`。在 FPSGAME 根目录用 Python 3.11 与 Blender 5.1.2 运行。批次名必须未被占用。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CookingCloseout/DISH/rebuild.py'
python -I -B -X utf8 $tool trial NewDish01
python -I -B -X utf8 $tool official NewDish02
~~~

[本组入口](rebuild.py)与 [输入清单](entry.json) 独立登记。恢复时必须保留相邻 `FOOD/` 中的 [运行器](../FOOD/rebuild.py)、[生产脚本](../FOOD/worker.py)及[对照程序](../FOOD/compare.py)的相对层级。DISH 只读取自身登记的制作输入，不读取 FOOD 的试制目录、输出或历史卷。

| 分支 | 现行生产入口 |
|---|---|
| 共用餐盘 | `author_aaa_seasonings_and_dish.py` 制作的独立 `SM_CookingPlate` |
| 西红柿炒鸡蛋、西红柿小炒肉 | `author_heightmap_dishes.py`、`tomato_eggs_height_cm.npy` 和 `tomato_pork_height_cm.npy` |
| 蔬菜肉汤 | `author_claypot_and_soup.py` 与 `veg_meat_soup_height_cm.npy`。旧 `dish_hunter_pot_stew` 沿用本分支的成品，勿重复建模。 |
| 水晶粉饺、锅内单饺 | `author_crystal_dumplings.py` 分别生成整盘多件组合和独立切块。保留粉饺定稿工程和餐盘材质。 |

三份高度数据、27 张正式材质图及五份参数脚本从 [SeasoningsAndDish](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/)、[水晶粉饺](F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/CrystalDumplings20261209/) 和 [Tools/CookingWorkbench](../../../../CookingWorkbench/) 按 SHA-256 复取。新建的 Blender 场景直接采用这些数据生产三档网格。未调用旧图标步骤、私人参考照片、清理历史目录、UE 或运行时验收，BK-COOK-R01 的书页输入保持独立。

生产结束后，逐一将 `Work/CookDish-01a2cd38/DISH-<批次>/isolated/output` 与现役导出比对。每轮 18 个 FBX、162 组数组逐值一致，材质槽、单位、UV 和连接关系也一致。文件时间和内部临时编号可能不同。各组 `evidence.json` 记录生产与核对依据，不将 Work 路径写入现役 UE 包。
