# AKM · MW19 R6 第一人称基础动作套装（R1 · 离线审片版，保留现有 AKM 音效）

2026-12-18 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)

## R1 制作要点

1. **动作源与直接骨骼重定向（R6）**：
   - 严格来源于用户本地 Workshop `2528829149`（*Modern Warfare 2019 SWEPS - Assault Rifles*）内 **`mg_akilo47`**（`models/viper/mw/weapons/v_akilo47.mdl`，MDL v49，`215` 骨，`67` 序列），无删帧、无简化，全套 **4 组 30 条 60 Hz 动作**（`01_Standard` 12 + `02_Movement` 12 + `03_Tactical` 4 + `04_Drum` 2）。
   - 直接在 R1 固化 M4A1 R1–R8 全部人体结构与工程标准：原生 UE5 V9 展手骨架与网格（`bind.npz` + `open_bind`）、`NightjarN9`/`Thumb_R12` 远端指节校准、待机/瞄准/开火/移动双手与枪身刚性锁定同步（`0.000 cm` 滑移）、`IndexFit R6` 检视饱满食指与 `V9_Index` Shape Key + 4K 局部关节细节、单段连续 C2 贝塞尔战术冲刺左臂摆动与零停顿回抓（`0.000 cm` 首尾衔接）。
2. **项目正式 SovietFab AKM 机械件与 4K `DrumV2_MW19` 同步联动**：
   - 完整拆解并驱动 SovietFab AKM（`AKMSoviet20260911` / `RearGrip20260913` 同源几何）的 **4 组可动机械件**：右侧拉机柄/枪机框（`WPN_bolt`，`0.94×` 行程精准贴合首次装备右手拉栓、空仓换弹左手枪底拉栓与空仓换鼓右手拉栓）、右侧快慢机拨片（`WPN_FireSelector`）、弹匣卡榫拨杆（`WPN_MagRelease`）、扳机（`WPN_Trigger`），以及双 30 发弯钢匣（`AKM_MagazineA/B`）。
   - 大弹鼓动作（`reload_drum`、`reload_empty_drum`）直接使用项目正式双套 4K PBR **`SM_AKM_drum`（`DrumV2_MW19`）**，完整继承用户认可的 `Game_R6` 大弹鼓左掌抓握姿态，经 Blender 5.1 BVHTree 实测 `0` 三角面穿模。
3. **严格遵循声音边界（零替换现有 AKM 声音）**：
   - 离线审片视频仅使用项目现有 AKM 原声（`SourceAssets/AKMVideoAudio20260921/S_AKM_{Fire,MagOut,MagInsert,MagSeat,ChargePull,ChargeRelease}.wav` + `S_AKM_DryClick.wav`），**未混入 GMod 音频，也未改动任何 UE `Content/` 音频或 C++ 代码**。

## 审片入口（R1）

- [逐帧交互审片页 `Index.html`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/Index.html)
- [完整 30 段连播 `AKM_All.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/AKM_All.mp4) · [慢放专片 `AKM_Quarter.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/AKM_Quarter.mp4)
- [标准基础动作 `01_Standard.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/01_Standard.mp4) · [大弹鼓换弹 `04_Drum.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/04_Drum.mp4)
- [6 视角基础特写板 `AKM_Closeups.png`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/AKM_Closeups.png) · [大弹鼓 3×3 审片板 `AKM_DrumReload_Showcase.png`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/AKM_DrumReload_Showcase.png) · [关键帧补充审片板 `AKM_Keyframes_Audit.png`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/AKM_Keyframes_Audit.png)

## 制作源交付（R1）

- [Blender 5.1 动作母版 `AKM_V9_ActionLibrary.blend`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/R1/Animation/AKM_V9_ActionLibrary.blend) · [33 份 FBX `Exchange/`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/R1/Animation/Exchange/) · [母版读回 10 门禁审计 `ReadbackAudit.json`](F:/FPSGAMEData/ArtReviews/Weapons/AKM_MW19_20261218/R1/ReadbackAudit.json)

当前为离线母版、FBX 与交互审片交付，**未改动任何游戏 UE `Content/` 资产、AKM 音效或 C++ 代码**，待用户审定后再按标准流程接入游戏。
