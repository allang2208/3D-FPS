# RSh-12 前握把装备动作 · R2 收枪倒放升级（2026-12-24）与 R1 归档 (`RSH12ForegripDraw_20261222`)

## R2 升级摘要（2026-12-24 · 收枪倒放 + 全 5 款前握把坐标无关相对轨迹精修）
- **核心变更**：应用户要求，将单持 RSh-12 装配任意前握把时的**全部装备动作（含首次装备与常规切枪）**由 R1 合成曲线升级为 **MW19 Basilisk 收枪动作（`holster.npz`）倒放并做细节匹配**：
  1. **去死尾裁切 + 重铁节拍（`180 Hz · 91 keys / 90 frames · 0.5000 s`）**：裁去收枪末段 `f_hol=66→44` 的 `210 ms` 屏外空窗，自 `f_hol=44→0` 倒放并在 `0.000–0.350 s` 平顺上举（`1.43×` 沉重感，峰值速度 `184.29 cm/s`）；首帧铁瞄 `maxH = -12.28 cm`、高倍镜顶 `maxH = -6.94 cm`（完全在 1P 视锥下方，0 闪入，`~45 ms` 破屏入镜）；`0.350–0.500 s`（`0.150 s`）叠加克制重铁微沉回稳尾段（`≤0.32 cm / ≤0.85°`），精准覆盖 `FPSGAMECharacterActionPose.cpp` 末段 `0.135 s` 的 `ActionAlpha` 交接窗。
  2. **坐标无关 `ik_hand_l` 相对轨迹（零扭臂适配全 5 款前握把 / 4 姿态族）**：在基础动画未蒙皮通道 `ik_hand_l` 中写入 DW715 裸枪左手预期世界位姿（`ExpectedDonorL`），供 `FRevolverBasiliskFit::ETake::ForegripDraw` 实时提取倒放收枪左手相对位移 `PosOffW` 与柔化 `0.42×` 旋转增量 `RotDeltaW`，叠加 `+2.2 cm` 向左外绕避让弧线、`0.345 s` 拍锁微震、`0.265–0.355 s` 左手张指包握与 `0.285–0.430 s` 右手食指护圈纪律回扣；彻底消除斜握把/穿孔前握把（HRX-8M）`-153°` 腕部拧折（实测全 4 姿态族 `bone_len_err = 0.00002%`，`twL ∈ [-34.7°, +0.23°]`，`maxStep ≤ 3.91°`，末帧接缝 `0.00017 cm / 0.0000°`）。
  3. **音画与 1P 镜头同步**：`Lift`（`0.000 s` 触发，峰 `+0.045 s` 对齐破屏）、`Catch`（`0.305 s` 触发，峰 `+0.040 s` 精准锁定 `0.345 s` 拍锁）与 `EquipRSH12ForegripDraw` 1P 镜头同步对齐至 `0.500 s / 0.345 s`，自动按源时钟联动快速抽拔握把（`2.0×`）与雷电迅捷加速。
- **修改的 C++ 与正式资产**：
  - C++（3 文件）：`Source/FPSGAME/Weapons/RSH12WeaponAssets.h`（`ForegripDrawDuration = 90/180`、`ForegripDrawCatchContact = 0.345f`、`ForegripDrawCatchCue = 0.305f`）、`Source/FPSGAME/Weapons/RevolverBasiliskFit.h`（新增 `IKLeft("ik_hand_l")` 并重构 `ETake::ForegripDraw` 相对映射）、`Source/FPSGAME/Weapons/WeaponActionCameraComponent.cpp`（同步 `EquipRSH12ForegripDraw` 至 `0.500 s / 0.345 s` + 11 Hz 重铁回稳）。
  - UE 5.8 资产：原位覆盖 `/Game/Weapons/RSH12/ForegripDraw20261222/Animations/A_RSH12_foregrip_draw`（`180 Hz`，`0.5000 s`，`90` frames / `91` keys，`BC_M4Viewmodel`，`enable_root_motion=false`，含 3 条 `DW715_Index_*` 曲线，`WPN_Loader` 缩放 `0.0001`）；`Lift/Catch` 音效路径与 `AlwaysCook` 零变动；裸枪 RSh-12、DW715、双持左轮零改动。
