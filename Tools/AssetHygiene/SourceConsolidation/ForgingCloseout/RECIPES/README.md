# FG-RECIPES-R01　锻造配方和隔离候选

## 当前制作来源

- [13 条锻造配方](../../../../../Content/ColdSteelData/forging-recipes.json)决定当前材料，四组 [三阶段工胚](../../../../../Content/ColdSteelData/forge-blanks.json)决定敲击面、钳口和淬火点。每条配方均有一份设计图和一张模具图。
- 双手剑 5 款、长刀 2 款、战锤 3 款、单手 3 款。普通分支使用铁、铜、银、铂金和金五档。魔晶剑独立使用高密度魔晶锭，按 8 至 18 块、每档增加 2 块保留六档材料选择。九条旧工件返料记录仅供旧档处理。火把保留在普通制作台。
- 10 月 24 日四条新增配方的旧计划留作原始凭证，不用于发布。现行定义与旧计划不同，旧安装顺序会在发现差异前保存三件单手工胚。现有入口不写正式包、配方或物品表。

## 生成独立候选

从 FPSGAME 根目录用 Python 3.11 运行。每次生成新目录。锻造输出没有自动覆盖步骤。

~~~powershell
python -I -B -X utf8 Tools/Forging/prepare_all_melee.py
~~~

| 历史命令 | 当前导出范围 |
|---|---|
| prepare_all_melee.py | 17 件几何和击打音效，含完整配方关系 |
| import_all_melee.py | 3 件单手工胚 |
| import_hammer_refinement.py | 3 件战锤工胚和专用导向面 |
| import_blank_variants.py | 3 件长刀工胚及上述战锤分支 |
| import_forge.py | 3 件基础剑胚、锤钳、瞄准环、火星和击打音效 |

[制作程序](catalog.py)先核对 [认可版本](approved.json)、工胚作者记录、物品与设计图对应、当前材料、返料和全部输入。文件齐备后在 `Work/ForgePrepared/Batch-…` 生成独立文件和空宿主，并在复读源文件后最后写出 `ready.json`。无此回执的目录一律不能取用。新修订需要核对相关改动及正式记录，不能只改清单散列。

若将来需要在 UE 内检查候选，通过 [V4.2](../../../../Build/README.md) 的 Invoke-UEPython.ps1 指定该批 Host/ForgeCandidates.uproject 和绝对路径的 [stage_host.py](stage_host.py)。仅新空宿主接受导入。入口先完成整批检查，再将几何和音效候选写入隔离宿主。只有完整成功才生成 imported.json。没有回执的失败批次不得续写或回填。此步骤不应用正式材质和游戏配置，不要把候选包直接复制回游戏。独立重导或发布前须重新确认现役材质和分支，保留正式 UE 引用和后续修订。

## 离线复取

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/RECIPES/rebuild.py official LocalReadback01
~~~

批次名必须未使用。五种模式分别在隔离副本执行，现役入口再对照全部文件摘要和取用关系。另在独立副本对照最后一条配方无效和未经认可的改动，两种情况均须在产生候选前停止。未对正式工程运行新 UE 导入，未试玩。
