# WD-CORE-R01　六种木芯

从 FPSGAME 根目录使用 Python 3.11、NumPy、Blender 5.1 和项目所用 UE 5.8 的离线解压库。每轮需使用新批次名。[正式复建入口](rebuild.py) 先读[输入指纹](inputs.json)。Blender 在独立空目录只取得六个可编辑场景和[导出脚本](produce.py)，退出后才对照定稿 FBX 和游戏包。

~~~powershell
$entry = 'Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/CORE/rebuild.py'
python -I -B -X utf8 $entry trial NewIsolation
python -I -B -X utf8 $entry official NewReadback
~~~

输出在 `Work/WoodCore-01a2cd38/<批次>/`，含六个 FBX、两份独立重制的 HLSL、六张取回的定稿图标和 evidence.json。工作目录不作长期输入。

| 在用分支 | 现役母版 | 材质和游戏包 |
|---|---|---|
| 原木、铁木、古树、灵纹 | [四个独立场景](../../../../../SourceAssets/WoodCoreMaterials20261026/Blends/) · [原图](../../../../../SourceAssets/WoodCoreMaterials20261026/Icons/) | [M_WoodCore 与独立实例](../../../../../Content/Items/WoodCores20261026/) |
| 赤纹、乌檀 | [两个 SM_WoodCore 场景](../../../../../SourceAssets/CraftingMaterialTiers20261026/Blends/) · [原图](../../../../../SourceAssets/CraftingMaterialTiers20261026/Icons/) | [M_WoodTier 与独立实例](../../../../../Content/Items/CraftingMaterialTiers20261026/) |

两组均为 30 × 7 × 5 厘米实心木坯。取用 [木板共用着色器](../../../../../SourceAssets/WoodworkingSurfaceV2_20261026/stock_surface.hlsl) 和 [原四种木芯配方](../../../../WoodCores/author_ue.py)、[赤纹和乌檀配方](../../../../CraftingMaterialTiers/author_ue.py) 内的木纹替换规则，逐字符比对重制着色器、定稿文本及父材质中的代码。分项记录实例和网格指向、参数签名、UV、端面颜色分区及材质槽。游戏编辑源的颜色存在量化，红通道的端面分类与重导网格一致。图标沿用 768 × 384 定稿 RGBA PNG，赤纹与乌檀另核导入包 MD5。未重渲图标。

[木芯目录](../../../../../Content/ColdSteelData/wood-cores.json) 按 [木工配方](../../../../../Content/ColdSteelData/woodworking-recipes.json) 与 [现役选材逻辑](../../../../../Source/FPSGAME/Building/WoodworkingMaterials.cpp) 取用。当前猎手长弓、高地长弓和学徒长杖使用木芯。复合弓与木质小圆盾新工件走金属分支，圆盾另选皮革。已付款旧工件按存档快照处理。保留六份母版、两类独立材质、工具及原始回执。钢锭和铂金锭沿用 SMT-INGOT-R01，避免重放整个材料导入器。未启动引擎、重导游戏包或执行玩法和联机验收。

[本批正式回执](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-CORE-R01/) · [恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/生产/木工制作/WD-CORE-R01/WoodClose-20270101-01a2cd38/)
