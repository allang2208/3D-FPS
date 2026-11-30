# 第三人称双持／双手近战动作重构、真实剑气对齐与双刀联机采样（2026-11-28～30）

来源：`DualOneHanded3PRepair20261129`（单手双持 R1–R9）与 `WarhammerThirdPersonCombo20261128`（双手锤 V21 + 铁匠防卫三连击）。按问题读取；历史检查不授权自动重测。

## 1. 双持第三人称去扭腰、去翻腕与寸劲爆发

- **同向催肩转胯，禁止骨盆与胸椎反拧**：双刀交替挥砍时，`pelvis` 与 `spine_01..03` 必须随出刀侧同向催肩转胯并叠加爆发前倾（如一段 `+44°` 转胯、`+20°` 前压），下肢复用成熟弓步承重底盘并锁死支撑脚防滑，避免上身左右拧麻花。
- **小臂—手腕共轴与蓄力终点对齐防 `160°` 翻腕**：挥斩与上挑蓄力阶段约束手腕弯曲角（`wb <= 45°`）并将旋前/旋后分摊回前臂 twist 链；双持上挑（`Dual.Uppercut`）蓄力姿态直接对齐 `0.296 s` 慢放终点切入挑斩，可彻底消除蓄力期手部 `160°` 翻转回折。
- **寸劲打击感三要素**：缩短引刀蓄势（`~0.155 s`）与挥斩窗口（`~0.088 s`）、放宽手部横向跨度与肘部展角（`~76 cm` 跨度、`28°` 满展肘角）拉满刀尖弧长，并在命中窗末端叠加微幅贯体过冲（`+5.5 cm`）+ 弹性急刹震刀（`3.8 cm`）与副手向后对拔平衡，兼顾高速爆发与身体/双刃最小安全净空（`>8 cm` / `>21 cm`）。

## 2. 动捕近战修整与 NPC 零重复资产共用（V21 模式）

- 当纯程序化合成导致双手重武器僵硬或拧臂时，优先退回已认可的动捕基线（如 Paragon Kwang），仅用平滑差量修复三处问题：`Idle -> 起势` 零接缝圆弧切入、单帧肘部跳变消峰、挥击后长定格改为胸前净空圆弧回落并配套生成命中回弹 `Recover` 序列。
- 同骨架 NPC（如共用 `SKM_Jason_body_Skeleton` 的铁匠大师）直接复用玩家正式 `AnimSequence`（零重复 `.uasset`），由 `SwingPrev + SwingCurr` 双评估器配合圆柱握柄副手锁死混合实现三连击无缝衔接。

## 3. 第三人称真实剑气采样、双刀联机高密窗口与远端裁剪

- **1P/3P 剑气严格分流**：相机空间固连的 1P 剑气（`KukriRift`、`KukriSkillRift`、`OffhandKukriUppercut`）在 `IsThirdPersonViewEnabled()` 时每帧更新隐藏（含挥刀/消散中途切 `F6` 视角），第三人称与旁观端统一由 `FFPSBodyKukriRifts` 实时采样世界双刃真实插槽轨迹（`BladeTip * 0.40f..1.35f`），根除剑气空间错位。
- **双刀第二击网络采样饥饿防坑**：`UFPSPlayerBodyComponent::SendBodyPresentation` 不能只在 `ContactFraction`（右手首刀）附近切 `62.5 Hz`（`0.016 s`）。对先后出刀或二段回拉动作（`DualAttack`、`DualAttack2`、`FalconRelease`、`FalconDualRelease`），必须同时将 `ReleaseFraction` 窗口（`[-0.13, +0.03]`）纳入 `62.5 Hz` 高密采样，否则 `<0.09 s` 的左手快斩在 `25 Hz` 下仅剩约 2 个网络包，远端剑气会折角或漏采。
- **闲置与远端零浪费**：`FFPSBodyKukriRifts::Advance` 对 `!T.Mesh->IsVisible()` 直接跳过，避免携刀静止时每帧向渲染线程提交无效 `MID` 参数；非本机远端角色在 `!GUsingNullRHI` 下对离屏（`!WasRecentlyRendered(0.25f)`）或 `>45 m` 目标直接跳过 `DynamicMesh` 顶点编辑与插槽矩阵链求值。
