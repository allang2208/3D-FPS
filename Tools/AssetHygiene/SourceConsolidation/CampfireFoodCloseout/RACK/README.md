# CF-RACK-R01　篝火烤架、转轴和整体装配

从 FPSGAME 工程根使用 Python 3.11、NumPy、Blender 5.1.2 和 UE 5.8 随附的离线解压库。每次给出新批次名。只生成独立工作副本，不调用 UE。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/RACK/rebuild.py'
python -I -B -X utf8 $tool trial RackTrial02
python -I -B -X utf8 $tool official RackOfficial02
~~~

[输入指纹](inputs.json)限定 [烤架可编辑工程和两份不带碰撞的作者分件](../../../../../SourceAssets/CampfireCooking20261014/RackSource/Campfire_RoastingRack/)、[碰撞组装脚本](../../../../../SourceAssets/CampfireCooking20261014/prepare_assets.py)、[合体脚本](../../../../../SourceAssets/CampfireCooking20261014/prepare_rack_preview.py)及生产工具。原始模型包和编制记录保留。正式取用分件位于 [Prepared](../../../../../SourceAssets/CampfireCooking20261014/Prepared/)，仅在生产进程退出后与本轮产物对照。

- 先直接从可编辑工程生成两份无碰撞基础网格，逐项核对其顶点、边、面和材料。原工程由较新版 Blender 写入，本机读取有版本提示，重新自动展 UV 时烤叉岛位会改变。保留原来两份无碰撞作者分件的 UV 和分裂法线，由工程中各个独立零件求值后重建碰撞。不要将工作区新展开的中间结果回盖定稿。
- 支架原点在地面。烤叉从工程坐标减去 0.702 米，围绕本地 X 轴旋转。支架、烤叉、整架分别带 12、4、32 个 UCX 凸包。整架含保留的篝火底座，仅供组合表现，原场景的火焰、交互与灯光未变更。
- 两轮均生成三份完整 FBX，303 组数组及材质、变换、碰撞均与定稿导出相符。当前包位于 `/Game/Building/Campfire20261014/RoastingRack`。三件导入摘要都匹配。另解出保存包的 MeshDescription，逐面检查三角化、方向、逐角 UV、法线和材质。烤叉有 48 个窄四边形，最短点距均不足 0.0000001 厘米，其中 32 个在引擎中各保留一个三角面，16 个没有保留三角面。原导出按面分解为 4,160 个三角形，现役包保留 4,096 个。未补面、改碰撞或改写原包。
- `Work/RoastRack-01a2cd38/RACK-<批次>/` 中的 `isolated/Prepared` 为本轮导出，`isolated/source-map.json` 列出取用关系，`evidence.json` 记录对照结果。工作路径不得登记为长期重导源。保留 [共用读取程序](../../../WeaponCloseout/) 的 `blocks.py` 和 `mesh_layers.py`。相邻 CHICKEN、SPOIL 两项共用此处的 `rebuild.py`、`producer.py` 和 `compare.py`。
