# 树篱迷宫 V33 · 城镇与庭院材质色阶

2026-12-15　[制作索引](../../../../Docs/Production/README.md) · [材质色样与前后差距](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA33/index.html) · [正式发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/published.json) · [V32](../PlanA32/README.md)

## 取舍与范围

依据[线性光色阶标准](../../../../Docs/Art/prop-color-contrast-standard.md)、建筑写实标准（本机 `skills/_shared/ue5-facility-photoreal-v31/SKILL.md`）及[村庄诺曼底建筑 R5](../../VillageMagicShop/WitchHut/upgrade_witch_hut_r5.py)。标准的后处理对比度 1.02 与下面的材质亮暗比是不同量。城镇有多种石材，选用低对比的诺曼底石墙、墙脚及铺石作主参考，保留酒馆烟囱作反差较强的对照。UE 读取的三个主参考 Desaturate 分别为 0.36、0.38、0.32。使用对应材质的实际纹理、染色和固有湿度，不把面向明亮扫描原图的倍率直接乘给较暗的 Meshy 资产。

- [落叶](autumn.ush) 继续按线性 Rec.709 分离亮度和色相。缩小阳光下亮部跨度，压实层单独压低，保留遮蔽、叶脉和枯黄叶尖。沿用 V30 昼夜参数与雨湿通道。入口和 16 个动态变体共用 `PlanA28/Materials/M_HM_A28_DryLeaf`。未更改密度、堆高、摆位或 LOD。
- [石材曲线](stone.ush) 对[石亭](pavilion.ush)、石棺、壁龛与五款矮墙做柔和的亮部压缩和暗部过渡。石亭的 4K 贴图、法线、玻璃及发光保留，干燥石面反射更柔。石棺和墙体由专用父材质读取原贴图，未修改旧的共用母版。保留庭院冷光和原有暗部氛围，石料比村庄主体墙面略中性。
- [烛组](votives.ush) 收敛蜂蜡反照率及透光色，保留烛焰的独立渐变。未改全局后处理、城镇资产、清水、草圃或其他房间的地砖与照明。

## 材质对比

亮暗比是亮度第 90 与第 10 百分位的比值，用于同类表面的相对比较。输入为 UE 贴图源与参数，色阶计算在光照之前进行。以下结果为材质估算，不代表游戏实拍。

| 取样面 | 原亮暗比 | V33 亮暗比 | 原线性亮度中位 | V33 线性亮度中位 |
|---|---:|---:|---:|---:|
| 城镇诺曼底石墙 | 2.79 | 未改 | 0.042 | 未改 |
| 城镇墙脚 / 铺石 | 2.79 / 2.38 | 未改 | 0.028 / 0.021 | 未改 |
| 庭院石亭 | 5.11 | 2.59 | 0.073 | 0.061 |
| 石棺 | 4.91 | 2.53 | 0.029 | 0.035 |
| 壁龛 | 4.11 | 2.37 | 0.034 | 0.038 |
| 矮墙主款 | 5.33 | 2.73 | 0.036 | 0.040 |
| 日光表叶 | 3.28 | 2.72 | 0.073 | 0.082 |
| 日光堆底 | 2.84 | 2.28 | 0.089 | 0.077 |
| 蜡身 | 1.34 | 1.34 | 0.382 | 0.204 |

[references.py](references.py) 在 V32 基线上读取 [材质参数与引用](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/references.json) 和 18 张原图。[samples.py](samples.py) 对 LOD0 做面积采样，[measure.py](measure.py) 用同一批样本比较两版色阶，城镇取无角落积泥的主体面，落叶每款等权，蜡身排除火焰和灯芯，细孔取中性。详见[明细](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/estimates.json)和 [palette.py](palette.py)。另用 [grade.py](grade.py) 复用 V30 的 263,914 个落叶样本与 2.2 传递方式，[日光整体 P50](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/leaf_levels.json) 由 0.08174 调到 0.08065，P95 由 0.11855 调到 0.11242，干燥粗糙度跨度 0.427。雨湿 P50 约 0.071，保留湿润压暗。此口径按面积加权，与表中分层取样统计有差异。

## 接入与恢复

- [制作输入](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA33/) 包括本轮模型表面样本，V28 和 V32 模型源保持不动。[隔离制作](stage.py) 使用 `Work/HedgeMazeCamp/A33Stage`，执行 [UE 材质写入](author.py)、[材质读回](bindings.py)和[发布](publish.py)。[读回结果](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/readback.json) 记录代码和原有贴图引用，未进行游戏实拍。
- 正式 `D:/FPS3D/FPSGAME/Content` 联接 `F:/FPSGAMEData/Content`。在 `/Game/Dungeons/HedgeMaze/` 更新 PlanA28 落叶、PlanA32 石亭与烛组、Materials 下的 MI_HM_T1_OssuarySarcophagus 和 MI_HM_T1_OssuaryGateWall。新增 `PlanA33/M_HM_A33_CourtStone`，仅两份实例引用。
- 恢复 V32 时按 [Before 的五个原包](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/Before/) 相对路径还原，先排除后续改动。新增父材质可独立保留。NAS 待备份。
