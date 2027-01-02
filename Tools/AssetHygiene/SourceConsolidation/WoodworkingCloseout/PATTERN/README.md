# WD-PATTERN-R01　五套木工样板

从 FPSGAME 工程根以 Python 3.11、NumPy、SciPy 和 Pillow 运行，使用全新批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/PATTERN/rebuild.py official PatternsLocal01
~~~

[输入清单](inputs.json)锁定样板、配方、产物目录、设计图和旧工件用图。复建按 512 × 256 网格像素中心执行奇偶规则，从四邻域计算边界、连接与边带。每项输出遮罩、关联设计图、材料来源和产物。猎手长弓弓臂图标用原有多边形脚本独立生成。

猎手长弓、高地长弓、学徒长杖使用木芯。边境复合弓消耗同种金属锭 12 块，小圆盾使用同种金属锭 4 块与皮革 1 张。保留旧工件先前的付款、木芯和品质记录。成品沿用 WP-BW01、WP-BW02、WP-BW03、WP-ST01 和 WP-SH01 各自的制作及装配记录。本批未改游戏配置、网络协议或存档。
