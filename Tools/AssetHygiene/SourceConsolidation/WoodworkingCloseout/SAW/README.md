# WD-SAW-R01　木工动态锯片与驱动水晶

## 正式制作

从 FPSGAME 工程根使用 Python 3.11、NumPy、Blender 5.1.2 及本机 UE 5.8 的离线解压库。每轮给出未占用的批次名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/SAW/rebuild.py'
python -I -B -X utf8 $tool trial SawLocal01
python -I -B -X utf8 $tool official SawLocal02
~~~

[生产清单](inputs.json)中 `production` 仅包含 [V6 已认可母版](../../../../../SourceAssets/WoodworkingBenchV6Controls20261013/GameReady/WoodworkingBench_NoGuard_RedEdge.blend)和 [V6 作者脚本](../../../../../SourceAssets/WoodworkingBenchV6Controls20261013/refine.py)。独立工作目录为 `Work/WoodSaw-01a2cd38/<批次>`。Blender 只执行已固定指纹的选中和三档导出步骤。去护罩、材质分区、局部原点等已在母版中保存。定稿 FBX 和 UE 包仅留给导出后的比对程序，无需水晶台目录中的锯片副本。禁止直接重放 V6 的整台安装脚本。

## 资产与取用

- 正式锯片只用 [V6 GameReady](../../../../../SourceAssets/WoodworkingBenchV6Controls20261013/GameReady/) 下 `SM_WoodworkingSawBlade_LOD0.fbx`、`_LOD1.fbx`、`_LOD2.fbx`。三档 1280、704、434 个三角面，独立锯片屏幕阈值为 1、0.45、0.18。整台和独立台身的入口另见 WD-MODEL-R01，台身 12 月 16 日的修订不套到锯片。
- 每档 11 组 FBX 网格数组逐值相同。UE 源数据另按坐标系核对有向索引、逐角 UV、法线和每面材质。源 FBX 两槽中面只用 `WW_SawEdgePaint`，对应 UE 源面组的唯一红刃槽。整台和台身均保留 `WoodworkingSawPivot`，局部位置 (86.5, 0, 88.8) 厘米。独立锯片原点在轴心，不添加碰撞。
- 顶点着色材质 `M_SawCutGuide` 用于工件引导线。[红刃材质](../../../../../SourceAssets/WoodworkingBenchV6Controls20261013/paint_material.py)在 13.2 至 13.4 厘米间平滑过渡，保留 1.5 发光强度和曝光补偿。静态整台通过 `MI_SawEdgeMerged` 使用轴心偏移。原始属性图集槽在[工作台材质统一](../../../../../SourceAssets/WorkbenchMaterialUnification20261108/material_mapping.json)中改为 `M_WBU_WoodworkingProps`，红刃与该材质仍依赖 V4 的四张图。导入回执里旧的图集绑定仅供追溯。
- [锯片组件](../../../../../Source/FPSGAME/Building/WoodworkingSawVisualComponent.cpp)按游戏世界与专服条件异步加载，运行时独立锯片各槽统一覆盖红刃，绕局部 X 轴转动。调整模式下降 12 厘米，按近景半径 16.2 厘米算，离木板底面 2.65 厘米。最远档减面后的最大径向约 16.30 厘米，沿用原导出件。水晶槽为 `CrystalCore`，`DriveStrength` 从停机 1.0 到运行 1.8。[驱动水晶](../../../../../SourceAssets/WoodworkingCrystalBench/Surfaces/author.py)采用 [11 月 21 日最终修订](F:/FPSGAMEData/ArtProduction/WoodworkingCrystalBench/20261121-Facets/published-final.json)，保留前一版回退资料。

每轮 `evidence.json` 含输入、程序与逐层结果。本次仅离线复建并回读已保存资产，未启动 UE 或游戏。
