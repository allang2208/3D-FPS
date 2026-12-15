# M4A1 与 HK416 弹匣 6-DOF 手部空隙配准、V9 极速 3.2f 鞭拍与 0.52s 延长阻尼枪震/零跳变回待机与 HK416 扭曲手臂根治（`M4HK416ReloadFix_20261214` V9）

本目录为 D 盘工程内跨盘索引入口，遵循 `WORKFLOW.md` §4.1 双盘存储边界。

## V9 升级要点（2026-12-15 定版，基于 V8 全量加固）

1. **进一步提速闭栓拍击（3.2 帧 / 53.3 ms 极速鞭拍，100% 保留 V5/原版手势）**：
   - 保持 `2.7000s (162f)` 总时长不变，将标准空仓拍击落点由 `f120` 再前移 4 帧至 **`f116`（`1.9333s`）**（`WPN_BoltCatch` 同步至 `f117`），挥拍由 V8 的 `5.0 帧 (83.3 ms)` 压缩为 **`3.2 帧 (53.3 ms)`**，60Hz 峰值出手速度由 **`267.7 → 396.7 cm/s`（+48.2%）**，240Hz 峰值达 **`478.4 / 478.2 cm/s`**（弹鼓 `475.9 / 460.4 cm/s`），接触误差 **`hit_err=0.000 cm`**、`slap_fdiff=0.00°`、`slap_wr=51.2°/s`。
2. **延长拍后枪身阻尼晃动至 2×（`0.52 s`）并根治两处跳变源**：
   - 消除 V8 的两大枪身跳变根因：① `14 ms`（不足 1 帧）起震导致 `f120→f121` 单帧 `259.5°/s` 瞬移冲击；② `f135..f137` 原生 `WPN_root` `237.2°/s` 猛折回正叠加 `f128` 过早启动 `converge_tail_to_idle` 截断余震并留出 16 帧僵停尾段。
   - 替换为物理阻尼简谐晃动（标准空仓 **`T_shake=0.52 s / 31.2 帧`**，弹鼓 **`0.36 s`**）：`26 ms` 平滑起震 + `2.65 Hz` 阻尼正弦主摆（`+1.25 cm` 右推 / `-0.50 cm` 下沉 / `+5.80°` 滚转 / `+2.45°` 偏航 / `+1.90°` 俯仰，受击前冲平滑铺展 `f117..f121` 5 帧、峰值由 `259.5 → 156.6°/s`）+ `8.5 Hz` Nyquist 安全金属余振；`WPN_root` 基础回正重构为 `f122.5→f160.0` 统一 C2 曲线（峰值由 `237.2 → 152.5°/s`、`f126..f136` 无停滞谷），并把最终贴合收敛延后至 `f148→f161`（弹鼓 `f138→f147`），30 条轨道末帧对各握把族 `idle` 误差全数 **`0.000° / 0.000 cm`**。
