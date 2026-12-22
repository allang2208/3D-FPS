# PKM · MW19 R6 第一人称机枪全套动作库（R2 · 提把翻转实握修订版）

2026-12-20 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)

## R2 修订重点（针对提把匹配反馈）

1. **拆离独立可翻转提把 `PKM_CarryHandle`（55 个联动机械件）**：
   - 在 `prep_pkm_model.py` 中将 `SK_PKM_Manny_Modular.fbx` 胶木提把本体、铆钉、冲压钢臂与箍座完整拆离为独立联动部件 `PKM_CarryHandle`（绕枪管中心轴 `[0.0, 33.15, 7.785]` `+Y` 铰接，与枪身零拉伸三角面）。
   - 由 MW19 `j_carryinghandleclasp` 驱动精确映射到 `0°`（左侧休止位）↔ `+50.0°`（枪管正上方竖直提枪位）；同时在普通冲刺、检视、近战中保留自然惯性微摆。
2. **首次装备 / 普通拔枪 / 普通收枪右手提把实握锁定（`carry_handle_grasp.py`）**：
   - 在 `PKM_CarryHandle` 实时局部系 `H_live(t)` 中求解零穿模右手行李提把包握（四指均匀下包并沿提把左侧上卷，拇指宽面锁压左上棱，掌心贴合右上棱，前臂-手腕自然顺直无鹅颈折弯）。
   - **`draw_first`（首次装备）**：`0.00..0.58 s` 稳固实握竖直提把（采用 `+32°` 绕杆微旋与胸高肘极保持 1P 镜头清晰不挡视线），`0.58..0.92 s` 五次方张指松手向右上方剥离并自然转入拉机柄上膛；提把同步回落左侧休止位。
   - **`draw`（普通拔枪）**：`0.00..0.72 s` 稳固实握竖直提把，`0.72..0.96 s` 五次方张指松手流畅转回胶木握把。
   - **`holster`（普通收枪）**：保留 `holster[0]` 与 `idle[0]` 接缝（`0.038 cm`），`0.22..0.40 s` 张指弧线上抬精准抓落左侧休止提把，`0.40..1.00 s` **100% 锁死随提把从 `10° → 25° → 50°` 同步上翻**提枪收离屏幕。
   - 审计实测：三段持握期 `hold_knuckle_drift_cm = 0.0000 cm`，全 25 段骨长误差 `<= 0.0012%`，全部 15 组状态接缝 `<= 0.0435 cm`（ADS 与高位战术冲刺全段 `0.0000 cm`）。
3. **顺手修复换弹空弹链节早隐**：
   - `PKM_EmptyLink` 拆分为独立可见性组，在旧弹链清盘/旧弹箱解锁瞬间即隐藏（标准换弹 `3.45 s` / 快手换弹 `2.45 s`），消除屏下换箱阶段的空弹链残留。
4. **审片增强**：
   - 60 Hz 慢放专片 `PKM_Quarter.mp4` 新增 `draw`（0.5×）与 `holster`（0.5×）慢放，与 `draw_first`（0.5×）连续展示提把抓握、翻转与松手细节。
   - 新增 12 视角高清审片板 `PKM_CarryHandle_Audit.png` 直观对照首次装备/拔枪/收枪的 1P 与左右特写。

## 审片入口（R2）

- [逐帧交互审片页 `Index.html`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/Index.html)
- [完整 25 段连播 `PKM_All.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/PKM_All.mp4) · [60Hz 慢放专片 `PKM_Quarter.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/PKM_Quarter.mp4)
- 分章视频：[标准基础套装 `01_Standard.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/01_Standard.mp4) · [快手换弹对照 `02_ReloadFast.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/02_ReloadFast.mp4) · [移动与战术冲刺 `03_Movement.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/03_Movement.mp4) · [脚架/近战/排障 `04_Tactical.mp4`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/04_Tactical.mp4)
- 高清审片合集：[12 视角提把翻转与实握特写 `PKM_CarryHandle_Audit.png`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/PKM_CarryHandle_Audit.png) · [6 视角握持与机瞄特写 `PKM_Closeups.png`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/PKM_Closeups.png) · [9 阶段开盖换箱铺弹链特写 `PKM_Reload_Showcase.png`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/PKM_Reload_Showcase.png) · [12 关键态审片板 `PKM_Keyframes_Audit.png`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/PKM_Keyframes_Audit.png)

## 制作源交付（R2）

- [可编辑 Blender 5.1 母本 `PKM_MW19_V9_R2.blend`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/R2/PKM_MW19_V9_R2.blend) · [审计报告 `ReadbackAudit.json`](F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/R2/ReadbackAudit.json)（历史初版保留在同目录 `R1/`）

当前仅完成离线母本与审片视频交付，**未修改任何游戏 UE `Content/` 资产、音效或 C++ 代码**，待用户审片认可后再进入游戏接入阶段。
