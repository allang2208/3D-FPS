# 共生心脏（`ASymbioticHeartBoss`）心脏弱点排查与修复记录（2026-12-28）

## 1. 结论与根因

`ASymbioticHeartBoss` 原本在代码中配置了 `HeartWeakpointSphere` 与 `heart_core` 弱点逻辑，但实际战斗中几乎无法触发心脏弱点暴击，根因共 **4 项**：

1. **主因（致命）：`PrepareSymbioticPhysics` 使用了反号 Blender `-Y` 朝前偏移，导致 `spine_01`/`spine_02` 物理球向前伸出彻底挡住心脏**
   - `SK_SymbioticHeart` 由 Blender（`-Y` 朝前）经 `convert_scene=True` 导入 UE 5.8 后翻转为 **UE 组件空间 `+Y` 朝前、`-Y` 朝背**（实测网格包围盒 `Y=[-54.98, +61.81] cm`，挂载 `Yaw=-90°` 使组件 `+Y` 对齐 Actor `+X` 正前方）。
   - 原 `PrepareSymbioticPhysics` 仍按 Blender 符号给背部 `spine_01` 施加 `+16 cm`（半径 `46 cm`，前缘伸至 **`Y=+58.0 cm`**；在心脏高度 `Z=150 cm` 处达 `Y=+53.4 cm`）、给 `spine_02` 施加 `+14 cm`（半径 `40 cm`，前缘 `Y=+48.0 cm`），反而给 `heart_core` 施加 `-4 cm`（向背缩至 `Y=+10.0 cm`，前缘仅 `Y=+42.0 cm`），连 `HeartWeakpointSphere`（`Y=+14`, `R=36`, 前缘 `+50.0 cm`）也被 `spine_01` 从正面完全包住。
   - Blender 全角度射线模拟验证：修复前正面瞄准心脏 9 个表面点弱点命中率仅 **12.5%（71/567）**，正中心水平站射 **0%**（全部被 `spine_01`/`spine_02` 截胡）；`MineWeakpointAuditCommandlet` 仅对 `HeartWeakpointSphere` 孤立调用 `LineTraceComponent` 未做全 Actor 射线检测，因此未拦截此问题。
2. **心脏弱点体积偏移与过大 + 缺少 `ECC_WorldDynamic` 响应**
   - 视觉心脏网格在 UE 组件空间位于 `X=[-15.9, +16.8]`、`Y=[+2.9, +36.4]`、`Z=[135.6, 170.7]`（中心 `(0.8, +18.1, 154.6)`），而原 `HeartWeakpointSphere` 停在 `heart_core` 骨根 `(0, +14.0, 150.0)` 且半径达 `36 cm`、仅阻挡 `ECC_Visibility`；侧肋 `rib_jaw_l/r`（`R=24 cm`）在 `X∈[-8, +8]` 中线交叠遮挡下缘。
3. **联机客机命中结算缺失回溯且 `FindClosestBone` 误吸附 `grab_anchor`/`rib_jaw_l/r`**
   - 远端客机上报命中后，`ColdSteelPlayerHitSettlement.cpp` 会清空 `BoneName`/`Component`；原 `FMonsterNetworkHitHistory` 未接入 `ASymbioticHeartBoss`，回退到 `Mesh->FindClosestBone(ImpactPoint)` 时，心脏前表面（`Y≈+36 cm`）常更靠近位于 `(0, +58, 146)` 的 `grab_anchor` 或 `(±16, +16, 132)` 的 `rib_jaw_l/r`，导致权威端 `IsWeakpointHit` 返回 `false`。
4. **致死弱点击杀反馈丢失**
   - 原 `ASymbioticHeartBoss::IsWeakpointHit` 开头存在 `if (IsDead()) return false;`，击杀最后一枪在 `ApplyHit` 将 Boss 置死后立即被 `FPSBallisticsComponent`/`FPSGAMECharacterFiring` 查询以播放弱点暴击音效时返回 `false`。

## 2. 本次修复内容

