# 城镇能源系统面板 · V4 冷钢一体总控台升级方案

> 依据：[冷钢 UI 正式规则](ui-cold-steel-design-system.md) · [面板与栏目工作流](../../UI-WORKFLOW.md) · [现行能源接入方案](town-energy-plan-20261212.md) · [规划模板](panel-column-plan-template.md)

## 目标与交付阶段

- **名称、入口、解决的操作需求**：城镇能源中枢总控台（`STownEnergyRoster` V4 + `ColdSteelNpcDialogueEnergy` 首页同步）。从城镇金色悬浮魔晶按 `E` 进入，统一承载「魔晶状态与成长（查看/升级/修复）」「商铺固定用能明细」「城防逐台调配」「实景俯视查看」四大操作闭环，消除频繁退出/重进对话、不对称防区大面积空列黑洞与冷钢视觉断层。
- **范围与用户已确定的内容**：沿用已确认的 V3.1 规则——营业场所灰色锁定优先供电、城防按稳定实例 ID 逐台分配、卡片直接标世界 X/Y 整米坐标（无手动改名/备注）、支持坐标/名称/编号搜索、停用城门二次确认、实景俯视查看（复用本地镜头不进施工模式）、停电禁止分配并可修复恢复。
- **阶段**：**方案审计 + 可操作高保真预览（待用户确认后接入 UE5 Slate）**。本次不改写游戏 UI 源码，不改变存档字段、能量数值公式或联机协议。
- **对照的现有面板、实际源码与规范版本**：
  - 现行源码：`Source/FPSGAME/UI/ColdSteelNpcDialogueEnergy.cpp`、`STownEnergyRoster.h/.cpp`、`STownEnergyRosterCamera.cpp`；
  - 同级标杆面板：`SSiegeWorkshopMarket.cpp`（守备工坊）、`SOutpostUpgradePanel.cpp`（外围据点）、`ColdSteelMarketCardStyle.h`（冷钢锻金主按钮与选卡态）、`ColdSteelNpcDialogueTheme.cpp`（`MakeCardChrome` 单层模糊 + 顶缘微金线 + 四角短线）、`ColdSteelScrollBar.h`（`ApplyGoldScroll` 金色脉冲滚动条）。

---

## 现行面板审计结论（痛点与根因）

| 编号 | 维度 | 现行问题（对照实机截图与源码） | 升级策略 |
|---|---|---|---|
| A1 | 交互流转 | 魔晶首页与名册页割裂：名册内看不到魔晶生命值，发现缺电或停电想升级/修复时被迫 Esc 退回首页再操作 3~4 步 | 总控台顶带内嵌魔晶核心卡（含生命/能源双微雕条 + 原地「升级 / 修复」冷钢弹窗），结算后留在本页即时刷新余量 |
| A2 | 空间布局 | `ListRows()` 将 4 防区硬塞进 3 条竖列：当玩家集中建设单面城墙（如西 1 台 / 东 11 台）时，第 3 列整列空白、第 1 列下方 80% 黑洞、第 2 列窄长猛滚 | 改为**防区横幅分组 + 组内自适应 2~3 列流式网格**，1 台占 1 行即收口，11 台满铺 3 列×4 行，彻底消灭空列黑洞 |
| A3 | 信息发现 | 顶栏「商铺固定用能 64 点」无按钮边框/图标/角标，玩家难以发现可点击查看 12 处商铺明细 | 改为显式冷钢可交互数据卡，配锁标 + `12 处明细 ›` 悬停微金反馈 |
| A4 | 冷钢统一 | 缺失单层 `SBackgroundBlur(9,21)`、顶缘 1px 淡金丝线、四角短角线与 `ApplyGoldScroll` 金色脉冲滚动条；对话首页仍用裸 `SProgressBar` | 全面接入 `MakeCardChrome` + `ApplyGoldScroll` + 微雕分段刻度条 |
| A5 | 字体与层级 | 坐标、点数、容量全混用 `Noto Sans SC`，未按规范对纯数字使用 `JetBrains Mono`；主按钮用刺眼纯白实心底（`Gray(226)`），与工坊/据点暗金锻钢主按钮割裂 | 严格遵循中文 `Noto Sans SC` 横排单行 + 纯数字/坐标 `JetBrains Mono`；主提交钮与选卡统一消费 `ColdSteelMarketCard` 暗金锻钢体系 |
| A6 | 调配效率 | 仅有状态筛选，缺防区/品类速筛；余量不足时右栏待供电卡全灰塞屏，缺「先释放哪台」直观引导 | 增设轻量单行防区/品类胶囊（0 项自动隐藏）；右栏账本置顶「本次调整」，「待供电」按可分配优先排序，缺电时提示高耗可释放项 |
| A7 | 实景俯视 | 右栏「俯视查看」缩在卡图右下角与背景融成暗灰块；俯视状态下调完开关仍须退回名册点应用 | 升级为带准星图标与暗金描边的显眼「◎ 实景俯视」角标（支持双击卡片直进）；俯视 HUD 顶栏常驻余量，底栏补直达「应用分配」与缺电提示 |

