---
name: ue5-dungeon-random-event-workflow
description: FPSGAME 地牢随机事件（通用池 / 矿洞专属 / 树篱迷宫专属 / 未来新地牢专属及隐藏分支子事件）全链路开发标准工作流，涵盖池路由、场景建筑/交互道具、Nanite/LOD、光效音效、T1~T10 判定公式与奖励预算、对话/选项框 UI 与标准文案规格、联机/专服权威同步、无头验收及 Excel 事件表登记。
---

# FPSGAME 地牢随机事件全流程标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

---

## 0. 适用范围与标准启动方式

当用户下达**「按地牢随机事件标准工作流开发 XXX 事件」**或提出新地牢事件、隐藏房间/通道事件、事件文案与判定档位调整需求时，直接按本工作流 **8 阶段闭环** 执行；**无需用户重复说明 UI 布局、字号、文案结构、T1~T10 公式、联机同步或桌面 Excel 登记规范**。

---

## 阶段 1 · 事件定义、作用域池与空间接入

1. **确定作用域与归属池（`Source/FPSGAME/Dungeons/DungeonEventPoolRouter.{h,cpp}`）**：
   - **通用池** `GetUniversalPool()`：跨地牢可出现（如 `supplyPile`、`mysteriousChest`、`goddessStatue`、`demonStatue`、`eerieMirror`）。
   - **地牢专属池** `GetExclusivePool(EDungeonEventScope::{AbandonedMine, HedgeMaze, ...})`：仅在对应地牢抽选；新地牢须新增枚举值并在对应 Generator 的布局求解器调用 `PlanRoomEvents(Scope, RoomCount, RunSeed)`。
   - **非池内链式子事件**（如 `treasureVaultChest`、`pseudoOmniscienceBook`、`mimicCallerRemains`）：不在随机池直接抽取，仅由父事件/隐藏房间定点生成，但仍须在 `GetEventEditorLabel()` 登记并分配**独立随机盐（严禁落入默认盐与其他事件撞车）**。
2. **命名与风险色系（金 / 红）**：
   - `EventId` 严格小驼峰英文（如 `hiddenPassage`、`pseudoOmniscienceBook`）。
   - **金色事件**（常规/探索/补给/低中风险）：`IsHighRiskCrimsonEvent() == false`，UI 边框与场景信标用冷钢暖金（`EDialogueAccent::Gold`）。
   - **红色事件**（高危/高额代价/隐藏核心/强制封门遭遇）：`IsHighRiskCrimsonEvent() == true`，UI 边框、角标与场景信标统一暗红（`EDialogueAccent::Crimson`，`#D64E56`）。
3. **空间与生成器衔接**：
   - **普通房内节点**：置于房间安全平地（避开出入口/门闸/刷怪点），朝向面向房间入口，交互碰撞半径兼顾 1P/3P 视线拾取。
   - **隐藏通道 / 外延分支（参照 `HedgeMaze` `hiddenPassage` 与矿洞 `treasureVault`）**：
     - 在主路外围随机过渡房执行严格包围盒零重叠探测后垂直主路向外延伸；
     - 入口必须针对原墙体轮廓做无缝贴合二次开发（0 漏天白缝、0 穿墙），所有延伸房间统一登记小地图（`PublishMapData`）、区域 HUD 追踪与客户端距离休眠光源；
     - 配套传送调试指令（如 `fps.<Dungeon>.Teleport...`）便于实机秒测。

---

## 阶段 2 · 模型、材质、Nanite/LOD 与道具接入

1. **文件落盘严格遵守 D/F 盘规则**：
   - 制作源（`.blend`、原始 FBX、烘焙中间图）：`F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/<Dungeon>/<Event>/`
   - 构建回执与日志：`F:/FPSGAMEData/ArtProduction/<Dungeon>/<Date>-<Event>/`
   - 审片图与 D3D12 对照板：`F:/FPSGAMEData/ArtReviews/<Dungeon>/<Date>-<Event>/`
   - 制作/导入脚本：`d:/FPS3D/FPSGAME/Tools/WorldGeneration/<Dungeon>/<Event>/`
   - UE 正式资产：`/Game/Dungeons/<Dungeon>/<Event>/{Meshes,Materials,Textures}`，确认顶层目录已被 `Config/DefaultGame.ini` 的 `DirectoriesToAlwaysCook` 覆盖。
