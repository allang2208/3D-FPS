# M4A1 · MW19 R6 第一人称动作套装（R8 · 含大弹鼓装填与同步音效）

2026-12-18 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)

## R8 修订要点（相对 R7）

1. **按新款 MW19 节奏与力量特征重构大弹鼓装填动作，完整保留认可抓握姿态**（[reload_drum.py](reload_drum.py) · [prep_m4_model.py](prep_m4_model.py) · [verify_readback.py](verify_readback.py)）：
   - **模型与资产**：接入项目正式终版 `SM_M4_LargeDrum_Upgrade`（`LargeDrumUpgrade20260920`，`17,238` tris + 2K PBR），与 `M4_MagazineA` 供弹口顶面精确 `0.000 cm` 对齐，母版与审片自动按片段切换标准弹匣/大弹鼓。
   - **保留认可抓握大弹鼓动作**：直接继承项目已认可的 `m4_drum_reload_empty.json.gz` / `A_M4_DrumContact_reload` 左手抓握大弹鼓姿态（`hand_l` + 19 根左手指/掌骨局部旋转 `0.00°` 零改写），仅做裸手厚度纯平移补偿 `(0.82, 0.28, -0.25) cm`，实测拖举→直轴对正→二段导入→上推落锁全段与大弹鼓刚性锁定（滑移 `≤ 0.0001 cm`），对 `M4_DrumA` 与 `M4_Receiver`（含扳机护圈）BVHTree 三角面相交均为 **`0`**（食/中指贴合 `0.50 mm`）。
   - **MW19 重型节奏与力量特征**：
     - **`reload_drum`（大弹鼓战术换弹，`2.650 s / 160f @ 60 Hz`）**：利落侧倾→2.5 kg 重鼓直轴脱井甩落（左手果断下探腰包不悬空）→弧线重举直轴对正（入井前横向误差 `0.0000 cm`）→二段导入与爆发性上推落锁（枪身反冲上跳 + 8.5 Hz 金属阻尼余振 + MW19 分轴相位滞后镜头冲量）→外摆离鼓零擦碰回握护木。
     - **`reload_empty_drum`（大弹鼓空仓换弹，`3.050 s / 184f @ 60 Hz`）**：更快急促脱井与重鼓锁死后，顺势外摆绕过 12.3 cm 宽鼓身接 MW19 `v_mike4` 高弧挥掌拍击空仓挂机解脱钮（`f121 = 2.019 s` 精准触发枪机前推闭锁与双段重型反冲）并负重回握 R7 护木（首尾与 `idle`/`idle_empty` 误差 `0.0000 cm`）。
2. **匹配 MW19 原包 48 kHz / 24-bit 大弹鼓同步拟音**（[audio.py](audio.py)）：
   - 全程采用 Workshop `2528829149` 原包 `Kilo433` 大弹鼓专属拟音（`wfoly_plr_ar_kilo433_reload_drum_*`）、`2459720887` 重型弹鼓坠地声（`MW_MagazineDrop.Drum`）、M4A1 空仓拍栓闭锁声（`weap_mike4_reload_empty_chamber_plr`）与重型机匣震动层（`Viewmodel.{Small,Medium,Large}`），按波形峰值精确对齐视觉机械接触点（±2 ms，全库 32 条动作 / 86 音频事件 / 42 源文件 / `missing=[]`）。
3. **完整继承 R1–R7 全部 30 条基础动作与门禁并升级为 12 门禁全绿**：含 R7 待机左手拇指零穿模（`0` 三角面相交、ADS 零遮挡）、R6 待机/瞄准/开火双手同步微抖与饱满检视食指、R5 原生 V9 展手解剖学求解、R4 混合甩匣换弹与战术冲刺 `0.00 cm` 锁定；新增大弹鼓抓握零穿模与待机左臂对大弹鼓零相交（`0` 三角面）双门禁。

## 审片入口（R8）

- [逐帧交互审片页 `Index.html`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/Index.html)
- [大弹鼓专属装填有声专片 `04_Drum.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/04_Drum.mp4) · [大弹鼓 3×3 关键帧与抓握特写板 `M4A1_DrumReload_Showcase.png`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/M4A1_DrumReload_Showcase.png)
- [完整 32 段有声连播 `M4A1_All.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/M4A1_All.mp4) · [慢放专片（含大弹鼓）`M4A1_Quarter.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/M4A1_Quarter.mp4)
- [6 视角基础特写板 `M4A1_Closeups.png`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/M4A1_Closeups.png) · [1P 待机主图 `M4A1_Hero.png`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/M4A1_Hero.png)

## 制作源交付（R8，完整保留 `R1/`–`R7/` 归档）

- [Blender 5.1 动作母版 `M4A1_V9_ActionLibrary.blend`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/R8/Animation/M4A1_V9_ActionLibrary.blend) · [35 份 FBX `Exchange/`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/R8/Animation/Exchange/) · [母版读回 12 门禁审计 `ReadbackAudit.json`](F:/FPSGAMEData/ArtReviews/Weapons/M4A1_MW19_20261217/R8/ReadbackAudit.json) · [制作源清单 `Files.json`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/R8/Files.json)

当前为离线母版、FBX 与交互审片交付，**未改动游戏 UE `Content/` 资产或 C++ 运行代码**，待用户审定后按 [定稿接入要点](../../skills/ue5-gmod-workflow/references/approved-to-ue.md) 接入。