- **R2 脚本、制作母本、审片与回滚**：
  - D 盘脚本：`Tools/RSH12ForegripDraw_20261222/{author_reverse_holster_r2.py,export_and_audit_r2.py,compose_sheets_r2.py,import_r2_ue5.py,verify_r2_ue5.py}`
  - D 盘核验回执：`Work/RSH12ForegripDraw_20261222/R2/{author_metrics.json,foregrip_audit_r2.json,ue_import_receipt.json,verify_ue_r2.json}`
  - F 盘母本 / FBX / 回执：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R2/{RSH12_ForegripDraw_R2.blend,FBX/Animations/A_RSH12_foregrip_draw.fbx,Timeline.json,ue_import_receipt.json,verify_ue_r2.json}`
  - F 盘审片图：`F:/FPSGAMEData/ArtReviews/Weapons/RSH12ForegripDraw_20261222/R2/{RSH12_ForegripDraw_R2_1P_Sequence.png,RSH12_ForegripDraw_R2_All4Grips_Audit.png}`
  - **R1 一键回滚备份**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/Backup_R1/A_RSH12_foregrip_draw.uasset`（`559,595 B`），回滚时覆盖回 `Content/Weapons/RSH12/ForegripDraw20261222/Animations/` 并还原上述 3 个 C++ 文件。
- **编译与冷启核验**：
  - `FPSGAMEEditor Win64 Development` 编链通过（`BUILD_EXIT=0 / OUR_STALE=0`，`UnrealEditor-FPSGAME.dll` `2026-12-24 14:43:06`，`93,252,608 B`）。
  - UE 5.8 `-NullRHI` 独立冷启双轨（Raw + Compressed `BC_M4Viewmodel`）回读全通（`VERIFY_EXIT=0`，`ok=true`，`errors=[]`，`duration_s=0.5`，`num_frames=90 / sampled_keys=91`，`wp_end_seam=0.00001 cm / 0.00002°`，`comp_end_seam=0.00001 cm / 0.00002°`，`mid_hand_l_ik_sep=27.254 cm`，`end_hand_l_ik_diff=0.0 cm`，3 条 `DW715_Index_*` 与 `Lift/Catch` `FORCE_INLINE` 全通）；`runtime_tested=false`，NAS 待备份。
- **2026-12-25 实机切枪瞬出排查与修复**：
  - **根因**：① PIE 切枪帧同步初始化视模/服装/ADS 校准实测耗时 `175–263 ms`（冷切最高 `1,016 ms`），而 `UpdateWeaponState` 仅保护换弹/星陨换核，未保护 `Equipping` 且首帧跳过（`PrevStateElapsed == 0`），导致切枪后第 1 帧直接跳过整段 `0.25–0.35 s` 抬枪（快拔握把 `2.0×` 下甚至第 1 帧直接 `FinishWeaponAction() -> Idle`、`raising_frames = 0`）；② `SetGunsmithHandstop` 未预载 `DA_RSH12_{vertical,angled,canted,prism}`，致 `StartEquipCharge -> UpdateActionPose(0.f)` 第 0 帧 `GripProfile = nullptr` 跳过 `FRevolverBasiliskFit`；③ `WeaponOwnershipPreloadSubsystem` 未预载 RSh-12 前握把网格与姿态配置，且初始化阶段对手枪做了无效 `DA_drum` 磁盘探测。
  - **修复与核验**：已在 `FPSGAMECharacter.{h,WeaponState,ActionPose,Initialization}.cpp`、`M4HandstopVisual.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`、`PistolDualWieldComponent.cpp` 与 `WeaponEquipCameraAuditCommandlet.cpp` 修复并编链通过（`BUILD_EXIT=0 / OUR_STALE=0`，`UnrealEditor-FPSGAME.dll` `2026-12-25 07:44:33`，`93,499,904 B`）；`-run=WeaponEquipCameraAudit -RSH12EquipAudit` 全 10 组用例（含 180 ms / 260 ms 切枪卡顿帧、快拔/非快拔、全 5 款前握把与裸枪）`failures=0` 全通，既有 51/51 装备镜头回归用例 `0` 失败；`runtime_tested=false`。

