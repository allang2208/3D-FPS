# WD-STOCK-R01　动态木板、木纹与切面

从工程根用 Python 3.11、NumPy、SciPy 调用。每次指定独立批次。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/STOCK/rebuild.py official StockLocal01
~~~

[输入清单](inputs.json)分开登记制作输入和正式对照。复用 [样板栅格生成器](../PATTERN/masks.py)，从木工参数生成整板及五款目标轮廓的矩形覆盖、边界、倒角高度、端面属性与侧面 UV。遵循每像素 0.22 cm、1.2 cm 厚度、0.045 cm 最大倒角和动态面预算。切割过程按原生动态几何与材质运行，静态层数据仅供离线复建。

原始木纹和标记代码从 [木板作者源](../../../../../SourceAssets/WoodworkingSurfaceV2_20261026/) 分别重建，核对正式包内两个 Custom 节点的完整代码和取用路径。标线、废料斜纹、损伤颜色保留各自的覆盖度。旧版材质及改前记录保留。未重发 UE 材质，也未执行引擎画面验收。
