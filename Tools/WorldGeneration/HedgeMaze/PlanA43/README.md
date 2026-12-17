# 树篱迷宫 V43 · 统一调色与枯黄落叶

[正式入口](../../../../Docs/Production/README.md) · [V42 方案](../PlanA42/README.md) · [下一阶段墙面计划](wall-upgrade.html)

- [迷宫生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在发布布局数据后根据 MapRooms 和 MapCorridors 计算整体包围盒。单个有界后处理组件覆盖固定入口、房间、通道与隐藏区。沿用 V42 的五项颜色覆盖参数，迷宫内部穿门不再淡出，不叠加原 T3 的独立组件。专用服务器不创建调色组件。新布局默认权重 1，本机输入 `fps.HedgeMaze.Grade 0` 或 `fps.HedgeMaze.Grade 1` 切换，旧指令 `fps.HedgeMaze.SpringGrade` 保留为别名。
- [堆叶材质](autumn.ush) 将 [圣泉散叶](../PlanA41/autumn.ush) 的五种色值、扫描底色混合比例和通道色调映射到 V38 的单叶色素、叶龄和高度。保留扫描法线、湿润、压实层视差和遮蔽。T3 独立散叶与浮叶继续使用原材质。本批没有重新铺撒、增加实例或改动墙体。
- [stage.py](stage.py) 保留旧件并创建独立宿主 Work/HedgeMazeCamp/A43Stage。[author.py](author.py) 在副本中生成迷宫专用 /Game/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf。[publish.py](publish.py) 只更新该材质。正式工程 Content 联接 F:/FPSGAMEData/Content。[制作清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA43/materials.json) · [正式回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA43/published.json) · [编辑器构建](../../../../Saved/BuildEditor/build-20261216-225935.log)。
- 恢复 V42 时按[本批改前副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA43/Before/)合并还原生成器与落叶材质，保留并行工作，重新编译 FPSGAMEEditor。未新增 NAS 快照。未运行游戏、截图或实机验收。
