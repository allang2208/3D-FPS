# DW715 / RSh-12 单持 V5 快装换弹、抬高待机与左甩转轮修复 · Game R2 (`DW715_BasiliskFull_20261221/GameR2`)

## 1. 交付内容与正式 UE 资产
- **正式 UE 5.8 包（`D:/FPS3D/FPSGAME/Content` → `F:/FPSGAMEData/Content`）**：
  - **新增 V5 纯 COD 快装器换弹动作（180 Hz，3.6667 s，`SK_DW715_Manny` 骨架，`BC_M4Viewmodel` 压缩）**：
    - `/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_speed_cod`
    - 基于用户认可的 V5 快装 + 高力度下甩回归位方案，针对新抬高待机机位 `(-2.2, 4.6, -1.8)` 校准了内部抬枪高度（`lift_z = 1.5 cm`、`M_wp_load_ref` Z `-2.0 cm`），保留 `WPN_Loader` / `WPN_Case_0..5` / `WPN_Round_0..5` 精确缩放轨以无缝兼容 `FDW715CartridgePose`（空仓与余弹战术换弹全支持），保留 `DW715_Index_Seat/Press/Cocked` 曲线；首尾与 `A_DW715_idle` 接缝实测 `0.0 cm`。
  - **新增 7 条 48 kHz / 24-bit Stereo 源时钟独立机械音效**（GMA `3529260905` 提取，随换弹速度词条保持原音高精准贴合接触帧；物理弹壳落地声仍由 `URevolverCaseSubsystem` 独立承载，无声学冲突）：
    - `/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SpeedCOD_{Raise,Open,Eject,LoadAlign,LoadSeat,Withdraw,Close}`
  - **修复转轮右甩符号 Bug（`-78° → +77.6°` 正确左甩）**：
    - `/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_inspect`（6.7333 s）
    - `/Game/Weapons/DanWesson715/BasiliskR2/Animations/A_DW715_draw_first`（1.3333 s）
    - 同步修正作者脚本 `Tools/DW715_BasiliskFull_20261221/author_full.py` 与 `Tools/DW715_Basilisk_20261219/author.py`。
- **完整保留项（零破坏）**：
  - 既有单发逐发换弹（`A_DW715_single_*` + `FRevolverReloadKineticNode` COD 动力学精修）完整保留。
  - 旧版 `/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_speed_0` 原位保留（供双持/三视角及瞬时回滚）。
  - 双持左轮（`DualAkimboMW19`）、既有枪声（DW715 实录 / RSh-12 原声）零改动。

## 2. C++ 核心接入摘要（DW715 & RSh-12 同步生效）
- **抬高单持左轮待机机位**：`FPSGAMECharacter.h` `RevolverHipViewmodelLocation = FVector(-2.2f, 4.6f, -1.8f)`（由 `(1.0, 3.2, -7.0)` 抬高 `+5.2 cm` 并拉近 `3.2 cm` 匹配 COD 机位；`UpdateADSPose()` 独立标定零偏移）。
- **V5 快装 + 同步 1P 镜头扯动**：
  - `DanWesson715WeaponAssets.h` 新增 `SpeedCOD*` 时钟/路径/7 音轨表（`Duration=3.6667s`、`Open=0.30s`、`Eject=0.7667s`、`CaseClear=0.96s`、`RoundsVisible=1.36s`、`Insert=1.8333s`、`Seat=2.1667s`、`CycleBegin=2.55s`、`Withdraw=2.5667s`、`CloseBegin=2.66s`、`Close=2.8667s`）。
  - `WeaponActionCameraComponent.{h,cpp}` + `FPSGAMECharacterCamera.cpp` + `FPSGAMECharacterReloadCamera.cpp` 新增 `EM4CameraAction::RSH12SpeedCOD` 与 `ReloadRevolverSpeedCOD()`，1:1 复现开仓/抛壳/入弹及下甩归位高力度镜头扯动（`-2.65° pitch / +1.85° yaw / +3.60° roll` + 12.5 Hz 锁止微弹，受玩家镜头抖动倍率与 `BoundReload` 约束）。
  - `RevolverReloadKinetic.h` 排除 `A_DW715_speed_cod`，避免与 V5 内置烘焙冲击叠加双抖。
- **RSh-12 全 5 套握把配置实时适配**：`RevolverBasiliskFit.h` 新增 `ETake::SpeedCOD`，兼容 `DA_RSH12_{base,vertical,canted,angled,prism}`：保留 RSh-12 摇臂枢轴与 5 发分度、5 发弹膛直推退壳、5 发快装器刚体搬运与装填、以及首尾前握把平滑交接。
- **联机与专服安全**：`ColdSteelPistolAuthority.cpp`、`FPSGAMECharacterReload.cpp`、`FPSGAMECharacterReloadInput.cpp`、`FPSGAMECharacterActionPose.cpp`、`RevolverCaseSubsystem.h` 严格对齐客户端与服务器单持快装时钟（含换弹速度倍率缩放与中断续关仓 `CycleBegin=2.55s`）；`FPSGAMECharacterInitialization.cpp` 与 `WeaponOwnershipPreloadSubsystem.cpp` 预载全部资源，且专服（`NM_DedicatedServer`）零音频加载与播放。

## 3. 核验结果、制作源与恢复入口
- **编译**：`FPSGAMEEditor Win64 Development` 编链通过（`414/414`，`BUILD_EXIT=0`），日志见 `Work/DW715_BasiliskFull_20261221/GameR2/build_receipt.json`。
- **无头 UE 5.8 核验**：`Work/DW715_BasiliskFull_20261221/GameR2/verify_ue.json`（`ok=true`，3 动画 + 7 音频加载通过；`speed_cod`/`draw_first`/`inspect` 甩仓位移一致为 `[+3.20, 0.00, -1.50] cm` 左甩；`WPN_Loader`/`WPN_Case_0`/`WPN_Round_0` 缩放轨全时段精确；首尾接缝 `0.0 cm`）。
- **1P 抬高机位离线目检帧**：`Work/DW715_BasiliskFull_20261221/GameR2/AuditFrames/*.png`（零顶边裁切、5 指贴合、左甩转轮确认）。
- **脚本与资产源**：
  - 制作/导入/发布/核验脚本：`Tools/DW715_BasiliskFull_20261221/GameR2/{author_game_r2.py,export_fbx_and_audit.py,prepare_stage.py,install_stage.py,publish.py,verify_ue.py}`
  - 源 FBX 与 48 kHz 音频：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_BasiliskFull_20261221/GameR2/{FBX/Animations,Audio}`
  - 发布回执与改前备份（`Before/` 含旧版 `A_DW715_inspect` 与 `A_DW715_draw_first`）：`F:/FPSGAMEData/ArtProduction/DW715_BasiliskFull_20261221/GameR2/published.json`
- **测试状态**：`runtime_tested=false`（按工程规则未启动交互式 UE 编辑器或实机/联机 PIE，交由用户实机体验；NAS 备份待登记）。
