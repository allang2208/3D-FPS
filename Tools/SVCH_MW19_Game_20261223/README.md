# SVCh (`ue_svch`) COD MW19 正式接入与 D3D12 验收说明（`SVCH_MW19_Game_20261223`）

## 1. 交付概览与落盘位置
- **动作源与批准基线**：Workshop `2528829149`（MW19 FN SCAR 17 `v_scharlie.mdl` v49，SHA-256 `a74c7654...69`）+ `2459720887`（MW Base 共享重击近战与落匣音），以用户审定批准的 **R3**（38 条 60 Hz 动作 + 93 条同步事件，[`R3/Index.html`](F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/R3/Index.html)）为唯一母本。
- **音效策略（用户明示）**：
  - **开火与消音枪声（1P/3P）**：100% 保留工程现用 SVCh 枪声（`/Game/Weapons/SVCH/Audio/S_SVCH_Fire_01..04` + `RifleSuppressedAudioAssets::Bank("ue_svch")`）。
  - **其余全部音效**：采用新提取的 **39 条** COD MW19 SCAR-17 / MW Base 48 kHz 16-bit 立体声 PCM `FORCE_INLINE` 机械/换弹/拉栓/开镜/空击/检视/重击近战音效。
- **正式 UE 资产隔离目录**（共 **84 个 `.uasset`**，已登记 `Config/DefaultGame.ini` `+DirectoriesToAlwaysCook`）：
  - `/Game/Weapons/SVCH_MW19_20261223/Animations/`（**41 条 60 Hz 动作**，`BC_M4Viewmodel` + `LINEAR`，精确补偿 `SK_SVCH_RealFoldingSights` 5.000° `WPN_root` 滚转、`SightsR2` 烘焙 `WPN_bolt` 零位偏置及 `WPN_Trigger`/`WPN_SOCKET_Magazine` 原生基准）：
    - 基础与射击：`draw_first`（左手直拉左侧拉机柄）/ `draw` / `holster` / `idle`（25.67s 原生呼吸）/ `idle_empty`（LRBHO `-7.356 cm`）/ `ads_in`（含 3.57° MW19 斜倾收肩曲线，起止 0 漂移）/ `aim_idle`（真实折叠机瞄 3 点同轴零偏）/ `ads_out`（2.94° 斜倾回正）/ `fire`（7.62×54R DMR 后坐峰值 `+1.64 cm / -2.35°`）/ `fire_ads`（同轴直退 `+1.44 cm / -0.38°`）/ `fire_last`（末发空仓挂机 `-7.356 cm`）/ `dryfire`（12f 清脆空击）/ `inspect`
    - 8 条全量换弹（标准 / 快手 × 10 发 `SM_SVCH_Magazine10` / 20 发 `SM_SVCH_Magazine20` × 战术 / 空仓）：`reload` / `reload_empty` / `reload_fast` / `reload_fast_empty` / `reload_xmag` / `reload_xmag_empty` / `reload_xmag_fast` / `reload_xmag_fast_empty`（标准战术双匣 L-Grip 留匣切换由 `WPN_SOCKET_Magazine` 与骨架闲置骨 `interaction` 双轨 60 Hz 驱动，零误差交接、不掉地；空仓 `f45=0.750s` 与快手 `f26=0.433s` 触发物理抛匣）
    - 12 条移动、空跃与高位战术冲刺：`walk_loop` / `jog_loop` / `jog_out` / `sprint_in` / `sprint_loop` / `sprint_out` / `super_sprint_in`（0.333s）/ `super_sprint_loop`（12 周期 6.000s 与 SVD 步频严格同拍）/ `super_sprint_out`（0.333s）/ `jump`（23f）/ `freefall_loop`（199f）/ `jump_land`（45f，0.0000 cm 接缝）
    - 原厂折叠托与全 6 款改装后托双招式（#1 横扫重击 ↔ #2 反手砸击 × 空挥 / 命中顿帧定格）完整 8 条近战：`melee_miss_01` / `melee_hit_01` / `melee_miss_02` / `melee_hit_02` / `melee_modstock_miss_01` / `melee_modstock_hit_01` / `melee_modstock_miss_02` / `melee_modstock_hit_02`
  - `/Game/Weapons/SVCH_MW19_20261223/Grips/`（**4 套前握把参考姿态**）：`A_SVCH_MW19_grip_angled`（`SM_HRX8M_SVD` 沿 SVCh 平直底轨前移 `+4.5 cm` 避开弹匣井，100% 原样复用 SVD/M4A1 已验收 `Route8` 四指+水平大拇指抓握与 8 帧轨迹，`elbow 50.5° / wrist 26.2° / 112° FOV 护袖净空 +1.34 cm`）/ `vertical`（`21.7°`）/ `canted`（`11.3°`）/ `prism`（`24.0°`，对齐 `PrismUniform_20261223` Super90 黄金刃面模板 × `SVCHForegripAssets` 刚性座标）
  - `/Game/Weapons/SVCH_MW19_20261223/Audio/`（**39 条 48 kHz 16-bit 立体声 PCM `FORCE_INLINE` 音效**）：`S_SVCH_MW19_*`
