# 《主厨手记》实体与插画复建

对应 `BK-COOK-R01`，采用 `CookingManual20261208` 装订版及水晶粉饺、面粉增补。正式包位于 `/Game/Building/CookingManual20261208`。从工程根运行，每次指定未使用的批次名。本批使用 Python 3.11、Pillow 12.3.0、NumPy 2.4.6 和 Blender 5.1.2。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/BookCloseout/COOK/rebuild.py'
python -I -B -X utf8 $script trial Recipe02
python -I -B -X utf8 $script official Readback02
~~~

[原始输入清单](inputs.json)记录造型、原画、贴图脚本、字体与工具版本。[定稿清单](release.json)补充两幅插画的已核定修正。源变更时先登记新版本，并保留本版原件。工作输出位于 `Work/BookCook-01a2cd38/<批次名>/`。工具不改写现有制作资料，不启动 UE，不重绘背包图标。

## 书模

- 参数重建在独立场景内调用 [原造型脚本](../../../../CookingManual/author_cooking_manual_meshes.py)，使用 [装订参考](../../../../../SourceAssets/AlchemyManualBindingTangents20261016/AlchemyManualBindingTangents.blend)。定稿中的 `CookingManual_Master.blend` 只为该阶段提供多边形序号。铆钉生成时球面面序会因分配顺序变化，按同向顶点环确认拓扑后再排列新生成的面。坐标、UV、材质和锚点均来自参数建模。
- 正式复取从 [可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend) 直接生成三个分件。两轮各自在私有副本中确认所有当前槽没有纹理节点或外部节点组，再移除 12 个废弃的魔法书贴图数据块。没有使用外部旧页图。
- 定稿为 Closed 10,628、Binding 8,184、Bookmarks 6,976 三角面。保留书签交互槽 `ManualRibbonV6` 和 `ManualClaspV6`。翻页骨架由 BK-LEAF-R01 独立管理。

## 贴图

- 从 [10 幅原画](F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/RawIllustrations/) 与 [霞鹜文楷字体](../../../../../Content/UI/CookingManual/Fonts/) 起算。隔离运行 [原纹理算法](../../../../CookingManual/author_cooking_manual_assets.py)，仅在内存中的脚本副本替换原料和输出位置，跳过旧的原画归档步骤及审阅图。既不读取私人素材目录，也不读取旧 `Raw` 目录。31 张早期贴图与 2 张后续增补分别按原清单、`ue-etchings-import-receipt.json` 确认。
- 两张增补原画按正式脚本生成的基础图与实际导入的定稿有色调和透明度差异。未找回当时最后一次修色操作的参数。以导入摘要匹配的定稿为准，[一次性提取工具](capture_grade.py) 已将其与原画生成底图的逐通道差值分离为 [两个独立修正层](ink.json)。每层为 XZ 压缩的四个有符号 16 位平面，顺序为 RGBA。它们只能配合指定底图使用，不可叠加在其他版本。复建先由原画产生 `Foundation`，再验证底图像素和修正层指纹，合成并编码 `Textures`。增补插画改稿时应重做对应修正，不盲用旧差值。
- 生产阶段不读取任何对照成品。生产结束后，独立 [对照程序](compare.py) 才打开正式 FBX、贴图及 UE 包，比较结构、连接、单位、材质槽、逐组数值数组、图像字节和 UE 历史导入摘要。本批两轮各 29 组 FBX 数组、33 张 PNG 全部吻合。各批 `evidence.json` 保留输入指纹、调用、实际读取、生成物和对照明细。FBX 文件时间及对象 ID 不作为几何依据。
