# 织绳卷轴与设计图的制作和恢复

2027-01-02 登记批次 `WovenClose-20270102-01a2cd38`。329 个物品使用同一支 24 cm 织绳网格，占 1×2 格。沿用[物品表](../../Content/ColdSteelData/items.json)中的名称、品级、价格、材料、词缀、用途与堆叠上限。分支清单只用于追踪引用和恢复外观。

| 分支与索引 | 范围 | 正式依据 |
|---|---|---|
| [卷轴母版](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-CORE-R01.json) | 卷纸、三股绳、铜坠、双遮罩 | [F 盘母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MagicScroll/20261212-Woven/)与[工艺](../../SourceAssets/MagicScroll5080_20260911/Woven20261212.md) |
| [蓝绳](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-BLUE-R01.json) | 59 个附魔卷轴 | `MI_EnchantBlue`。以目录键为标识，行内可以没有 id |
| [金绳](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-GOLD-R01.json) | 130 个逐件图纸和 1 个通用特殊设计图 | `MI_DesignGold` |
| [红绳](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-RED-R01.json) | 58 个逐件图纸、通用传说设计图和隔热包装方案 | `MI_DesignRed` |
| [灰白绳](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-IVORY-R01.json) | 78 个装备制作图纸 | `MI_CraftIvory`，沿用 [Learning 参数](../../Tools/Items/EquipmentBlueprint/Learning/scroll.json)及图册认可脚本 |
| [绿绳](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-GREEN-R01.json) | 定神熏香油药品设计图 | `MI_AlchemyGreen`，从另外四张图标在独立目录生成 |
| [共用入口](../../SourceAssets/ProductionMasters_20261228/WovenEditions/WS-PIPE-R01.json) | 五色取用、入库、拾取与预加载 | [逐一映射](../../Tools/AssetHygiene/SourceConsolidation/WovenCloseout/import_recipe.json)和[拾取分派](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp) |

## 独立恢复

在正式工程根使用 Python 3.11、NumPy、OpenCV、Pillow 和 Blender 5.1。每次选择新的工作目录。生产步骤仅读取显式的制作程序与参数，生成三档 FBX、可编辑工程、三张 2K 图集及五张 512×1024 透明图标。对照阶段再读取定稿、物品表和预加载登记，依据逐项清单恢复独立图标副本，不写正式目录。

~~~powershell
py -3.11 -B -I -X utf8 Tools/AssetHygiene/SourceConsolidation/WovenCloseout/recover.py Work/WovenRecoveryNew
~~~

[图标入口](../../Tools/Items/ScrollBands/Woven/publish.py)无参数只核对，显式加 `--restore-missing` 只补回缺失的已认可 PNG。任一图标异版时保留原件。无需恢复工程材料、图册或药瓶。新增物品后应复核清单、着色及拾取分支。不要用历史 21 项目录快照回写现行物品。

## UE 和预加载

需要重导时使用 [V4.2 专属入口](../../Tools/Items/ScrollBands/import.ps1)。默认恢复织绳网格、三张 PBR、主材质、五个腰封实例及绿绳图标纹理。可选 `-Branch Ivory` 只处理灰白实例，`-Branch Green` 只处理绿色实例及图标。其余四张背包图纹理由原各自图标链保留。批次先核对全部输入、占用和所有权，保存前把原包逐个备份到 F 盘本版 Imports 票号目录并回读。集齐目标后集中请求保存，成功才写 saved.json。UE 跨包写盘不保证原子性。中断时核对 before.json、Before 及当前磁盘状态，保留后续修订，禁止自动重放。

[预加载生成器](../../Tools/Performance/generate_preload_registry.py)的 `--woven-output <新文件>` 按拾取与图纸头文件常量，仅生成织绳分支候选。保留其他路径和原排序。可选预加载仍默认关闭，不以登记推断运行时常驻或帧耗。服务器沿用 [woven_scroll 包围盒](../../Content/ColdSteelData/folio-pickup-bounds.json)。

## 保护与回执

- 矿洞桌面使用 `/Game/Items/MagicScroll/magic_scroll/SM_magic_scroll`，沿用 VM-DEEP-R01 与 SD-QUARRY-R01。保留原模型、旧 UV、旧腰封源、主材质和历史图标。新版导出文件仍名为 `SM_magic_scroll*.fbx`，实际物品包是 `/Game/Items/MagicScroll/Woven/SM_WovenScroll`。
- 图册 BK-FOLIO-R01 固定的 Learning 工具只读。灰白绳用新入口恢复，避免运行旧共用发布。IC-BLUEPRINT-R01 的图版、FG-RECIPES-R01 的制作逻辑、EM-IMPORT-R01 的工程材料与 BK-ALCHEMY-R01 的手记均沿用原回执。
- [恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/织绳卷轴与设计图/WovenClose-20270102-01a2cd38/)按编号和阶段存储。Baseline 为改前资料，Approved 为现役资料，RegistryCandidate 为预加载候选。恢复时先核对 verified.json、manifest.json 和 sources.zip，再按 [正式路径映射](F:/FPSGAMEData/ArtProduction/StorageLayout/WovenClose-20270102-01a2cd38/Common/ApprovedMapping.json) 解至新目录。历史脚本不得直接用于现役入库。
- [引用与包记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WovenClose-20270102-01a2cd38/Common/Bindings.json)、[隔离结果](F:/FPSGAMEData/ArtProduction/StorageLayout/WovenClose-20270102-01a2cd38/Common/Isolated.json)、[正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/WovenClose-20270102-01a2cd38/Common/Official.json)及[移交后复取](F:/FPSGAMEData/ArtProduction/StorageLayout/WovenClose-20270102-01a2cd38/Common/AfterHandoff.json)在 Trash 外留存。未触发 UE 资产重导、游戏或联机验收。


本批预加载候选为 371 条，原登记数为 370，原数组实有 369。已登记灰白、绿色实例。编辑器构建在随从头像模块报 C4150，未发布新 DLL。保留该模块现场，详见[构建记录](F:/FPSGAMEData/ArtProduction/StorageLayout/WovenClose-20270102-01a2cd38/Common/BuildScope.json)。
