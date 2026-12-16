# 装备与武器设计图册

一本装订稿，背包 2×2，单册存放。封面书名为「设计图册」，副标题为「装备 · 武器」。靛蓝皮面、五道书脊起筋和铜护角用于区别卷轴。开边夹有标注「初稿」「修订」「定稿」的三张纸条和红色侧签，上方夹有一页草稿，底部是两条开叉书签。右侧几张字条下另有错位稿页。首次交付为合拢模型。后续翻阅、手写图版和自动收录见[设计图册页面](../../Docs/UI/design-folio-plan-20261212.md)。

## 展开书封 · 20261212-OpenCase

- [分件工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-OpenCase/OpenCase.blend) · [导出 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-OpenCase/SM_EquipmentDraft_Open.fbx) · [UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-OpenCase/import.json)。正式包为 `/Game/Items/EquipmentBlueprint/Reader/SM_EquipmentDraft_Open`，仅供打开图册时使用。
- [Blender 建模脚本](../../Tools/Items/EquipmentBlueprint/Reader/case.py) 的参数为 `-- F:/FPSGAMEData/ArtProduction`。按 V1 的装订图集绘制书板 UV，保留双道烫金、靛蓝皮革、五道起筋与黄铜包角。上方护角收短到书签扣外侧。四块护角均贴靠书板并折向两侧，每块三枚铆钉。
- [原阅读器模型](F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend) 只提供展开尺寸和静止页叠。书封槽 `DraftBinding` 使用原图册 `M_EquipmentDraft_Binding`，页叠槽 `LeafEdges` 沿用 `M_CookingManual_PageEdges`。单一阅读距离下使用 14,588 三角面的无碰撞静态网格。
- [后台发布](../../Tools/Items/EquipmentBlueprint/Reader/publish.ps1) 在 [CaseHost](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-OpenCase/CaseHost/) 导入。只复制依赖做输入，仅新增展开书封包，不覆盖同名正式资产。回退至 Reader3D 时取消 `DesignFolioReader.cpp` 的 `OpenBinding` 设置并重建编辑器模块即可恢复手记书壳。未做实机检查，NAS 待备份。

## 闭合书源文件

[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/) 在 F 盘，D 盘保留[物品定义与重建脚本](../../Tools/Items/EquipmentBlueprint/)。书本图标沿用[《主厨手记》图标的取景方式](../../Tools/CookingManual/render_cooking_manual_icon.py)，直立露出左书脊，85 mm、16.5°，输出透明 512×512 PNG。封面与装订部分分成两个材质槽。

| 原件 | 使用方式 |
|---|---|
| [Artwork/Cover.png](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/Artwork/Cover.png) | 用 imagegen 为此物品新制的铠甲与星徽纹章插页。[原始提示词](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/Artwork/Cover.prompt.txt) |
| [EquipmentBlueprint.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/EquipmentBlueprint.blend) | Blender 5.1，MASTER 分件和 LOD0、LOD1、LOD2 独立集合。母版 20,996 三角面，FBX 导出为 8,280、3,298、746 三角面。 |
| [EquipmentBlueprint.glb](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/EquipmentBlueprint.glb) | 带嵌入贴图的 LOD0。 |
| [Icons/equipment_blueprint_book.png](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/Icons/equipment_blueprint_book.png) | 从 LOD0 生成的背包图标。 |
| `Textures/T_EquipmentDraft_{BC,N,ORM}.png` | 2K 装订图集，包括书名、皮纹、铜件、底稿纸、丝织带和书口。「霞鹜文楷」取自[项目内字体目录](../../Content/UI/CookingManual/Fonts/)，沿用 OFL。 |

## 再制作

[首次构建](../../Saved/BuildEditor/build-20261212-131036.log) 已编译拾取源文件，但另一个编译单元出错。并行构建结束后，[正式 FPSGAMEEditor 构建](../../Saved/BuildEditor/build-20261212-131222.log) 返回成功，目标已是最新，执行 0 个动作。

1. 传入上述制作源根目录，用 Python 3.11 和 NumPy、OpenCV、Pillow 运行 `stocks.py`，生成书皮、烫字和纸签的纹理图集。
2. 按顺序使用 Blender `--background --factory-startup --python-exit-code 1 --python <脚本> -- <制作源根>` 运行 `folio.py`、`icon.py` 与 `portable.py`。作者工程保持竖直。世界 FBX 以封面向上、封底贴地的方向保存。
3. `import.ps1` 通过 UE 批次互斥将本书资产导向 `/Game/Items/EquipmentBlueprint/`。使用 `publish.py F:/FPSGAMEData/ArtProduction` 仅新增 `equipment_blueprint_book` 及其图标。脚本不覆盖其他物品和同名冲突文件。

首发时主工程正在 PIE，使用 `stage.ps1` 在 [FolioHost](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-V1/FolioHost/) 独立生成资源包，保持与正式工程相同的挂载点和相对目录。`publish_host.ps1` 仅支持向全新目录首次发布，不会替换已有包。[宿主回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-V1/host.json) · [正式资产清单](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-V1/import.json) · [物品定义回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-V1/catalog.json)。本书未替换《主厨手记》、魔法书或卷轴。

工程 `Content/` 通过联接指向 `F:/FPSGAMEData/Content/`。书册模型使用 `SM_EquipmentBlueprint`。物品定义由 [item.json](../../Tools/Items/EquipmentBlueprint/item.json) 管理，地面物理和拾取沿用 [ColdSteelPickupConsumable](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp)。未运行游戏测试，NAS 待备份。