2. **表面工艺与几何门禁**：
   - 大块地砖/石板地面与砌石壁面按 `ue5-hard-surface-relief-v32`（锁相 4 变体单采 POM）或 `ue5-facility-photoreal-v31` 制作；
   - 顶部石拱/门套/柱头须用闭合外向法线 3D 实体构件（严禁单面/翻转绕序致 `TwoSided=False` 漏空）+ 1:1 等比石纹 UV + 16 射线 BVH 接触 AO + 拱背深嵌拱顶防缝；
   - AI/Meshy 扫描件悬空碎片清理、零 CPU 顶点色局部幽光、`UDungeonHangingSwayComponent` 悬挂摆动与离线 3 级 LOD、以及底部自然泥土覆盖（含全网络端一致碰撞）详见 **[meshy-prop-vfx-sway-and-soil.md](references/meshy-prop-vfx-sway-and-soil.md)**；
   - 多结局剧情支线 2-Pass 强联动、游离封闭密室联机增援/传送朝向、Boss 零显存转友军助战与多槽水体 LOD 覆写详见 **[dungeon-quest-vault-and-ally-boss-patterns.md](references/dungeon-quest-vault-and-ally-boss-patterns.md)**；
   - 红标事件预锁 Exit 门闸、多阶段防逃逸与共游模态同步、局部克隆 `ClearwaterV2Rain` 桌面流体、曲面零拉伸等弧长 UV、2K 高度图糕点与 BVH 暗面哑光金属工艺详见 **[crimson-lock-multistage-and-tabletop-craft.md](references/crimson-lock-multistage-and-tabletop-craft.md)**；
   - 复用项目已认可材质/贴图做到低显存或 `+0 MB VRAM`，所有新建贴图 `NeverStream=False`、`VT=False`、禁用 `TC_GRAYSCALE`。
3. **Nanite / LOD / 碰撞决策（严格执行 `nanite-decision-rules.md`）**：
   - 大中型不透明静态建筑/岩壳/门框/围墙（`≥ 5,000` 面）→ **开启 Nanite**（`explicit_tangents=True`，所有引用/覆写材质 `used_with_nanite=True`，碰撞用解析 `KBoxElem` / `CTF_USE_SIMPLE_AS_COMPLEX`，严禁百万面复杂三角网格碰撞）；
   - POM 地面、半透明/Masked WPO 构件、可动双门、中小交互道具（`< 5,000` 面或需动态旋转/物理）→ **保持 Non-Nanite**（中小交互件与可动门补齐 **3 级自动 LOD**，小件关闭 `VisibleInRayTracing` / `AffectDistanceFieldLighting` / `ReceivesDecals` 并设合理 `CullDistance`）。
4. **关键道具接入（如钥匙/眼球/遗物）**：
   - 同步登记 `Content/ColdSteelData/items.json`（图标、名称、描述、格子、堆叠、不可错误售卖属性）；
   - 接入 F6 开发者生成菜单（`DevelopmentSpawnComponent.cpp`）；
   - 若要求**离牢掉落而非销毁**（如 `horrific_eyeball`），在对应地牢退出/结算子系统实现权威端卸载并生成地面拾取物（同时同步客机背包防回滚）。

---

## 阶段 3 · 光效、氛围与音效

1. 严格遵守 `ue5-lighting-workflow`：
   - 事件光柱/点光与风险色系一致（金事件暖金、红事件暗红）；
   - 房间内所有装饰/事件辅助点光禁投阴影（`CastShadows=false`）、禁体积雾散射（`VolumetricScatteringIntensity=0`）、`bUseInverseSquaredFalloff=false`、`LightFalloffExponent=6.5–7.2`、接入 `ConfigureManagedPointLight` 距离休眠与渐隐；
   - 单室动态阴影灯硬上限 `≤ 4` 盏。
2. 音效优先复用工程既有合规音频或按 `ue5-audio-workflow` 母带化（48kHz/24-bit）；远端 3D 播音必须显式传入 GC 持有的 `USoundAttenuation`（`2400–2800 cm`），严禁无衰减 3D 爆音。
3. **专用服零开销**：所有点光、粒子/Niagara、材质动态脉冲、纯视觉悬挂摆动件（`UDungeonHangingSwayComponent`）与音效必须包裹 `!IsRunningDedicatedServer()` / `GetNetMode() != NM_DedicatedServer`；带可行走碰撞的地形补件（如事件底部泥土堆）须在全部网络端一致挂载。

---

## 阶段 4 · T1~T10 概率判定与奖励预算标准

