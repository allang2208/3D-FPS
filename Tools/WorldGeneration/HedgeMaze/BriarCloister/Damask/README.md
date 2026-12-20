# T2 大马士革蔷薇 R2

[制作入口](../../../../../Docs/Production/README.md) · [工程存储规则 4.1](../../../../../WORKFLOW.md#41-存储分配与文件操作边界)。本版本只接管 T2 的花丛、柱头花枝及落瓣，不改共享白花、回廊建筑和水面。

- D 盘制作索引为 SourceAssets/HedgeMaze/。F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BriarDamaskR2/ 保存 Damask.blend、六个本地原点 FBX 和 T_BC2_Velvet.png。原叶片及花瓣微纹理来自已有 WhisperGardenR3 的 Quixel 图集，原始素材和来源见该制作源的 Fab/。
- UE 包根 /Game/Dungeons/HedgeMaze/BriarDamaskR2/。HedgeMazeDungeonGenerator.cpp 以 bc2_briar_0..2、bc2_crown_0..1 和 bc2_petals 读取六款模型。柱头两组使用各自的实例池。沿用种子与摆放坐标。M_BC2_Damask 在网格槽中直接绑定，原有 T2 染色覆盖已退出。
- F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-BriarDamaskR2/ 为隔离宿主及回执目录。可从同名 Content 子目录仅恢复 R2 包，按 catalog.json 恢复引用。退回 R1 时只从 Before/ 合并对应的模型键和三处材质覆盖，保留并行工作。R1 旧网格及材质未删除。
- 在系统 Python 运行 velvet.py，Blender 后台运行 roses.py，末参数指向制作源。BC_SOURCE、BC_STAGE、BC_RECIPE 对应外置源、隔离宿主与此脚本目录。宿主预备 MPC_FPS_Weather、T_WG3_Flora_D/N/ORM；UE 5.8 传统 FBX、D3D12 SM6 PythonScript commandlet 运行 import_ue.py。最后构建 FPSGAMEEditor。
- 取色参考为 T2 V1 入口概念图与 R1 Garland 实拍。花瓣以独立的冷酒红明度曲线控制，贴图用于叶脉、材质和细微明暗。512 平方像素的附加遮罩记录表面纤维斜率及色素纹。花瓣不连接自发光。UV1 分别记录层次与器官编号，花蕊减弱金黄，落瓣额外压暗。花苞 16 瓣、半开 24 瓣、完整花头 28 瓣；四级 LOD，关闭碰撞。旧版图集仅作参考。
