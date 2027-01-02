# 装备与武器设计图册的实体模型

BK-FOLIO-R01 负责闭册、展开书壳、校样拼框与五块拼片。物品为 `equipment_blueprint_book`，正式 UE 根目录为 `/Game/Items/EquipmentBlueprint`。原有图版、两张目录图和物品图的重印继续使用 [IC-BLUEPRINT-R01](../../SiteNPCIcons/IC-BLUEPRINT-R01/README.md)。本次不重复计算排版工作。

## 从正式入口复取

从 FPSGAME 工程根使用 Python 3.11、NumPy 2.4.6、OpenCV 5.0.0、Pillow 12.3.0 和 Blender 5.1.2。按[来源及指纹](entry.json)先核对所需素材，来源或工具版本有变化时应登记新修订。下列命令为两份独立制作，第二条可单独调用。每个阶段选择尚未使用的批次名。

~~~powershell
$program = 'Tools/AssetHygiene/SourceConsolidation/BookCloseout/FOLIO/rebuild.py'
python -B -X utf8 $program trial Edition01
python -B -X utf8 $program official Edition01
~~~

输出位于 `Work/BookFolio-01a2cd38/<批次>/<阶段>/`。每次建立一个独立空目录，输入按清单限定。原 FBX、GLB 和三个成品材质图仅用于生产结束后的独立比对。完成回执为该阶段的 `evidence.json`。正式证据另存于 [BK-FOLIO-R01](F:/FPSGAMEData/ArtProduction/StorageLayout/Books-20270101-01a2cd38/BK-FOLIO-R01/)。本工具不改原文件，不运行 UE，不重做图标或审片。

## 素材与复建关系

- 两种模式都从 [stocks.py](../../../../Items/EquipmentBlueprint/stocks.py) 和 [霞鹜文楷 Medium](../../../../../Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf) 重制装订底色、法线和 ORM。保留同目录的 [OFL 授权](../../../../../Content/UI/CookingManual/Fonts/OFL.txt)。
- 参数重建以 [V1](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/) 的 `Artwork/Cover.png`、生成纹理和 [folio.py](../../../../Items/EquipmentBlueprint/folio.py) 制作装订原模及三档游戏模型，另由 [portable.py](../../../../Items/EquipmentBlueprint/portable.py) 导出带贴图的 LOD0 便携 GLB。[展开制作](../../../../Items/EquipmentBlueprint/Reader/case.py) 从新建闭册取材质，从 [CookingManual_Master.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend) 取纸页和开本尺寸。这项跨书依赖与 BK-COOK-R01 共用。采用本地追加，生成的展开网格没有外部链接。拼图由 [pieces.py](../../../../Items/EquipmentBlueprint/Pages/Snipers/pieces.py) 使用 [20261215-Snipers](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Snipers/) 的 `prepared.json` 和 `Spreads/T_ProofMat.png` 生成。
- 正式复取从 `20261212-V1/EquipmentBlueprint.blend`、`20261212-OpenCase/OpenCase.blend`、`20261215-Snipers/FolioPuzzle.blend` 各自重新导出。闭册按原脚本的底面、轴向与比例转换，展卷保持双材质，拼片回到各自原点导出再恢复编辑坐标。正式资料仍使用已登记的原始导出件，不以工作目录作为长期导入源。

## 这次复取的边界

`Release01` 两轮均生成 10 个 FBX、1 个 GLB 和 3 张装订 PBR 图。闭册为 8,280、3,298、746 面，展开 14,588 面，拼框 1,692 面，拼片每件 376 面。闭册与拼图两轮的对象、材质和摆放记录一致。GLB 和 3 张 PBR 图均逐字节吻合。

逐件比较单位、轴、连接、材质和 114 组数组。参数重建有 70 组原序逐值一致，拼图的面序受 Blender 建模顺序影响，按有向三角面与展开角点逐个核对，顶点、边、面朝向、UV 和材质一致，法线最大分量偏差 1.20×10⁻⁷，切线及副切线最大分量偏差 3.01×10⁻⁶。正式复取有 112 组原序逐值一致，另两组属于展开书壳切线及副切线，最大分量偏差 2.39×10⁻⁷。保留初版源及定稿模型。