1. **统一公式（`Source/FPSGAME/Dungeons/DungeonAttributeCheck.{h,cpp}`）**：
   - `RawRate = Base + AttrValue × 1.0`（初始六维各 10 点，每级 3 点，Lv20 全点单属性 = `67` 点）；
   - 软拐点 `SoftMin=20`、`SoftMax=80`（指数平滑逼近边界），叠加事件增益（镜中洞察/繁花赐福）后钳位在 **`[10%, 99%]`**（永无必败 0% 或必成 100%）。
2. **十档标准基准表（严禁在逻辑中散写硬编码字面量，统一定义 `constexpr` 常量）**：

| 档位 | `Base` | Lv1 裸手(10) | Lv20 均摊(19.5) | Lv20 全点(67) | Lv30 全点(97) | 建议用途与定位 |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| **T1 极易** | `27` | 37.0% | 46.5% | **89.9%** | 97.1% | 零风险保底 / 剧情向补给 |
| **T2 简单** | `16` | 26.0% | 35.5% | **82.8%** | 95.7% | 金色普通事件主力支线 |
| **T3 标准** | `8` | 18.2% | 27.5% | **75.0%** | 93.9% | 红色高危事件主力档位 |
| **T4 困难** | `0` | 13.7% | 19.5% | **67.0%** | 91.2% | 首领门槛 / 高价值收获 |
| **T5 极难** | `-7` | 11.8% | 14.7% | **60.0%** | 87.8% | 极限挑战 / 隐藏核心（如伪全知之书） |
| **T6 噩梦** | `-15` | 10.8% | 12.1% | **52.0%** | 81.9% | 进阶地牢普通主支 |
| **T7 绝境** | `-22` | 10.3% | 10.9% | **45.0%** | 75.0% | 进阶地牢高危档位 |
| **T8 禁域** | `-30` | 10.1% | 10.3% | **37.0%** | 67.0% | 后期地牢首领门槛 |
| **T9 炼狱** | `-37` | 10.0% | 10.1% | **30.0%** | 60.0% | 后期地牢极限挑战 |
| **T10 深渊** | `-45` | 10.0% | 10.0% | **22.0%** | 52.0% | 终极传奇事件 / 高阶满配赌注 |

3. **奖励发放规范**：
   - 配件设计图优先调用 `ModificationPlans::RollRandomSpecialPlan`（特殊品质）或 `RollRandomLegendaryPlan`（传说品质），均内置「优先抽取玩家尚未解锁配方」，全解锁后必须提供合理灵魂/粉尘保底；
   - 强化石按新经济公式 `2 + 2n`（目标强化等级 `n`）校准投放；
   - 遭遇战后置宝箱统一复用 `AMineCavernRewardChest` 并配置独立奖励档（保留原生宝箱交互与开盖动画）。

---

## 阶段 5 · 对话与选项框 UI + 标准文案规格（必遵）

> 详细像素尺寸、字体表、颜色编码、自动高亮词库与完整正反例模板见 **[event-dialogue-ui-copy-spec.md](references/event-dialogue-ui-copy-spec.md)**。

核心铁律速查：
1. **卡面契约**：全部随机事件统一走 `UColdSteelDungeonEventDialogue`（`EDialogueLayout::CompactEvent`，宽 `680–860 px`、高上限 `300–410 px`、选项区免滚动上限 **4 行**），严禁私改全局 `ColdSteelNpcDialogueTheme` 卡面尺寸以免破坏现有事件卡片比例。
2. **开场白结构（`BuildIntroPassages`，`Appearance` 样式 + `bKeepWhole=true`）**：
   - **固定两段式**（中间单个 `\n`，UI 会自动折叠 `\n\n`）：
     - **第 1 段（环境与交互物特写，65–110 字）**：用视觉、光影、材质与气味立住画面（红事件以「暗红微光…」起笔，金事件以「微暖金光…」或客观环境描写起笔）；
     - **第 2 段（悬念点题与抉择引子，25–55 字）**：点明潜在收获与隐忧，并以第二人称短问句收尾（如「你打算如何处置……？」）；
   - 总字数控制在 **90–165 汉字**（14 px 下约 3–5 行，保证与 3–4 个选项同屏无需滚动条）。
