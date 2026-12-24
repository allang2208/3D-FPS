# RSh-12 前握把低位 COD 风格切枪与装备动作 · R1 (`RSH12ForegripDraw_20261222`)

## 1. 功能定位与作用域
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
