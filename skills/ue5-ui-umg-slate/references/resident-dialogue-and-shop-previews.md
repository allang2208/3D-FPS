# 村民对话、商店浮窗与目录图标

## 同一对话框接入不同角色

全部 11 位可交互村庄 NPC（含教堂修女与枪匠 `AVillageGunshopCounter`）由 `ColdSteelNpcDialogueCatalog.h/.cpp` 中的 `FNpcSpeakerProfile` 统一定义称呼、身份胶囊、E 交互双行提示、顶部状态栏活动语、外表观察（`Appearance`）、常规问候、回归承接语、核心业务前置的动作列表与可变长闲聊/追问列表（`ColdSteelNpcDialogueArtisans.h` 仅保留薄兼容转发）。对话框拆分为 `ColdSteelNpcDialogue.cpp`（状态机与输入）、`ColdSteelNpcDialogueFrame.cpp`（底部居中浮动冷钢玻璃卡与顶栏/阅读条）、`ColdSteelNpcDialogueTheme.cpp`（独立对话画刷与 3 级左键帽按钮，不修改 `ColdSteelUIStyle.h`）与 `ColdSteelNpcDialogueQuests.cpp`（修炼与任务子页）。

`SColdSteelNpcSpeech` 严格按 `px * 0.75f` 换算字号（正文 `16px Regular` 行高 `1.55`、小标题 `14px SemiBold`），内置 `ApplyGoldScroll` 独立滚动与 `EColdSteelSpeechKind::Appearance` 观察样式框；默认**手动点击/空格翻句**，支持 `GoPrevious()`（`← 上一句` / `BackSpace`）回看与会话级 `自动翻页` 开关。首次交谈先播外表观察再播问候，完成后展开底栏选项；通过 `UChapelDialogueComponent::TradeWithMerchant` / `OpenStableTackShop` 进入商店或仓库时挂起对话并向 `UColdSteelHUDWidget` 注册 `SetDialogueReturnHandler`，在 `SetInventoryOpen(false)` 重置输入模式之后瞬收抽屉并回调 `ReturnFromExternalPanel()` 回到原 NPC 对话（跳过外表描述直出 `ResumeGreeting`）；若玩家主动切换到状态/图鉴/技能树等其他页签，则由 `AbortDialogueReturn()` 取消退回并关闭会话（同步释放草药师巡逻锁）。离开页面时停止当前计时器并解除回调。

## 把货架实例交给背包浮窗

`UColdSteelShopGrid` 向现有 HUD 传入 `FColdSteelItemTooltipPreview`，内含本批真实商品和货架位置、操作提示。普通背包能由背包实例 ID 找物品，尚未买入的货架货品需显式传预览值，否则品质、实际属性或详情会错位。沿用同一浮窗的悬停、固定与键盘焦点。货架更新后依商品键重找当前行；原批次售出时关闭该来源的固定浮窗。背包与附加收纳区共用物品底色规则。

## 无渲染设备也能解析目录图

`UColdSteelWeaponIcons::Request` 先算配方键。命中缓存直接返回；`!FApp::CanEverRender()` 或 `GUsingNullRHI` 时也返回键，省掉实时拍摄排队。商店绘制时优先已就绪的实时图，目录候选依次为配件变体、`Icons/<Definition>.png`、物品的 `ue_icon`。例如魔晶双手剑使用 `Content/ColdSteelData/Icons/ue_frost_crystal_sword.png`，此目录由 `FPSGAME.Build.cs` 的 UFS 运行时依赖随包携带。NullRHI 可用于读回路径和状态；图标的屏幕观感需要有渲染设备的画面。
