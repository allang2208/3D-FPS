# 树篱迷宫 · 不规则积叶

2026-12-16　[同机位改前](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37/05_Plan.png) · [改后](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA38/01_Plan.png) · [火盆附近](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA38/04_Drift.png) · [庭院](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA38/02_Court.png) · [藤门](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA38/03_Portal.png)

- [build.py](build.py) 沿用 V28 的真实叶片 UV、折叠叶脉和接触遮蔽。两侧分别计算叶脊、轮廓和收尖位置，连续采样替代等距排。边界优先整叶取舍。沿用原堆高等级、进门净空、距离分级和非碰撞。四类积叶各四款，每款四级，使用现有 V34 调色后的 M_HM_A28_DryLeaf。
- [preview.py](preview.py) 以 V37 封顶庭院为输入，在 Blender 内单独重铺积叶。厚堆贴近墙脚和底座，空地采用弯曲稀疏的风吹轨迹。预览可用 LEAF_SEED 改变布局，默认 381107。[可编辑场景](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA38/HM38_T6_Garden.blend) · [独立网格](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA38/HM38_Windrows.blend)。图为 Blender，包含日晷等预览资产。
- [stage.py](stage.py)、[author.py](author.py)、[bind.py](bind.py)、[publish.py](publish.py) 建立隔离副本、导入、绑定和发布。正式 UE 的随机房间共用 /Game/Dungeons/HedgeMaze/PlanA38/Meshes/ 中 16 个包，PCG 提高散叶和外溢机会，缩短沿墙密度波长，保留原预算和禁入范围。[参数](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38/bindings.json) · [发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38/published.json)。UE 按原有种子逻辑落点，未逐叶复刻 Blender 预览，固定入口烘焙分块未变。未运行 PIE。
- [模型源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA38/) · [V37 配置备份](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38/Before/Content/ColdSteelData/hedgemaze_catalog.json)。回退时只合并 16 个 leaf_* 引用和五项 leaf_litter 参数，保留门顶与其他房间的更新。NAS 待备份。