3. **选项结构（`BuildChoices`，建议 2–4 项，末项恒为离开选项）**：
   - **`Label`（主标题，`14px SemiBold`）**：**4–10 汉字**动宾短语；**严禁在 `Label` 内手写「（智力判定）」**（UI 会在同行自动拼接 `  ·  <属性>判定` 彩色标签，手写会重复！）；
   - **`DetailHint`（副说明，`12px Regular`）**：**6–22 汉字**单行可读提示（优先走矿洞地牢克制的氛围/风险提示风格，如「稳妥抄录，可得特殊图纸」「直视禁忌秘纹，高风险博取传说图纸」；严禁写超 30 字的数值剧透长句导致卡片撑成 3 行）；
   - **`CheckBadge`（右侧徽章，`12px SemiBold`，单行省略上限 `236 px`）**：有属性检定时由系统自动渲染 `成功率 XX% (+X%)` 呼吸脉冲药丸；无检定时仅在需要条件/定性提示时填写 **2–10 汉字**（如 `稳妥抄录`、`消耗：恐怖的眼球 ×1`、`缺少随身十字镐`）；
   - **离开项（`bIsLeave=true`）**：放最末项，标题 `暂不触碰，转身离开` / `暂且离开`，副说明 `不计入节点消耗，可稍后折返`（若封门则写 `出口仍封锁，试试找找别的路`）。
4. **结算叙事与结果条（`ShowResolution`）**：
   - **带属性检定**：`ResultNarrative` 必须以 `DungeonAttributeCheck::FormatResultLine(CheckRes) + "\n\n" + 叙事正文` 开头，UI 自动解析首行生成顶部 36 px 标准检定横幅（`判定成功/失败 + 属性点 + 呼吸脉冲成功率 + 轻松/顺利/惊险/仅差一线/未能通过`）；
   - **结果正文**：**40–85 汉字**，生动写清动作反馈与奖惩后果；
   - **`SummaryBadge`（底部单行结算条，`12px SemiBold`）**：严格按 `判定成功 · <动作> · 获得<物品> ×N` 或 `判定失败 · <后果> · <具体数值代价>` 格式书写（UI 按前缀自动着翠绿/金或绯红）；
   - **重要校验**：`OutcomeType` 必须与实际奖惩语义一致（伤害/扣蓝/扣 SAN/加负面状态严禁用 `Reward*`，必须用 `TrapTrueDamage` / `TrapDebuff` / `TrapAmbush`）。
5. **补充对话（`HasPostResolutionDialogue` / `BuildPostResolutionDialogue`，可选）**：
   - 用于串联隐藏 Boss 房预警或二段剧情：点击结算确认键后无缝切换，标题 `事件名 · 副题`、角色标 `补充对话 · 直觉警示`，正文 **45–90 汉字**，末段直出核心警示台词，单确认键收尾。
6. **实体词高亮登记**：若事件文案提及新 Boss/怪物名或新友好 NPC 名，同步加入 `ColdSteelNpcDialogueTheme.cpp` 的 `EntityTokens[]`（按字数从长到短排列），自动触发红名/绿名高亮。

---

## 阶段 6 · 联机权威、晚进同步与专用服硬门禁

**可重建庭院中的交互物。** 稳定命名的碰撞池在各端按种子构建，服务端以组件、实例和槽位共同预约，双面长凳的左右提示随观察方向变化。服务器重算视线、占用和退出净空。家具在换种子时失效，旧坐标可能位于另一间已封锁的房间，按地图的固定入口寻找有地面、可站立且胶囊无遮挡的落点。客户端先应用服务器确认的退出点，再恢复碰撞和移动。按服务器时钟只结算静止休息所覆盖的时间，区分净恢复与额外奖励。

带灯的骨骼展示物等骨架就绪且挂点存在后才挂本地灯，BeginPlay 与迟加入回调复用同一初始化路径。变身或换骨架前先拆灯，专服跳过表现组件。钟摆、转碑等动态装置需区分持续状态与一次性事件，晚加入同步当前姿态，避免重放过期音效。可参考[守望者节点](../../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)和[坐卧组件](../../../Source/FPSGAME/Movement/FPSFurnitureRestComponent.cpp)。

