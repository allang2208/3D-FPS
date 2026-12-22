# 双持 1911 基础全套动作 · MW2019 R6 重定向（Nightjar 1911 + V9 手部）

2026-12-20 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)

## 审片与母版入口

- [交互式审片页](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Index.html)
- [1.0x 原速全套 60fps 视频](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Dual1911_MW19_FullSet_1x.mp4)（`41.50 s`，23 段连贯演武，48 kHz 立体声）
- [0.5x 慢放精查视频](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Dual1911_MW19_SlowMo_05x.mp4)（30 fps 逐 60 Hz 原样本零插值）
- [原版 MW2019 左右同步对照视频](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Dual1911_MW19_SideBySide_Compare.mp4)（同源时钟 / FOV 74 / 60 fps）
- [可编辑 Blender 5.1 母版（R2 食指解剖学零扭转定骨长精修）](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Dual1911_MW19_20261220/Master/Dual1911_MW19_V9_R2.blend)（含打包 4K PBR 贴图、Showcase 总轨 + 全部 24 条独立剪辑 Action、相机与 48 kHz 混音）
- [R2 食指 6 视角高清特写图](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Still_07_Index_R2_Closeup.jpg)
- [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Dual1911_MW19_20261220/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Files.json)

## 来源与制作说明

- **源素材**：用户本地提供的 Steam Workshop `3258297368`（`[ARC9] Modern Warfare 2019`）中 `models/weapons/cod2019/c_akimbo_m1911.mdl`（MDL v49，`SHA-256: 758c31a017b21e6413ce8d293d979f16b5b2bfbba6a3789cea06904c4578f310`，237 骨、56 动画描述、32 序列，零外部 `.ani`）与 `lua/weapons/arc9_cod2019_pi_m1911_akimbo.lua`。仅做离线制作与视频审验，未写入游戏正式 UE 资产与 C++ 代码。
- **目标模型**：项目 1911（Nightjar N9，`ue_m1911`）+ 用户认可的纯净开放姿态 V9 裸手（`BareSkinV9M4_20261017` / `NJ.raw`，移除原 `NJ.bind` 闭握预雕导致的食指 `2.22 cm` 偏移与 `NJ.grip` 继承的 `+14.1%` 拉伸及 `45.8°` 轴向扭转）。
- **重定向方法**：R6 直接骨骼重定向（比例 `S = 2.685`，枪身配准偏移 `(0, +1.55, +0.25) cm`）+ 严格十指零扭转解剖学求解器（沿用 `M4A1_MW19_GMod_20261217` R5–R8 与 `NightjarFingers_R4` 纪律：`100%` 固定 `NJ.rest` 骨长误差 `< 0.01%`、掌骨零扭转生理掌弓、MCP 无轴向自转双自由度、PIP/DIP 严格 1-DOF 单平面铰链防反折、纯平面关节旋转清隙零骨长拉伸），覆盖全部 24 条动作、源 `tag_camera` 旋转、枪械全可动部件与 `EventTable` 原包 MW2019 机械声。
- **读回体检**：重开 `.blend` 执行 Blender 5.1 BVHTree 三角面级碰撞审计（`qa_mesh_audit.json`），12/12 关键帧跨手/跨枪相交均为 `0`（`gun-gun = 0`, `hand-hand = 0`, `handR-gunL = 0`, `handL-gunR = 0`）。

## 重建顺序

在工程根依次执行：
1. `python Tools/Dual1911_MW19_20261220/ingest.py`
2. `python Tools/Dual1911_MW19_20261220/retarget.py`
3. `python Tools/Dual1911_MW19_20261220/audio.py`
4. `python Tools/Dual1911_MW19_20261220/pack_local.py`
5. `& "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --python-exit-code 1 --python Tools/Dual1911_MW19_20261220/build_blender_master.py`
6. `python Tools/Dual1911_MW19_20261220/render_review.py`
7. `python Tools/Dual1911_MW19_20261220/render_compare.py`
8. `python Tools/Dual1911_MW19_20261220/build_review_page.py`
