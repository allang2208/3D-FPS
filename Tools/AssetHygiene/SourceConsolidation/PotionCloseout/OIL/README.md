# 定神熏香油 IT-POT-OIL-R01

本入口对应 `V2_CalmingIncense_20261221`。脚本只在新建的 `Work/PotOil-01a2cd38/<批次>/<阶段>/` 中生产交付副本。按现役定稿复取时进入 `D:/FPS3D/FPSGAME`，使用 Python 3.11、NumPy、Pillow 及本机 Blender 5.1.2。为每次工作选用新批次名。

```powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/PotionCloseout/OIL/recover_oil.py'
python -I -B -X utf8 $tool trial FreshEdition01
python -I -B -X utf8 $tool official FreshEdition01
```

- `trial` 由 [正式脚本](../../../../AlchemyWorkbench/author_calming_incense_v2.py) 的参数重建四级可编辑场景、四组带三档细节的 FBX 和三组碰撞。肩链、封蜡凸饰的七个球体网格会因 Blender 分配顺序产生边和面的排列变化。先从现役可编辑场景读取顺序，严格比对有向面和边的集合，再按原顺序装配重新计算的点、面、UV 和材质。
- `official` 在另一空目录重新读取正式可编辑母版，复用同一导出段独立制作四组 FBX。该阶段不使用 trial 目录。
- 两次均从 `F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_Concept_20261221` 取四张原始腰封，以生产脚本保留 2K 图标贴图并生成三张游戏贴图。背包图标从 `CalmingIncenseOil_20261221/calming_incense_oil_raw_1024x2048.png` 执行原裁切、增强和合成步骤。该中间图是正式输入，未重渲染。对照图和复查渲染不执行。
- LOD0 的瓶壳玻璃经实体化和倒角，重复求值时 UV 插值尾差可显著影响切线。随入口保留 [494 点玻璃 UV 层](glass_uv.json)，只在经过面序与偏差检查的求值网格上应用。该层由 [登记脚本](extract_glass_uv.py) 从已批准的瓶壳、整瓶两个 FBX 共同提取且逐角一致。它不包含瓶型、法线、切线或 FBX 文件。登记脚本仅供追溯，不是日常复建步骤。若造型、脚本或 UV 有意更改，另建修订，禁止套用本版。
- 最新母版和成图输入均位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_20261221`。每次只将许可输入引入 Production，单独在 Judge 中解析原版 FBX。核对材质槽、模型、变换、全部数组和 UV，比较导入清单时仅重定位工作目录。FBX 的时间和对象标识不要求字节一致。
- [试制回执](Evidence/trial.json)、[正式复取回执](Evidence/official.json) 及 [消费路径和依赖](Evidence/dependencies.json) 独立于工作目录保留。旧工作路径仅标明取证现场。两次均有 68 个场景对象、150 组 FBX 数值数组，7 张贴图与 1 张背包图标逐字节一致。
- 现役入口为 `/Game/Items/Consumables/PotionTiersV1`。保留定神熏香油自己的瓶壳、液体、瓶塞、整瓶，及饮用、丢瓶、拾取共享的材质与游戏配置。未写游戏资产、未调用 UE 或测试玩法。