3. **V9.1 直连主链接入拍击枪震与屏震（2026-12-15，彻底消除旧链相消与死链）**：
   - 新增纯客户端头文件 `Weapons/M4HK416BoltSlapPresentation.h`，在 `ReloadSourceTime(WeaponStateElapsed)` 精确时钟 `f116 (1.9333s)` 起同步驱动双主链（标准 `0.54s` / 弹鼓 `0.38s`，首尾 C2 `0.000` 归零，零新增 RPC/复制字段、专服零开销）：
     - **直连 `FirstPersonCamera` 屏幕抖动（`FPSGAMECharacterCamera.cpp`）**：写入 `CameraFeedback` + `TargetLocation`（激活期旁路 `Exp(-18*Dt)` 缓动）+ `TargetHorizontalFOV`，使视模随相机框架一起运动、**彻底消除 `AddAdditiveOffset` 同向抵消 40–70% 枪震的结构冲突**；实屏 2 帧起峰（`33 ms`）至 `-2.17° Pitch / +1.14° Yaw / +2.48° Roll / +0.91 cm / -0.90° FOV`，叠加 `11.2 Hz` 多周阻尼余震与弹性回摆。
     - **直连 `AKMViewmodel` 枪身受击晃动（`FPSGAMECharacterViewmodel.cpp`）**：在相机空间以刚体施加于 `AKMViewmodel`（双手随枪刚体同动、零脱手穿模），2 帧迅猛推入 `+2.49 cm 右 / -1.27 cm 下 / -4.72° Pitch / +3.89° Yaw / +7.37° Roll` + `12 Hz` 阻尼金属闭栓余振 + `f129..f136` 弹性回摆 + `f148` 归零。
     - **停用竞争旧链**：`Weapons/WeaponActionCameraComponent.cpp` 跳过 `EReloadCameraContact::BoltSlap` 竞争的 `AdditiveOffset` 脉冲；`FPSGAMECharacterActionPose.cpp` 跳过 M4/HK416 拍击的无效 `0.048°` 过阻尼 `GunKick` 弹簧微冲。同步保留 `WeaponReloadStages.cpp` / `FPSGAMECharacterReloadInput.cpp`（`116/60`）与 `RifleReloadHandoff.h`（`122.5/60`）。3P 避让门控阈值 `phase=0.66 < 116/162=0.716`，完全兼容零修改。

## V8 完整修复策略（2026-12-14 基础沉淀）

1. **彻底根治 HK416 左臂扭曲坍塌（双独立根因）**：
   - **根因 A — `SK_HK416_SilentHunter_Manny` 静态 RefPose 遗留预 V9 坍塌手臂**：经 Blender 与 UE 5.8 D3D12 双端确认，寂静猎手原生手臂槽 `[4,5,6]` 沿用了 `BareSkinV9Rollout` 之前已压扁扭曲的 `M4_BareArmsV6` 网格。先做 SHA-256 不可变原件备份至 `Before_SilentHunter/SK_HK416_SilentHunter_Manny.uasset`（`sha256=1d7d782e95afdafdb3500c420019e732d5bd892499868391ec5a4e3579ac220e`），再用 UE 5.8 `GeometryScript`（`fix_hk416_arms_and_profiles.py`）在同骨架 `SK_HK416_Manny_Skeleton`（`101/101` 骨骼索引一致）上仅手术式替换槽 `[4,5,6]` 为 `SK_HK416_Manny` 的干净 `BareSkinV9` 几何，100% 保留寂静猎手枪身 CAD 几何、BVH AO/PulseFX 顶点色与 11 材质槽，并按 `DA_HK416_SilentHunter_LODSettings` 重建 4 级安全 LOD（`verts=[397088, 213113, 116265, 64686]`，标记 `BareSkinV9ArmsFix=20261214_v1_clean_v9_arms`）。其余 HK416 变体（原厂 / `EnergyAccelerator` / `FrostArcane`）D3D12 实拍确认原已干净。
   - **根因 B — 4 份 `ue_hk416/DA_*` 与 `ue_m4a1/DA_*` 过期前臂扭转增量**：全部 4 份 `ue_hk416/DA_{angled,vertical,canted,prism}` 的非换弹动作（`idle`/`aim`/`fire`/`sprint_*`/`inspect`/`quick_melee` 等）残留 `75.8°–128.6°` 过期 `lowerarm_twist_01/02_l` 增量，且 `ue_m4a1/DA_*` 冲刺/近战存在 `16.6°–167.58°` 漂移。已全部重烘焙，UE 回读核验 4 份 `ue_hk416/DA_*` 全部 14 条动作最大漂移 `<= 0.0323°`。
