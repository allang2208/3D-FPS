# DW715_BasiliskFull_20261221 — Dan-Wesson 715 单持全套补齐离线审片（R1）

## 1. 范围与决策
- **源资产**：本地 GMod 创意工坊 GMA `3529260905`（MW2022 `.500 Basilisk`，`models/zeron/v_swhiskey.mdl` v48，共解包 42 序列 / 56 记录），与项目已接单持 R1/R2（`DW715_Basilisk_20261219` / `RevolverBasilisk_20261219`）同源。
- **用户拍板方案（选项二）**：**保留现有单发逐发 & 快装器换弹零改动**（`DanWesson715PalmClearance20260915` / `LeftRecovery20260914`），补齐全部 **20 条非换弹单持动作**，并保留 4 条 R1 衔接参考动作（`charge_hip` / `charge_ads` / `draw_first` / `melee_miss_01`）用于全状态机无缝连播验证。
- **阶段边界**：当前为 **离线审片 R1**，未修改 UE 正式资产、未改动 C++、未触发 UBT 编译。待用户审片认可后再执行 UE 导入、状态机接入与 `RSh-12` 复用。

## 2. 动作清单（20 新增 + 4 R1 衔接参考，180 Hz 母版）
| 分组 | 动作 Key | 源序列 (record) | 时长 | 关键处理 |
|---|---|---|---:|---|
| 核心/瞄准/开火 (6) | `idle` | `a_idle_active` (55) | 25.67s | 周期闭环，0.0000 cm 锚定 `DW715_idle`（与现有换弹完全对齐） |
| | `aim_idle` | `aim_offset` (26) + 0.28×呼吸 | 3.00s | 锚定 `DW715_aim`，前后准星居中无晃动 |
| | `ads_in` / `ads_out` | `ads_in` (103) / `ads_out` (104) | 0.33s | 提取源抬枪弧线与翻腕残差，精确落点 `DW715_idle` ↔ `DW715_aim` |
| | `fire` / `fire_ads` | `fire` (89/90) | 1.17s | 无缝承接 `charge_hip/charge_ads[-1]` 扳机 `+0.24 rad` + 12ms 击锤猛砸释放 + 认可实录枪声 `S_DW715_Fire_Recorded.wav` |
| 牛仔转枪检视 (2) | `inspect` | `inspect` (83) | 6.73s | 右手 `pose_fit` 护圈食指自转 + `-78°` 甩仓展示 6 发实弹 + 36 轨原包音效 + `+5.2 cm` 视口平滑抬帧 |
| | `inspect_empty` | `inspect_empty` (84) | 7.67s | 右手正倒转 + 左手食指水平双侧转 + 38 轨原包音效 + `+5.2 cm` 视口平滑抬帧 |
| 移动/冲刺/跳跃 (12) | `walk_loop` / `jog_loop` / `jog_out` | `walk_loop`(36) / `jog_loop`(41) / `a_jog_to_walk`(107) | 3.73s / 2.40s / 0.77s | 4 步/2 步周期闭环 |
| | `sprint_in` / `sprint_loop` / `sprint_out` | `a_walk_to_sprint`(109) / `sprint_loop`(45) / `a_sprint_to_walk`(111) | 0.77s / 2.13s / 0.77s | 肩臂防穿镜头约束（`min_cam >= 5.83 cm`）+ 4 步周期闭环 |
| | `super_sprint_in` / `super_sprint_loop` / `super_sprint_out` | `a_walk_to_super_sprint`(117) / `super_sprint_loop`(71 sub0) / `a_super_sprint_to_walk`(119) | 0.77s / 2.03s / 0.80s | 绕开损坏的 `super_sprint_offset`(180 cm 偏移)，左手离枪高举冲刺 + 0.0000 cm 接缝 |
| | `jump` / `freefall_loop` / `jump_land` | `a_jumpdelta`(115) / `freefall_loop`(59) / `a_landdelta`(113) | 0.37s / 3.30s / 0.73s | 起跳/滞空/落地缓冲闭环回正 |

## 3. 审片与资产落盘位置
- **脚本目录**：`d:/FPS3D/FPSGAME/Tools/DW715_BasiliskFull_20261221/`（`paths_full.py`、`ingest.py`、`solver_full.py`、`contact_full.py`、`author_full.py`、`audio_full.py`、`master_full.py`、`film_readback_full.py`、`film_stage_full.py`、`audit_visual.py`、`film_full.py`）
- **工作目录**：`d:/FPS3D/FPSGAME/Work/DW715_BasiliskFull_20261221/`
- **离线母版与 FBX**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_BasiliskFull_20261221/R1/`（`DW715_BasiliskFull_R1.blend`、`FBX/SK_DW715_Manny_Contact.fbx`、`FBX/Animations/A_DW715_*.fbx`、`Audio/*.wav`、`Timeline.json`）
- **离线审片输出**：`F:/FPSGAMEData/ArtReviews/Weapons/DW715_BasiliskFull_20261221/R1/`（`Index.html`、`DW715_Full_All.mp4`、`DW715_Full_SlowMo.mp4`、`DW715_Full_Spin_Inspect_Audit.png`、`DW715_Full_KeyStates_Audit.png`）

## 4. 关键定量与视觉审计结果
- **臂长误差**：全 24 条动作 `0.0000% – 0.0003%`。
- **跨动作无缝衔接**：24 组关键链路（含 `idle -> existing_DW715_reload_anchor`、`idle -> ads_in -> aim_idle -> charge_ads -> fire_ads -> ads_out -> idle`、`idle -> charge_hip -> fire -> idle`、`sprint` / `super_sprint` 全套与双检视）其中 21 组 `0.0000 cm`，最大 `0.0235 cm`。
- **音效校验**：24 条 WAV（48 kHz / 24-bit Stereo），`unresolved source cues = []`。
- **镜头与穿模修正**：
  - ① 修复 `sprint_in/loop/out` 与 `fire` 右肩随源位移过前问题（`0.25 cm -> 5.83–6.54 cm` 退至镜头后方）；
  - ② 双牛仔检视中段增加起止 `0.0000 cm` 平滑 `+5.2 cm` 视口抬升，避免低位转枪落出画面底边；
  - ③ **ADS 歪斜根治**：母版与审片机位全面对齐游戏真实 `FPSGAMECharacterViewmodel.cpp`（`game_camera.py`）参数——腰射 `75° VFOV`，ADS `55° VFOV` + 沿 `(FrontSight - RearSight)` 与 `WPN_root.Z` 完整消旋（消除旧审片相机未消旋 `DW715_aim` `-8.355°` 滚转导致的歪斜），`ads_in/ads_out` 随同源 `ads_alpha` 曲线同步 SLERP/变焦，达到 `0.000°` 水平居中准星；
  - ④ **切换 ADS 小臂抽动根治**：移除握枪态 `pole_reach` 对原肘部的强制 `hand_axis` 偏拉，并将 `twist()` 改为保留 `orig/ad` 原生扭转基准的增量解算（`twist_delta`），`ads_in/ads_out` 前臂最大 180Hz 单帧步长由 `7.58 cm / 18.1°` 降至 `0.52 cm / 1.3°`，全 17 条非自由手动作起止前臂与扭转骨接缝全部收敛至 `0.00–0.02 cm / 0.0°`。