- **[SymbioticHeartBoss.h](../../Source/FPSGAME/Monsters/SymbioticHeartBoss.h) / [SymbioticHeartBoss.cpp](../../Source/FPSGAME/Monsters/SymbioticHeartBoss.cpp)**
  - 在 `SymbioticBossAssets` 建立 UE `+Y` 朝前统一几何常量，修复 `PrepareSymbioticPhysics` 全部反号偏移：`spine_01`（`R=38`, `(0, -20, +8)`）、`spine_02`（`R=34`, `(0, -18, +16)`）、`pelvis`（`R=30`, `(0, -6, +4)`）、`crystal_crown`（`R=42`, `(0, -12, +34)`）归位背部；`heart_core`（`R=22`, `(0, +5.5, +4.5)`）居中包覆视觉心脏 `(0, +19.5, 154.5)`；`rib_jaw_l/r` 外移至侧肋不越中线；`foot_l/r` 前移至脚趾 `+Y`。
  - `EnsureAssetsLoaded()` 从 `RefSkeleton` 精确反算 `HeartCoreLocalOffset` / `HeartCoreLocalForward` / `Spine01LocalOffset` / `Spine02LocalOffset`，将 `HeartWeakpointSphere`（半径收紧为 `23.5 cm`，同时阻挡 `ECC_Visibility` 与 `ECC_WorldDynamic`）与 `heart_core` 物理球同心对齐到视觉心脏中心。
  - `IsWeakpointHit` 移除 `IsDead()` 早退以保留致死暴击音效/HUD 标记（死亡时已禁用碰撞不会误击尸体）；补充 `IsPointOnHeartWeakpoint` 前半球空间 + 背脊遮挡校验。
  - `TakeDamage` 命中弱点时触发轻量 `MulticastHeartWeakpointFlash`（仅客户端驱动 `HeartGlowLight` 0.22 s 暖金红瞬闪，专用服零开销）。
- **[MonsterNetworkHitHistory.cpp](../../Source/FPSGAME/Monsters/MonsterNetworkHitHistory.cpp)**
  - 将 `ASymbioticHeartBoss` 纳入 `FMonsterNetworkHitHistory`（30 Hz 追踪 `heart_core`/`spine_01`/`spine_02`/`pelvis` 4 骨位姿回溯），在客机结算首轮按 `ClientFireTime`（`0 / -0.05 / -0.10 s`）验证历史心脏半球位置与背脊遮挡，彻底消除 `grab_anchor`/`rib_jaw` 误吸附与穿背伪报。
- **物理资产重烘保存（F 盘正式资产）**
  - 通过 V3.5 队列执行 [rebake_symbiotic_heart_physics_20261228.py](../../Tools/Monsters/SymbioticHeart/rebake_symbiotic_heart_physics_20261228.py) 重烘并保存 `/Game/Monsters/MineZombies/SymbioticHeart/Meshes/SK_SymbioticHeart_PhysicsAsset`（`SK_SymbioticHeart_PhysicsAsset.uasset` SHA-256 由 `55975DC9...FAB6A` 更新为 `A66EF38A...11DA8`）。

## 3. 验证与产物回执

- **Blender 全动作离线几何验证**：静态正面心脏 9 点命中率 **12.5% → 100.0%（567/567）**；8 套活体战斗动画（Idle / Walk / RitualSway / HitReact / StunLoop / GrabWhiff **100.0%**，KickAttack **96.8%**、GrabCharge **97.1%** 仅极端侧角自然受挥臂/侧肋遮挡），背部/皇冠/矿工头/四肢 **0% 误判**，全身无漏检。
- **编译（实际重链，`LinkedModule=true`）**：V3.5 票号 `0639340669041526968-3f78cd566a3b434da9dd26fe0dc699a2`，`FPSGAMEEditor Win64 Development` 29/29 动作 `ExitCode=0`，产物 `UnrealEditor-FPSGAME.dll`（`BuildId=55116800`，SHA-256 `11689E6E623B0B47EBCEE50355D5BDE346CB3C8AF576E8176CC7F3CAEC98B571`），回执见 [build_editor_receipt.json](F:/FPSGAMEData/ArtProduction/Monsters/SymbioticHeart/WeakpointFix_20261228/build_editor_receipt.json)。
- **UE 5.8 物理资产重烘**：V3.5 票号 `0639340675652093945-2a6376bdbaf94dd492f70e32585b891b`，`ExitCode=0`，`physics_baked=true`、`saved_physics_asset=true`，回执见 [physics_rebake_receipt.json](F:/FPSGAMEData/ArtProduction/Monsters/SymbioticHeart/WeakpointFix_20261228/physics_rebake_receipt.json)。
- **修改前备份与恢复**：F 盘 [Before/manifest.json](F:/FPSGAMEData/ArtProduction/Monsters/SymbioticHeart/WeakpointFix_20261228/Before/manifest.json) 保存 4 个原始文件与 SHA-256。
- **运行状态**：`runtime_tested=false`（未启动交互式编辑器或 PIE，待实机复测）。
