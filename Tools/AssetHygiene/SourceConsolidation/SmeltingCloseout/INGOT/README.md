# SMT-INGOT-R01　锭模型、矿石与俯视图标

从工程根用本机 Python 3.11（NumPy）与 Blender 5.1.2 执行。每一轮指定尚未使用的批次名。正式取用遵照 [输入指纹](inputs.json)，只读现行制作源。无需运行 UE。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/INGOT/rebuild.py'
python -I -B -X utf8 $tool official LocalMint01
~~~

输出位于 `Work/SmeltIngot-01a2cd38/LocalMint01/isolated/Export`，包含三件 FBX 和通用锭独立可编辑工程 `SM_Ingot.blend`。同级 `Icons` 保留六张原始图。批次下的 `evidence.json` 含制作与程序指纹、物品取用、几何比对和正式包摘要。工作目录只供本次生产，永久回执见 [归档前取用记录](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-INGOT-R01/)。

## 来源与消费范围

- 通用锭按 [原建模配方](../../../../Smelting/build_ingot_blender.py) 制作。入口只在隔离副本重定向输出，不从 `Saved/IngotPipeline` 取任何文件。这件 FBX 是复建导出，未找回历史字节。UE 的导入信息仍保留旧路径和 MD5。需要重导时依照正式索引选取复建文件，不要直接运行旧 `build_ingot_assets_ue.py`、`render_ingot_icons.py` 或重放旧发布脚本。
- 铁、铜、银、金共用 `/Game/Items/Smelting/Ingot/SM_Ingot` 和槽 `M_Ingot_Slot`。拾取时分别覆盖对应 `MI_…Ingot` 实例。魔晶锭、铅锭、钨锭也共用这个网格，专属材质分别归 SMT-CRYSTAL、SMT-METALS。模型本身没有 UV 层，UE 源角点 UV 均为零，继续保留原约定。
- 铂金和旧钢锭由 [两个独立母版](../../../../../SourceAssets/CraftingMaterialTiers20261026/Blends/) 导出，对应专用槽、网格和实例。旧钢锭仍有物品和显示路径，[当前高炉配方](../../../../../Content/ColdSteelData/smelting-recipes.json) 已不生产钢锭。保留旧档兼容，勿恢复旧精炼配方。
- 五种普通原矿按 [拾取代码](../../../../../Source/FPSGAME/Production/ProductionHarvestAssets.cpp) 共用强化石网格和 `M_Ore_Tinted` 基色、法线，各有独立实例。魔晶矿另有模型。共用强化石和图标输入均保留。
- [统一图标母版和原图](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/IngotIcons20261220/) 对应铁、铜、银、铂金、金、钢。读取每个同名对象和材质后，复取已认可的 768×384 PNG 与游戏图逐字节比对，不重新渲染。

## 复取依据

隔离的 Blender 只读取三种建模输入和图标母版，临时配置、输出与 Blender 资源目录按本轮分开。生产退出后才通过 [只读解压器](../../WeaponCloseout/blocks.py) 与 [可编辑网格读取器](../../WeaponCloseout/mesh_layers.py) 读取 UE 的 MeshDescription，按 [FBX 解析助手](../../CampfireFoodCloseout/RACK/compare.py) 比对。每个源多边形对应 n−2 个三角面，检查绕序、对消内部边后完整的有向边界、逐角法线和 UV、逐面材质。铂金与钢另对原 FBX 的所有数组和变换。比较专用的三个材质输入单列在 `inputs.comparisonOnly`，不交给 Blender。
