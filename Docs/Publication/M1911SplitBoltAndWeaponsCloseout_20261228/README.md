# M1911「智能子弹追踪系统」· 沙鹰金弹史诗音效 · 统一脚架/枪口/动作调优收尾发布（`M1911SplitBoltAndWeaponsCloseout_20261228`）

- **发布批次**：`M1911SplitBoltAndWeaponsCloseout_20261228`（2026-12-28）
- **基线提交**：`origin/main` (`93aa6a985`)
- **发布范围**：本段对话完成的全部 9 大枪械动作/数值/建模/音频/传说玩法交付 + 收尾全景联机/专服/性能/Nanite 审计与 11 项 P0 加固。

## 1. 本次交付清单（9 项主交付 + 11 项 P0 收尾加固）

1. **M870 快速装填尾帧防抖 × 三款机枪弹药箱 C1 非线性换弹时钟（QJB-201 / PKM / M249）**：
   - 修复 M870 快装恢复待机跳变；新增 [`LMGBoxReloadTiming.h`](../../../Source/FPSGAME/Weapons/LMGBoxReloadTiming.h) 为三款机枪弹药箱（QJB-201 布弹箱 / PKM 钢箱 / M249 弹链箱）延长脱手换箱空档与总耗时（不影响非箱弹匣/弹鼓），单持 1P/3P/炮台音频与服务端弹匣权威同源驱动。
2. **通用枪械改造件数值平衡总表同步**：
   - 按 `枪械改造件总表_20261225.xlsx` 逐项校对并同步 `gunsmith.json` / `items.json` / `GunsmithModificationTier`，完成 `kv_scope_4x` 与 `tactical_vertical_foregrip` 升格特殊改造，通过 `validate_modification_copy_standard.py` 零违规门禁（`19` 表 `992` 项 + `18` 卷轴 `violations=0`）。
3. **四款 12G 霰弹枪专属枪口 4K PBR 升级 + M870 接入 + Saiga-12K 专属枪口收束**：
   - `CK-12F` 收束器、`BC-12V` 鸟笼消焰器、`SV-12X / SV-12XLP` 散弹枪消音器、`DB-12W` 鸭舌收束器全量 4K PBR / 4-LOD / 0 碰撞实装；补齐 M870 全套 4 款通用霰弹枪口接入；收束 Saiga-12K 仅保留原厂 + 4 款专属枪口并剔除通用枪口/重型 VEX 消音器。
4. **全 6 款机枪与狙击枪默认无脚架 × 统一 QJB-201 展开态脚架 × 240 Hz 双自由度物理阻尼与部署动画**：
   - 统一 [`UnifiedBipod201Assets.h`](../../../Source/FPSGAME/Weapons/UnifiedBipod201Assets.h) 覆盖 QJB-201 / PKM / M249 / M24 / SVD / SVCh：默认无脚架、统一 `SM_LMG201_Bipod{Base,LegA,LegB}` 保持展开下垂姿态、统一被动开镜耗时 `+10%` 与一致架枪收益、全 6 枪推广 QJB-201 标准 `bipod_in`/`bipod_out` 动画与 240 Hz 双自由度过阻尼摆动/开火微颤/落位回弹。
5. **大口径狙击消音器 `KRS-338H` 4K PBR 升级与图标重做**：
   - `SM_SniperHeavySuppressor` 4K PBR / 4-LOD / 0 碰撞升级与双形态图标重绘，SVD/SVCh 零滚转直坐枪口端面。
6. **M1911 通用防滑纹 V3 精修**：
   - `SM_M1911_GripSurface` 1:1 贴合原厂 `M_N9_Walnut` 轮廓并补齐 3D 钛钢螺钉与 4K V2 材质实例（全兼容三枪身）。
