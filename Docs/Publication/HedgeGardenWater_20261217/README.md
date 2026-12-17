# 树篱迷宫与水体推广 · 2026-12-17

本批承接 [V18.1](../HedgeMazeCloseout20261215/README.md) 和[隐藏通道](../HedgeMazeHiddenPassageAndRootseerCloseout20261216/README.md)。日常制作根为 `D:/FPS3D/FPSGAME`，正式 `Content` 联接至 `F:/FPSGAMEData/Content`。Git 仅收录本批代码、文本配置、作者工具和经验，不分发 UE 二进制、原始模型、贴图、第三方素材、工作宿主或实拍媒体。

## 恢复路径

- [制作入口](../../../SourceAssets/HedgeMaze/README.md) · [T6 日晷](../../../Tools/WorldGeneration/HedgeMaze/PlanA36/README.md) · [T3 圣泉](../../../Tools/WorldGeneration/HedgeMaze/PlanA40/README.md) · [墙面、隐藏门与分级](../../../Tools/WorldGeneration/HedgeMaze/PlanA53/README.md)。迷宫制作源在 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA*`，正式地图为 `/Game/GameMaps/Design/L_HedgeMaze_Subject`，包位于 `/Game/Dungeons/HedgeMaze`。V31 为布局调整。固定地图实例和[随机目录](../../../Content/ColdSteelData/hedgemaze_catalog.json)须配套恢复。
- [双样板](../../../Tools/Fluids/ClearwaterV2/README.md) · [雨天推广](../../../Tools/Fluids/ClearwaterV2Rain/README.md) · [风雨环境](../../../Tools/Fluids/GardenWeather/README.md)。正式包在 `/Game/Fluids/ClearwaterV2`、`/Game/Fluids/ClearwaterV2Rain` 和 `/Game/Fluids/GardenWeather`。按 `F:/FPSGAMEData/ArtProduction/` 下的 `HedgeMaze/20261215–17-PlanA*`（按各版实际日期）、`ClearwaterV2/20261217`、`ClearwaterV2/20261217-Rain`、`GardenWeather/20261217` 各自发布回执恢复，保留原材质及关联库。最后叠加[35 个网格的最终版本](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/published.json)。
- [收尾报告](../../../Tools/Fluids/HedgeWaterCloseout/README.md)记录保存后回读、源码构建、种子和碰撞数据。历史本机构建的 DLL 时间为 23:17:25，未运行真实双机及最终雨天性能验收。Git 裁剪版本未单独构建，不包含其他任务尚未发布的运行时代码。
- 主线已有静态书模型，保留原放置。其他任务独立维护的动态书、隐藏宝箱和红光事件不随本批发布。带有 `bRepHiddenBossCleared`、`ManagedSmokeVfx` 的本机宿主已经应用了[迟加入保护补丁](Integration/HiddenBossGuard.patch)。等相关宿主进入主线后，仅当清场仍无条件重置该标志时，按补丁合并服务端判断。缺少该字段的旧主线不应用此补丁。
- 本批生产前原件和恢复哈希在 [Before](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/Before/) 与各制作批次中。按路径、版本和哈希核对后按需恢复。NAS 待备份，单独克隆仓库不能恢复资产库。

## 清退与后续维护

- 主清单在 [Retirement/manifest.json](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/Retirement/manifest.json)。`units` 记录原路径、目标、原因和保留替代物，`files` 按顺序记录所属单元序号、原路径、目标、字节数、修改时间、硬链接数和 SHA-256，`junctions` 记录单元序号、旧联接及目标。原工作路径在 `trash/HedgeGardenWater_20261217/D`，外置文件在该目录的同级 `F` 下。仅按需逐个恢复，不将旧宿主覆盖回正式工程。临时联接保留路径记录，归档中不挂载正式库。
- 已退役审图页面和媒体按原层级存放，仍使用的机位、数值记录、最终概念图、Blender 成稿及来源说明保留。整理工具和一次性发布索引另列在 [Retirement](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/Retirement/)。
- [地编](../../../skills/ue5-landscape-authoring/references/hedge-seams-and-foliage.md) · [水体](../../../skills/ue5-fluid-vfx-workflow/references/clearwater-surface-lifecycle.md) · [天气](../../../skills/ue5-weather-workflow/references/garden-rain-and-shelter.md) · [收尾](../../../skills/fpsgame-task-closeout-audit/references/procedural-scene-readback.md)
