# 炉具导入记录与现役分件的对应关系

`CK-HEAT-R01`，2027-01-01。适用于 [pairs.json](pairs.json) 登记的五个 UE 5.8 包及十五个 FBX。保留正式模型、材质、历史导入摘要与旧回执，不作覆盖性导入。

## 四件不一致的来源

| 分件 | UE 包内的源文件时间（2026-12-08，北京时间） | 当前 FBX 头部时间 | LOD0 / LOD1 / LOD2 三角面数 |
|---|---|---|---|
| 炒锅 | 18:20:31 | 19:11:03.188 | 2844 / 1572 / 988 |
| 锅铲 | 18:20:32 | 19:11:03.267 | 1508 / 756 / 508 |
| 火力旋钮底座 | 18:20:32 | 19:11:03.349 | 1236 / 592 / 368 |
| 推杆 | 18:20:32 | 19:11:03.312 | 732 / 276 / 236 |
| 菜刀（对照） | 19:11:03 | 19:11:03.391 | 772 / 308 / 244 |

[导出器](../../../../../CookingWorkbench/author_cooking_props_and_stage.py) 的 `--only-stove-controls` 会导出上述五件。[导入器](../../../../../CookingWorkbench/import_cooking_props_ue.py) 的 `ONLY_STOVE_CONTROLS=1` 分支只取菜刀和净台，随后直接返回，不更新整批 `ue_import_props_receipt.json`。磁盘五件均为 19:11 批次，只有菜刀仍逐字节命中原始导入摘要。源文件时间、内容摘要和脚本范围共同支持“整组重新导出，选择性导入”的判断。未取得早批四个 FBX 的原始字节，不推定差异仅发生在时间戳。早期整批回执的面数与当前正式包不符，禁止据此回退。

## 逐档复核

在 FPSGAME 根目录以 Python 3.11、NumPy、本机 Blender 5.1 随附 FBX 解析器与 UE 5.8 自带的离线压缩库运行。共享读取程序位于 [WeaponCloseout](../../../WeaponCloseout/)。

~~~powershell
python -B -I -X utf8 Tools/AssetHygiene/SourceConsolidation/CookingCloseout/HEAT/Audit/verify_pairs.py NextScopedRead01
~~~

每次选择新批次名。脚本逐段读取正式包里的三档 MeshDescription，重组后与解压的源数据逐字节相等。按 FBX 坐标系、厘米换算、V 轴方向及 sRGB 转线性规则，对照每个顶点、每个三角形及其三个角点。核对分件名、槽位名称、逐面材质、包内实际碰撞盒与生产清单。未依据包名、时间或相同面数单独判定。

四件十二档的有向三角索引和逐面材质完全一致。最大单分量差为位置 0.00000364 cm、UV 5.97×10⁻⁸、法线 1.79×10⁻⁷、线性顶点色 5.31×10⁻⁸。每件一个碰撞盒，中心、尺寸及旋转与清单相符。菜刀按同一算法对照。比较限值为位置 0.00001 cm，UV、法线及颜色各 0.000001。此结论限定为当前输入和上述字段，不覆盖未来修订或游戏交互。

[首次对照](F:/FPSGAMEData/ArtProduction/StorageLayout/CookClose-20270101-01a2cd38/CK-HEAT-R01/MeshDescription.json) · [正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/CookClose-20270101-01a2cd38/CK-HEAT-R01/MeshReadback.json)。日常复建在独立目录产出。后续如更改形状、碰撞或材质，分别登记实际变更的导出件和导入件，按 V4.2 排队，并在正式保存后建立新回执。不可手改 AssetImportData 冒充同一批次。
