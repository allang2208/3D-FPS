# DW715 / RSh-12 单持全套补齐接入 · Game R1 (`DW715_BasiliskFull_20261221/GameR1`)

## 1. 接入范围与核心原则
- **正式 UE 资产根**：`/Game/Weapons/DanWesson715/BasiliskFullR1/`（物理位置 `F:/FPSGAMEData/Content/Weapons/DanWesson715/BasiliskFullR1/`，沿用 `DefaultGame.ini` 已登记的 `/Game/Weapons/DanWesson715` AlwaysCook 目录）。
  - `Animations/`（20 条 180 Hz 动作，绑定至 `SK_DW715_Manny` 骨架、`BC_M4Viewmodel` 压缩、保留 `DW715_Index_Seat/Press/Cocked` 形态曲线）：`idle`、`aim_idle`、`ads_in`、`ads_out`、`fire`、`fire_ads`、`inspect`、`inspect_empty`、`walk_loop`、`jog_loop`、`jog_out`、`sprint_in`、`sprint_loop`、`sprint_out`、`super_sprint_in`、`super_sprint_loop`、`super_sprint_out`、`jump`、`freefall_loop`、`jump_land`。
  - `Audio/`（4 条 48 kHz / 24-bit Stereo WAV）：`S_DW715_AdsUp`、`S_DW715_AdsDown`、`S_DW715_Inspect`（36 轨事件对齐转枪与甩仓混音）、`S_DW715_InspectEmpty`（38 轨空仓双侧转混音）。
- **零改动保留项**：
  - 既有单发逐发 & 快装器换弹全部保留（`PalmClearance20260915` / `LeftRecovery20260914`、`RecordedAudio20260914/S_DW715_Loader_*`、物理退壳 `URevolverCaseSubsystem`）。
  - 既有 `BasiliskR2` 11 条动作（`draw_first`/`draw`/`holster`/`charge_hip`/`charge_ads`/`melee_miss/hit_01..03`）与 6 条音效全部保留。
  - 既有认可实录枪声保留（DW715 `S_DW715_Fire_Recorded`、RSh-12 `S_RSH12_Fire`）。
  - 双持与独左手持枪路径完全不受影响。

## 2. 空仓检视与状态机接入
- **空仓检视分支（DW715 & RSh-12 单持均生效）**：在 `FPSGAMECharacterInput.cpp` `InspectPressed()` 中判断 `UsesBasiliskMotion() && (MagazineAmmo == 0 || NeedsReloadCycle())`：
  - **空仓（余弹 = 0 或需换弹循环）**：播放 `A_DW715_inspect_empty`（7.67s 牛仔转枪 + 左手食指水平双侧转，不甩空仓）+ `S_DW715_InspectEmpty`。
  - **有弹（余弹 > 0）**：播放 `A_DW715_inspect`（6.73s 牛仔转枪 + `-78°` 甩仓，经 `FDW715CartridgePose` 实时呈现当前弹仓内的实弹与空壳数量）+ `S_DW715_Inspect`。
  - 中断检视（开火/换弹/冲刺/切枪）时 `StopMechanicalAudio()` 立即停止检视音效，无残留音尾。
