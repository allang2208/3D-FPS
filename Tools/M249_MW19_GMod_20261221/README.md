# M249（MW19 Bruen Mk9 R6）第一人称轻机枪全套离线动作与审片（R1）

基于标准 GMod 工作流（R6 直接骨骼重定向 + 真 UE5 V9 展手裸手 + NightjarN9/Thumb_R12 指尖校准），将本地 GMA `3258297368`（`[ARC9] Modern Warfare 2019`）中的 `arc9_cod2019_lm_bruenmk9` / `c_lmg_bruenmk9.mdl`（v49，246 骨）完整移植至项目正式 M249 轻机枪模型 `SK_M249_V7.fbx`（原厂无前握把护木 + 后置倍镜 + 32 个联动机械与供弹件，含 `BipodPin41`/`Repair08` 可折展脚架与 `Repair17` 侧插 30 发 STANAG 弹匣体系）。

## 交付范围与技术要点（R1）

1. **动作源与 32 联动机械件**：
   - `WPN_root`（去除原骨架 `5°` 横滚偏角，零倾斜水平对正）、`M249_Cover`（含原厂后置倍镜与红点玻璃，绕真实前铰链 `[0, 16.85, 10.50]` 掀开 `95.0°`）、`M249_Tray`（绕 `[0, 16.65, 7.55]` 翻起 `91.32°`）、`M249_Charge`（右侧拉机柄 `-11.52 cm` 行程）、`M249_Trigger`、`M249_CarryHandle`（绕枪管轴 `[0, 21.40, 7.32]` 铰接）、可折展脚架（`M249_BipodBase` + `M249_BipodLegA/B`，常态前折、`bipod_in/out` 真实 `82.0°` 展开收起）、双弹箱与双 9 节 5.56 铜壳弹链（左进弹）、以及侧插口 `M249_SidePort` 与双 30 发 STANAG 弹匣 `M249_SideMag / New_M249_SideMag`。
2. **首次装备 / 普通拔枪 / 普通收枪 提把实握锁定（`carry_handle_grasp.py`）**：
   - 沿 `M249_CarryHandle` 实测握杆中心轴 `H_live(t)` 求解零穿模右手行李提把包握，三段持握期指节漂移 `0.0000 cm`，`holster[0] <-> idle[0]` 接缝 `0.24 cm`（枪体 `0.021 cm`）。
3. **5 组 30 条 60 Hz 动作（73.90 s，4,464 帧）**：
   - `01_Standard`（12）：`draw_first`、`idle`、`ads_in`、`aim_idle`（后置倍镜红点三点一线）、`fire_ads`、`ads_out`、`fire`、`reload`（标准 5.77s）、`reload_empty`（标准 8.37s）、`inspect`、`draw`、`holster`
   - `02_ReloadFast`（2）：`reload_fast`（4.73s）、`reload_fast_empty`（6.33s）
   - `03_SideMag`（5）：`reload_smag`（2.70s）、`reload_smag_empty`（3.87s）、`reload_smag_fast`（2.13s）、`reload_smag_fast_empty`（2.87s）、`inspect_smag`（5.70s）
   - `04_Movement`（7）：`walk_loop`、`sprint_in/loop/out`、`super_sprint_in/loop/out`（含左臂自然摆臂，与左侧弹箱最小净距 `31.29 cm`）
   - `05_Tactical`（4）：`bipod_in`、`bipod_out`、`melee`、`jam_fix`
4. **混合音效（48 kHz / 24-bit，95 节点）**：
   - 开火（`fire` / `fire_ads`）保留项目已认可 V3 实弹 `S_M249_Fire_01.wav`；拔收、开镜、弹箱/侧插换弹、检视与排障同步解码 MW19 Bruen Mk9 原包机械 Foley。
5. **定量回读门禁（`ReadbackAudit.json`）**：
   - 全 30 段最大骨长误差 `0.00113%`；冲刺 / 战术冲刺 / 机瞄全部接缝 `<= 0.0463 cm`；检视左手/左肘无跳变（单帧最大步进 `<= 3.27 / 2.66 cm`）。

## 审片入口（R1）

- [逐帧交互审片页 `Index.html`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/Index.html)
- [完整 30 段连播 `M249_All.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/M249_All.mp4) · [60Hz 慢放专片 `M249_Quarter.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/M249_Quarter.mp4)
- 分章视频：[标准基础套装 `01_Standard.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/01_Standard.mp4) · [弹箱快手换弹 `02_ReloadFast.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/02_ReloadFast.mp4) · [侧插弹匣套装 `03_SideMag.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/03_SideMag.mp4) · [移动与战术冲刺 `04_Movement.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/04_Movement.mp4) · [脚架/近战/排障 `05_Tactical.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/05_Tactical.mp4)
- 高清审片板：[提把 12 视角特写 `M249_CarryHandle_Audit.png`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/M249_CarryHandle_Audit.png) · [握持与后置倍镜特写 `M249_Closeups.png`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/M249_Closeups.png) · [弹箱与侧插换弹 9 阶段特写 `M249_Reload_Showcase.png`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/M249_Reload_Showcase.png) · [12 关键态审片板 `M249_Keyframes_Audit.png`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/M249_Keyframes_Audit.png)

## 制作源交付（R1）

- [可编辑 Blender 5.1 母本 `M249_MW19_V9_R1.blend`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M249_MW19_GMod_20261221/R1/M249_MW19_V9_R1.blend) · [审计报告 `ReadbackAudit.json`](F:/FPSGAMEData/ArtReviews/Weapons/M249_MW19_GMod_20261221/R1/ReadbackAudit.json)

当前仅完成离线母本与审片视频交付，**未修改任何游戏 UE `Content/` 资产、音效或 C++ 代码**，待用户审片认可后再进入游戏接入阶段。
