# 调味品、原料与切块

对应 `CK-FOOD-R01`。从 FPSGAME 根目录使用 Python 3.11 和 Blender 5.1.2。每轮须指定未使用的批次名。原材料和运行库由 [entry.json](entry.json) 的 SHA-256 限定。变更配方或造型时请另立修订，勿以新结果覆盖定稿。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CookingCloseout/FOOD/rebuild.py'
python -I -B -X utf8 $tool trial NewIngredient01
python -I -B -X utf8 $tool official NewIngredient02
~~~

[运行器](rebuild.py)将原脚本与所需的 28 张材质图按清单引入 `Work/CookDish-01a2cd38/FOOD-<批次>/isolated/`，仅重定位制作、审阅及图标输出地址。新 Blender 进程不加载用户配置，禁用自动执行与网络，按当前制作函数重新计算几何、UV、法线和材质，逐件生成 LOD0、LOD1、LOD2。清单不收录原 FBX、历史对照物、其他工作目录或归档。生产输出不得作为长期 UE 引用地址。

| 模型 | 取用入口 | 分支边界 |
|---|---|---|
| 盐、糖、油、醋 | `author_aaa_seasonings_and_dish.py` | 油瓶保留玻璃和标签两槽。旧导出顺序在 LOD0 先生成图标，故恢复当时 IconWorld 的材质环境色，不执行图标渲染。 |
| 肉块 | 同上 | 保留独立锅内切块。 |
| 整鸡蛋 | `author_egg_and_tomato_eggs.py` | 和锅内蛋块分开。 |
| 蛋块、番茄块 | `author_heightmap_dishes.py` | 沿用后续的炒锅块修订，早期同名导出不能覆盖当前分支。 |
| 蔬菜块 | `author_claypot_and_soup.py` | 升级后的炖煮分支。 |
| 面粉袋 | `author_flour_sack.py` | 独立细麻布版，保留原可编辑工程与四张贴图。磨坊加工按 SD-WIND-R01 取用。 |

前三个贴图目录位于 [SeasoningsAndDish](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/)，另取 [面粉袋原料](F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/FlourSack20261209/)。[生产脚本目录](../../../../CookingWorkbench/)与正式包 `/Game/Building/CookingWorkbench20261207/Props` 保留。随本入口保留 [worker.py](worker.py) 和 [compare.py](compare.py)，后者仅在生产进程结束后读入正式导出和本次工作副本。

每轮 30 个 FBX 的 270 组数值数组逐值一致。工作回执 `evidence.json` 包含输入散列、读取记录、逐件拓扑与材质槽、文件及数组摘要。逐项比对 FBX 全局属性、单位、对象关系与材质数据；导出时间及会话内对象编号不作字节相同要求。现役贴图作为生产输入保留，未重绘贴图、图标或执行 UE 导入。