2. **V8 疾速闭栓拍击 + 完整 42 帧顺滑回待机 `0.00°` 零跳变（100% 保留 V5 已认可手势）**：
   - 保留 100% V5 已认可的弹匣抓握（M4A1 前移 `+1.3 cm` + 双枪 `ShellFrame` 6-DOF 空隙配准）与闭栓拍击手势（`grip_finger_diff_deg=0.00°`、`slap_finger_diff_deg=0.00°`、`hit_err=0.000 cm`、`hand_r` 滑移 `<=0.0012 cm`、`elbow_tw<=27.9°`）。
   - **拍击前置与显著提速**：在 `2.7000s`（`162f`）总时长不变前提下，标准空仓拍击由 `f130` 前移至 **`f120`（`2.000s`，`-167 ms`）**，`WPN_BoltCatch` 同步前置至 `f121`（`10.0°`）；挥拍压缩为 **5.0 帧（`83.3 ms`）** 迅猛鞭拍，3D 峰值速度提升至 **`315.4 / 315.2 cm/s`**（较 V7 `+75%`），1P 1080p 屏幕挥拍峰值提升至 **`114.5 / 118.3 px/f`**（较 V7 `+57%`）。
   - **42 帧完整回待机收敛（彻底根治拍后跳变）**：新增 `converge_tail_to_idle`（标准空仓 `f128→f161` 550 ms C2 平滑收敛、战术换弹 `f104→f125`、弹鼓空仓 `f130→f147`，并自 `f123` 引导握把肘极与锁骨），30 条 240Hz 轨道末帧对各握把族 `idle` 误差全数 **`0.000° / 0.000 cm`**；UE 保存后回读 11 份空仓 `.uasset` 末帧对族待机 `.uasset` 最大误差 **`0.0001°–0.0004° / 0.00000–0.00001 cm`**（消除此前 `23.1°–102.6° / 3.7–7.3 cm` 收尾跳变）。
3. **枪身物理回弹 + 镜头抖动强化 + 6 处 C++ 精确同步（联机/专服安全）**：
   - 动画内 `WPN_root` 拍击物理冲量强化（`+0.82 cm` 右移、`-0.34 cm` 下沉、`+4.10°` 滚转、`+1.85°` 偏航、`+1.45°` 俯仰，`14 ms` 起震 + `12 Hz` 金属阻尼余震 `0.26s`，`slap_max_v_wr=102.8 cm/s`）。
   - C++ 同步与增强：`FPSGAMECharacterReloadInput.cpp` 与 `Weapons/WeaponReloadStages.cpp` 将 M4/HK416 空仓闭栓触发/服务端 `Ready` 阶段同步前置至 `120/60 (2.000s)`；`Weapons/RifleReloadHandoff.h` 将视口回正起点由 `2.37s` 提前至 `123/60 (2.05s)`；`Weapons/WeaponReloadCamera.h` 放宽上限至 `(4.2°, 2.4°, 2.8°) / 1.15 cm` 并强化 `BoltSlap` 镜头节拍至 `{-3.40°, 1.65°, 2.55°} / {0.45, 0.48, -0.36} / 0.28s`；`Weapons/WeaponActionCameraComponent.cpp` 强化 `12 Hz` `BoltSlapTremor`（`12 ms` 起震、`0.26s`）；`FPSGAMECharacterActionPose.cpp` 将 M4/HK416 拍击 `ContactKickScale` 由 `0.25f` 提升至 `0.65f`。全链路零新增 RPC/复制字段，镜震/枪震纯客户端执行，专用服零开销。

## 文件位置索引

