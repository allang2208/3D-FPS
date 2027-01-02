# 冷钢公共对话框统一外壳与白崖深窟 2× SDF 战争迷雾地图规范

> 适用范围：NPC 对话框、地牢随机事件对话框、冷钢四档检定分色与禁选状态、以及地牢战争迷雾与真实物理可移动区域剪影地图（参考实践：`ColdSteelDialogueOverhaul_20261204`、`MineCavernMapWarFogGamedevScout_20261205`）。

## 1. 冷钢公共对话框外壳与双模式选项排版

- **单一共享外壳（`Source/FPSGAME/UI/ColdSteelNpcDialogueTheme.{h,cpp}`）**：
  - `UColdSteelNpcDialogue` 与 `UColdSteelDungeonEventDialogue` 复用同一 `WrapDialogueShell` / `ComputeShellMetrics`，消除重复外壳实现；
  - `EDialogueLayout` 按用途选尺寸。普通 NPC 与高页 NPC 使用 `62%` 视口宽（`820–1080 px`，窄屏自动贴边 `ViewW - 24/32 px`），最大高 `64%`（`360–580 px`）。地牢事件开场、选项、特殊对话和结算统一用 `CompactEvent`：宽 `min(W-24, clamp(W×0.54, 680, 860))`，按内容收高，上限 `clamp(H×0.44, 300, 410)`，小于 `640×420` 时按同一倍率缩放一次；
  - 双主题：`Gold`（常规 NPC / 金光事件）与 `Crimson`（高危绯红事件）；
  - 卡片外壳、正文容器、选项区与按钮均设 `EWidgetClipping::ClipToBounds`，选项区经 `MakeBoundedChoiceDeck` 限高并使用 `GoldScrollBoxStyle()`。NPC 正文 `16 px / 1.38`；事件正文 `14 px / 1.10`，段间单换行。长文可用滚轮、`PageUp / PageDown` 或手柄左右肩键翻看。四个双行选项留足滚动容器内边距；缺条件的按钮保持禁用，只对内容应用一次灰色，保证红色提示清晰。
