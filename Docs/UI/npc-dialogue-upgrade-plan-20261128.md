# NPC 对话框 UI/UX 升级与全 NPC 格式统一方案

> **阶段**：Phase 1 + Phase 2 已实施并编译通过（`FPSGAMEEditor Win64 Development`，`runtime_tested=false`，未启动 UE / 未实机测试，交由用户验收；Phase 3 头像与语音延后）
>
> **日期**：2026-11-28
> **对照规范**：[面板与栏目工作流](../../UI-WORKFLOW.md) · [冷钢 UI 正式规则](ui-cold-steel-design-system.md) · [UE UI 技能](../../skills/ue5-ui-umg-slate/SKILL.md) · [村民对话参考](../../skills/ue5-ui-umg-slate/references/resident-dialogue-and-shop-previews.md) · [全界面交互音效](../../skills/ue5-ui-umg-slate/references/ui-audio-feedback.md) · [金色脉冲滚动条](../../skills/ue5-ui-umg-slate/references/gold-pulse-scrollbar-and-live-panels.md) · [性能开发约束](../../skills/ue5-performance-packaging/references/fpsgame-performance-development.md) · [存储规则 §4.1](../../WORKFLOW.md#41-存储分配与文件操作边界) · [制作目录与功能索引](../Production/README.md)

---

## 1. 目标与交付阶段

- **名称与入口**：村庄全 NPC 对话系统（`UColdSteelNpcDialogue` / `SColdSteelNpcSpeech` / `UColdSteelDialogueViewport` / `UChapelDialogueComponent` / `ColdSteelWorldInteraction` / `VillageResidentStatus`）。
- **解决的操作需求**：
  1. 升级对话框 UI 视觉与交互体验，对齐冷钢 UI 正式规则（v2.19+）及近期 `SSiegeWorkshopMarket` / `SWarehouseUpgradeMarket` / `SSmartTurretDrawer` 的精细度。
  2. 统一全项目 **11 位可交互 NPC** 的对话入口、姓名口径、主选项结构、话题层级、E 交互提示与顶部友好状态栏格式（补齐当前跳过对话系统的枪匠，收敛修女与村民两套硬编码实现）。
  3. 同步解决 `ColdSteelNpcDialogue.cpp` 达 **978 行**（超过 `AGENTS.md` 800 行拆分红线）的架构膨胀与可扩展性问题，并为 `ue5-audio-workflow` NPC 语音与可选立绘预留接口。
- **当前交付阶段**：规划方案（`Docs/UI/npc-dialogue-upgrade-plan-20261128.md`）。用户确认拍板后分批实施并后台编译 `FPSGAMEEditor`。
- **现有基线源码**：
  - `Source/FPSGAME/UI/ColdSteelNpcDialogue.h` / `.cpp`（978 行）
  - `Source/FPSGAME/UI/ColdSteelNpcDialogueArtisans.h`（169 行）
  - `Source/FPSGAME/UI/ColdSteelNpcDialogueSpeech.h` / `.cpp`（146 行）
  - `Source/FPSGAME/UI/ColdSteelDialogueViewport.h` / `.cpp`（134 行）
  - `Source/FPSGAME/UI/ColdSteelVillageTree.cpp`（317 行）
  - `Source/FPSGAME/NPC/ChapelDialogueComponent.h` / `.cpp`（693 行）+ `ChapelDialogueSmithTraining.cpp`（260 行）+ `ChapelDialogueFirstAid.cpp`
  - `Source/FPSGAME/NPC/ResidentConversation.h` / `.cpp`、`VillageResidentStatus.cpp`
  - `Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp`、`FPSGAMEPlayerController.cpp`、`WorldGeneration/VillageGunshopServices.h/.cpp`

---

## 2. 现状全量审计（11 位可交互 NPC + 2 组作业工人）

### 2.1 全项目 NPC 对话与格式对照表

| # | NPC 实体 | 对话框姓名 | E 交互浮窗格式 | 顶部状态栏 | 按 E 入口 | 主选项与快捷键位置 | 副标题 / 闲聊 / 追问 | 现存不统一问题 |
|---|---|---|---|---|---|---|---|---|
| 1 | `AChapelNun` | `教堂修女` | 单行 `修女 · 交谈`（无 Title） | `修女` · `可交谈` | `Open(Nun)` | 1 建设村庄 / 2 学习魔法 / [3 伐木场] / [4 采石场]（**数字键在右**） | `留下的人` / **无闲聊** / 无追问 | 姓名三处打架；无闲聊；每次重开强播 3 段并隐藏按钮；按钮宽写死 `194/236`；快捷键在右与其余 9 人相反 |
| 2 | `AVillageBlacksmithResident` | `铁匠` | 单行 `铁匠 · 交谈`（无 Title） | `铁匠` · `工作中/戒备/等待急救` | `OpenArtisan` | 1 闲聊 / 2 交易 / 3 **修炼技能**（数字键在左） | `铁匠铺` / 4 话题 / 0 追问 | 仅铁匠叫「修炼技能」，木匠叫「学习技能」；无追问；买完退出不回对话 |
| 3 | `AVillageCarpenterResident` | `木匠` | 单行 `木匠 · 交谈`（无 Title） | `木匠` · `工作中/戒备/等待急救` | `OpenArtisan` | 1 闲聊 / 2 交易 / 3 **学习技能**（数字键在左） | `木工工坊` / 4 话题 / 0 追问 | 第 3 项文案与铁匠口径不一致 |
| 4 | `AVillageMasterArtisan` | `工匠大师` | **双行** `Title=工匠大师` / `交谈` | `工匠大师` · `可交谈` | `OpenMerchant` | 1 闲聊 / 2 升级守备机械 | `机械工坊` / 4 话题 / 0 追问 | 从升级抽屉返回时硬贴 `18px` 静态字，绕过 `SColdSteelNpcSpeech`（20px）导致字号跳变 |
| 5 | `AVillageBaker` | `面包师` | 单行 `面包师 · 交谈`（无 Title） | `面包师` · `可交谈` | 柜台 `OpenMerchant` | 1 **对话** / 2 交易 | `村庄面包屋` / 4 话题 / 2 追问 | 第 1 项叫「对话」而非「闲聊」 |
| 6 | `AVillageTavernKeeper` | `酒馆老板娘` | 单行 `酒馆老板娘 · 交谈`（无 Title） | `酒馆老板娘` · `可交谈` | 柜台 `OpenMerchant` | 1 闲聊 / 2 **购买食品** | `村庄酒馆` / 4 话题 / 0 追问 | 交易文案与面包师/草药师不统一 |
| 7 | `AVillageHerbalist` | `草药师林芷` | 单行 `草药师林芷 · 交谈`（无 Title） | `草药师林芷` · `可交谈` | `OpenHerbalist` | 1 **对话** / 2 交易 / 3 **学习技能(灰禁)** | `村庄草药铺` / 4 话题 / 4 追问 | 全村唯一摆出灰掉的未开放按钮（Tooltip「药草教学暂未开放」）；第 1 项叫「对话」 |
| 8 | `AVillageMillKeeper` | `磨坊管理员` | 单行 `磨坊管理员 · 交谈`（无 Title） | `磨坊管理员` · `可交谈` | `OpenMerchant` | 1 闲聊（**仅 1 项**） | `风车磨坊` / 4 话题 / 2 追问 | 主界面只有 1 个「闲聊」按钮，点进去还要再选 1-4 话题，多一层无效点击 |
| 9 | `Stablemaster`（蓝图） | `马厩管理员` | **双行** `Title=马厩管理员` / `交谈 · 马市与马具` | `马厩管理员` · `可交谈` | `OpenMerchant` | 1 闲聊 / 2 浏览在售马匹 / 3 马具商店 | `东门马厩` / 4 话题 / 0 追问 | 借用 `FSpeaker::Lesson` 教学槽硬塞「马具商店」 |
| 10 | `AVillageWarehouseKeeper` | `仓库管理员` | **双行** `Title=仓库管理员` / `交谈 · 存取与升级` | `仓库管理员` · `值守仓库 · 交谈/存取与升级` | `OpenMerchant` | 1 **对话** / 2 打开仓库 / 3 仓库升级 | `村庄仓库` / 4 话题 / 0 追问 | 借用 `Lesson` 槽硬塞「仓库升级」；第 1 项叫「对话」；升级返回台词同工匠大师绕过打字机且字号跳变 |
| 11 | **`AVillageGunshopCounter`** | **❌ 未接入** | 单行 `枪匠 · 查看在售枪械` | `枪匠` · `营业中` | **按 E 直跳 `OpenGunshop`** | **无对话框** | **无** | 已有 3D 枪匠模型（`SK_Gunsmith_Head`）与 `FResidentConversationFacing` 转身注视，却彻底跳过对话系统 |
| 附 | `ALumberMillWorker` / `AQuarryWorker` | 户外作业工人 | 无 | 未登记 | 不可交互 | — | — | 纯生产/运货 AI，本轮保持非对话单位（不在 11 人对话名册内） |

### 2.2 现有对话框 UI / UX / 代码核心缺陷

1. **视觉过素、无居中留白**：`DialogueFrame()` 使用 `HAlign_Fill` 全宽贴底，在 1080p/2K/带鱼屏下被拉成极扁长条，左上姓名与右上「离开」相隔过远；缺少冷钢顶栏底带、淡金角线与主次按钮分层。
2. **字号换算 Bug 与不一致**：
   - `SColdSteelNpcSpeech.cpp:47` 写 `TextFont(15)` 漏乘 `0.75f`（实际 `20px`）；第 51 行 `TextFont(12, true)` 漏乘 `0.75f`（实际 `16px`）。
   - `ColdSteelNpcDialogue.cpp:516/521` 回归台词写 `Label(..., 18)`（实际 `18px`），同一对白区两种字号跳变。
3. **正文无滚动容器、无句数与翻页提示**：
   - `SColdSteelNpcSpeech` 未接入 `SScrollBox`（与旧规划“正文独立滚动”不符），超长句+教学插图（如 `ForgeAimExample`）+反馈文本在矮窗下存在挤压风险。
   - 一次仅显示 1 句，**既无 `2/4` 句数进度，也无「点击/空格继续」提示**，且读完后 `1.15–7.0s` 自动跳句，跳过后无法回看上一句。
4. **话题布局错位**：主页面选项在底栏 `Footer(Actions)`，进入 `MerchantTopicsPage` 后 4 个话题按钮却跳到正文区中间（第 554 行），底栏只剩孤零零一个「返回交谈」，视线来回跳跃。
5. **键鼠交互与音效不一致**：
   - 显现期间透明遮罩拦鼠标点击，但 `NativeOnPreviewKeyDown` 的数字键 `1–4` 未判 `IsRevealing()`，键盘可直接切页而鼠标不行。
   - 键盘 `Space/Enter` 推进对话时未播 `ColdSteelUIAudio::ECue::Slot`（仅鼠标点击播了音）。
   - 按钮悬停态不显示左侧金条（仅焦点态显示），键鼠反馈不一致；缺少 `EaseSmooth` 入场/退场过渡。
6. **嵌套双层 `SDPIScaler`**：`ColdSteelDialogueViewport::Show()` 外层已包 `SDPIScaler`，`UColdSteelNpcDialogue::DialogueFrame()` 内部又套一层 `SDPIScaler`。
7. **源码超 800 行且高度硬编码**：`ColdSteelNpcDialogue.cpp` 达 **978 行**，`UChapelDialogueComponent` 存在 10 个 `IsXxx()` 分支，每加一个 NPC 需改 7–8 处代码。

---

## 3. 信息结构与布局升级（严格对齐冷钢 UI v2.19+）

### 3.1 面板 → 区块 → 控件层级

| 栏目 | 内容与优先级 | 宽屏位置（≥1280px） | 紧凑/矮窗位置（<960px 或高<600px） | 固定或滚动 | 显示条件 |
|---|---|---|---|---|---|
| **底部轻渐隐衬底** | 底部 36% 高度透明→46% 黑渐变，提升 3D 场景与文字对比度（HitTestInvisible） | 贴底全宽 | 贴底全宽 | 固定 | 对话页显示；全屏建设树/右侧升级抽屉时隐藏 |
| **浮动对话主卡** | 单层 `SBackgroundBlur`（强度 9 / 半径 21 / 圆角 10px）+ `GlassTint` + `1px Border` + 顶缘微金高光 + 四角淡金短角线 | 底部居中，宽 `Clamp(W*0.70, 760, 1080)`，底距 `24px` | 底部居中，宽 `W - 24px`，底距 `12px` | 弹性高度 `Clamp(H*0.30..0.38, 250, 390)` | 对话主/子页常驻 |
| **顶栏 Header（固定 ~44px）** | 左：`3×18px HUDGold` 竖标 + 角色名（`20px Bold HUDGoldLight`）+ 场所身份胶囊（`12px`）+ 面包屑（`› 闲聊 › 关于村子`）；右：句数进度胶囊 `2 / 4` + 「自动翻页」轻开关（多句时显示）+ `离开 [Esc]`（高 `28px`） | 主卡顶部全宽，`HeaderTint` 底带 + 底 `1px Border` | 隐藏次要面包屑超长部分（省略号），保留姓名、胶囊、句数与离开 | 固定 | 常驻 |
| **状态/任务条（可选）** | 修炼步骤进度、伐木场/采石场阶段与怪数、圣光 Lv15 条件提示 | 顶栏下方独立紧凑横条（`StripGoldBrush` / `StripNormalBrush`） | 同上，自动换行 | 固定 | 仅任务/修炼/授课子页显示 |
| **对白正文区 Body** | 段落小标题（`14px SemiBold HUDGoldLight`）+ 说话正文（`16px Regular TextPrimary`，行高 `1.55`）+ 可选插图（如打铁蓝圈示意）+ 底部内联操作反馈条 + 右下角推进提示（`左键 / 空格继续 ▾` / `上一句`） | 主卡中部 `FillHeight(1)` | 主卡中部 `FillHeight(1)` | **`ApplyGoldScroll` 独立纵向滚动** | 常驻 |
| **操作栏 Footer（固定）** | `1px Border` 分隔 + 横排选项（`SWrapBox`，统一左侧键帽 `1/2/3/4`，高 `36px`，间隔 `8px`，严禁单字竖排）+ 右侧对齐返回按钮（子页显示 `返回 [Esc]`） | 主卡底部固定 | 整枚按钮自动折行，绝不裁切或挤压正文 | 固定 | 常驻（主菜单/话题/追问/任务均统一落在此区） |
| **内嵌子面板（保留既有合同）** | 修女「村庄建设树」（全屏 `ColdSteelTreePanel`）、工匠大师「守备设施升级」（右侧 `SSiegeWorkshopMarket`）、仓库管理员「仓库扩建与升级」（右侧 `SWarehouseUpgradeMarket`） | 保持既有布局与动画 | 保持既有紧凑断点 | 各自独立滚动 | 对应子页激活时切换 |

- **双层 `SDPIScaler` 治理**：外层 `ColdSteelDialogueViewport` 已完成统一 DPI 基准换算，对话主卡移除重复除 `PixelScale` 的二次缩放，仅在超小视口（`<640×420`）做保护性紧凑缩放。
- **开合动效**：对话主卡入场/退场复用 `ColdSteelUI::EaseSmooth`（约 `0.18s`，自下轻浮 `16px` + 透明度 0→1）；隐藏态必须 `Collapsed`，杜绝 `RenderOpacity=0` 残留 1px 描边（遵守设计系统 §2 淡出陷阱条款）。

---

## 4. 主题、字号与资源规范

| 元素 | 复用主题 / 组件 | 字体角色与字号档（严格 `px * 0.75f`） | 资源来源 |
|---|---|---|---|
| 主卡玻璃外壳 | `ColdSteelUI::GlassTint` / `GlassFallback` / `GlassBlurStrength(9)` / `GlassBlurRadius(21)` / `PanelRadius(10)` + 淡金短角线 | — | `ColdSteelUIStyle` + 新增 `ColdSteelNpcDialogueTheme`（**不改 `ColdSteelUIStyle.h` 避免全量重编译**） |
| 角色名 / 场所胶囊 / 面包屑 | `HUDGoldLight` / `PillDarkBrush` / `TextTertiary` | 角色名 `20px Bold`；胶囊与面包屑 `12px Regular` | 工程内 `Noto Sans SC` |
| 说话正文 / 段落小标题 | `TextPrimary` / `HUDGoldLight` | 正文 **`16px Regular`**（行高 `1.55`，修正原 20px/18px 混用）；小标题 `14px SemiBold` | 工程内 `Noto Sans SC` |
| 状态/反馈横条 | `StripGoldBrush`（成功/进行中）/ `StripErrBrush`（失败/不足）/ `StripNormalBrush`（说明） | `14px SemiBold` / `12px Regular` | 工程内 `Noto Sans SC` |
| **3 级动作按钮** | ① **核心业务 / 待推进任务**：暗金高亮（复用 `ColdSteelMarketCard::PurchaseStyle` 语义 + 左金标 `✦`）<br>② **常规选项 / 闲聊话题**：冷钢深灰卡片，悬停与焦点**同步**亮起 `2px` 左侧金条与细金边<br>③ **返回 / 离开**：`SecondaryActionStyle`，统一居右 | 按钮文字 `14px SemiBold`（严禁自动换行）；键帽 `12px Bold HUDGoldLight` | `ColdSteelUIStyle` + `ColdSteelMarketCardStyle` |
| 键帽（Keycap） | 左侧 `20×20px` 圆角石墨暗金小框（`1/2/3/4`），返回/离开右侧 `Esc` 键帽 | `12px NumberFont` | 工程内 `Noto Sans SC` |
| 滚动条 | `ColdSteelUI::ApplyGoldScroll`（厚度 `5.5px`，30Hz 可见性与溢出门控） | — | `ColdSteelScrollBar` |
| 交互音效 | `ColdSteelUIAudio`：按钮由全局拦截器自动播 `Button`，推进/回退对白统一在键鼠两条路径播 `Slot` | — | 复用现有 `/Game/Audio/GamedevUI20261002/S_Button_Click` |
| 语音与立绘扩展槽（预留） | `FNpcSpeakerProfile` 预留可选 `FSoftObjectPath PortraitAsset` 与每句可选 `FSoftObjectPath VoiceAsset` | — | 首期纯代码零新增资产；后续接入时语音走 `ue5-audio-workflow` 入 `/Game/Audio/NpcVoice/...` |

---

## 5. 全 NPC 对话格式统一方案（11 位 NPC 统一标准）

### 5.1 统一数据模型（取代原固定 4 话题 `FSpeaker` 与硬编码分支）

将全部 11 位 NPC（含教堂修女与新接入的枪匠）纳入同一套 `FNpcSpeakerProfile`：

```
FNpcSpeakerProfile
├─ SpeakerId        : ENpcSpeakerId (Nun / Blacksmith / Carpenter / MasterArtisan / Baker / TavernKeeper / Herbalist / MillKeeper / Stablemaster / WarehouseKeeper / Gunsmith)
├─ DisplayName      : 唯一权威名称（对话标题、E 交互浮窗、顶部状态栏三处同源）
├─ RoleTag          : 场所/身份短胶囊（如 教堂 · 守望者 / 铁匠铺 / 村庄枪店 / 村庄仓库）
├─ HintSummary      : E 交互浮窗副文案（如 交谈 · 武器交易与打铁）
├─ StatusActivity   : 顶部友好状态栏默认活动语（如 营业中 / 守望教堂 / 值守仓库）
├─ FirstGreeting[]  : 初见开场段落（如修女 3 段衰败独白，本局/本档听过一次后不再强迫重听）
├─ Greeting         : 常规问候语（重开对话立即显示，不阻塞操作选项）
├─ ResumeGreeting   : 从内嵌子面板（建设树/守备升级/仓库升级）返回时的承接语（统一走 SColdSteelNpcSpeech！）
├─ TopicPrompt      : 进入闲聊话题页的引导语
├─ bInlineTopics    : 纯闲聊无业务 NPC（磨坊管理员）直接把话题平铺在主操作栏，省去多余一层点击
├─ Actions[]        : 有类型声明的业务动作列表（Kind: VillageTree / HolyLight / LumberQuest / QuarryQuest / OpenShop / OpenTackShop / OpenWarehouse / ArtisanLesson / WorkshopDrawer / WarehouseDrawer / OpenTopics）
└─ Topics[]         : 可变长闲聊话题数组（Title / Reply / Optional FollowUp / FollowUpReply / Optional VoiceAsset）
```

### 5.2 全部 11 位 NPC 统一格式清单（推荐方案：高频业务在前，闲聊殿后）

> 下表为推荐的「核心业务前置、闲聊统一命名」标准；若用户希望保留「1 闲聊在前」，只需调换 `Actions` 排序即可，其余统一标准完全不变。

| # | NPC 统一姓名 | 身份胶囊 (`RoleTag`) | E 交互浮窗（统一双行） | 主对话操作栏（左键帽 `1..N`，主业务金标） | 闲聊与追问标准 |
|---|---|---|---|---|---|
| 1 | **教堂修女** | `村庄教堂` | Title: `教堂修女`<br>Text: `交谈 · 村庄建设与圣光` | `1` ✦ 村庄建设 · `2` 学习圣光 · (`3` ✦ 重建伐木场) · (`4` ✦ 重建采石场) · `末位` 闲聊 | **新增 3–4 条修女闲聊**（教堂往事、村民近况、丘陵夜色等）；初见 3 段听过一次后记录，重开直接简短问候+展开选项 |
| 2 | **铁匠** | `铁匠铺` | Title: `铁匠`<br>Text: `交谈 · 武器交易与打铁` | `1` ✦ 交易武器 · `2` ✦ 打铁修炼（带当前阶段/可领料角标） · `3` 闲聊 | 保留 4 条原故事，后续可渐进补追问 |
| 3 | **木匠** | `木工工坊` | Title: `木匠`<br>Text: `交谈 · 武器交易与木工` | `1` ✦ 交易武器 · `2` ✦ 木工修炼（与铁匠命名对齐！） · `3` 闲聊 | 保留 4 条原故事 |
| 4 | **枪匠** *(新接入)* | `村庄枪店` | Title: `枪匠`<br>Text: `交谈 · 枪械交易` | `1` ✦ 购买枪械 · `2` 闲聊 | **补齐开场白 + 4 条枪店闲聊**（枪店开业、保养试枪、村防与弹药、与铁匠协作；含 2 条追问）；按 E 走统一对话，点 1 打开原 `OpenGunshop` |
| 5 | **工匠大师** | `机械工坊` | Title: `工匠大师`<br>Text: `交谈 · 守备设施升级` | `1` ✦ 守备升级 · `2` 闲聊 | 保留 4 条原话题；升级抽屉返回台词统一走 `SColdSteelNpcSpeech` |
| 6 | **仓库管理员** | `村庄仓库` | Title: `仓库管理员`<br>Text: `交谈 · 仓储与升级` | `1` ✦ 打开仓库 · `2` ✦ 仓库升级 · `3` 闲聊 | 保留 4 条原话题；文案由「对话」统一为「闲聊」；升级抽屉返回台词统一走 `SColdSteelNpcSpeech` |
| 7 | **马厩管理员** | `东门马厩` | Title: `马厩管理员`<br>Text: `交谈 · 马市与马具` | `1` ✦ 浏览马匹 · `2` ✦ 购买马具 · `3` 闲聊 | 保留 4 条原话题；马具商店不再借用 `Lesson` 字段 |
| 8 | **面包师** | `村庄面包屋` | Title: `面包师`<br>Text: `交谈 · 购买面包` | `1` ✦ 购买面包 · `2` 闲聊 | 保留 4 条原话题与 2 条追问；文案由「对话」统一为「闲聊」 |
| 9 | **酒馆老板娘** | `村庄酒馆` | Title: `酒馆老板娘`<br>Text: `交谈 · 购买餐食` | `1` ✦ 购买餐食 · `2` 闲聊 | 保留 4 条原话题 |
| 10 | **草药师林芷** | `村庄草药铺` | Title: `草药师林芷`<br>Text: `交谈 · 购买药水` | `1` ✦ 购买药水 · `2` 闲聊（*建议隐藏未开放灰按钮「学习技能」，待药草教学实装再开放；可拍板*） | 保留 4 条原话题与 4 条追问；文案由「对话」统一为「闲聊」 |
| 11 | **磨坊管理员** | `风车磨坊` | Title: `磨坊管理员`<br>Text: `交谈` | **直接平铺 4 条闲聊话题** `1..4`（`bInlineTopics=true`，免除单按钮二次点击） | 保留 4 条原话题与 2 条追问 |

---

## 6. 状态、阅读体验与输入合同

| 状态 / 触发 | 表现与反馈 | 选择、焦点、滚动与音效 |
|---|---|---|
| **逐字显现中** | 以 `0.032s/字`（约 31 字/秒，略快于现行 `0.040s` 更利落）逐字显现；右下角提示 `点击 / 空格快速显示` | 鼠标点击对白区或按 `Space/Enter` 立刻补全本句并播 `Slot` 音；**直接点击底部选项按钮或按数字键 `1–5` 立即生效**（不再被全屏透明罩锁死，仅初见必读段可选等待或点一次跳过） |
| **多句对白停顿** | 顶栏显示 `2 / 4`，对白区底部显示呼吸提示 `左键 / 空格继续 ▾` 与轻按钮 `上一句`（第 2 句起可用） | **默认手动推进**（防止长故事 1.15s 自动跳走漏看）；顶栏提供可选 `自动翻页` 轻开关（会话记忆），开启后按字数宽裕停留再自动翻句 |
| **对白结束** | 指示器消失，底部操作栏主选项自动获得默认焦点（或保持用户选中焦点） | 会话内已读过的闲聊话题加轻量 `✓` 暗金小标记 |
| **子页导航与返回** | 顶栏面包屑实时更新（如 `铁匠铺 › 闲聊 › 关于铁匠铺`）；所有选项固定在底栏，返回按钮固定居右 | `Esc` / 手柄 B 逐级返回父页，主页面按 `Esc` 关闭对话；退场平滑过渡且 `FlushPressedKeys` 防关闭穿透为开火/挥刀 |
| **任务/修炼可执行态** | 修女伐木场/采石场处于 `TalkToNun`/`ReportToNun`、铁匠/木匠处于 `CanCollectTrainingSupplies()` 时，对应主选项自动切为**暗金高亮 + ✦ 标记**并成为 `DefaultChoice` | 服务端请求中（`IsPending()`）按钮禁用并显示 `正在确认…`，反馈条显示结果；切页或结果刷新不重建无关控件 |
| **距离/死亡/加载中断** | 保留 `UChapelDialogueComponent::Watch()` 0.25s 检查：离太远、玩家死亡、过图加载或 NPC 倒地/迎敌立即安全收起并释放输入锁与本地转向 | `NativeDestruct` / `ReleaseSlateResources` 严格停止 `ActiveTimer`、解绑 `OnChanged` 委托并释放 `DialogueViewport` |
| **联机与测试兼容** | 保持服务端权威校验（`ServerOpen` / `ServerOpenMerchant` / `ServerAction` / 交易与升级 RPC 不改网络协议）；每个本地玩家独立 UI 与局部转向 | `FSiegeDrawerReview`、`HerbalistConversationProbe`、`VillageDeliveryReview`、`VillageConstructionReview` 接口兼容同步维护 |

---

## 7. 文件范围、代码拆分方案与 D/F 双盘落盘边界

### 7.1 `ColdSteelNpcDialogue.cpp`（978 行）超 800 行拆分计划（遵守 `AGENTS.md`）

| 目标文件（均位于 D 盘 `D:/FPS3D/FPSGAME/Source/FPSGAME/`） | 预估行数 | 职责边界 |
|---|---|---|
| `UI/ColdSteelNpcDialogueTypes.h`（新增） | ~90 | `ENpcSpeakerId`、`ENpcActionKind`、`FNpcDialogueAction`、`FNpcDialogueTopic`、`FNpcSpeakerProfile` |
| `UI/ColdSteelNpcDialogueCatalog.h/.cpp`（新增，取代 `ColdSteelNpcDialogueArtisans.h` 主数据） | ~360 | 全部 11 位 NPC（含修女、枪匠）的统一台词、话题、追问、E 提示与状态名单一真源（保留 `ColdSteelMerchantDialogue` 兼容别名供既有探针编译） |
| `UI/ColdSteelNpcDialogueTheme.h/.cpp`（新增） | ~220 | 对话框冷钢视觉画刷、淡金角线容器、3 级按钮、键帽、状态横条、胶囊组件（纯消费 `ColdSteelUIStyle`，**不动 `ColdSteelUIStyle.h`**） |
| `UI/ColdSteelNpcDialogueSpeech.h/.cpp`（升级） | ~240 | 修复字号 `×0.75f`、接入 `ApplyGoldScroll` 独立滚动、句数进度、手动/自动翻页、上一句回看、继续指示器与语音预留钩子 |
| `UI/ColdSteelNpcDialogue.h/.cpp`（瘦身重构） | ~380 | 对话壳层、浮动居中布局与 `EaseSmooth` 动画、通用页面路由、键鼠/焦点/音效统一处理 |
| `UI/ColdSteelNpcDialogueQuests.cpp`（新增） | ~280 | 修女圣光、铁匠/木匠修炼、伐木场与采石场任务专用内容页与状态刷新 |
| `UI/ColdSteelVillageTree.cpp`（微调） | ~317 | 保持建设树结构，仅对接新回归与状态刷新 |
| `UI/ColdSteelDialogueViewport.cpp`（微调） | ~134 | 清理与内部对话框的双层 `SDPIScaler` 冗余 |
| `NPC/ChapelDialogueComponent.h/.cpp`（接入枪匠 + 枚举收敛） | 增约 30 行 | 纳入 `AVillageGunshopCounter` 至 `IsVillageSpeaker` / `TradeWithMerchant`；提供 `ResolveSpeakerId()` 统一分发并保留旧 `IsXxx()` 转发 |
| `FPSGAMEPlayerController.cpp` / `UI/ColdSteelWorldInteraction.cpp` / `NPC/VillageResidentStatus.cpp`（局部同步） | 各 ~20 行 | 枪匠按 E 接入对话；全部 11 位 NPC 的 E 交互浮窗与状态栏统一从 Catalog 读标准名称与双行格式 |

### 7.2 D / F 双盘文件安置边界（严格遵守 `WORKFLOW.md §4.1`）

| 类别 | 盘符与路径 | 本次任务安排 |
|---|---|---|
| C++ 源码与工程配置 | **D 盘**：`D:/FPS3D/FPSGAME/Source/FPSGAME/{UI,NPC,WorldGeneration}/` | 全部对话系统代码拆分与升级在此进行 |
| 规划、规范与功能索引 | **D 盘**：`D:/FPS3D/FPSGAME/Docs/UI/npc-dialogue-upgrade-plan-20261128.md`、`Docs/UI/ui-cold-steel-design-system.md`、`Docs/Production/README.md`、`skills/ue5-ui-umg-slate/references/resident-dialogue-and-shop-previews.md` | 本阶段先落规划文档；实施完成后同步更新设计规范、功能索引与技能参考 |
| 正式游戏资产（若未来增立绘/语音） | **F 盘实盘（经 D 盘联接）**：`D:/FPS3D/FPSGAME/Content/` → `F:/FPSGAMEData/Content/`（代码仅写 `/Game/...` 或相对 `Content/ColdSteelUI/...`） | 第一期纯 Slate 代码升级，**零新增贴图/资产**；若拍板加立绘/语音，分别落 `/Game/UI/NpcDialogue/`、`/Game/Audio/NpcVoice/` |
| 大体量制作源 / 批次发布回执 / 审查截图 | **F 盘**：`F:/FPSGAMEData/ArtProduction/NpcDialogueUpgrade/<批次>/`、`F:/FPSGAMEData/ArtReviews/NpcDialogueUpgrade/<批次>/` | 仅在涉及资产烘焙、导入或用户明确要求审查截图时使用 |
| 一次性工作文件 | **D 盘**：`D:/FPS3D/FPSGAME/Work/NpcDialogueUpgrade20261128/` | 严禁散落到 `D:/FPS3D/` 或工程根 |
| 已退役文件 | **D 盘**：`D:/FPS3D/FPSGAME/trash/npc-dialogue-upgrade-20261128/` | 本轮保留 `ColdSteelNpcDialogueArtisans.h` 兼容垫片则零退役文件；若确认退役则按 §4 记录清单与 SHA-256 |

### 7.3 实施阶段与构建验收边界

- **Phase 1（核心重构与视觉升级）**：代码拆分 + 冷钢居中浮动对话卡 + 3 级按钮/键帽 + 字号修复 + `ApplyGoldScroll` + 手动/自动翻页与上一句回看 + 音效/动效补齐。
- **Phase 2（全 11 位 NPC 统一）**：枪匠接入对话 + 修女合流（补闲聊、初见记忆）+ 磨坊直铺话题 + 11 位 NPC 姓名/按钮文案/E 交互双行提示/顶部状态栏全员统一 + 探针适配。
- **Phase 3（可选视觉/音频扩展，按拍板决定）**：11 位 NPC 2D 头像烘焙或通过 `ue5-audio-workflow` 接入 NPC 中英文问候语音。
- **构建与验收**：实施完成后仅后台编译 `FPSGAMEEditor`（Win64 Development）；不构建独立 EXE、不启动 UE、不主动运行测试或截图，交由用户实机验收并如实注明未测试。

---

## 8. 已确认决策与实施回执（2026-11-28）

### 8.1 用户拍板定稿
1. **主选项排序（方案 A + 修女四项定稿）**：高频核心业务在前、闲聊殿后（如 `1 交易 / 2 修炼 / 3 闲聊`），全 11 位 NPC 完全同构。教堂修女主选项固定为四项：**`1 村庄建设 / 2 学习魔法 / 3 了解情报 / 4 闲聊`**；「重建采石场」与「重建伐木场」任务收敛进 **`3 了解情报`** 子菜单置顶（有待了解或待汇报阶段时主栏 `3 了解情报` 自动亮起金标高亮并优先获焦），并常驻「周边怪物与夜袭动向」「位面波动与走失者的风声」两条背景情报，使开局阶段进入也不为空。草药师未开放的灰禁「学习技能」已隐藏；磨坊管理员无业务，4 条话题直接平铺主栏（`bInlineTopics=true`）。
2. **翻页与回看（方案 A）**：默认手动点击/空格推进，正文下方支持 `← 上一句`（及 `BackSpace`）回看，顶栏提供会话持久的 `自动翻页 · 开/关` 切换。
3. **统一两段式开场（全 11 人）＋修女初次见面世界观引导**：
   - 所有 NPC 首次进入对话时，第 1 拍先呈现基于真实 3D 模型外观撰写的**外表观察**（`EColdSteelSpeechKind::Appearance`，带「观察」淡金竖标与暖象牙墨色框）→ 第 2 拍**简短问候** → 展开底部选项栏；从商店/仓库/建设树/升级抽屉返回时直接播 `ResumeGreeting` 并立即显示选项。
   - **教堂修女初次见面特化**（`FColdSteelProfile::bHeardNunWorldIntro == false`）：`外表观察 → 介绍世界观（3 段「这个位面」，交代中转位面/诸界旅者聚集与稳定节点/未知事件导致位面波动、连接失稳、新怪物涌入、村庄损毁与人员失踪）→ 简短问候 → 展开选项栏`；完成后自动写入玩家档案持久化（中途按 Esc 或打断不提前置位），后续对话回归标准两段式开场，同源世界观正文与追问常驻修女 `闲聊 → 这个位面`（F6「重置村庄升级」同步清零以便复测）。详见 [世界观设定：中转位面与丘陵村庄](../Gameplay/world-lore-transit-plane-20261128.md)。
4. **枪匠接入**：`AVillageGunshopCounter` 已完整纳入统一对话系统（按 E 进标准对话框：`外表观察 → 问候 → 1 购买枪械 / 2 闲聊`，并补齐 4 条枪店话题与 2 条追问）。
5. **关闭商店/仓库退回对话框**：从 NPC 对话进入商店（含铁匠/木匠/枪匠/面包师/酒馆/草药师/马厩马市/马厩马具）或仓库后，关闭商店/仓库（Esc / Tab / × / 屏外点击 / 收起仓库）直接瞬收抽屉并平滑退回对应 NPC 对话框；若在商店/仓库内主动切换至状态/图鉴/任务/坐骑/技能树等其他面板，则取消退回并正常释放对话与草药师巡逻锁。
6. **分期范围**：本轮完成 Phase 1 + Phase 2（纯 Slate 冷钢升级，零新增二进制资产）；头像与 NPC 语音留作 Phase 3（`FNpcSpeakerProfile` 与 `FColdSteelSpokenPassage` 已预留 `PortraitAsset` / `VoiceAsset` 扩展字段）。

### 8.2 实际变更文件与编译回执
- **新增 / 拆分模块（均位于 D 盘 `Source/FPSGAME/UI/`，全部 < 660 行）**：
  - `ColdSteelNpcDialogueTypes.h`（类型与扩展字段）
  - `ColdSteelNpcDialogueTheme.h/.cpp`（冷钢玻璃卡、底部渐隐衬底、四角淡金短角线、3 级动作按钮、键帽、顶栏胶囊；未改 `ColdSteelUIStyle.h`）
  - `ColdSteelNpcDialogueCatalog.h/.cpp`（全 11 位 NPC 单一真源：外观描述、问候、回归语、动作、话题/追问、E 提示与状态栏文案）
  - `ColdSteelNpcDialogueFrame.cpp`（浮动主卡壳层、顶栏/句数/自动翻页开关/阅读工具条/页脚与升级抽屉宿主）
  - `ColdSteelNpcDialogueQuests.cpp`（铁匠/木匠修炼、圣光传授、伐木场/采石场任务页）
- **核心重构与接入**：
  - `UI/ColdSteelNpcDialogue.h/.cpp`（978 行瘦身至 652 行）、`UI/ColdSteelNpcDialogueSpeech.h/.cpp`（修复 `16px/14px` 漏乘 `0.75f`、接入 `ApplyGoldScroll`、`Appearance` 样式、手动翻页与 `GoPrevious`）、`UI/ColdSteelNpcDialogueArtisans.h`（保留薄兼容转发）
  - `NPC/ChapelDialogueComponent.h/.cpp`（接入枪匠、`SpeakerId()`、外部商店/仓库挂起与 `ReturnFromExternalPanel` / `CancelExternalPanelReturn`）
  - `UI/ColdSteelHUDWidget.h/.cpp`、`UI/ColdSteelShopHUD.cpp`、`UI/ColdSteelWarehouseHUD.cpp`、`UI/ColdSteelPanelNavigation.cpp`、`UI/ColdSteelHUDConstruction.cpp`
  - `FPSGAMEPlayerController.cpp`、`UI/ColdSteelWorldInteraction.cpp`、`NPC/VillageResidentStatus.cpp`
  - 探针适配：`Development/SiegeDrawerReview.cpp`、`Development/HerbalistConversationProbe.cpp`、`Development/ArtisanVillageNetworkProbe.cpp`
- **构建回执**：全量改动（含 Phase 1+2、中转位面世界观与修女四项菜单/「了解情报」子菜单）均已编译并链接入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-11-28 13:57:08`，`0 error`）；`runtime_tested = false`（未启动 UE 编辑器、未执行 PIE 试玩，待用户实机验收）。

---

## 9. 极简 3 层格式重构、等宽选项卡与修女对话减噪回执（2026-11-28 21:16）

> **用户验收反馈**：原对话框提示注释过多、框中套框、修女任务页纵堆 6 层且底部选项卡宽窄不一；经 V2 视觉对比图确认后全量接入（覆盖全部 **13 位**可交互 NPC，含精灵大法师与精灵学徒）。

- **减噪与 3 层极简重组**：
  - 顶栏从 6 控件收敛为 3 轻元素（去 `RoleTag` 胶囊框、去 `自动翻页` 常驻按钮、去句数金框、子页单级面包屑且隐藏重复「离开」）。
  - 删除重复的 `IntroFooterHintHost` 底部继续提示、去掉「观察」套娃圆角框与 `| 观察` 标签（改 `2px` 左细金线 + 暖象牙色文字）、合并 `StatusHeaderStrip` + `FeedbackFrame` 为正文下唯一单行无框轻注（无信息时折叠 `0px`）。
  - 增加同世界会话记忆（`HasSeenSpeakerInSession`）：每位 NPC 首次交谈播一遍外貌观察（修女初见仍保留 3 段世界观），同局回访直接进问候并立刻展开选项栏。
- **比例、按钮克制分层与全等宽选项卡**：
  - 宽屏卡片宽度收敛至 `Clamp(W*0.54, 680, 860)`，高度更紧凑。
  - **克制金标**：常规业务项与闲聊统一采用冷钢深灰卡（悬停/焦点亮 `2px` 左金条与金边），仅待办/可汇报任务（`QuestHighlight`）使用暗金高光 + `✦`。
  - **全部底部选项卡统一等宽等高（`38px`）**：主页 3–4 项满宽均分、1–2 项 `178px` 等宽；修女「了解情报」与全员「闲聊话题」改 `SUniformGridPanel` 固定 **2 列等宽网格**；任务/圣光/修炼页单动作与返回左右 `178px` 对称等宽。
- **修女专项净化与建设树联动**：
  - 「学习魔法 · 圣光」由 3 拍强制翻页精简为 **1 拍直达**，满 Lv15 取消冗余注释；采石场/伐木场/营救魔法师剥离正文内 `(M 键)` / 菜单系统注释与 `阶段 X/5` 前缀，并缩短服务端回执至单行短句。
  - 「了解情报」按钮改为「左短标题 + 右极简状态（`待接取` / `可解救` / `可汇报` / `3/7`）」，待办置顶、已完成任务自动沉底降暗（`ENpcActionTone::Completed` + `✓ 已恢复/已完成`）。
  - 同步精简 `ColdSteelVillageTree.cpp` 右侧详情重复注释（保留并发合入的「外围据点升级」全部逻辑与探针按钮文案）。
- **代码健康与构建回执**：
  - 将原 `790` 行的 `ColdSteelNpcDialogue.cpp` 拆出 `ColdSteelNpcDialogueActions.cpp`（`309` 行），主文件降至 `568` 行，全部 12 个对话与建设树源码均 `< 590` 行。
  - 视觉对比归档：`F:/FPSGAMEData/ArtReviews/NpcDialogueSimplify20261128/npc-dialogue-simplify-preview-v2.png`
  - 构建目标：`FPSGAMEEditor Win64 Development`（`0 error`，日志 `Saved/BuildEditor/npc-dialogue-simplify-20261128.log`），全部 9 个改动 `.obj` 已编入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`60,378,112 bytes`，更新于 `2026-11-28 21:16:24`）；`runtime_tested = false`（未启动 UE / 未实机 PIE 试玩）。