---

## R1 原始基线归档（2026-12-22）

### 1. 功能定位与作用域
- **严格作用域**：仅对**单持 RSh-12（`ue_rsh12`、`!HasOffhandPistol()`）且装配任意前握把（5 款配件 / 4 套姿态族）**生效：
  - `angled_foregrip`（HRX-8M 穿孔前握把 → `DA_RSH12_angled`）
  - `vertical_foregrip`（VGR-90S 垂直握把 → `DA_RSH12_vertical`）
  - `tactical_vertical_foregrip`（SVF-4K 战术垂直握把 → `DA_RSH12_vertical`）
  - `canted_foregrip`（KAG-45M 斜握把 → `DA_RSH12_canted`）
  - `prism_handstop`（PRX-7H 阻手 → `DA_RSH12_prism`）
- **零改动保护**：裸枪 RSh-12（`DA_RSH12_base`）、DW715（`ue_dan_wesson715`）及双持左轮（`DualRevolversMW19_20261220`）零覆盖、零行为变更。
- **双情境覆盖与速率联动**：装配前握把时同时覆盖**首次装备与常规切枪**（首次装备仍登记 `MW19FirstEquippedInstances`），完整联动快速抽拔握把（`rsh12_quickdraw_grip`，`FirearmEquipRate = 2.0f`）与雷电迅捷加速词条（动画、音效、1P 镜头严格共用源时钟）。

## 2. 非线性 COD 风格运动与音画节拍（180 Hz · 0.6667 s）
1. **蓄力破屏（`0.000–0.050 s`）**：枪身自 1P 抬高机位 `(-2.2, 4.6, -1.8)` 底部视锥之外（`WPN_root dZ = -34.79 cm`、铁瞄 `maxH = -4.89 cm`、高倍镜顶 `maxH = -1.73 cm`）以 `-24.5° → -27.8°` 惯性压头与 `+26.5° → +28.5°` 内倾侧姿蓄力上提，`S_RSH12_ForegripDraw_Lift` 峰值落在 `0.045 s` 与破屏瞬间同步。
2. **爆发翻正（`0.050–0.205 s`）**：峰值线速度 **`346.5 cm/s @ 0.061 s`**（均值 `74.8 cm/s`，非线性比 **`4.63×`**）、峰值角速度 **`446.8°/s @ 0.122 s`**；枪身从内倾迅速甩正并轻微反倾（`-6.4°`）超调至待机线上方（`+4.03 cm` / `+7.6°` 仰头），同时左手在可见画面内从左下方（`+7.2 cm 左 / -4.0 cm 后 / -7.2 cm 下`）张开手指加速切入拦截前握把。
3. **前握把拍锁冲击（`t = 0.215 s`）**：左手掌精准拍锁至当前前握把接触面，叠加 `14.0–14.5 Hz` 二阶欠阻尼重铁震颤与手指瞬时收紧；`S_RSH12_ForegripDraw_Catch`（提前 `40 ms` 于 `0.175 s` 触发，瞬态峰值精确对齐 `0.215 s`）与 `EM4CameraAction::RSH12ForegripDraw` 1P 镜头拍锁微震同步触发。
4. **错相重铁回沉与归位（`0.215–0.667 s`）**：跨轴错相回沉（滚转谷 `0.318 s` → 垂向谷 `0.335 s` → 重枪管俯仰谷 `0.358 s` 滞后 `+23 ms`），右手食指保持护圈外安全伸直并于 `0.340–0.530 s` 平顺回扣扳机位，末帧与全部 4 套前握把 `Neutral.Pose` 及 `A_DW715_idle` 接缝实测 `0.00017 cm / 0.0000°`。

