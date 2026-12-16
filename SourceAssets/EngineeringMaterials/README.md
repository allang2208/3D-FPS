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

物品表条目 `engineering_materials` 为普通材料，一包占 2×2，暂不堆叠。复用背包、地面物理、拾取和保存逻辑，不配置配方、价格、商店或掉落来源。[拾取入口](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp) 按 `world_mesh` 读取方包并按包围盒居中。[打包配置](../../Config/DefaultGame.ini) 收录该目录。

用 [review.py](../../Tools/Items/EngineeringMaterials/review.py) 传入批次目录、其下 Icons 目录和 `icon` 参数，按 LOD0 渲染 512² 透明图标。首版与[卷轴批次](../MagicScroll5080_20260911/Bands20261212.md)共用发布入口，[正式图标](../../Content/ColdSteelData/Icons/engineering_materials.png)。

## 模型图

[主图](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-Model-V2/EngineeringMaterials_01.png) · [正面、右侧与俯视](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-Model-V2/EngineeringMaterials_02.png) · [侧光图](F:/FPSGAMEData/ArtReviews/EngineeringMaterials/20261212-Model-V2/EngineeringMaterials_03.png)。由 [review.py](../../Tools/Items/EngineeringMaterials/review.py) 使用 Blender Cycles 渲染 LOD0。脚本参数为批次源目录和审图目录，末尾加 `raking` 生成侧光图。未做 UE 实机测试。

## 重建与导入

从 [Tools/Items/EngineeringMaterials](../../Tools/Items/EngineeringMaterials/) 执行。手工改过的母版另存版本，重新生成会写回指定的源目录。新批次采用独立目录，导入脚本只重写带对应批次标记的资产。

1. 用装有 NumPy 和 OpenCV 的 Python 运行 `surfaces.py <批次源目录>`，生成布纹、齿轮印章、皮革缝线与铁件表面。
2. 用 `blender --background --factory-startup --python-exit-code 1 --python model.py -- <批次源目录>` 生成母版、GLB 和 FBX。保留模型旁的 Textures 目录。
3. 用 `./import.ps1 -ArtRoot F:/FPSGAMEData/ArtProduction -Batch 20261212-V2` 在共享互斥下执行后台导入。静态网格采用单材质槽、三档显式 LOD 和盒体碰撞。

工程 [Content/Items/EngineeringMaterials](../../Content/Items/EngineeringMaterials/) 联接落在 [F 盘 Content](F:/FPSGAMEData/Content/Items/EngineeringMaterials/)。正式网格为 `/Game/Items/EngineeringMaterials/SM_EngineeringMaterials.SM_EngineeringMaterials`，同目录有材质 `M_EngineeringMaterials` 与三张贴图。[导入回执](F:/FPSGAMEData/ArtProduction/EngineeringMaterials/20261212-V2/import.json)。NAS 待备份。
