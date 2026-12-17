# 树篱迷宫 V42 · 成片垂叶与 T3 局部色阶

[制作索引](../../../../Docs/Production/README.md) · [V39 造型源](../PlanA39/README.md) · [V41 圣泉与门顶](../PlanA41/README.md) · [发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA42/published.json)

## 画面范围

- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 和 [墙面布置](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 将随机房间与通道的三段正面改为通高的 9.6 米树篱表面。四种垂叶组按种子、墙面方向、所在墙线和沿线位置取样。专用服务器跳过装饰。保留原有墙芯、墙盖、基础碰撞、植物下层、藤门和拱洞。T3 与 T6 使用已有的贴合门顶，在两个方向补上同源的树篱表面。
- 固定入口地图 `/Game/GameMaps/Design/L_HedgeMaze_Subject` 保留原墙段摆放并改用两种 3.2 米分段墙面和回转面。[地图制作回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA42/map.json) 记录 492 个墙面组件、144 个端面组件和 107 组新叶幕。固定叶幕归在 HM42_Canopy。
- 仅 T3 沉陷圣泉迷苑启用有界调色，侧边 180 厘米渐变至门口。增加颜色饱和度、中间调反差和暖色高光，略微提起暗部，保留原曝光、天气和雾。房间重新生成时随旧组件清除，新房间默认启用。没有改动圣泉水面、石阶、池底和其它场景的颜色参数。
- 进入树篱迷宫后，房主或单机可用 `fps.HedgeMaze.TeleportRoom T3`。当前本地视图在 T3 内用 `fps.HedgeMaze.SpringGrade 0` 关掉色阶、`fps.HedgeMaze.SpringGrade 1` 打开、`fps.HedgeMaze.SpringGrade 0.5` 取一半。不传参数显示当前值。此开关只控制色阶，树篱仍为 V42。

## 制作与恢复

- [export.py](export.py) 用 Blender 5.1 从 [HM39_T3_SunkenSpring.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA39/HM39_T3_SunkenSpring.blend) 读取整枝垂藤、侧叶与新梢。八个可重新导入的网格和 kit.json 保存在 [PlanA42 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA42/)。[yew.ush](yew.ush) 与 [ivy.ush](ivy.ush) 复用 V3 树篱和 V10 常春藤贴图。
- [stage.py](stage.py) 建立独立副本 Work/HedgeMazeCamp/A42Stage 与改前原件。[author.py](author.py) 保存网格、材质，[bind.py](bind.py) 写入副本的 [目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)，[level.py](level.py) 保存入口地图，[publish.py](publish.py) 按清单发布。正式包 /Game/Dungeons/HedgeMaze/PlanA42/。D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。 [FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261216-221300.log) 成功。按用户要求留待自行对比，未启动游戏、截图、测试联机或对光照做实机验收。
- 回退 V41 时，依据[改前副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA42/Before/) 合并还原入口地图、迷宫目录、生成器和 HedgeMazeGardenArt.h，保留并行工作及新增资源后重编 FPSGAMEEditor。本批未新增 NAS 快照。
