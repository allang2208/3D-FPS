# HunterLodge-R6 狩猎小屋与伐木场延伸道路 · 跨盘制作源索引

按 [FPSGAME 工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界) 与 [制作目录与功能索引](../../Docs/Production/README.md) 规范，本目录为 D 盘轻量化逻辑入口，大体量可编辑制作源、正式 UE 包与审查渲染位于 F 盘：

| 类别 | 路径 |
|---|---|
| 地形/道路/PCG 源批次 | `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild/` |
| 建筑/路边栅栏与道具 FBX / 清单源 | `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207/`（29 份 FBX：`ArchFBX/`、`PropsFBX/`、`arch_manifest_r1.json`、`props_manifest_r1.json`，29/29 通过 R6 法医级 `0/0` 共面审计与多岛 BVH 做旧烘焙） |
| 自研无缝法线 PBR 贴图源 | `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R2_20261208/Textures/` |
| 正式 UE 资产与子关卡 | `/Game/ForestPathStudy/VillageRegion/HunterLodge/`（实盘 `F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/HunterLodge/`，含 `L_ForestHunterLodge.umap` 与新版做旧主材质 `M_HunterLodge_NormandyArch`）及 `L_ForestPathVillage.umap`（`LumberRoad_WoodlandFence`） |
| 制作与法医审计回执 / 改前备份 | `F:/FPSGAMEData/ArtProduction/HunterLodge/R6_20261208/forensic_audit_r6_clean.json`（29/29 零共面法医报告）、`R1_20261207/install_r1_receipt.json`（`HunterLodge-R6` 回执）、`R5_20261208/Before/`（地图备份与 SHA-256） |
| Blender / UE 5.8 D3D12 审查图 | `F:/FPSGAMEData/ArtReviews/HunterLodge/R6_Forensic_20261208/`（16 视角法医级 4×4 验收板 `hunter_lodge_r6_forensic_16view_sheet.png` 与 `hunter_lodge_r6_qa_metrics.json`）、`R5_Polish_20261208/`、`R4_GroundDressing_20261208/` |
| D 盘制作与审计脚本 | `Tools/WorldGeneration/ForestVillage/prepare_hunter_lodge_terrain_r1.py`、`Tools/WorldGeneration/HunterLodge/{author_hunter_lodge_pbr_textures_r2,hunter_lodge_weathering,audit_hunter_lodge_forensics,build_hunter_lodge_arch_r1,build_hunter_lodge_props_r1,install_hunter_lodge_r1,capture_hunter_lodge_r6_qa,compose_hunter_lodge_r6_sheet}.py`、`Tools/OutpostUpgrades/build_hunterlodge_outpost_art.py` |
| 修女外围据点升级卡 UI 与原画 | 原画备份 `F:/FPSGAMEData/ArtProduction/SourceAssets/UI/HunterLodgeOutpost20261208/` · 深色 UI QA 拼图 `F:/FPSGAMEData/ArtReviews/HunterLodge/OutpostUpgradesUI_20261208/HUNTERLODGE_OUTPOST_ART_QA.png` · 运行时资产 `Content/ColdSteelUI/OutpostUpgrades/{HunterLodgeCamp.jpg,hunterlodge_{scale,tanning,forage,bounty}.png}` |