| 类别 | 路径 | 说明 |
|---|---|---|
| D 盘制作、修复与核验脚本 | `D:/FPS3D/FPSGAME/Tools/Weapons/M4HK416ReloadFix_20261214/` | `fix_hk416_arms_and_profiles.py`（寂静猎手干净 V9 换臂 + 8 份 Profile 去扭曲重烘焙）、`author_reloads.py`（V9 3.2f `f116` 鞭拍 + `0.52s` 延长阻尼枪震与统一零跳变回待机 240Hz 烘焙）、`publish_to_ue.py`、`render_v8_vs_v9_review.py`（V8 vs V9 1P 对比图条/GIF 渲染）、`restore_before.py`（40 份 SHA-256 还原） |
| D 盘 C++ 1P/3P 源码 | `D:/FPS3D/FPSGAME/Source/FPSGAME/` | `Weapons/M4HK416BoltSlapPresentation.h`、`FPSGAMECharacterCamera.cpp`、`FPSGAMECharacterViewmodel.cpp`、`FPSGAMECharacterReloadInput.cpp`、`Weapons/WeaponReloadStages.cpp`、`Weapons/RifleReloadHandoff.h`、`Weapons/WeaponReloadCamera.h`、`Weapons/WeaponActionCameraComponent.cpp`、`FPSGAMECharacterActionPose.cpp`、`FPSGAMECharacterReloadCamera.cpp`、`Characters/FPSPlayerBodyMotionApply.cpp`、`Characters/FPSBodyRifleArmSolver.inl`、`Characters/FPSPlayerBodyAnimInstance.cpp`（已零错编译写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`，`2026-12-15 00:46:06`） |
| F 盘大体量可编辑制作源 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4HK416ReloadFix_20261214/` | `solved_mag_grips_v5.json`、`author_summary_v9.json`、`AuthoredTracks240Hz_V9/`（30 份 V9 240Hz 完整骨骼轨道 `.json.gz`，保留 V2–V8 历史对照） |
| F 盘当批产物、备份与发布回执 | `F:/FPSGAMEData/ArtProduction/M4HK416ReloadFix_20261214/` | `Before/`（全部 32 份动画与 8 份 GripProfile 写前原始 `.uasset` 及 `manifest.json` SHA-256，不可变）、`Before_SilentHunter/`（`SK_HK416_SilentHunter_Manny.uasset` 原件与 `manifest.json`，不可变）、`publish_receipt.json`（V9 发布回执 `2026-12-15T00:16:20`，32 动画 + 8 Profile 回读 `<=0.131° / <=0.00001 cm`） |
| F 盘视觉对比、逐帧图条与 GIF 审片 | `F:/FPSGAMEData/ArtReviews/M4HK416ReloadFix_20261214/V9_FastSlapExtendedRock/` | `V8_vs_V9_{M4,HK416}_EmptySlap_KeyStrip.png`、`{M4,HK416}_EmptySlap_V8_vs_V9_{realtime,slowmo}.gif`（保留 `V8_FastSlapAndIdle/` 历史审片） |
| D 盘临时工作目录 | `D:/FPS3D/FPSGAME/Work/ThirdPersonAndGlovesFix_20261214/` | 诊断/预览脚本、`d3d12_v8_3p_audit.log`（3P 回归 `anomalies=0`、`reload_match=16`） |

## 正式 UE 资产（`/Game/...`，位于 F 盘 `Content`）

- **HK416 寂静猎手骨骼网格（修复原生臂槽 `[4,5,6]` + 4 级安全 LOD）**：
  - `/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny`
- **M4A1 换弹序列（17 份，统一 240 Hz，`BC_M4Viewmodel`）**：
  - `/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload`、`_reload_empty`
  - `/Game/Weapons/M4TacticalTossFinal/A_M4_HK416_reload`、`/Game/Weapons/M4SlapImpactFinal/A_M4_HK416_reload_empty`
  - `/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_{reload,reload_empty,drum_reload_empty}`
  - `/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_{reload,reload_empty,drum_reload_empty}`
  - `/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_{reload,reload_empty,drum_reload_empty}`
  - `/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_{reload,reload_empty,drum_reload_empty}`
  - `/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty`
- **HK416 换弹序列（15 份，统一 240 Hz，`BC_M4Viewmodel`）**：
  - `/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_{reload,reload_empty,drum_reload_empty}`
  - `/Game/Weapons/HK416/Reworked20260930/Animations/{angled,vertical,canted,prism}/A_HK416_{family}_{reload,reload_empty,drum_reload_empty}`
- **运行时握把增量配置（8 份全动作重烘焙）**：
  - `/Game/Weapons/AnimationProfiles20261001/ue_m4a1/DA_{angled,vertical,canted,prism}`
  - `/Game/Weapons/AnimationProfiles20261001/ue_hk416/DA_{angled,vertical,canted,prism}`
