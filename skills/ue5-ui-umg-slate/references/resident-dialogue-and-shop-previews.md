# 村民对话、商店浮窗与目录图标

## 同一对话框接入不同角色

全部 11 位可交互村庄 NPC（含教堂修女与枪匠 `AVillageGunshopCounter`）由 `ColdSteelNpcDialogueCatalog.h/.cpp` 中的 `FNpcSpeakerProfile` 统一定义称呼、身份胶囊、E 交互双行提示、顶部状态栏活动语、外表观察（`Appearance`）、常规问候、回归承接语、核心业务前置的动作列表与可变长闲聊/追问列表（`ColdSteelNpcDialogueArtisans.h` 仅保留薄兼容转发）。对话框拆分为 `ColdSteelNpcDialogue.cpp`（状态机与输入）、`ColdSteelNpcDialogueFrame.cpp`（底部居中浮动冷钢玻璃卡与顶栏/阅读条）、`ColdSteelNpcDialogueTheme.cpp`（独立对话画刷与 3 级左键帽按钮，不修改 `ColdSteelUIStyle.h`）与 `ColdSteelNpcDialogueQuests.cpp`（修炼与任务子页）。

`SColdSteelNpcSpeech` 严格按 `px * 0.75f` 换算字号（正文 `16px Regular` 行高 `1.55`、小标题 `14px SemiBold`），内置 `ApplyGoldScroll` 独立滚动与 `EColdSteelSpeechKind::Appearance` 观察样式框；默认**手动点击/空格翻句**，支持 `GoPrevious()`（`← 上一句` / `BackSpace`）回看与会话级 `自动翻页` 开关。首次交谈先播外表观察再播问候，完成后展开底栏选项；通过 `UChapelDialogueComponent::TradeWithMerchant` / `OpenStableTackShop` 进入商店或仓库时挂起对话并向 `UColdSteelHUDWidget` 注册 `SetDialogueReturnHandler`，在 `SetInventoryOpen(false)` 重置输入模式之后瞬收抽屉并回调 `ReturnFromExternalPanel()` 回到原 NPC 对话（跳过外表描述直出 `ResumeGreeting`）；若玩家主动切换到状态/图鉴/技能树等其他页签，则由 `AbortDialogueReturn()` 取消退回并关闭会话（同步释放草药师巡逻锁）。离开页面时停止当前计时器并解除回调。

## 把货架实例交给背包浮窗

`UColdSteelShopGrid` 向现有 HUD 传入 `FColdSteelItemTooltipPreview`，内含本批真实商品和货架位置、操作提示。普通背包能由背包实例 ID 找物品，尚未买入的货架货品需显式传预览值，否则品质、实际属性或详情会错位。沿用同一浮窗的悬停、固定与键盘焦点。货架更新后依商品键重找当前行；原批次售出时关闭该来源的固定浮窗。背包与附加收纳区共用物品底色规则。

## 无渲染设备也能解析目录图

`UColdSteelWeaponIcons::Request` 先算配方键。命中缓存直接返回；`!FApp::CanEverRender()` 或 `GUsingNullRHI` 时也返回键，省掉实时拍摄排队。商店绘制时优先已就绪的实时图，目录候选依次为配件变体、`Icons/<Definition>.png`、物品的 `ue_icon`。例如魔晶双手剑使用 `Content/ColdSteelData/Icons/ue_frost_crystal_sword.png`，此目录由 `FPSGAME.Build.cs` 的 UFS 运行时依赖随包携带。NullRHI 可用于读回路径和状态；图标的屏幕观感需要有渲染设备的画面。

## 居民商店双向交易、类目收购白名单与服务端权威（2026-12-04）

