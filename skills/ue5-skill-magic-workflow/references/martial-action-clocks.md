# 连段武技与跃击的动作、权威时钟

本页收敛为仓库内发布快照入口：[完整规则与逐条原因](../../_shared/ue5-skill-magic-workflow/references/martial-action-clocks.md)。

- 共用规则在个人维护源修改，获授权发布时更新上述快照；工程专属增补仍写在对应工程文档。原因：同一规则保留两份正文会在后续修订时重新分叉。
- 当前入口已包含仓库内发布快照，换机时按快照清单恢复所需资料。原因：仓库相对链接不依赖个人目录，快照仍需与本次发布版本对应。
- 下列原章节名只保留旧链接定位，不代表额外执行步骤。原因：已存在的章节引用需要继续落到可识别的位置，执行规则仍以维护源为准。

## 连段与镜头

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/martial-action-clocks.md)中的同名章节。

## 跃击混合轨迹

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/martial-action-clocks.md)中的同名章节。

## 数值与说明

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/martial-action-clocks.md)中的同名章节。

## 双手锤跃击的落地交接

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/martial-action-clocks.md)中的同名章节。

## 跃击穿怪落点防头顶卡死与城墙/斜坡口径（2026-12-04 工程增补）

- **大体型怪物头顶防卡死**：起跳至腾空及落地 `0.28 s` 缓冲期内将玩家胶囊 `ECC_Pawn` 暂改 `ECR_Overlap`（保留原响应值，`EndPlay` 强制还原），同时在 `IsValidLandingSpot` 与 `CompleteLeapLanding` 双重拒收非 `VillageDefense` 怪物落点；缓冲结束先对仍重叠怪物建双向 `IgnoreActorWhenMoving` 再恢复 `ECC_Pawn`，随后在 `PerformMovement` 内按 `≤240 cm/s`、`≤12 cm/帧`、总预算 `≤110 cm` 平滑滑离（顺应 WASD、不瞬移不推崖），离开碰撞半径 `+6 cm` 后逐体自动恢复实心碰撞。
- **城墙、斜坡与卡死阈值**：`VillageDefense` 城墙/城门继承 `APawn`，落点与冲击波扫描不得按 `APawn` 一刀切跳过；`TickLeapStrike` 上坡落地不因 `Velocity.Z > 0` 跳过 `ComputeFloorDist`；`LeapStalledTime` 位移重置阈值设 `8 cm`，`bLeapPending` 配 `2.5 s` RPC 超时防卡忙；冲击波判定用「法向平面垂距 `≤85 cm` + 绝对高差 `≤185 cm`」兼顾斜坡与多层楼板隔离。
- 入口：`Source/FPSGAME/Skills/LeapStrikeMotion.h`、`Movement/FPSLeapRootMotionSource.cpp`、`Production/ProductionLeapStrike.cpp`、`Production/WarhammerShockwave.cpp`。
