# QJB-201（多源 MW19 FiNN + AK-47 R6）Wave 2 第一人称轻机枪离线动作与审片（R5）

基于标准 GMod 工作流（R6 直接骨骼重定向 + 真 UE5 V9 展手裸手 + NightjarN9/Thumb_R12 指尖校准），采用本地 GMA `3258297368` **多源 MW19 融合架构**（主源 `c_lmg_finn.mdl` + 副源 `c_rif_ak47.mdl`）。

## R5 针对第 11 轮 75 发大弹鼓两项反馈的专项重构（`mag_drum_grasp.py`）
1. **非空仓大弹鼓换弹（`reload_drum`）两段式贴形包握（根治 R4 悬空 `1.3–1.9 cm`）**：
   - 查明根因：QJB-201 的 `LMG201_Drum75` 为紧凑单圆鼓（`R=6.20 cm × 厚度 Y=9.18 cm`，底缘 `Z=-16.34 cm`，前盖含中轴上弦旋钮与 6 颗外圈螺钉），R3/R4 强套 AKM `DrumV2` 单侧托握导致掌心与四指悬空 `1.3–1.9 cm`。
   - R5 保留 MW19 原生两段式机械节奏并精准适配 `LMG201_Drum75` 外形：
     - **Phase 1（`0.36–1.04 s` 取下旧鼓）**：`drum75_tac_p1_off_cm = [-2.75, -0.80, -0.55]`，左手稳抓圆鼓左后外缘，零鼓缘切掌（`wr_bd ≤ 28.62°`、`hinge_err = 0.06°`）。
     - **Phase 2（`1.02–2.12 s` 托举新鼓入仓）**：`drum75_cradle_off_cm = [-0.25, +0.55, -1.35]` + `yaw +4°` + 分指弧度微调（`thumb -2° / index +22° / middle +18° / ring +22° / pinky +18°`），掌心紧托底缘、拇指实贴左侧弧壁、四指贴合前盖弧面并避让中轴旋钮与螺钉；14 射线 Blender `BVHTree` 实测 `1.70 s` 六区 `p05 = +0.9..+6.2 mm`（零悬空、零穿钮、`0.000 cm` 锁位）。
2. **空仓大弹鼓换弹（`reload_empty_drum`）根除扭腕并校正重心发力点**：
   - 查明根因：R4 将固定侧握强锁于空仓击落全段 `169°` 大幅翻转挥摆中，导致手腕被反向拧至 **`+178.9° / -177.6°`**、腕弯达 **`88.4°`**，掌面发力偏离弹鼓重心。
   - R5 保留 MW19 原生**底缘掌心向上重心承力托握**贯穿击落（`0.72 s`）→ 翻转竖直（`1.05 s`）→ 垂直上推入仓（`1.55 s`），配合全局 1-DOF 肘铰链与 `relax_wrist_bend(≤28°)`：全段 **`max_hinge_err = 0.06°`**、**`max_wrist_bend = 29.85°`**、前臂平滑旋向 **`[-88.9°, +54.4°]`**（彻底消除反翻扭腕与错位发力），随后无缝衔接 AKM 源右手 82° 外展拉栓（声画同步 @ `2.78 s`）。

## 保留继承的 R3/R4 核心升级与定量门禁（`ReadbackAudit.json`）
- **待机/ADS**：认可 M249 左手微调护木握持（拇指低于 V5 机瞄 **`5.75 cm`**，0 遮挡机瞄）。
- **升级 11.35mm M27 弹链与软链物理**：宽体磷化钢 C 扣 + 14 枚铰接钢桥 + 认可 PBR + M249 软链阻尼 44 轮 PBD（全帧最大链节拉伸 **`0.3461%`** / `0.04 mm`，铺链接触 **`0.15 cm`**、`wr_bd ≤ 21.15°`，装袋 `wr_bd ≤ 27.77°`）。
- **40 发弯匣换弹**：原生 AK-47 节奏 + 0 穿模（`0.000 cm` 锁位），空仓先左手扶护木（`1.66–2.02 s`）后 AKM 源右手拉栓（`2.34 s` 声画同步）。
- **高位战术冲刺**：1:1 复用已认可 M249 左臂摆臂（离弹袋 **`42.03 cm`**，`wr_bd = 12.30°`，接缝 `0.0000 cm`）。
- 全 6 章 **28 段 60 Hz 动作（3,816 帧，63.133 s）**：最大骨长误差 **`0.00422%`**（`< 0.01%`）；最大状态接缝 **`0.0303 cm`**（跨源换弹/机瞄/收枪/战术冲刺全为 **`0.0000 cm`**）。

## R5 审片入口与可编辑母本（未入 UE，待你定稿）
- [R5 交互审片页 `Index.html`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/Index.html)
- [R5 12 视角弹鼓贴形与零扭腕击落板 `QJB201_R5_Drum75_Closeups.png`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_R5_Drum75_Closeups.png)
- [R5 75发弹鼓专章视频 `04_ReloadDrum75.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/04_ReloadDrum75.mp4) · [R5 完整 28 段 1× 含声连播 `QJB201_All.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_All.mp4) · [R5 14 段 0.5×/0.25× 慢放专片 `QJB201_SlowMo.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_SlowMo.mp4)
- R5 高清审计板：[三供弹换弹 9 阶段 `QJB201_Reload_3Feeds_Showcase.png`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_Reload_3Feeds_Showcase.png) · [12 关键态总板 `QJB201_Keyframes_Audit.png`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_Keyframes_Audit.png) · [R4 16 视角解剖精修板 `QJB201_R4_4Points_Closeups.png`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_R4_4Points_Closeups.png) · [升级弹链微距板 `QJB201_UpgradedBelt_Macro.png`](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/R5/QJB201_UpgradedBelt_Macro.png)
- [R5 可编辑 Blender 5.1 母本 `LMG201_MW19_V9_R5.blend`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201_MW19_GMod_20261222/R5/LMG201_MW19_V9_R5.blend)（历史 `R1/`–`R4/` 完整保留对照；审批通过后接入 UE 5.8 时一并推进升级弹链网格/布局/物理与 28 条动作、音效及 4 前握把参考姿）