- **外置归档与回执（F 盘）**：
  - 39 条母带 WAV 与 UE 导入回执：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MW19_GMod_20261223/Game_R1/`（含 `audio_manifest.json`、`ue_import_receipt.json`）
  - UE 5.8 D3D12 实拍验收拼图（44 格）：
    - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/UE58_D3D12_Final/SVCH_D3D12_Sheet1_CoreAndReloads.png`
    - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/UE58_D3D12_Final/SVCH_D3D12_Sheet2_AttachmentsAndIsolation.png`
    - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/UE58_D3D12_Final/SVCH_D3D12_Melee_Audit.png`
    - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/UE58_D3D12_Final/SVCH_D3D12_Sheet4_FixAudit.png`
    - `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/UE58_D3D12_Final/SVCH_D3D12_Sprint_Audit.png`（2026-12-24 方案 A 两档冲刺右臂重构 + 仿 SVD 构图 + 护袖 12 格实拍终验）

## 2. 核心 C++ 接入点与实机 5 项联调修复
- 资产与单源时序：`Source/FPSGAME/Weapons/SVCHMW19Assets.h`、`Source/FPSGAME/Weapons/SVCHMW19Camera.inl`（16 角色 60 Hz 相机轨，含 4 条双招式空挥/命中定格近战相机轨）
- 角色与动画状态机：`FPSGAMECharacter.h`（`UsesMW19SVCHMotion()` / `HasSVCHModularStock()` / `UsesSVCHFastReload()`）、`FPSGunplayAnimInstance.cpp`、`M4TacticalSprintComponent.cpp`（`SuperLoopPhi0=1.6486f`, `24*PI`，且接入 `bMW19SVD` 中途撤出平滑反转）、`RifleHipFraming.cpp`（移除旧偏移）、`RifleReloadHandoff.h`（移入 MW19 0.14s/0.10s 换弹交接分支）、`FPSGAMECharacterViewmodel.cpp`（保留 `SVCHWeaponAssets::SightUp` 5° 铁瞄水平校正）、`FPSGAMECharacter{Initialization,AssetsAudio,ActionPose,ReloadInput,Reload,WeaponState,Camera,Profile}.cpp`（补齐 `jump/freefall_loop/jump_land` 载入、专服音频门禁、`0.09s` 换弹/检视 `ActionBlendIn`）
- 枪机与前握把系统：`GripPoseLayer.{h,cpp}`（新增 `bMannyUpperFrame` 覆盖 `SK_SVCH_RealFoldingSights` / `SK_SVD_ModularStock` 上臂/三角肌求解）、`ResonanceData.inl`（`svch_0.NativeIdle/Aim` 精确对齐 `Route13[0]` 消除 9.76 cm 抢权）、`ResonanceWindows.inl`（Route 13 补齐 34 条 `A_SVCH_MW19_*` 窗口并重算 `WindowOffsets[0..15]` 同步恢复 Route 14 Saiga-12K）
- 快速近战与后坐力参数闭环：`FPSQuickCombatComponent.cpp`（解除 MW19 SVCh `AdvanceAction` 跳过锁死，恢复命中触发与冷却推进）、`QuickCombatContact.cpp`（防止旧 `ContactTime` 覆写 MW19 动作进度）、`LongGunCalibration.inl`（为 `ue_svch` 与 `ue_svd` 注册 60 Hz `EFill::Native` 实测后坐力轨，完整接入 Gunplay 后坐力/枪口抖动/稳定性/脚架/从容度/高倍镜阻尼参数，消除旧弹簧双叠）
- 双匣与落匣：`M4DrumVisual.cpp`（`KnockoutDrum` 挂接 `interaction` 骨在 `f26..f108` 以 0.0000 mm 精确 R3 位姿呈现双匣 L-Grip 换弹，空仓/快手自动隐藏 `LargeDrum` 并由 `WeaponMagazineDrop.cpp` 接管物理抛匣）、`WeaponReloadStages.cpp`
- 音频与联机/专服隔离：`LongGunAudio.{h,cpp}`（保持 `Resolve` 开火音不变，仅新增 `MechanicalGain`）、`LongGunReloadAudio.cpp`、`FPSPlayerBodyGunEffects.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`（专服跳过音频预载）、`ColdSteelIconResources.cpp`
- **快手换弹技能预留 CVar**：`fps.Weapon.SVCHFastReload`（默认 `0` = 标准双匣/空仓换弹；置 `1` 立即切换至 10/20 发快手换弹 `reload_fast*` / `reload_xmag_fast*`）。

## 3. SVD (`ue_svd`) 严格隔离边界
- `/Game/Weapons/SVD_MW19_20261223/`、`/Game/Weapons/SVDDragunov20260922/`、`SVDMW19Assets.h`、`ResonanceData.inl` `svd_0` 及 Route 8 动作资产全部零改动（仅在 `LongGunCalibration.inl` 与 `GripPoseLayer` 同步补齐 `ue_svd` 原生后坐力校准与 Manny 上臂保护）。

## 4. 验收记录
- **无头导入回读（`-NullRHI`）**：`SVCH_UE_IMPORT_OK clips=41 grips=4 sounds=39`（84 个 `.uasset`，`max_rot_deg=0.0293°`、`max_pos_cm=0.00006 cm`，39/39 音效均为 `48000 Hz 2ch PCM FORCE_INLINE`，`0 error(s)`）。
- **C++ 编译**：`FPSGAMEEditor Win64 Development` 增量编链 **`BUILD_EXIT=0`**（`UnrealEditor-FPSGAME.dll` `2026-12-23 16:35:51`，`92,679,168 B`）。
- **UE 5.8 D3D12 离屏实拍与编译冒烟**：`qa_svch_d3d12.py`（`-AllowCommandletRendering -d3d12 -RenderOffscreen`）`QA_EXIT=0`、`0 error(s)`、`COMPILED_CPP_SMOKE_OK`，40 格高分辨率 D3D12 实拍全通（含 `Sheet4_FixAudit` 实证拉机柄归位与 LRBHO、4 系前握把微距紧贴、`ads_in` 斜倾收肩与 `jump` 腾空姿态、SVD MW19 隔离完好）。

## 5. 一键回滚方案
- 原 `/Game/Weapons/SVCH/` 全部网格、原 `S_SVCH_Fire_01..04`、旧 `DA_SVCH_ElbowFitGrip` / `DA_SVCH_Grip_*` 及 `/Game/Weapons/SVDDragunov20260922/` 原位留存未删除。
- 如需回滚 SVCh 至旧版：将 `AFPSGAMECharacter::UsesMW19SVCHMotion()` 返回 `false`，将 `RifleHipFraming::Supports()` 恢复 `Definition == TEXT("ue_svch")`、还原 `LongGunReloadAudio.cpp` / `WeaponReloadStages.cpp` / `ResonanceData.inl` `svch_0` 并重编 `FPSGAMEEditor` 即可。
