# 提灯观者 / 无眼观者（ChainWatcher）100× 根缩布娃娃爆炸根治、零布料尸体切换与共享骨架变体规范（2026-12-18 V4.3–V4.5 实战沉淀）

**第一条（FPSGAME）　文件位置与引用路径。** 新建或维护怪物与布娃娃物理资产前，先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)，正式资产位于 `/Game/Monsters/...`，制作源与回执按功能批次归档于 `F:/FPSGAMEData/ArtProduction/`。

## 1. 根骨 100× 缩放骨架的 `UPhysicsAsset` 关节百米拉扯爆炸根治（V4.3 血泪根因）

当骨架由 Blender `0.01` 米制导出至 UE 厘米制而带有 `root_001`（`scale = 100`）时，布娃娃死亡第 2 帧可能出现**尸体瞬间拉飞百米、天空出现巨型黑色拉伸物体**的致命故障，由两个叠加缺陷导致：

1. **严禁剥离 `Frame2` 本地约束锚点的 `100×` 缩放**：UE 5.8 运行时 `InitArticulated` 会将骨骼局部 `SetRefFrame(EConstraintFrame::Frame2, ...)` 再次乘以父骨缩放；若烘焙脚本提前把 `Pos2` 转换成厘米值写入，实机将再乘 `100×` 变成 `-5760 ~ -6511 cm`，导致物理求解器第 2 帧把肢体扯飞百米横跨天空。
   - **正确做法**：保持 `SetRefFrame` 在未剥离缩放的骨骼本地空间，并在 `StartDeathRagdoll()` 中增设**运行时刚体厘米锚点守卫**（核查关节世界锚点偏差与极限夹紧，防止任何非法量级进入求解器）。
2. **修改 `Joint->DefaultInstance` 后必须调用 `Joint->SetDefaultProfile(Joint->DefaultInstance)`**：UE 5.8 的 `UPhysicsConstraintTemplate` 落盘序列以 DefaultProfile 为真源；漏调 `SetDefaultProfile` 会导致全部 23 组角限位（`Swing1/Swing2/Twist`）与 `bDisableCollision = true` 在保存 `.uasset` 后静默丢失，进局关节完全无阻尼无限制。
3. **验证口径**：离线烘焙后必须在真实 `-game` 地图（如 `/Game/GameMaps/DayNight_Lighting`）及无头 `RunHeadlessRagdollFloorAudit` 同时核验所有关节锚点厘米级误差、`ang=(1,1,1)`、`disCol=1`、`freeze_pop_cm = 0.00`、`min_bone >= 4 cm`。

## 2. 死亡动态 Chaos Cloth 浮空与零布料 `CorpseFollow` 尸体安全切换

带动态布料（裆布/裙摆/破布披风）的大型人形怪进入布娃娃后，动态 Chaos Cloth 极易与物理资产脱节、悬空或把残缺切片拉长：

- **双网格零布料尸体分离**：在 Blender 导出同骨架、同 PhysicsAsset、零 Chaos Cloth 绑定、静态贴腿烘焙的 `CorpseFollow` 尸体网格（如 `SK_ChainWatcher_CorpseFollow` / `SK_EyelessWatcher_CorpseFollow`）。
- **死亡切换三连守卫**：
  1. 切换尸体网格前必须清空覆写材质槽：**`BodyMesh->EmptyOverrideMaterials()`**，防止原网格动态 MID 错槽串到尸体/灯笼罩上（实测曾导致灯笼罩串青光）。
  2. 先置 `ClothBlendWeight = 0.f` 并 `SuspendClothingSimulation()`，再切换 `CorpseFollow` 并启动布娃娃。
  3. 布娃娃静止冻结（`FreezeDeathRagdoll`）时切用零开销 **`UMonsterCorpsePoseAnimInstance`** 锁定最终姿态（`freeze_pop_cm = 0.00`），并纳入 `UHumanoidRagdollBudget` 预算回收。
- **变体布料绑定白名单**：`WitchRebuiltAuthoring.cpp` 的 `BindCoincidentGarment` 按骨骼网格名称子串匹配，新增共享布料变体（如 `EyelessWatcher`）时必须同步加入子串判断，否则变体布料在运行时回退默认绑定导致穿模或飘浮。

## 3. 共享骨架 Boss 变体与红光随机事件零显存增量复用

- **子类零增量变体模式**：`AEyelessWatcherMonster : public AChainWatcherMonster` 仅覆写 `GetBodyMeshPath()`、`GetCorpseMeshPath()` 与开关字段（`bCanUseEyeLaser = false`、`bDropsHorrificEyeballOnDeath = false`），即可与本体 100% 共用全部 60fps 动画（`Idle / Walk / Chase / Hit / Death / AttackLanternWhip / AttackGroundSlam`）、`SK_ChainWatcher_PhysicsAsset`、紫色冲击波 VFX 与 48 kHz/24-bit 砸地爆震音效（`+0 MB` 动画/音频重复开销）。
- **参考源码与脚本**：`Source/FPSGAME/Monsters/ChainWatcherMonster.{h,cpp}`、`EyelessWatcherMonster.{h,cpp}`、`WitchRebuiltAuthoring.cpp`、`Tools/Monsters/ChainWatcher/{step1b_split_loincloth_blender.py,step1c_export_chain_watcher_corpsefollow_blender.py,step15_build_eyeless_watcher_blender.py,step16_import_eyeless_and_corpse_ue5.py}`。