7. **M1911 传说枪身「智能子弹追踪系统」× 独立瞄具「SB2 无框蓝宝石微型反射镜」× 专属「硬化锻碳防滑纹」× 拓扑减面 × 垂直握把 90° `.45 ACP` 子弹升级**：
   - 全 6 骨架 `SK_*_SplitBolt_*` 4-LOD 拓扑优化（`80,073 → 51,628` tris，`-35.5%`）；独立瞄具 `SM_SB2_MicroReflex_M1911` V3 抗拖影（`MTP_AFTER_MOTION_BLUR` + `ddx/ddy` AA + 箭头尖端零视差弹道归零，常驻开镜耗时 `-10%` / 枪械稳定性 `+10%`）；枪身常驻物理攻击 `+35%` / 暴击伤害 `+25%` / 换弹速度 `-25%`，服务器权威**命中后 50%** 触发弧线蓝轨弱点追踪弹（继承全部射击效果、障碍阻挡、防递归）+ 锐利出膛音（`SW_SB2_HomingLaunch_01..03[_3D]`）；同步解锁机制覆盖 SB2 反射镜与专属 `硬化锻碳防滑纹`（`SM_M1911_SB2_GripSurface` 减面 `-82.2%` 至 `3,058` tris，4-LOD，常驻腰射散布 `-20%` / 后坐力 `-10%` / 开镜耗时 `+10%`）；全系透明弹匣与裂栓视窗 `.45 ACP` 子弹升级为垂直握把 90.0° 零缝堆叠与 2K PBR。
8. **沙漠之鹰「金色子弹 Golden bullet」史诗三段式音效升级**：
   - 用户选定发射 `01_A_SovereignCannon`、命中嵌入 `02_A_GoldSpikeImpale`、结算引爆 `03_C_ImperialExecutionCollapse` 及冷铁叠息音 `SW_DE50_GoldenTick_3P`；压制 7 份 48 kHz/24-bit `FORCE_INLINE` 母带（1P/3P RMS 差 ≤0.37 dB，配 `ATT_*`/`CON_*` `STOP_OLDEST`），接入全 11 处 C++ 1P/3P/专服链路，14 份未采纳候选与中间预览已 SHA-256 归档至 `F:/FPSGAMEData/ArtProduction/trash/DesertEagleSovereignPyre_Audio_20261228/`。
9. **收尾全景自检 11 项 P0 联机/专服/渲染/性能加固**：
   - `M1911SplitBolt.cpp`：`ResolveWeakpointWorldLocation` 增加 `Mesh->GetNumComponentSpaceTransforms() > 0` 守卫，彻底根治专用服/离屏空骨缓存退化瞄脚底缺陷；
   - `M4MuzzleVisual.cpp` / `FPSWeaponFXComponent.cpp` / `FPSPlayerBodyGunEffects.cpp`：补齐 M1911 裂栓协议无枪口件时的 Option-B `+2.95 cm` 枪口火光/烟雾/追踪弹起点偏移（1P 单持 / 1P 双持 / 3P 联机全覆盖）及霰弹枪/狙击枪口 `CullDistance = 4500 cm`；
   - `FPSSplitBoltTrailSubsystem.cpp`：4 组蓝轨 ISM 补关 `bAffectDynamicIndirectLighting = false` + `CullDistance = 9000 cm`，并对 `Emission` 标量加脏检；
   - `FPSBallisticsComponent.cpp`：`bRender` 补齐 `GI->IsDedicatedServerInstance()` 三重专服守卫；
   - `PKMBipodComponent.cpp` / `WeaponBipodDeploymentComponent.cpp`：统一 QJB-201 脚架底座及双腿补关 HWRT / MeshDF / GI 并设 `CullDistance = 4500 cm`，全入口补齐三重专服短路；
   - `DesertEagleSovereignPyreComponent.cpp`：远端队友 `OnRep_Mark` / `OnRep_HudState` 触发异步 `RequestAsyncLoad` 预热金弹引爆 VFX 与 3D 音频，消除非持有者首次观战引爆时的 GameThread 同步卡顿；
   - `WeaponOwnershipPreloadSubsystem.cpp` / `WeaponSwitchStreaming.cpp`：补齐沙鹰金弹纯视觉/音频预加载的 `!IsRunningDedicatedServer()` 短路；
   - `Config/DefaultGame.ini`：补齐 `/Game/Weapons/LMG201/Production20260927` 至 `+DirectoriesToAlwaysCook`（确保 6 枪统一脚架网格在打包版本必入 Cook）。

## 2. UE 5.8 `-NullRHI` 资产冷检与编译状态