- **双模式选项区**：
  - **模式 A（NPC 对话 · `SColdSteelAdaptiveGrid`）**：按 `EstimateCompactChoiceMinWidth` 与实时 `AllottedWidth` 动态降列（4 项优先 `2×2` 不留 `3+1` 落单行，`TrailingTag` 限宽 `168 px` 防压垮主标题）。
  - **模式 A 分阶段对话、内联富文本标记与打字机零抖动（`2027-01-02`）**：NPC 对话采用「先逐句听完对白 → 末句完结再展选项区 + 正文下方暗钢胶囊（真图标 + 单行目标摘要）」取代孤立底部金字提示，并在框外空白区锁防误触；`FormatDialogueSpeechMarkup` 支持 `[[RED]]...[[/RED]]`（`<NpcSpeech.Danger>` 鲜红警告）及物品稀有度/技能内联分色，`SColdSteelNpcSpeech::StartLine` 构造 `FBreakIterator` `CharacterEnds` 时必须跳过标记区间，保证逐字揭示零停顿帧、零露方括号、零换行抖动。
  - **模式 B（随机事件 · `MakeRichChoiceButton` + `MakeCheckResultBanner`，`2026-12-12` V4 定案）**：全宽纵向 RPG 双行卡（统一冷钢深灰卡底 `StandardAction` 与中性按键帽/胶囊边框，取消旧四色铺底）；带属性判定项第 1 行以单段 `SRichTextBlock` 拼合 `主标题 · <属性>判定`（六维语义色：力量红 `#FF6262` / 敏捷绿 `#56E068` / 智力蓝 `#58A2FF` / 体质黄 `#F7CE46` / 精神青 `#38E8F0` / 幸运紫 `#D87CFF`），第 2 行放 `/` 后悬念子内容，右侧深黑胶囊显示 `成功率 <Pct>%` 并按事件进度条连续色带（`0% 红 → 33% 黄 → 66% 蓝 → 100% 绿`）驱动无框柔光呼吸脉冲（`SColdSteelPulsingRateText`）；结算页顶部 36 px 横幅单族 `NotoSansSC` 0 px 同水平线展示通俗结论（`轻松通过 / 顺利通过 / 惊险通过 / 仅差一线 / 未能通过`），正文只述事件不露具体道具/数值，精确明细落底栏 `MetaNote`；支持 `FRichChoiceSpec::bEnabled = false` 缺货置灰红标并同步拦截点击与快捷键。完整文案与事件格式标准见 [地牢随机事件规范 §8](../../ue5-world-interaction/references/dungeon-random-event-pipeline.md#8-随机事件对话框格式与文案写作标准规范2026-12-12-定案)。

仅在明确要求检查时，给 [离屏对话检查脚本](../../../Tools/WorldGeneration/QuarryCavern/UniversalEvents/verify_supply_pile_dialogue_pilot.py) 设置环境变量 `FPSGAME_EVENT_CARD_REVIEW_DIR` 指向本批审查目录。该模式复用实际选项与结算组件，覆盖通用池、矿洞池及断桥、内箱、骸骨的 `720p/1080p` 布局，跳过没有对话的 `mimicCaller`。检查卡宽、限高、按钮数量（含页头退出）和选项区内部裁切。危梁悬索绞盘另查 `640×420 / 480×320` 的长文、缺材料及四选项。

### 事件卡的输入与异步回执

- 对话关闭时递增 `DungeonEventDialogueId`；选择和关闭回调捕获打开时的 ID，服务端原样回传。客户端按本地控制器、会话号、活动节点和对话类型判断归属。同一节点重开也算新会话；迟到的结果不能关掉重开的卡、盟约剧情或其他事件。会话号仅用于 UI 关联，不能替代服务端准入。
- 节点复制可能早于结果 RPC。未提交的旧选项卡可在队友结算后关闭；自己的 `bPendingResponse` 要等匹配回执。先播放本次结算提示，再处理侦察；开图会关闭对话，返回后须再次核对会话号。断桥点击、回车和手柄确认统一走 `TriggerChoice(0)`，重新检查是否可交互。
- 准星首行只放对象名，操作行用短动词和 `ActionMeta`，只读状态显示原因。正文翻页用 `PageUp/Down` 或手柄肩键，选项区独立滚动；禁用态同时拦点击与快捷键，保留缺材料说明的对比度。

## 2. 地牢战争迷雾与 2× SDF 可移动区域剪影地图

- **战争迷雾防盲与热点优化（`Source/FPSGAME/UI/ColdSteelDungeonMap.cpp`）**：
  - `IsPatchClear` 禁止以玩家为中心做大体积整格 Overlap（站墙/贴怪会被背后遮挡物致盲），改为 5 射线中心+内缩四角可见性探测并忽略全部 `APawn`；
  - **外提 `APawn` 收集**：在 `Update()` 逐格掀雾循环外收集一次 `TArray<const AActor*, TInlineAllocator<16>> IgnoredPawns` 传入 `IsPatchClear`，避免每格重复 `TActorIterator<APawn>` 全场景扫描；
  - 回归门禁保留在 `ColdSteelDungeonFogCheckCommandlet`（含背后 35 cm 贴墙不遮蔽前方用例）。
- **2× SDF 平滑可移动区域剪影（`BuildMineSilhouettePixels`）**：
  - 对当前已访/已侦察房间按需执行 `35 cm` 物理可行走泛洪采样（`WorldStatic + WorldDynamic`，`[+48..+156 cm]` 胶囊跨过铁轨碎石并精准镂空岩壁/石柱/帐篷），经 1 遍孤点降噪 + 2 遍 Chamfer SDF + 2 遍 3×3 高斯平滑输出 `17.5 cm/px` 抗锯齿剪影纹理；
  - 仅在 `Revision` 变化时重建纹理，常规每帧单次 Draw Call；未探岔口自然软雾渐隐不画假封墙，房间标题锚定可行走北缘并做视口防裁切与防重叠避让。
- **前沿 BFS 事件侦察（`RevealNodesByDepth`）**：
  - 所有 `Visited` 房间同时入队，距离为 0；没有已访房间才回退到起点。一次 FIFO 遍历，正深度上限为 `1 + min(Depth, 6)` 跳：首跳为普通相邻，矿灯另揭六层。`Scouted` 不作新起点，重复回执不可继续向外扩张。
  - 提示数只累计从 `Hidden` 变成 `Scouted` 的房间。原相邻房间由冰蓝改成金色可参加波纹，但不计作新发现；不把 0 强行显示成 1。

## 3. 全探索事件自动开图与波纹由近及远逐级显影（`2026-12-09`）

- **自动开图输入解锁顺序（`FPSGAMEPlayerController::ClientRevealDungeonMapNodes_Implementation`）**：
  - `OpenWorldMap()` 会拦截 `IsMoveInputIgnored() / IsLookInputIgnored() / bShowMouseCursor`；因此触发玩家侧必须先调 `CloseDungeonRandomEvent()` 恢复游戏输入态，再调 `OpenWorldMap()`（遇伏击 `TrapAmbush` 或已死亡时跳过自动开图防锁死操作）；联机队友仅传 `bAutoOpenMap = false` 静默揭雾并排队脉冲，不抢占队友屏幕。
- **双态剪影 + `48×48` 顶点径向遮罩（零自定义着色器 / 零逐帧纹理上传）**：
  - `RevealNodesByDepth` 快照 `NewlyRevealedNodes`、`UpgradedFromAdjacentNodes` 与基于真实步行网格的精确径向距离 `NodeCenterDistCm / MaxWaveRadiusCm`；
  - `BuildMineSilhouettePixels(..., PrePulseMask)` 输出脉冲前基础剪影 `MineBasePrePulseSilhouetteTexture`（新房 100% 隐于暗雾、相邻升级房保持冰蓝）；
  - `SColdSteelWorldMap` 以单一波前时钟 `ComputeScoutWavefront()` 通过 `PaintRadialMaskedTexture`（`48×48` 细分网格 `FSlateDrawElement::MakeCustomVerts` 按每顶点与 `OriginXY` 的世界距离计算 Alpha 与白金蚀刻高亮）同步驱动剪影揭幕、内腔金雾、轮廓光晕、矿道分段光流、Marching-Squares 曲线蚀刻、逐房发现光爆以及按距离升序防跳动的房间标签/地标淡入；主波前结束后自动回落单次 `MakeBox`。
- **跨局唯一性防漏播（`PlayedScoutPulseLayout`）**：
  - `FColdSteelDungeonMap::ResetExploration()` 会重置 `ActiveScoutPulse.Serial = 0`，但持久化在 `FColdSteelWorldMapSession` 上的 `PlayedScoutPulseSerial` 跨局留存；必须同时记录 `PlayedScoutPulseLayout` 并按 `(LayoutSerial, Pulse.Serial)` 组合判重，防止第二局首个探索事件因 `1 == 1` 静默跳过动画。
- **无头 Slate GPU GIF 验证**：可复用 `UDungeonEventSystemTools::CaptureMineScoutPulseGifFrames`（`FWidgetRenderer` 离屏抓取 96 帧 `20 FPS` 序列）快速检验波纹节奏、标签防重叠与顶部横幅安全区。