## 3. 正式 UE 资产与制作源位置（D / F 双盘规范）
- **正式 UE 5.8 包（`D:/FPS3D/FPSGAME/Content` → `F:/FPSGAMEData/Content`，已包含在 `DefaultGame.ini` `/Game/Weapons/RSH12` AlwaysCook）**：
  - `/Game/Weapons/RSH12/ForegripDraw20261222/Animations/A_RSH12_foregrip_draw`（180 Hz，`0.6667 s`，`SK_DW715_Manny_Skeleton`，`BC_M4Viewmodel`，`enable_root_motion=false`，含 3 条 `DW715_Index_*` 曲线，`WPN_Loader` 缩放 `0.0001`）
  - `/Game/Weapons/RSH12/ForegripDraw20261222/Audio/S_RSH12_ForegripDraw_Lift`（48 kHz / 24-bit Stereo，`0.32 s`，`FORCE_INLINE`）
  - `/Game/Weapons/RSH12/ForegripDraw20261222/Audio/S_RSH12_ForegripDraw_Catch`（48 kHz / 24-bit Stereo，`0.40 s`，`FORCE_INLINE`）
- **C++ 核心接入（9 文件）**：
  - `Source/FPSGAME/Weapons/RSH12WeaponAssets.h`：资产路径与统一时钟常量（`ForegripDrawDuration / CatchContact / CatchCue`）
  - `Source/FPSGAME/Weapons/RevolverBasiliskFit.h`：新增 `ETake::ForegripDraw`，沿 `Neutral.Pose` 自身锁骨/肘部屈伸平面求解 2-Bone IK 并按 `95% / 55%` 增量分配 `lowerarm_twist_01/02` 扭转，零拉伸、零手腕翻折适配全部 5 款前握把（含穿孔握把 HRX-8M）
  - `Source/FPSGAME/Weapons/WeaponActionCameraComponent.{h,cpp}` + `FPSGAMECharacterCamera.cpp`：新增 `EM4CameraAction::RSH12ForegripDraw`（纳入 `bEquip` 支持中断平滑淡出 `0.14 s`）
  - `Source/FPSGAME/FPSGAMECharacter.{h,Initialization,WeaponState,ActionPose}.cpp` + `Weapons/WeaponOwnershipPreloadSubsystem.cpp`：前握把判定 `HasRSH12Foregrip()`、专服零音频隔离、预加载、滚轮切枪护栏与 `0.135 s` 尾段平顺交接
- **D 盘脚本与过程回执**：
  - 脚本：`Tools/RSH12ForegripDraw_20261222/{paths.py,author_draw.py,export_and_audit.py,compose_sheets.py,prepare_stage.py,install_stage.py,verify_ue.py,publish.py}`
  - 过程与核验：`Work/RSH12ForegripDraw_20261222/R1/{author_metrics.json,foregrip_audit.json,curves.json,ue_import.json,verify_ue.json,build_editor.log}`
- **F 盘制作源、审片与发布回执**：
  - 可编辑母版 / FBX / 48 kHz WAV / Timeline：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R1/`
  - 隔离 Stage 与 SHA-256 发布回执：`F:/FPSGAMEData/ArtProduction/RSH12ForegripDraw_20261222/R1/published.json`
  - 1P 序列与 4 握把对比审片图：`F:/FPSGAMEData/ArtReviews/Weapons/RSH12ForegripDraw_20261222/R1/{RSH12_ForegripDraw_1P_Sequence.png,RSH12_ForegripDraw_All4Grips_Audit.png}`
- **编译与核验**：
  - `FPSGAMEEditor Win64 Development` 编链通过（`[749/749]`，`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-22 22:59:09`，`91,524,608 B`，UTF-16 符号核验 `all_symbols_present=true`），回执见 `Work/RSH12ForegripDraw_20261222/R1/build_receipt.json`。
  - UE 5.8 `-NullRHI` 隔离 Stage 实库回读通过（`verify_ue.json`：`ok=true`，`errors=[]`，`duration=0.66667 s`，`start_wp_dz=-34.79 cm`，`apex_wp_dz=+4.03 cm`，`end_seam=0.00001 cm`，`Lift/Catch` 均为 `FORCE_INLINE`）。
- **测试与备份状态**：`runtime_tested=false`（按工程规则未启动交互式 UE 编辑器或 PIE），NAS 待备份。