---

## 信息结构与布局

结构链路：`魔晶对话首页（同步微雕条）` → `城镇能源中枢总控台（主视图）` ↔ `原地弹窗（商铺明细 / 升级确认 / 修复确认 / 城门确认 / 放弃确认）` ↔ `实景俯视模式（本地镜头 HUD）`。

| 栏目 | 内容与优先级 | 宽屏位置（≥1320px） | 紧凑/窄窗（1280×720） | 固定或滚动 | 显示条件 |
|---|---|---|---|---|---|
| 顶栏 Header | 魔晶纹章、标题、运行状态胶囊、供电统计、模式徽章、`Esc 返回` | 顶部通栏 `52px` | 顶部通栏 `46px`（收紧间距） | 固定 | 常驻 |
| 中枢仪表带 Telemetry | 魔晶核心卡（立绘/等级/血条/能源分段条/升级·修复钮）、商铺固定卡（可点明细）、城防配额卡、可分配焦点槽 | 顶栏下方 `86px`（4 格横排） | 顶栏下方 `74px`（保持 4 格横排单行） | 固定 | 常驻 |
| 名册筛选与搜索栏 | 状态页签（全部/供电中/待供电/已停用/本次调整）+ 搜索框；次行防区+品类轻量胶囊 | 主体左栏顶部 `80px` | 主体左栏顶部 `72px`（单行不换行） | 固定 | 常驻 |
| 防区流式名册网格 | 按有设备的防区横幅分组，组内等宽 **3 列**设施卡（图/名/编/XY/状态/开关/单耗/直达俯视标） | 主体左栏弹性区 | 组内自动降为 **2 列**，保持卡片不挤字 | 独立纵向滚动（`ApplyGoldScroll`） | 常驻（空列表显示引导文案） |
| 右栏 · 当前设施检视卡 | 16:9 设施卡图 + 左上编号防区徽标 + 右下暗金「◎ 实景俯视」钮 + 名称/坐标/单耗 + 暗金主开关钮 | 主体右栏上部（宽 `348px`） | 宽 `316px`、卡图高度收至 `116px` | 固定 | 选中设施时显示 |
| 右栏 · 调度账本 | 「本次调整」置顶（含释放/分配点数标）+「待供电」优先队列；停电态切换为珊瑚红停电修复引导卡 | 主体右栏下部（填满余高） | 同宽，独立滚动 | 独立纵向滚动（`ApplyGoldScroll`） | 常驻 |
| 底栏 Footer | 单行操作反馈/草稿汇总 + `恢复自动` / `撤销一步` / `应用分配`（暗金主钮） | 底部通栏 `56px` | 底部通栏 `50px` | 固定 | 常驻 |
| 实景俯视 HUD | 顶部冷钢仪条（设施名/坐标/状态/余量/Esc）+ 画面微金双层瞄准框 + 底栏切台/开关/应用/提示 | 全视口透明叠层 | 全视口透明叠层 | 固定 | 进入俯视查看时（隐藏主面板） |

- **文字方向与防截断**：全控件遵守 2026-10-12 横排单行规则，按钮/页签/状态/数值/坐标禁止折行；仅弹窗确认说明允许自然换行。

---

## 主题与资源

| 元素 | 复用主题 / 组件 | 字体角色与字号档 | 资源来源及加载位置 |
|---|---|---|---|
| 主外壳 & 弹窗 | `ColdSteelUI::GlassTint` (`#1A1A1AF8`) + `SBackgroundBlur(9, 21)` + `MakeCardChrome` 顶金线/四角线 | `20px` 标题 | `ColdSteelUIStyle` / `ColdSteelNpcDialogueTheme` |
| 分区卡片 & 选卡态 | `StatusCard` (`#252525E8`)、`Content` (`#121212EB`)、`ColdSteelMarketCard::CardStyle(Selected)` | `16px` 卡片头、`14px` 名称/正文、`12px` 副标 | 共享 `ColdSteelMarketCardStyle.h` |
| 纯数字 / 坐标 / 容量 | `TextPrimary` / `HUDGoldLight` / `Success` / `Warning` / `Danger` | **`JetBrains Mono`** `20/16/14/12px` | `Content/UI/GunsmithWorkbench/Fonts/` 工程字体 |
| 动作按钮 | 主提交用 `ColdSteelMarketCard::PurchaseStyle()`（暗金锻钢）；辅助用 `SecondaryActionStyle()`；高 `36px` | `Noto Sans SC 14px SemiBold` | 共享样式 |
| 魔晶微缩图 & 城防卡图 | `TStrongObjectPtr` 进程级缓存（`OnEnginePreExit` 释放） | 不适用 | 复用 `SiegeWorkshop/*.jpg` + 魔晶资产渲染图（无需新增大包） |
| 滚动条 | `ColdSteelUI::ApplyGoldScroll` | 不适用 | 共享 `ColdSteelScrollBar.h` |