- **无头资产核验**：经 V3.5 `Invoke-UEPython.ps1` 冷重载回读本轮全部新建/升级模型（`14` StaticMesh + `6` SkeletalMesh + `21` Material/MIC + `39` Texture2D + `13` SoundWave）：
  - **Nanite 决策**：全部 14 份武器动态小件/半透光学镜/透弹弹匣均按 `nanite-decision-rules.md`（C/E/F 类）保持 `Non-Nanite` + **3~4 级显式 LOD**（屏占比非零）、`0` 碰撞（脚架旧体运行时显式 `NoCollision`）；6 套 `SK_*_SplitBolt_*`（D 类）均绑持久 `USkeletalMeshLODSettings` 4 级 LOD；
  - **材质/贴图/音频**：全部不透明武器母材 `used_with_static_lighting=True`、`WeaponWetness=True` 并 100% 注册于 `WeaponSurfaceStandard::SelfWetSource()`；`39/39` 贴图 `NeverStream=False` 且压缩/sRGB 规范；`13/13` 音频 `FORCE_INLINE` + 完整 `ATT_*`/`CON_*`。
- **编链与文案门禁**：
  - `validate_modification_copy_standard.py`：`19` 表 `992` 项 + `18` 卷轴 `violations=0`；
  - V3.5 `Build-Editor.ps1` 批次 `0639340597131145858-76236e6d394747bf854daa091d8dbf42`（含前序 `0639340565208558173`）完成实际编链，**`BUILD_EXIT=0`**，`UnrealEditor-FPSGAME.dll` 最新链接且全部 12 份改动源码 **`OUR_STALE_COUNT=0`**；
  - **`runtime_tested=false`**（遵循全局规则未主动启动交互式 UE 编辑器或多人 PIE）。
- **仓库边界**：独立源码与可无冲突回放的 `origin/main` 共享源码已直接入库；本机拆分宿主（含 `ModificationPlans.cpp`、`FPSGAMECharacter*.cpp`、`FPSBallisticsComponent.cpp`、`FPSWeaponFXComponent.cpp`、`FPSPlayerBody*.cpp`、`DesertEagleSovereignPyreComponent.*`、`WeaponOwnershipPreloadSubsystem.cpp`、`WeaponSwitchStreaming.cpp`、`ColdSteelPlayerHit*.cpp`、`UI/*` 等 38 份宿主消费者改动）已完整导出为作用域补丁 [Integration/splitbolt-weapons-host.patch](Integration/splitbolt-weapons-host.patch) 并登记于 [Integration/order.json](Integration/order.json)。

## 3. 双盘 `trash` 可逆归档与 SKILL 经验沉淀

- **双盘可逆归档（零误删、100% SHA-256 回读校验）**：
  - 本批汇总见 [retired-summary.json](retired-summary.json)，逐文件 SHA-256 清单存于隔离区外 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M1911SplitBoltAndWeaponsCloseout_20261228/retired.json`；
  - 仅保留各功能终版可编辑母本（`.blend` / `.bin` / 终版 6-Rig & 弹匣 & 瞄具 FBX / 正式导入 4K/2K 贴图 / 48 kHz 24-bit 终版母带 WAV / 正式可重建生产脚本与回执）；全部阶段备份 `Before/`、中间烘焙通道、`.blend1`、检测截图与拼图板、临时 `Work/` 日志、`39` 份一次性 QA/概念/诊断脚本及对话 `scratch/` 已归入 `F:/FPSGAMEData/trash/M1911SplitBoltAndWeaponsCloseout_20261228/` 与 `D:/FPS3D/FPSGAME/trash/M1911SplitBoltAndWeaponsCloseout_20261228/`（另含本会话早前归档于 `F:/FPSGAMEData/ArtProduction/trash/DesertEagleSovereignPyre_Audio_20261228/` 的 14 份沙鹰未选候选音轨）。
- **沉淀 SKILL**：
  - 新增武器专题参考 [m1911-splitbolt-optic-bipod-and-lmg-clock-contracts.md](../../../skills/ue5-weapon-workflow/references/m1911-splitbolt-optic-bipod-and-lmg-clock-contracts.md) 并接入 [skills/ue5-weapon-workflow/SKILL.md](../../../skills/ue5-weapon-workflow/SKILL.md)；
  - 补充收尾联机/性能核查条目至 [closeout-audit-checklist.md](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)。