- **开火节拍与换弹响应保护**：`FPSGAMECharacterFiring.cpp` 与 `FPSGAMECharacterActionAvailability.cpp` 对 `BasiliskFullR1` 的 1.17s 后坐回正尾段解耦射速锁与换弹锁，严格保持原 `0.40s` 射速与 `0.36s` 后坐回正后立即换弹手感；`FPSGunplayAnimInstance.cpp` 将 `charge -> fire` 纳入无残影直切，杜绝击锤重影。
- **双段冲刺与完整移动/空中状态机**：新增 `ERifleSprintWeapon::Basilisk`，单持左轮完整接入 `walk_loop / jog_loop / jog_out`、`sprint_in/loop/out → super_sprint_in/loop/out`、`jump / freefall_loop / jump_land` 与 `ads_in / ads_out`（含 `S_DW715_AdsUp/Down`）。
- **RSh-12 全兼容适配（含 4 款前握把与 5 发弹仓防错位）**：在 `FPSGunplayAnimInstance.cpp` 与 `RevolverBasiliskFit.h` 新增 `RSH12RefProfile` + `BaseRevolverFit` 并扩展 `RevolverFit`，保持 `DA_RSH12_base` 与 `DA_RSH12_{vertical,canted,angled,prism}` 零改动，实时将全部 `BasiliskFullR1` 动作的 `WPN_*` 机械件（5 发分度、摇臂枢轴、击锤/扳机）与双掌/前握把贴合至 RSh-12 自身坐标，并保留 RSh-12 原生 `UpdateADSPose()` 准星/光学瞄具标定。
- **单持换弹 COD 风格抖动与力量感精修（2026-12-21，DW715 & RSh-12 全 22 条换弹通用）**：
  - 新增后置 `ActionProfile` 动力学节点 `RevolverReloadKinetic.h`（`FRevolverReloadKineticNode`，支持实时 CVar `fps.RevolverReloadKineticScale`，默认 `1.0`），零改动任何 `.uasset`、保留全部现役 `PalmClearance20260915`（6 mm 掌面避让）/ `LeftRecovery20260914` / `DA_RSH12_*`（5 套握把配置）/ 物理抛壳与音频时序，对全部 22 条单持换弹（`speed_0` + `single_0_1..6` + `single_{1..5}_{1..5}`，含 RSh-12 `1.10×` 大口径重感与独左手镜像）注入 COD 风格腕轴二阶欠阻尼冲击、金属高频止位颤振、开仓 `WPN_Crane` 止位微弹、每发单弹手劲差异、以及非周期托重呼吸微颤；双臂经 2-Bone IK + 锁骨微随动 + 锚点守恒前臂扭骨分配求解，实测持握/掌拍/快装器偏移 `0.000–0.041 mm`、首尾接缝 `0.000 cm / 0.000°`。
  - 同步打通 `FPSGAMECharacterCamera.cpp` / `FPSGAMECharacterReloadCamera.cpp` / `WeaponActionCameraComponent.cpp`：DW715 与 RSh-12 统一启用 COD 风格换弹 1P 镜头随动与节拍微震（仍受 `CameraMotionScale * ReloadStrength * (1 - CameraADSFactor)` 与 `AngleLimit` 严格约束）。
  - 1:1 离线前后分屏对比视频：`F:/FPSGAMEData/ArtReviews/Weapons/DW715_BasiliskFull_20261221/R1/DW715_Reload_CODPolish_Before_vs_After.mp4` 与关键帧图 `DW715_Reload_CODPolish_Audit.png`。
- **联机与专服安全**：音频预载与检视/ADS 音效严格屏蔽 `NM_DedicatedServer`；不改动任何服务器弹药/伤害/射速权威结算逻辑。

## 3. 文件与恢复入口
- 导入/发布/验证脚本：`d:/FPS3D/FPSGAME/Tools/DW715_BasiliskFull_20261221/GameR1/{prepare.py,install.py,publish.py,verify_ue.py}`
- 回执与工作目录：`d:/FPS3D/FPSGAME/Work/DW715_BasiliskFull_20261221/GameR1/{ue_import.json,build_receipt.json,verify_ue.json}`、`Work/DW715_BasiliskFull_20261221/CODPolish/ue_verify.json`、`F:/FPSGAMEData/ArtProduction/DW715_BasiliskFull_20261221/GameR1/published.json`
- C++ 修改文件：`DanWesson715WeaponAssets.h`、`M4TacticalSprintComponent.{h,cpp}`、`RevolverBasiliskFit.h`、`RevolverReloadKinetic.h`、`FPSGunplayAnimInstance.{h,cpp}`、`WeaponActionCameraComponent.cpp`、`FPSGAMECharacter.h`、`FPSGAMECharacterInitialization.cpp`、`FPSGAMECharacterInput.cpp`、`FPSGAMECharacterActionPose.cpp`、`FPSGAMECharacterWeaponState.cpp`、`FPSGAMECharacterViewmodel.cpp`、`FPSGAMECharacterCamera.cpp`、`FPSGAMECharacterReloadCamera.cpp`、`FPSGAMECharacterFiring.cpp`、`FPSGAMECharacterActionAvailability.cpp`。
- 未启动交互式编辑器或实机/联机 PIE 验收；NAS 备份待登记。
