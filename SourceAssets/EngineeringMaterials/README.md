# 工程材料 · 扁平方包 V2

沿用 [V2 设计稿](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-V2/EngineeringMaterials_V2.png) 的方形底面、侧折口、十字皮带与正面齿轮印章。按正、侧视图取包体名义尺寸 24 × 24 × 12 cm，皮带和扣件向外凸出。底部中心为原点，Blender 中正面朝 −Y，Z 向上。背包占格为 2×2。

## 制作文件

本目录是检索入口。实际制作源在 [F 盘 Items/EngineeringMaterials/20261212-V2](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EngineeringMaterials/20261212-V2/)，采用相对路径关联贴图，迁移时保留整个批次目录。

| 文件 | 用途 |
|---|---|
| `EngineeringMaterials.blend` | Blender 5.1 分件母版（32,324 三角面）。默认显示 MASTER。单独打开 LOD 集合前隐藏 MASTER，避免重叠。 |
| `SM_EngineeringMaterials.glb` | 带材质的 LOD0 交换模型。 |
| `FBX/SM_EngineeringMaterials_LOD{0,1,2}.fbx` | 游戏网格，分别为 11,052、4,744、1,900 三角面，按档重建布面、折边与扣件。 |
| `Textures/T_EngineeringMaterials_{BC,ORM,N}.png` | 2048² 图集。BC 为 sRGB，ORM 各通道依次为遮蔽、粗糙度、金属度。N 为 OpenGL 切线法线，UE 导入时翻转绿色通道。 |
| `authoring.json` | 包体尺寸、占格设计、导出文件与面数。 |

## 物品接入

[正式物品表](../../Content/ColdSteelData/items.json)里的 `engineering_materials` 是普通材料。每组占 2×2 格，最多 **5 包**。`stack` 的 1 是起始数量，`stack_max` 和 `maxStack` 均为 5。[主仓库](../../Source/FPSGAME/UI/ColdSteelWarehouseRules.h)沿用五包上限，不受仓库堆叠倍率增益。[读档](../../Source/FPSGAME/UI/ColdSteelProfileLoading.cpp)按现行目录同步旧版单包上限。

[村防工坊](../../Docs/UI/defense-workshop-prices-20261219.md)按目标等级报价。[服务器结算](../../Source/FPSGAME/WorldGeneration/VillageWorkshopPayment.cpp)跨堆叠扣除操作人背包、背包夹层与个人主仓库中的合格材料。[拾取入口](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp)按 `world_mesh` 读取方包并按包围盒居中。[打包配置](../../Config/DefaultGame.ini)收录该目录。

[正式图标](../../Content/ColdSteelData/Icons/engineering_materials.png)为 512×512 透明 PNG。首版发布与[卷轴批次](../MagicScroll5080_20260911/Bands20261212.md)共用目录工具。当前单独恢复图标使用 [recover_icon.py](../../Tools/Items/EngineeringMaterials/recover_icon.py)，默认只核对。显式传 `--restore-missing` 可补回缺件，也可用 `--source` 和 `--destination` 指定两个 PNG 文件路径。仅接受已认可的 V2 摘要，已有异版时保留现场。此入口不改卷轴、物品表或游戏数值。

## 模型图

[主图](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-Model-V2/EngineeringMaterials_01.png) · [正面、右侧与俯视](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-Model-V2/EngineeringMaterials_02.png) · [侧光图](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-Model-V2/EngineeringMaterials_03.png)。由 [review.py](../../Tools/Items/EngineeringMaterials/review.py) 使用 Blender Cycles 渲染 LOD0。脚本参数为批次源目录和审图目录，末尾加 `raking` 生成侧光图。未做 UE 实机测试。

## 重建与导入

[本轮恢复入口](../../Docs/Production/PackBookCloseout-20270102.md)记录复取方法与各批次凭据。使用 [Tools/Items/EngineeringMaterials](../../Tools/Items/EngineeringMaterials/) 重制时，给候选分配独立的空批次目录。可编辑工程旁必须保留 Textures。禁止把试制文件写回已认可的 V2 源目录。

1. 使用装有 NumPy 和 OpenCV 的 Python 运行 `surfaces.py <候选目录>`，生成布纹、齿轮印章、皮革缝线与铁件表面。
2. 使用 `blender --background --factory-startup --python-exit-code 1 --python model.py -- <候选目录>` 生成母版、GLB 和三档 FBX。用 [review.py](../../Tools/Items/EngineeringMaterials/review.py) 传入候选目录、空图标输出目录及 `icon` 参数，按 LOD0 渲染候选图。保留正式图标原件。
3. 需要在 UE 中恢复已认可批次时，从工程根运行 `./Tools/Items/EngineeringMaterials/import.ps1`，由 V4.2 排队。入口核对 V2 制作清单、三档 FBX、三张 PBR 图集的 SHA-256 及目标包归属和占用。重导出的 FBX 可能含不同的时间信息，不能自行替换指纹。
4. 全组在内存制作。三档面数、单材质槽、关闭 Nanite、盒体碰撞及五件目标均核对后才请求批量保存。UE 写盘没有跨包原子保证。保存失败或没有完整回执时，应核查该票对应的五个包及保存前摘要，禁止自动重放。

[工程资产](../../Content/Items/EngineeringMaterials/)联接至 [F 盘 Content](F:/FPSGAMEData/Content/Items/EngineeringMaterials/)。正式网格为 `/Game/Items/EngineeringMaterials/SM_EngineeringMaterials.SM_EngineeringMaterials`，同目录有材质 `M_EngineeringMaterials` 与三张贴图。保留[原导入回执](F:/FPSGAMEData/ArtProduction/EngineeringMaterials/20261212-V2/import.json)，新导入按运行编号写入该批次下的 `Imports` 子目录。