- **菜单归属与纯购开关解耦（`UI/ColdSteelShopModel.*`）**：居民商贩菜单（`FColdSteelResidentMenu`）的货架定价、距离监控（`WatchSeller`/`SellerHasLeft`/`CanTrade`）与店名标题统一走 `HasResidentMenu()`，是否隐藏待售栏与禁用收购统一走 `IsPurchaseOnly()`（`Menu != nullptr && Menu->SellMode == nullptr`）。需要同时支持出售与收购的居民店（如酒馆 `TavernShopMenu`）只需配置 `SellMode`、`SaleSectionTitle`、`SaleEmptyHint`、`SaleInfoHint`、`SellRejectPrompt` 与 `AcceptsSaleItem`，其余纯购店零改动。
- **可信目录白名单与过期拦截**：收购类目限制（如酒馆仅收食物与饮品，严禁药水/合剂/灵药、生肉、祭品、装备与材料）必须基于 `Model->CreateItem(Definition)` 解析服务端可信目录字段（如 `category == "consumable"`、排除 `potion`/`elixir`/药水/药剂/合剂/灵药及 `useEffect` 含 `hp`/`mp`/`maxHpPercent`/`maxMpPercent`、要求食物/饮料/酒饮或正 `hunger`/`maxHungerPercent`/`hydration`/`alcohol`），绝不信任客户端实例 JSON；可腐败食物同步在 `CanSell` 拦截 `ColdSteelFood::IsExpired`。单件售价规则（目录 `price`、多口 `maxUses`、搜索物 `sell_souls`）与白名单判定一并缓存在会话级 `FSaleRule` 表内。
- **单机与联机统一服务端权威**：`ConfirmSale` 在居民商店下与联机共用 `UColdSteelShopModel::ExecuteNetworkTrade`（专用 `<vendor>.sell` 模式，如 `tavern.sell`），服务端校验商贩类型、同世界、`Profile->RuntimePawn() == R.Pawn`、`ResidentConversation::CanReach`、逐项目录过滤器、`CanSell`、防溢出重算 `Credit == R.Count` 及客机 `ServerSoulCredits` 记账。可售自制/烤制食物必须在 `Content/ColdSteelData/items.json` 配置目录 `price`，以保证 50% 回收价与多口剩余比例折算生效。
- **商店网格防卡顿与动态文案（`UI/ColdSteelShopWidget.*`、`ColdSteelShopGrid.cpp`）**：待售栏标题、空栏提示与操作提示由模型按当前商店动态提供；`CatalogBrushes` 保留上限 64 项的会话缓存（避免清空待售栏/翻页重复同步读盘解码 PNG），`SetItems` 对无变更列表直接短路跳过重排重绘。
- **混卖堆叠/单件商品与跨店提示隔离（2026-12-05，服装店 `TailorShopMenu` 审计沉淀）**：
  - 同一货架混卖可堆叠材料（如布料）与单件装备（`stack_max <= 1` 成衣/腰带）时，客户端 `Buy()` 与数量框须按 `SellsSingleItem(Item)` 与服务端 `ExecuteNetworkTrade` 对齐限购单件，防止客户端绕过单件校验或 UI 数量框可输入 `>1` 后被服务端拒单。
  - 每家双向居民店须在 `FColdSteelResidentMenu` 配置独立 `CannotSellPrompt`（不可复用酒馆硬编码「食物/饮品」拒绝提示，防跨店串话）。
  - 凡开放装备/腰带/服饰 50% 回收的商店，入库前须全表核查 `Content/ColdSteelData/items.json` 中同类所有条目的目录 `price > 0`（补齐免费或遗漏定价的腰带/饰品，避免 `price=0` 无法回收或与购买价倒挂刷灵魂）。

## 冷钢设施总控台与科技树面板内嵌分步教程（2026-12-13）

以城镇能源总控台 V4（`STownEnergyRoster*`）与村庄建设树 4 步指引（`ColdSteelVillageTreeTutorial.cpp`）为基准：
- **标准冷钢对话壳体与功能总控台一致性**：能源中枢等非人形交互体对话主页直接沿用 `ColdSteelNpcDialogueTheme` 标准 `Npc` 壳体（右上单关闭叉、`BuildFooterBar` 顶分隔线、主页不重复底栏退出键、子页统一 `› 子页名` 面包屑与右置 `返回 Esc`）；进入总控台后复用 `MakeCardChrome`（离线自动切 `Crimson` 边框）、`PurchaseStyle` 锻金主按钮与 `ApplyGoldScroll`，并在总控台内闭环完成升级/修复弹窗与实景俯视应用。
- **语义化状态卡片色阶复用**：资源余量卡使用专属冷钢绿底（仅离线/超额负值切赤红告警）；容量配额卡直接复用事件进度条色阶 `ColdSteelNpcDialogueTheme::SuccessRateTierColor(AvailPct)`（`0% 红 → 33% 黄 → 66% 蓝 → 100% 绿`），随可用能源占比动态渲染边框、顶条与数值色，杜绝手工硬编码第二套健康度色表。
- **建设树/技能树面板内嵌轻指引浮层**：在全屏树状面板根部用 `SOverlay` 叠加底部居中指引卡（复用 `TreeStyle.CardBrush / TabLine / Primary / Muted`），切步时自动调用 `Relayout + Tree->Reveal(TargetNode)` 把焦点平滑滚到目标卡片；输入层统一绑定 `Space / Enter` 下一步、`Esc` 跳过并向服务端同步已阅标志位（防重复弹出），且离开页面自动清零教程步序。
