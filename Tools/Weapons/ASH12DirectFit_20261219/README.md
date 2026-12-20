# ASH-12 · 一体式夹爪 R3

2026-12-19 · Game R3 · `ASH12DirectFit_20261219`。沿用原有主副槽、物品 ID 和存档。此前的排查（本机资料）与换位图（本机资料）保留作历史参考。

| 枪身 | 主槽 / 副槽 | 握持与导轨 |
|---|---|---|
| 0 原厂 | 左侧 / 右侧 | 使用原有侧轨及五款原握把。空握时重配 Oden 左腕及 19 个指关节的抓握与松开姿势，左腕后移约 52.8 mm。 |
| 1 蚀日 | 左上 / 右上 | 两轨同高，承托面避开下排斜槽。保留原护木开孔和压线。按握把类型补足夹脚及中间承托面。 |
| 2 蔷薇线 A | 护木上侧 / 集成枪口前底轨 | 挂件沿枪口方向错开。保留原底轨及枪口限制。五种夹座随形调整，战术垂直握把夹脚局部收低约 0.167 mm。 |

两款传说新短轨随枪身显示，卸掉挂件时仍保留。旧侧轨区段和挂件形态停用，保留握把和瞄具形态。螺钉、沉孔、倒角与轨齿为实体。每件挂件使用一个静态网格，去掉原夹座并重新构造夹爪。红镭射与赐福镭射保留已有 4K 材质、刻字和出光插槽。手电与握把继承原材质，新金属件复用 `M_Q191_Seat`。没有新增贴图集。挂件四级 LOD 的目标三角形比例为 100%、47%、16%、5.5%，导轨和握把为 100%、42%、15%、4.5%。

## 位置与恢复

- UE 包在 `/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12`。新增 18 件挂件、两套导轨与十件传说握把，未覆盖原包。[发布清单](F:/FPSGAMEData/ArtProduction/ASH12DirectFit_20261219/Game_R3/published.json)记录文件、时间、构建日志和 SHA256。
- [F 盘批次](F:/FPSGAMEData/ArtProduction/ASH12DirectFit_20261219/Game_R3/)的 [Source](F:/FPSGAMEData/ArtProduction/ASH12DirectFit_20261219/Game_R3/Source/) 含 18 份 Blender 文件。每套 `ASH12_枪身_槽位.blend` 在集合中单选 RL、BL 或 FL。导轨为 `Rail_1/2`，专用握把为 `G1/G2`。手部参数为 `pose.json` 和 `OT_base.inl`。
- 本目录为 D 盘脚本。工作区为 `Work/ASH12DirectFit_20261219`。输入包括先前的 R3 夹爪、`ASH12TacticalReview_20261219` 及 Oden Support R2。批次 `Inputs/Geometry` 留存形态、试排和夹座测量源，`placements.json` 保存六个挂点的逐件变换。
- `rails.py`、`grips.py`、`devices.py` 和 `masters.py` 生成建模源。沿用 `RailLock_20261219/Direct_R3/forge.py`。隔离工程 `Stage/ASH12Fit.uproject` 与 `host.ps1`、`author_ue.py` 保存静态网格。`publish.ps1` 仅用于空目标目录的首次发布。
- `Before` 是改动前源码，`Release` 是本次源文件、差异、脚本、构建记录。回退时根据 [ASH12.patch](F:/FPSGAMEData/ArtProduction/ASH12DirectFit_20261219/Game_R3/Release/ASH12.patch) 在当前分支只撤回本功能的差异，保留其他修改，再编译 FPSGAMEEditor。旧网格、原始枪身、挂件与 Oden Support R2 均保留，新增包可留存。恢复本版时使用同一差异及 `Stage/Content` 下清单对应的 30 个包，不覆盖后续版本。


## 底挂转向与装配数据

蔷薇线副槽的三个模型在 UE 制作时将四分之一圈转向烘入网格法线、顶点与 Emitter / AimGuide 插槽，枪身不再额外旋转副挂。可编辑源仍以夹爪为局部坐标。底挂修正前的中间件保存在 `Before/Under`，正式包以最新发布清单为准。

[正式装配几何记录](F:/FPSGAMEData/ArtProduction/ASH12DirectFit_20261219/Game_R3/game_fit.json)采用 UE 输出的 LOD0，手和手套取 Oden 静态握持姿势，传说握把处采用对应的护木形态。sections 前两项为挂件对枪身与新轨的相交面对应数，末项为沿安装面内收 0.001 mm 时是否接触。seat 为握把相交面对应数与内收接触结果。记录仅用于模型贴合，不涵盖游戏运行、换弹、冲刺、多人或远景 LOD。
