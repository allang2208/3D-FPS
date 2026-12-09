# WildlifeLoot20261207 — 阶段 1 野生动物战利品收束资产源索引

按 [WORKFLOW.md §4.1](../../WORKFLOW.md#41-存储分配与文件操作边界) 双盘落位：

- **可编辑大型源（F 盘物理目录）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/`
  - `Blends/SM_{RawMeatChunk,RoastedMeatChunk,RawLargeSteak,RoastedLargeSteak,Leather_T1..T4}.blend`
  - `Export/SM_*[_LOD1|_LOD2].fbx`（8 套网格 × 3 档 LOD = 24 份 FBX）
  - `Maps/T_*_{BaseColor,ORM,NormalGL}.png`（8 套 × 3 通道 = 24 张 1K PBR 原图）
  - `Icons/{raw_meat_chunk,roasted_meat_chunk,raw_large_steak,roasted_large_steak,leather_t1..t4}.png`
- **正式 UE 5.8 包（F 盘经 `Content/` 联接）**：`/Game/Items/WildlifeLoot20261207/{Meshes,Materials,Textures}/`
- **制作与发布脚本（D 盘源码库）**：`D:/FPS3D/FPSGAME/Tools/WildlifeLoot20261207/`
- **发布与退役清单回执（F 盘隔离目录外）**：`F:/FPSGAMEData/ArtProduction/WildlifeLoot20261207/`
- **审查图（F 盘）**：`F:/FPSGAMEData/ArtReviews/WildlifeLoot20261207/`
- **退役旧资产归档（D 盘 `trash/`）**：`D:/FPS3D/FPSGAME/trash/WildlifeLootConsolidation20261207/`
