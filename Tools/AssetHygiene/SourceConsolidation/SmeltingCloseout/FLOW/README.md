# SMT-FLOW-R01　出铁口、浇铸和成品架

使用 [浇铸面制作脚本](../../../../Fluids/build_furnace_casting_mesh.py) 及 [输入指纹](inputs.json)。在工程根运行，使用两组新的批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/FLOW/rebuild.py trial Casting01
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/FLOW/rebuild.py official Casting02
~~~

运行环境与 [炉体复取](../FURNACE/README.md) 一致。共享 [隔离启动器](../FURNACE/rebuild.py) 和 [离线读取程序](../FURNACE/contracts.py)。每轮仅把现役制作脚本放入空目录，重建 `FurnaceCasting.blend`、`SM_FurnaceCastingSurface.fbx` 和 `geometry.json`。工作输出在 `Work/SmeltFurnace-01a2cd38/FLOW-批次名/isolated/SourceAssets/FurnaceCasting20260926`。生产进程退出后按 [正式几何回执](../../../../../SourceAssets/FurnaceCasting20260926/geometry.json)、FBX 数据数组、UE 源网格三者核对。

## 现役取用

- 局部坐标均用厘米。出铁通道（17.5, 0, 63.5），喷口（24.7, 0, 63.5），中心锭模液面（45, 0, 26.2）。连续圆管和液面共 1,166 点、2,112 面，视觉组件禁碰撞。实际浇铸由 [FurnaceCasting.cpp](../../../../../Source/FPSGAME/WorldGeneration/FurnaceCasting.cpp) 驱动。默认网格两槽为 CastingStream 和 CastingPool，排队铸造会覆盖为 Buffered 材质。
- 当前飞溅用 `NS_CastingDroplets`，由 [author_furnace_casting.py](../../../../Fluids/author_furnace_casting.py) 创建。[旧喷流脚本](../../../../Fluids/author_furnace_tap_metal.py) 留有现役脚本导入的 `ensure_emitter`。旧喷流包和旧落点记录仅作历史参考，不将旧版 32.9 厘米落点套到当前锭模。保留 [缓冲材质制作入口](../../../../../SourceAssets/CastingStation20260926/install_buffered_materials.py)。
- [九条配方](../../../../../Content/ColdSteelData/smelting-recipes.json) 逐条对应拾取网格及材质，铂金和硫磺饼单独选模，其余共用材料锭。沿用 [铸造台成品架](../../../../../Source/FPSGAME/WorldGeneration/CastingRack.cpp) 的四排陈列，每排最多展示三件，库存数另由 [冶炼系统](../../../../../Source/FPSGAME/Building/SmeltingCasting.cpp) 管理。预载按现役高炉配方汇集成品，并保留旧存档钢锭。铅、钨修订源码和构建凭据归 SMT-METALS-R01。

UE 发布需另走 V4.2。本次核对保存包、制作来源和代码取用，未做引擎内重导或运行时验收。
