# 铸造台与独立分件 · SMT-STATION-R01

在 FPSGAME 根目录使用 Python 3.11、NumPy、Blender 5.1.2 和工程既有 UE 5.8 CPU 解压库。每次换一个新批次名。脚本在独立工作目录重建，不启动 UE、不写回游戏资产。

~~~powershell
$entry = 'Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/STATION/rebuild.py'
python -I -B -X utf8 $entry STATION trial LocalTrial01
python -I -B -X utf8 $entry STATION official LocalRead01
~~~

[输入指纹](inputs.json)限定 [V3 砧体](../../../../../SourceAssets/CastingStation20260926/AnvilReferenceV3/Authored/)、[台体与挂架几何](../../../../../SourceAssets/CastingStationRealism20260927/author_geometry.py)和[工具架配方](../../../../../SourceAssets/CastingStationRealism20260927/author_tool_rack.py)。从已认可的 V3 可编辑工程取砧身、两个耳座和两枚螺栓，保留其布尔结果及磨损层。台体沿用 V5 结构、V6 吊眼和 V7 随风分件。作者同批导出的水桶和水面另见[淬火取用](../QUENCH/README.md)。

- 静态整台和空架共享砧面、收料及水面挂点。风动分支按槽名转移材质，四件独立工具绕 X 为 8、27、43、57 cm，Y 为 44 cm，Z 为 94.3 cm 的挂点摆动。[运行时切换](../../../../../Source/FPSGAME/Building/CastingToolRackComponent.cpp)保留整台回退。
- 独立架钳 `SM_RackTongs`、静态钳 `SM_BlacksmithTongs` 与手持锻钳 `SM_ForgeTongs` 的用途不同。单独铁砧仍由矿洞目录复用。保留 V3 工程、V5 作者工程、V7 全套导出与角色工具母版。
- 8 件分别比对 98 组 FBX 数组、编辑源网格和每面材质。顶点、面序、法线、UV、顶点色和材质号对照原 FBX。切线与副切线可能有小于 0.0000005 的浮点偏差。UE 忽略未使用的材质槽，按每个三角形的实际槽名比对。
- UE 保存的颜色层与 FBX 原始分层不同。独立砧和整台的 UE 源网格角点颜色为白，空架保留非均匀砧体颜色。保留 FBX 的 AnvilWear 和 BarrelWetness，同时单独保留[已保存的角点颜色](published-colors.json)。以 `vertexOrderSHA` 校验三角面角点索引顺序后，按 Base64、zlib、四通道小端 float32 解码。切勿将某一版的导入颜色选项套用到整组。
- 每轮证据见工作目录中的 `evidence.json`。正式回执存入[本批分项目录](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-STATION-R01/)。记录限于制作与静态绑定，未运行游戏。
