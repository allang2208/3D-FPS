# BRD-BAGUETTE-R01　法棍几何与五张贴图

从 FPSGAME 工程根运行 Python 3.11，使用 NumPy、Pillow、Blender 5.1.2 及本地 UE 5.8 压缩数据读取库。每次给一个未占用的批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/BreadCloseout/BAGUETTE/rebuild.py official Local01
~~~

[输入指纹](inputs.json) · [共享复建工具](../LOAF/rebuild.py) · [几何导出脚本](../LOAF/produce.py) · [正式证据目录](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/)

- 物品 `baguette_bread` 用[可编辑工程](../../../../../SourceAssets/Baguette20261003/Baguette_Authored.blend)。历史 Fab 扫描文件的原始字节尚未找回。保留[原始清单](../../../../../SourceAssets/Baguette20261003/manifest.json)中的作者、下载编号与来源记录，不将失效缓存作为输入。
- 独立导出沿用 30 cm 全长、底部原点、4,986 个三角面、中心高约 15 cm 的 UCX 凸包和 `Bread` 材质槽。实际食品材质为 `M_Baguette`。复建与现存定稿逐数组对照，并把法线索引展开到每个角点，再与 UE 的源网格、UV、法线和按面材质对照。法棍和普通面包的正式包保持分开。
- 从 UE 编辑源读取 BaseColor、Roughness、Normal、AO、Specular 五张 JPEG 原始字节，对照导入 MD5。前三张同时匹配 Blender 中的内嵌文件。Normal 的绿色通道只供 Blender 图标材质翻转，原始 RGB 不改。图标取用现行 320 × 960 PNG。
- 在 `Work/BreadMesh-01a2cd38/BAGUETTE-Local01` 下取得 `isolated/Export/SM_Baguette.fbx`、`Textures`、`Icons` 和 `evidence.json`。该导出属于游戏资产复建。禁止冒用原始 Fab 名称回填，禁止从临时目录自动发布到 UE。