---

## 数据与动作（严格复用既有业务真源）

| 字段或操作 | 模型 / 业务入口 | 来源范围与过滤 | 单位 / 排序 / 公式 | 更新触发 | 确认、扣除与保存 |
|---|---|---|---|---|---|
| 魔晶等级 / 生命 / 容量 | `AChapelShrine` (`PowerTier`, `Durability`, `MaxDurability`) + `TownEnergy::Capacity/MaxLife` | 权威服务端复制 | 整点 / 整数生命 | `UChapelDialogueComponent::Watch()` + `OnRep` | 只读展示 |
| 商铺固定用能（12 处） | `AChapelShrine::Grid.Shops` + `TownEnergy::Units[0..11]` | 仅统计已修复/营业场所 | 整点，固定 8 点标尺 | `Grid.Revision` | 不可手动停用 |
| 城防名册 & 逐台分配 | `AChapelShrine::Grid.Rows` + `UChapelDialogueComponent::CommitEnergyGrid` | 已建成存活防御实例 | 防区分组 → 品类优先级 → 持久编号 | `Grid.Revision` | 服务端 `UVillageDefenseState::ApplyGrid` 校验并原子写盘；停城门二次确认 |
| 原地升级 / 修复魔晶 | `UChapelDialogueComponent::BuyEnergy` → `ServerBuyEnergy` → `ClientEnergyResult` | 背包 + 夹层 + 个人仓库魔晶锭；灵魂余额读 `WorkshopBalance()` | 沿用既有 `Ingots(L)` / `Price(L)` / `RepairCost(L, Life)` | `ClientEnergyResult` 即时回执 | 沿用 `UVillageDefenseState::BuyCore` 交易意图与回执事务 |
| 实景俯视查看 | `STownEnergyRosterCamera.cpp` (`BeginSurvey` / `FrameSurvey` / `EndSurvey`) | 按 `Row.Id` 查找本地已加载 `AVillageDefenseSection` | 包围盒自动取景 + 滚轮缩放 `-5..+2` | 切换 / 缩放 / 视口变化 | 纯本地相机，不写档、不改施工状态 |

---

## 状态与输入

| 状态 / 触发 | 显示、隐藏或禁用 | 原因文案 / 反馈 | 选择、焦点、滚动与确认行为 |
|---|---|---|---|
| 正常 / 缺电 | 状态胶囊翠绿/琥珀；待供电卡标注缺口点数 | 缺电按空格/点开关实时提示「还差 X 点，请先停用其他设施」 | 切换页签/防区/品类筛选保留当前草稿与滚动 |
| 魔晶损毁停电 | 全城防开关禁用、魔晶卡转暗琥珀红警、右栏账本切修复引导卡 | 「魔晶已损毁，全镇停电。修复后按停电前方案恢复供电」 | 允许原地点击「修复能源魔晶」并停留在面板 |
| 等待服务端回执 | 动作按钮与开关统一锁定防重提 | 底栏显示「正在应用分配… / 正在结算…」 | 收到回执 + 新 `Grid.Revision` 后自动解锁并同步 |
| 外部变动冲突 | 服务端 `Revision` 变更时撤回过期草稿 | 底栏警告「供能或设施已变化，未应用的调整已撤回」 | 保持原选中 `Id`（若仍存在），退出过期俯视 |
| 快捷键 | `Esc` 逐级关弹窗/退俯视/放弃草稿确认/返回；`Ctrl+Z` 撤销；`Ctrl+Enter` 应用；俯视下 `←/→` 切台、`Space` 开关、滚轮缩放 | 搜索框聚焦时放行打字不截胡快捷键 | 遵循全局关闭顺序与防穿透释放 |

---

## 文件范围与交付

- **本阶段产出（预览与规划，不改游戏源码）**：
  - 规划文档：`Docs/UI/town-energy-panel-v4-plan-20261213.md`（本文件）
  - 预览源码：`Tools/UI/TownEnergy/v4/`（`build_preview.py`、`v4.html`、`v4.css`、`v4.js`）
  - 高保真预览与可操作 HTML：`F:/FPSGAMEData/ArtReviews/TownEnergy/20261213-Panel-V4/`（含 6 张多状态 PNG 与 `TownEnergy_V4.html`）
- **后续获确认后游戏接入预计改动范围**：`ColdSteelNpcDialogueEnergy.cpp`、`STownEnergyRoster.h/.cpp`、`STownEnergyRosterCamera.cpp`（复用现有 `ColdSteelUIStyle`、`ColdSteelMarketCardStyle`、`ColdSteelScrollBar`、`ColdSteelNpcDialogueTheme`）；需编 `FPSGAMEEditor Win64 Development`。
