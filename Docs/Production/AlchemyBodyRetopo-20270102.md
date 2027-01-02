# 制药台台身的分区重拓扑与距离层级

`FW-POTION-R03` 接续 [原 R3 入库分支](../../SourceAssets/ProductionMasters_20261228/LodRestore/FW-POTION-R02.json)。制作目标仅为 `/Game/Building/PotionWorkbench20261015/ThermometerV9/SM_AlchemyBody`。[表现代码](../../Source/FPSGAME/Building/PotionWorkbenchVisualComponent.cpp)负责自建制药台与修复后的丘陵草药铺，两处调用同一台身。村庄容器按材质槽名设置覆盖，离心机盖、转子、搅拌工具、标签文字、药水手册、手持物与交互锚点有各自的运行分支。

## 制作依据

- [R3 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/PotionWorkbench/Upgrade20261204/Meshes/PotionWorkbench_R2_Master.blend)提供可编辑场景与本地材料。[R3 完整密度交换文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/PotionWorkbench/Upgrade20261204/Meshes/SM_AlchemyBody_LOD0.fbx)是经分离的几何、UV、顶点 AO 与法线输入，保留 1,338 个有面积的连通部件。原 311,958 个三角形中有 348 个零面积面，原 UE 近景显示 311,610 个三角面。
- [新可编辑模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/PotionWorkbench/AlchemyBodyRetopo-20270102/AlchemyBody_Game.blend)按层分物体。打开时只显示近景层。最终绑定继续使用游戏中的 14 个材质槽，表面图集采用工程已统一的 `M_WBU_PotionProps`。运行时名称、原点、统一材质、接口和水平方向保持原有约定。
- [生产包](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/PotionWorkbench/AlchemyBodyRetopo-20270102/)中四个 FBX 由 [生成程序](../../Tools/AssetHygiene/SourceConsolidation/AlchemyBodyRetopo/rebuild.py)输出。R02 的三档旧母版、原始配套说明以及 RuntimeV2 的另一个同名网格均保留原位。再次制作本台身时只从 R03 入口开始。
- 大面积木板和端面接合处保持连续，印刷标贴、显示和字形保留原始有面积的全部面片。按独立部件处理高密度倒角螺件、环口、支架及瓶罐，玻璃与液体的误差预算更紧。每层保留各部件局部极值，保留原有角点 UV 与顶点色，不焊接不同材质或跨道具顶点。平面重新贴合几何法线，平滑面沿用原始法线，切线在 UE 用 MikkTSpace 重建。
- [分区数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Building/PotionWorkbench/AlchemyBodyRetopo-20270102/selection.json)记录每个部件的取舍。以双向顶点、边中点及面心到另一表面的最近点控制距离，超过预算的部件自动选较高精度的解。下列偏差只针对几何采样，未测游戏画面。

| 层级 | 原有三角面 | 新三角面 | 屏幕尺寸 | 采样最大偏差 |
|---|---:|---:|---:|---:|
| LOD0 | 311,610 | 148,298 | 1.000 | 0.450 mm |
| LOD1 | 111,955 | 69,459 | 0.550 | 1.435 mm |
| LOD2 | 43,326 | 41,667 | 0.240 | 3.700 mm |
| LOD3 | — | 32,983 | 0.095 | 8.428 mm |

前三级沿用当时正式网格保存的 1 / 0.55 / 0.24，区别于 R02 恢复说明的 1 / 0.30 / 0.10。新增 0.095 的远层。保留传统 LOD，因台身已有透明玻璃与液体分区。没有对任何公共材质或全局 Nanite、光照、碰撞开关作调整。

## 重建与恢复

在工程根使用 Python 3.11（NumPy、SciPy）、Node 和 Blender 5.1。新工作目录须不存在。程序复制登记过的源文件和已带许可文件的 meshoptimizer，独立制作且不写入游戏。

```powershell
$path = Join-Path $PWD ("Work/AlchemyBody-" + [Guid]::NewGuid().ToString("N"))
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/AlchemyBodyRetopo/rebuild.py --destination $path
```

两次离线重建使用 Blender 原生 FBX 导出器。四份 FBX 的顶点、面、材质、平滑、颜色、UV 和法线解码后逐项一致。切线和副切线最大数值差低于 0.0000003，UE 入库时重算。FBX 头信息、切线和 Blender 文件摘要不作逐字节相同的保证。详见 [重建回执](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03/Isolated.json)。

### UE 接入

- [生产程序](../../Tools/AssetHygiene/SourceConsolidation/AlchemyBodyRetopo/package.ps1)通过 V4.2 同一票据备好含 29 个包的独立内容宿主，仅导入台身。保存前要求旧包、材质槽、分区、屏幕尺寸、碰撞、轴心与边界条件相符。正式发布前再次检查实盘和编辑器占用。程序保留一次性发布保护，禁止自动重放。
- 首次尝试以通用 FBX 结构编码的交换文件未获 UE 接受，隔离宿主未触及正式包。保留 [失败记录](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03/RejectedEncoding01.log)。改用 Blender 原生导出后的[正式回读](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03/Official.json)来自正式工程的新进程。
- [旧版与定稿卷](Y:/备份/FPSGAME_SlingStationLight_20270102/FW-POTION-R03/)分别保存 BodyBaseline 与 BodyApproved 批次。恢复时找对应子目录中的 verified.json 和 manifest.json，核对 sources.zip 与目标成员。使用原旧包时保留配套的 R3 交换文件和公共材料。使用定稿时保留四级 FBX、生产程序、编辑工程和本批正式资产，不要用 R02 的旧恢复脚本覆盖台身。

### 实际回读与边界

- V4.2 批次 `0639344796501045953-2c2f57b8ea214d4eb9fccff76575985f` 在新宿主导入，正式环境用独立进程复取。各级渲染顶点 202,005 / 107,036 / 71,727 / 63,343。原先为 449,572 / 157,441 / 63,521。第三级顶点数比原来多 8,206，新远档降至 63,343。保留法线、UV 和材质分区的拆点，不能仅从三角面估算 GPU 节省。
- [隔离构建日志](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03/Build-0639344796501045953-2c2f57b8ea214d4eb9fccff76575985f.log)含临时导入目录扫描和局部退化切线提示。原 LOD0 FBX 有 46,354 个有面积的三角形落在 UV 面积近零的区域（阈值为双倍 UV 面积小于 1e-12），本版为 12,670 个。原件和新版近景均有 99 个近零切线角点；为保持图集与笔触，没有整体改 UV 或关闭 MikkTSpace。[冷读日志](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03/Readback-0639344796501045953-2c2f57b8ea214d4eb9fccff76575985f.log)未出现切线提示，不能据此保证实际光照外观。未启动交互编辑器、PIE、游戏、联机或画面验收。