开发与收尾阶段必须逐项核对以下 6 条联机红线：
1. **严格服务端权威**：属性掷骰、道具扣除、图纸/战利品发放、扣血/扣 SAN/加醉酒或 Buff、开关门、锁铁栅门、刷 Boss 与开宝箱全部在 `HasAuthority()` 执行。
2. **客机背包/档案防 2s `TickUpload` 覆写**：服务端扣除客机随身关键道具（`Offering`）、发放战利品或解锁改造图纸时，必须确保档案路径递增 `CampfireInventoryRevision++` 并立刻通知宿主镜像同步（`NotifyWarehouseUpgradeCommitted()` / `CommitWorkshopCheckpoint` + `ForceNetUpdate()`），严禁只改内存不推版本导致 2 秒后客机心跳把物品刷回或把新图纸冲掉。
3. **只查随身背包，不穿透家库**：地牢事件所需消耗品/钥匙（如 `horrific_eyeball`、`tool_pickaxe`）严格按随身背包（`Place 0/5`，视需求设 `bAllowEquipped`）统计，绝不读取家园仓库。
4. **节点共享、红标预锁与多阶段并发防卡死**：单次节点在提交瞬间置 `bConsumedOnServer = true` 并 `ForceNetUpdate()`；过渡房红标事件（`IsHighRiskCrimsonEvent() && !IsMimicCaller()`）预锁仅锁 Exit 铁闸（放行入口/跨路门），`OnEventResolved` 须守卫 `!LockedEncounterRooms.Contains(RoomCode)`，可重复红事件清怪后若仍未消耗须保持出口封门；多名玩家同开对话框时，先提交者结算，其余客机由 `UColdSteelDungeonEventDialogue::NativeTick` 自动安全关闭（含多阶段 `bShowingResult && !SubStageChoices.IsEmpty()` 场景防卡模态与死亡自动关窗），无信标多阶段事件 `HasPendingSubStageChoices()` 严禁门控 `!bBeaconSuppressed`；已提交选项等待回包（`bPendingResponse`）的客户端不受复制提前到达误关（细则见 [crimson-lock-multistage-and-tabletop-craft.md](references/crimson-lock-multistage-and-tabletop-craft.md)）。
5. **机关/门禁/Boss 遭遇晚进还原**：
   - 石门开启态、铁栅门开闭态、事件消耗态、遭遇战阶段、宝箱开启态全部走 `ReplicatedUsing=OnRep_*`；
   - 晚加入客户端（Late-Join）在 `OnRep_*` / `BeginPlay` 即刻同步门体角度、隐藏信标光效与碰撞开关，并用 `bReceivedInitialState` 抑制历史开启音效幽灵重播。
6. **多人交互与本地过滤**：仅向触发交互的 `APlayerController` 发送 `ClientShowDungeonEventResolution` / 打开对话框；相机震动与 2D 提示音仅在 `IsLocalController()` 触发，禁止无条件 `GetFirstPlayerController()`。

---

## 阶段 7 · 编链、无头审计与 D3D12 视觉验收

1. **检查编辑器占用**：执行编译或写 `.uasset` 前先查 `Get-Process UnrealEditor`，运行中则不强杀、先汇报阻塞。
2. **按需编译**：有 C++ 改动时仅编译 `FPSGAMEEditor Win64 Development`（不编独立 EXE/不打包），核验 `BUILD_EXIT=0` 与 `STALE=0`。
3. **UE 5.8 `-NullRHI` 资产冷检**：实测新导入网格的 `nanite_settings.enabled`、`num_lods`、`lod_tris`、`simple_cols`、`used_with_nanite` 与贴图流送/压缩标志，确保 0 异常。
4. **UE 5.8 D3D12 无头实拍**：凡涉及新建筑/道具/材质/光效，走 `-run=pythonscript -AllowCommandletRendering -d3d12` + `RenderCommandletCamera(28..32)` 渲染多角度验收板并逐图目检，确认零漏空、零棋盘格、零穿模、光影与地牢基调一致（Nanite 无头全精度回退抓拍与活编辑器桥接重导避坑见 [meshy-prop-vfx-sway-and-soil.md](references/meshy-prop-vfx-sway-and-soil.md#5-ue-58-导入与无头-d3d12-实拍关键避坑)）。

---

## 阶段 8 · 台账登记与桌面 Excel 同步

1. **工程索引登记**：在 `FPSGAME/Docs/Production/README.md` 对应功能条目登记完整资产包名、F 盘源件/审片板路径、核心脚本、DLL 编链状态与 `runtime_tested=false`。
2. **桌面事件 Excel 同步**：同步更新 `C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx` 对应地牢子表（矿洞填 `02 逐事件映射`，树篱迷宫填 `08 树篱迷宫`，未来新地牢按序号新建同 16 列格式子表），完整记录 `事件 ID / 事件名 / 灯色 / 事件简述 / 选项 / 检定 / 现 Base / 现 Lv20 / 建议档 / 新 Lv20 / Δ / 选项简述 / 成功对话 / 成功 / 失败对话 / 失败 / 代价`。
