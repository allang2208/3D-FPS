# 冷钢公共对话框统一外壳与白崖深窟 2× SDF 战争迷雾地图规范

> 适用范围：NPC 对话框、地牢随机事件对话框、冷钢四档检定分色与禁选状态、以及地牢战争迷雾与真实物理可移动区域剪影地图（参考实践：`ColdSteelDialogueOverhaul_20261204`、`MineCavernMapWarFogGamedevScout_20261205`）。

## 1. 冷钢公共对话框外壳与双模式选项排版

- **单一共享外壳（`Source/FPSGAME/UI/ColdSteelNpcDialogueTheme.{h,cpp}`）**：
  - `UColdSteelNpcDialogue` 与 `UColdSteelDungeonEventDialogue` 复用同一 `WrapDialogueShell` / `ComputeShellMetrics`，消除重复外壳实现；
  - 卡片尺寸：`62%` 视口宽（`820–1080 px`，窄屏自动贴边 `ViewW - 24/32 px`），最大高 `64%`（`360–580 px`）；
  - 双主题：`Gold`（常规 NPC / 金光事件）与 `Crimson`（高危绯红事件）；
  - 全链路防溢：卡片外壳、正文容器、选项区与按钮均设 `EWidgetClipping::ClipToBounds`，选项区经 `MakeBoundedChoiceDeck` 限高并使用 `GoldScrollBoxStyle()`（根除 `SScrollBox` 默认白条底影），正文行距 `1.38`。
- **双模式选项区**：
  - **模式 A（NPC 对话 · `SColdSteelAdaptiveGrid`）**：按 `EstimateCompactChoiceMinWidth` 与实时 `AllottedWidth` 动态降列（4 项优先 `2×2` 不留 `3+1` 落单行，`TrailingTag` 限宽 `168 px` 防压垮主标题）。
  - **模式 B（随机事件 · `MakeRichChoiceButton`）**：全宽纵向 RPG 双行卡（主标题 `15 px` + 收益/风险副说明 `12.5 px`）；含属性检定的选项按实时成功率整卡四档分色（`<40%` 暗绯红、`40–59%` 暖金黄、`60–79%` 冷钢蓝、`>=80%` 翠碧绿）；支持 `FRichChoiceSpec::bEnabled = false` 缺货置灰红标并同步拦截点击与快捷键。

## 2. 地牢战争迷雾与 2× SDF 可移动区域剪影地图

- **战争迷雾防盲与热点优化（`Source/FPSGAME/UI/ColdSteelDungeonMap.cpp`）**：
  - `IsPatchClear` 禁止以玩家为中心做大体积整格 Overlap（站墙/贴怪会被背后遮挡物致盲），改为 5 射线中心+内缩四角可见性探测并忽略全部 `APawn`；
  - **外提 `APawn` 收集**：在 `Update()` 逐格掀雾循环外收集一次 `TArray<const AActor*, TInlineAllocator<16>> IgnoredPawns` 传入 `IsPatchClear`，避免每格重复 `TActorIterator<APawn>` 全场景扫描；
  - 回归门禁保留在 `ColdSteelDungeonFogCheckCommandlet`（含背后 35 cm 贴墙不遮蔽前方用例）。
- **2× SDF 平滑可移动区域剪影（`BuildMineSilhouettePixels`）**：
  - 对当前已访/已侦察房间按需执行 `35 cm` 物理可行走泛洪采样（`WorldStatic + WorldDynamic`，`[+48..+156 cm]` 胶囊跨过铁轨碎石并精准镂空岩壁/石柱/帐篷），经 1 遍孤点降噪 + 2 遍 Chamfer SDF + 2 遍 3×3 高斯平滑输出 `17.5 cm/px` 抗锯齿剪影纹理；
  - 仅在 `Revision` 变化时重建纹理，常规每帧单次 Draw Call；未探岔口自然软雾渐隐不画假封墙，房间标题锚定可行走北缘并做视口防裁切与防重叠避让。
- **前沿 BFS 事件侦察（`RevealNodesByDepth`）**：
  - 已访房间零耗跳数，按深度向前沿未知房间扩散（相邻侦察冰蓝虚线、事件侦察暖金虚线、领主房绯红虚线，未侦察区 100% 隐藏）。
