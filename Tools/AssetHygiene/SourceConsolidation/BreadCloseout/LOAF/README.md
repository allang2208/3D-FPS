# BRD-LOAF-R01　普通面包的独立制作入口

从 FPSGAME 工程根运行 Python 3.11，使用 NumPy、Pillow、Blender 5.1.2 及 UE 5.8 自带的本地压缩数据读取库。每次指定新批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/BreadCloseout/LOAF/rebuild.py official Local01
~~~

- 由[可编辑工程](../../../../../SourceAssets/Bread20261003/Bread_Authored.blend)和 [produce.py](produce.py) 在空目录生成 12 cm、5,064 个三角面的面包和独立凸包。对照 FBX 及 UE 资产均在生产进程结束后核对。工具按 [inputs.json](inputs.json) 识别当前作者工程和对照资料。
- [原始压缩包](D:/FPS3D/资产/bread_ukjkbef_high.zip) 的 11 份文件分别与[保留的原始输入](../../../../../SourceAssets/Bread20261003/Source/) 比对。保留 Quixel 的来源信息、额外贴图、图标和现用 5 张 4K JPEG。图标采用 320 × 320 正式 PNG。
- 产物在 `Work/BreadMesh-01a2cd38/LOAF-Local01`，包括 `isolated/Export/SM_Bread.fbx`、`Textures`、`Icons` 和 `evidence.json`。仅核对离线结果，不启动 UE，不覆盖正式包。两种食品使用不同握高，物品为 `bread`，不要用法棍的尺度套用。
- 实际握点以进食配置为准。碰撞中心约在 6 cm，接触点和握姿另按 BRD-GRIP-R01 处理。CK-BENCH-R01 和 CAT-COOKDONORS-R01 使用现存 FBX。有其他取用的输入和持有版本均保留。
- 避免调用早期 `prepare_sources.py`。该脚本会从法棍工具拼接并覆盖普通面包的作者脚本、导入器及驱动。现用独立入口不读取法棍的生成脚本。复建与定稿之间的小量浮点差异和法线索引变化见 [正式证据目录](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-LOAF-R01/)，不要批量重导。
