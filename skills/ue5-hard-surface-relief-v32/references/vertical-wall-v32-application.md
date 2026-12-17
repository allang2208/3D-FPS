# v3.2 锁相 AI 浮雕立面围墙与院墙扩展规范

**第一条　落盘与引用。** 先从[制作目录与功能索引](../../../Docs/Production/README.md)定位 `VillageDivisionUpgrade-R1` / `VillageWallV32`，按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)落盘；游戏资产用 `/Game/...`，制作源位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageWallV32/`。

## 立面墙体适配要点（`M_VillageWall_V32Relief`）

1. **三向/立面坐标锁相**：立面城墙（`MI_VillageHighWall_V32` 规整灰石）与低矮野石围墙/院墙（`MI_VillageLowPerimeter_V32` / `MI_VillageYardWall_V32`）按世界空间水平走向 + 垂直高度（`XZ/YZ`）锁相采样，消除墙体拐角与分段接缝处的块石双缝。
2. **雨湿与底部 20 cm 接地融合**：共用母材内原生接入 `MPC_FPS_Weather.WeatherWetness`（雨天同步降糙加深）与墙脚 20 cm 毛细潮湿/沾泥渐变，再配合 `UVillageWallRootDressing` 的延迟污渍贴花 + 半埋 `VergeR58` 碎石/矮草三件套实现零生硬切边接地。
3. **双开关与 Nanite/Non-Nanite 分流**：
   - 母材必须同时开启 **`used_with_nanite=True`** 与 **`used_with_instanced_static_meshes=True`**（覆盖 176 段院墙 ISM 批量合批与高模围墙）。
   - `15k–61k` 面雕刻围墙/墩台/城楼（`SM_VillageWall*`、`SM_HighPortalGallery*`、`SM_HighWatchtower`）开启 **Nanite**（可行走城墙廊道保持 `fallback_percent_triangles=1.0`）；`<800` 面 POM 低模高墙与可破坏碎片（`SM_HighWall` / `SM_HighWallCorner` / `SM_HighWallShard_00..08`）按规则保持 **Non-Nanite**。
