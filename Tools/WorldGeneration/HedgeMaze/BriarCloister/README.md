# T2 哭泣荆棘回廊 · R1

按 [制作索引](../../../../Docs/Production/README.md) 和 [WORKFLOW 4.1](../../../../WORKFLOW.md#41-存储分配与文件操作边界) 落盘。工程从 D 盘 FPSGAME.uproject 开发。只在 T2 使用以下新包，保留其他主题。

## 恢复位置

- 源目录 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BriarCloisterR1/`，逻辑索引 SourceAssets/HedgeMaze/。保留用户提供的 Meshy_AI_Gothic_Stone_Arches_20261219_texture_remesh_quad.glb、BriarCloister.blend、BriarCloisterDressed.blend、CloisterFont.blend、FBX、4K 纹理和配方记录。
- 制作批次 `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-BriarCloisterR1/`。**只从 Court/Content/Dungeons/HedgeMaze/BriarCloisterR1/ 恢复正式包**，其余宿主含早期切面及碰撞版本。Court/saved.json 与 Court/import.log 为导入记录，T2.json 为目录键，Before/ 为变更前快照。依赖副本不得回写到共享资产。需要回退时仅合并 T2 改动，不整份覆盖并行工作。
- 游戏包根 `/Game/Dungeons/HedgeMaze/BriarCloisterR1`。目录为 Content/ColdSteelData/hedgemaze_catalog.json，原生入口为 Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp、HedgeBriarCourt.h 与 WorldGeneration/RiverPilotFXSubsystem.cpp 的独立八角水面匹配。地图依种子生成，不需要重存关卡。
- 从工程根用系统 Python 执行 stone.py；Blender 5.1 后台依次执行 kit.py、thorns.py、font.py，末参数均为上述源目录。以厘米导出。复制依赖用 Python stage.py，末参数为独立宿主。设置 BC_STAGE、BC_SOURCE、BC_RECIPE 分别指向独立宿主、源目录和脚本目录。UE 5.8 开启 PythonScript、关闭 Interchange FBX，D3D12 SM6 无窗口运行 import_ue.py。重新构建 FPSGAMEEditor。

## 组合约定

- 10×8 格，32×25.6 m。以房心为基准，沿 X 两列各四跨。Y 为 ±710 cm，柱心 X 为 −960、−480、0、480、960 cm。柱头标高 410 cm，两拱脚分别承托于同一块柱头两侧。A 泪滴、B 三叶、C 百合、D 人面各一跨，随机洗牌后对侧错位排列。各柱使用独立简化 UCX，拱顶沿曲线分段，不使用封住拱洞的整体盒碰撞。
- 四个原拱顶均来自 GLB。柱身为独立共用件，C 型柱几何改取 A 款另一根柱身以处理扫描切线，C 型拱顶保留原百合花饰。校色保留原 UV0 和法线，UV1 储存补切面与近地潮湿权重。柱饰加入贴柱荆棘、暗红蔷薇、灯具、蜡烛及落叶。红花独立派生自 T5 花材，不改白花。
- 中央为外径 280 cm、高 90 cm 的八角石盆，实底高 76 cm，浅水面高 84 cm，复用 A32 Clearwater 水面。保留中段上方净空。横跨两廊的荆棘主拱、翡翠泪滴以及对应滴落表现均暂不制作。

暗红蔷薇由 [R2 独立模型和材质](Damask/README.md) 接管。R1 的白花染色方案仅用于历史版本恢复。

[八角石盆 R3](FontR3/README.md) 替换旧盆体和铜饰。独立水面、浅水参数及位置仍用 R1，R1 图集为历史记录。
