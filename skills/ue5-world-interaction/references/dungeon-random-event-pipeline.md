# 地牢随机事件全链路制作、随身支付与可复用 3D 机关规范

> 适用范围：地牢双池随机事件扩展、属性软边界检定、随身背包道具真实支付、零新包 3D 活火与满房毒雾机关，以及 Meshy 100k 事件道具 Blender 精修入库（参考实践：白崖深窟 4 通用 + 8 矿洞专属共 12 事件全收官，`QuarryCavernEventsCloseout20261205`）。

## 1. 双池洗牌袋路由与属性软边界检定

- **双池洗牌袋（`Source/FPSGAME/Dungeons/DungeonEventPoolRouter.{h,cpp}`）**：
  - 按 `30% 通用事件池 / 70% 区域专属事件池` 切分，单次地牢进程内采用无放回洗牌袋保证两池 `0` 重复；
  - 每次新增事件同步更新 `UDungeonEventSystemTools::RunAttributeCheckAndPoolSelfTest()`（`DungeonAttributeCheck.cpp`），以 1,000 种子压测确认两池占比均衡且 `univ_dup_runs = 0`、`excl_dup_runs = 0`。
- **软边界属性判定（`DungeonAttributeCheck.{h,cpp}`）**：
  - `[20%, 80%]` 区间保持线性直观映射，两端平滑渐近至 **`[10%, 99%]`** 硬上下限（保留 1% 叙事悬念、永不归零）；
  - 统一引用 `DungeonRandomEventNode.cpp` 五档常量（严禁裸字面量基准率）：`T1 极易 = 27.0` / `T2 简单 = 16.0` / `T3 标准 = 8.0` / `T4 困难 = 0.0` / `T5 极难 = -7.0`（Lv20 全点单属性 67 点对应 `89.9% / 82.8% / 75.0% / 67.0% / 60.0%`）。

## 2. 随身探险道具真实支付契约

- 玩家支付类交互事件（如 `mineSpiritShrine` 矿道地灵供龛）扫描与扣减物品时，严格执行以下空间边界：
  - 仅允许扫描随身背包（`Place == 0`）与夹层（`Place == 5`）；火把等可持握道具可额外兼容已装备槽（`Place == 1`）；
  - **严禁扣除家中仓库/储物箱（`Place == 4`）**，防止玩家身处地牢却隔空消耗据点存货；
  - 客户端对话选项通过 `FRichChoiceSpec::bEnabled = false` 置灰红标缺货项；服务端 `ResolveChoiceOnAuthority` 必须再次复检随身库存，不足时直接返回失败且**不消耗节点**（允许离开搜齐后折返）；
  - 消耗 `Place == 1` 已装备物品时，随档案提交成功刷新手持网格，不能在保存前提前清空外观。

## 3. 零新包 3D 活火与满房空间毒雾复用模式

- **3D 体积活火复用**：无需新建材质/贴图/特效包，直接在 Blender 精修脚本中实测炭柴或铁火盆局部锚点坐标，运行时挂载既有 `SM_HearthFlameVolume`（错相缩放）+ `NS_CampfireTorchFire` + `ue5-lighting-workflow` 无影 `k = 8.0` 暖火微光（支持复制标志如 `bCampfireStoked` / `bShrineBrazierLit` 驱动动态点燃与旺燃，专用服 100% 跳过）。
- **满房毒雾机关复用**：复用既有 Mantaflow 烟雾基座派生调色 Niagara（如 `NS_DungeonEvent_ToxicRoomGas`），由生成器按房间真实内腔写入有向包围盒 `RoomHazardCenter/Rotation/HalfExtent` 与贴地发射点集；服务端按 `OBB + 贴地近距 + ECC_WorldStatic LOS 防穿墙` 判定停留并走共享 `UMaggotPoisonComponent::AddStack` 叠毒，离开房间即停止叠层。

## 4. Meshy 100k 事件道具 Blender 5.1 精修入库标准

- 三视图生成遵循「全实体贴地无悬浮火苗/无文字/主体与摆件分层清晰」；
- Blender 精修统一对齐 `+X` 正面朝向、底台微埋 `Z = -2.0 cm` 贴合起伏地形、BVH-360 校验 `0` 背面，细小亮点部位（如金丝雀黑曜石双眼）采用局部 Taubin 平滑 + 独立高光次材质槽；
- UE5 入库后统一满足：无损 Nanite（`fallback_percent_triangles = 1.0`、`explicit_tangents = True`）、2K PBR（`never_stream = False`）、4 凸包简单碰撞（`CTF_USE_DEFAULT`，禁止 `195k` 面复杂碰撞，且**必须回读断言 `convex_elems >= 1`**，防 `-NullRHI` 下漏建碰撞导致 `[E]` 无法聚焦）、水密单面（`two_sided = False`），事件锚点与光柱交由 `ADungeonRandomEventNode` 统一管理（交互完成 100% 熄灭光柱）。

## 5. 环境房型绑定、零 Tick 材质状态联动与伏击预载（`2026-12-09`）

- **环境主题小房专属绑定**：如 `karstMineralSpring`（喀斯特滴水石泉）仅应刷在潮湿/溶洞过渡小房，需在 `mine_cavern_catalog.json` 标注 `bIsWetKarstRoom`（12 间：`M3/M9/M10/M12/M16/M17/M19/M20/M23/M24/M25/M26`），并在 `MineCavernDungeonGenerator` 主调度与单房兜底双路径强制校验与改道，配合 40+ 种子审计确认 `0` 违规。
- **零 Tick HLSL 材质状态随信标联动**：如 `lanternCode`（矿灯暗号）拆分菲涅尔灯罩为独立槽 1（`M_CAV_LanternCode_Lens`），由材质内 `Time` 驱动零 CPU Tick 的 `· · · —` 摩斯脉冲，通过单一 `SignalActive` 参数与 `SetBeaconActive(bool)` 绑定——事件完成熄灭金色光柱时灯罩同步切为暗色烟熏玻璃（专用服跳过 MID 创建）。
- **新增伏击怪同步入预载池**：事件分支引入新精英伏击怪（如 `lanternCode` 顺光失败刷新 `ABlueCrystalOreSpider`）时，必须同步写入 `MonsterPreloadRegistry::GatherQuarryCavernPaths`，避免首次伏击触发同步加载卡顿。

## 6. 洞壁表皮原生裂隙、深颈全封闭洞室与 2 Draw Calls 金币山规范（`2026-12-11`）

- **OpenVDB 附生藏宝洞室三铁律（参考 `treasureVault` V2，`M9 / M10 / M11 / M19`）**：
  1. **严选纯岩壁宿主房 + 深颈基岩隔离**：淘汰带木支架或侧壁采空副室的复杂过渡房（如 `M1`），选用纯喀斯特无水外凸岩壁房，主洞室推深至 `u >= 235 cm` 并强制断言与主厅间基岩隔离厚度 `>= 150 cm`，杜绝主洞室反穿主厅漏空；
  2. **置换后硬雕刻通行走廊（根治水平岩层横梁封门）**：OpenVDB 壳体在施加 `sin(Z)` 水平层理置换（`±40–60 cm`）后，必须在颈道内执行**后置换硬清空** `sdf_vol = min(sdf_vol, d_walk_clear)`（`184 × 232 cm`，`u ∈ [-30..+390]`），并强制通过 **`63/63` 站立通行射线零阻挡**与 **`1,272` 射线零漏空（含 `Z=206..282` 顶拱带）** 双重 BVH 门禁；
  3. **原位表皮原生裂隙切片（告别“硬塞独立岩块”）**：直接从宿主房未开洞精确等值面 `D_closed_disp` 切出同曲率、同层理、同 `M_CAV_VDB_TriplanarKarst` LINEAR 顶点色（注意 `VC.g = 0.25` 为深暗裂隙 AO、`1.0` 为明面，勿写反）的表皮裂壁；计算 `sin(u*pi)^p` 裂口轮廓前**必须 `np.maximum(0.0, sin(...))`**，防止 float32 `sin(pi) = -8.7e-8` 开幂变 `NaN` 把裂壁上半截整体截平；裂口周边装饰直接融合进同一体积 SDF，避免贴低面平直多边形块。
- **2 Draw Calls 零浮空金币山与 UE 5.8 Python 材质硬门禁**：
  - 藏宝室内地形高度图统一压平下沉至 `-10 cm` 平盆（`calm = 1.0` 清零宏起伏），彻底杜绝灰岩地面穿帮吞没金币前坡；开放单面网格（如金币丘）在 Blender 导出前必须断言 `sum(f.normal.z) > 0` 防背面剔除；
  - UE 5.8 Python 构建材质时：对 `TextureSample` 必须使用 `"RGB"` / `"R"` 等显式引脚名（不能用 `""`）、`MaterialExpressionCustom` 默认输出引脚为 `""`（不能写 `"return"`）、`srgb=False` 的 `TC_GRAYSCALE` 高度图**必须使用 `SAMPLERTYPE_LINEAR_GRAYSCALE`**（错用 `SAMPLERTYPE_GRAYSCALE` 会导致 SM6 编译静默回退 `WorldGridMaterial` 棋盘格），且每根连线外包 `must_wire(...)` 断言；
  - 底层 POM 金币丘保留 Non-Nanite + 3 LODs，表层高密不透明静态 3D 立体散币（`SM_CAV_TreasureVault_HeroCoins`，`100k+` 三角、无 WPO/POM）开启 **无损 Nanite ON + `used_with_nanite=True`**，兼顾近距立体感与 GPU 光栅性能。

## 7. 绑定优先零重复事件匹配、实景镜面剪影与矿洞 R12 多首领池（`2026-12-11`）

- **绑定优先 Kuhn 二分图匹配 + 全局零重复路由（`DungeonEventPoolRouter.cpp`）**：当事件库同时包含专属房型绑定事件（如潮湿溶洞/纯岩壁藏宝库/祭坛）与通用事件（如 `eerieMirror`）时，先对有房型约束的候选做 Kuhn 二分图最大匹配锁定宿主房，再维护全图 `UsedEventIds` 集合按洗牌袋分配剩余通用房间，确保全 23 事件在任意随机种子下 `0` 越界、`0` 重复。
- **实景剪影镜面事件（`eerieMirror` + `UEerieMirrorReflectionComponent`）**：静态雕花高模镜框（`80,908` 面、不透明）开启无损 Nanite（`explicit_tangents=True`、`fallback=1.00`、`used_with_nanite=True`、`CTF_USE_DEFAULT`）；镜面与裂镜片（`270 / 504` 面）保持 Non-Nanite 并全关阴影/RT/DF/Decal/碰撞；剪影反射仅在非专服由 `IsLocalController()` 驱动 `160×256` `SceneCapture2D` RT，按视距与视线自动在 `12 Hz / 2.8 Hz / 1.3 Hz` 梯度降频，空闲 `15 s` 自动释放 RT；由镜面诞生的 `AMirrorPhantomBoss` 在专用服与独立调试兜底中使用 `GetPlayerControllerIterator()` 替代 `GetFirstPlayerController()`。
- **矿洞最终首领池（R12）多首领随机抽取规范**：新增标准矿洞最终首领（如 `AScorchedFireMage` 与 `ABlueCrystalKnight` 同入 `GetStandardMineBossPool()` 按 `Seed ^ 0x52313242` 50/50 随机抽选）时，必须同步完成四件事：① 隐藏首领（`AMagicCrystalConstructBoss`）仍严格保持独立契约覆写不混入常规池；② `R12` 决战目标标题/提示按实际抽中首领动态生成，`R_Conv` 进门前常规提示去具体首领名防剧透；③ 统一首领等级档位（Lv.8）、`EMonsterRank::Boss` CDO 查询与 `OmniSight`；④ 将新首领及其服装/武器/技能资产同步写入 `MonsterPreloadRegistry::GatherQuarryCavernPaths`。

## 8. 随机事件对话框格式与文案写作标准规范（`2026-12-12` 定案）

> 所有新建与翻新的地牢随机事件必须严格执行本节视觉排版与文案口径，确保全事件体验一致、信息分层清晰且无剧透/无错位（实现真源：`ColdSteelUIStyle.h`、`ColdSteelNpcDialogueTheme.{h,cpp}`、`ColdSteelDungeonEventDialogue.{h,cpp}`、`DungeonAttributeCheck.{h,cpp}`、`DungeonRandomEventNode.cpp`）。

### 8.1 选项卡视觉格式（`MakeRichChoiceButton`）
- **准星提示**：沿用 [统一世界交互卡片](../../../Docs/UI/ui-cold-steel-design-system.md) 的 `152 px` 最小宽、`14×9 px` 内边距、`20×20 px` 键帽。第一行只显示对象名，第二行 `[E] 简短动词 · 随机事件`；只读时隐藏键帽和副参，显示实际状态。`GetInteractVerb` 的动作不复述对象名。
- **交互后对话**：共享外壳选择 `CompactEvent`，恢复 `54%` 宽（`680–860 px`，窄窗留两侧各 `12 px`）、`44%` 高度上限（`300–410 px`）。标题 `16 px`，正文、选项与同行判定 `14 px`，副说明与胶囊 `12 px`。单行/双行最小高 `38/44 px`、间距 `4 px`，避免叠加行距和内边距把双行按钮撑成 `60 px`。正文过长在正文区滚动，超过四个双行选项的内容在操作区独立滚动。
- **统一卡底（禁止多色铺底）**：所有带属性判定的选项卡统一采用冷钢深灰卡底（`StandardAction`）、中性按键帽与中性黑底胶囊边框，杜绝多色卡底与六维属性字色互撞。
- **主标题同行判定**：带属性判定的选项，第 1 行用单段 `SRichTextBlock` 拼合 **`<选项主标题> · <属性>判定`**（如 `仔细翻找背包与药囊 · 敏捷判定`），其中 `<属性>判定` 固定使用六维属性语义色并与主标题共享同一文字基线（0 px 错位）。
- **六维属性语义色（`ColdSteelUIStyle.h`，最小色差 `ΔE = 51.1`，暗玻璃对比度 `5.95:1–12.47:1`）**：
  - 力量（`Strength`）：炽绯红 `#FF6262`
  - 敏捷（`Agility`）：翠林绿 `#56E068`
  - 智力（`Intelligence`）：钴星蓝 `#58A2FF`
  - 体质（`Constitution`）：琥珀黄 `#F7CE46`
  - 精神（`Spirit`）：苍灵青 `#38E8F0`
  - 幸运（`Luck`）：紫晶紫 `#D87CFF`
- **子内容（第 2 行）**：对应设计表 `选项简述` 中 `/` 后的引导句（无 `/` 则取整句，如 `没准能获得点好东西`、`需要清醒的精神才能发现真相`）；仅对明确 `<属性>判定/检定` 或当前选项所检定属性词上色，无判定选项不误染叙事词（如 `获得强悍的力量` 保持中性灰）。
- **右侧成功率胶囊与呼吸脉冲（`SColdSteelPulsingRateText`）**：
  - 右侧深黑胶囊统一显示 **`成功率 <Pct>%`**（若有镜中洞察等事件加成，尾随金色 `(+15%)`）；
  - 百分比数字颜色严格对齐**事件进度条连续色带**（`0% #E5413E 红 → 33% #F1C13F 黄 → 66% #418BE7 蓝 → 100% #3DC45B 绿`，`50%` 附近保色防灰）；
  - 成功率数字自带 1.8 s 无框羽化柔光脉冲（渐隐光束 + 底部 1.5 px 渐隐光丝 + 亮度/1.055× 微缩放呼吸，仅弹窗打开时 30 Hz 运行、专用服零开销）。

### 8.2 结算对话框格式（成功 / 失败）
- **顶部判定横幅（`MakeCheckResultBanner`）**：自动解析 `DungeonAttributeCheck::FormatResultLine` 首行，于正文上方渲染 `36 px` 统一高度横幅：
  - 左侧：`[判定成功]`（翠绿）或 `[判定失败]`（绯红）状态标 + 六维属性色 `<属性>判定`；
  - 右侧：`属性色 <属性名> <点数> · 成功率 <脉冲百分比%> · <通俗判定结论>`；
  - **严禁展示晦涩的「掷出小数」**，统一按实际余量转译为通俗中文：成功用 `轻松通过`（`Roll <= 0.35 * Rate`）/ `顺利通过` / `惊险通过`（压线 `≤ 8%`），失败用 `仅差一线`（差 `≤ 8%`）/ `未能通过`；
  - 整行全部使用单族 `NotoSansSC` 字体与对称 0 纵向内边距，保证 **0 px 严格同水平线对齐**。
- **语义联动收尾**：正文左侧 2 px 竖线、底部汇总栏（`MetaNote`）及底部确认钮按成功（翠绿+暖金）/ 失败（绯红）联动分色；非属性判定事件自动折叠顶部横幅，普通 NPC 对话零改动。

### 8.3 文案写作与信息分层铁律
1. **引入正文（`BuildIntroPassages`）**：只描绘环境氛围、物体形态与潜藏风险/契机，不剧透具体道具名、精确数量、具体 Buff 百分比或持续秒数。
2. **选项主标题 & 子内容（`BuildChoices`）**：
   - 主标题简洁动词短语（对应策划表 `选项` 列，如 `仔细翻找背包与药囊`、`尝试拆弹，拆离引信与药卷`），不在标题括号里塞规则注解；
   - 子内容取 `选项简述` `/` 后的悬念或倾向提示（如 `没准能获得点好东西`、`收益更高但可能会引来麻烦`、`进入一场艰难的战斗`），禁止在选项子内容写具体掉落清单（如 `成功：强化石×2+灵魂360`）。
3. **成功 / 失败正文（`ResultNarrative`）**：
   - **只描述事件经过与画面结果，严禁出现具体获得什么物品、具体数量、具体回血/回蓝/真伤点数或具体 Buff 数值与持续时间**；
   - 正例：`你指尖贴着帆布缝隙缓缓摸索，避开了缠绕在铁箱扣环上的那根细若游丝的绊线，顺利掏出一只软木衬垫的小药匣——里面躺着密封完好的物品。`
   - 失败真伤分支禁止在正文末尾拼接「你受到了 X 点真实伤害」系统句。
4. **下方结算汇总栏（`SummaryBadge`）**：唯一承载精确数值与物品明细的层，格式统一为：
   - 成功奖励：`判定成功 · 获得 <精确物品×数量 / 回复百分比 / Buff名(效果, 时长) / 侦察层数>`（非判定事件前缀为 `获得奖励 ·` / `获得祝福 ·` / `献祭 X血/Y蓝 ·`）；
   - 失败惩罚：`判定失败 · <精确真伤/减益名(效果, 时长)/伏击编队>`。
5. **高危无免费离开事件边界**：若事件第 3 项为强制战斗（如 `demonStatue` `拒绝契约`、`foremanLedger` `暴力撕毁账本`），须同时确保 `BuildChoices` 该项 `bIsLeave = false`、`ResolveChoiceOnAuthority` 将 `LeaveIndex = INDEX_NONE` 且 `MaxActiveChoices = (LeaveIndex == INDEX_NONE) ? 3 : LeaveIndex`，防止所有选项被 `ChoiceIndex >= LeaveIndex` 误拦。

### 8.4 权威结算与可重试事件

- 按事件 ID 和选项下标，把策划表、`BuildChoices` 与 `ResolveChoiceOnAuthority` 三处逐项对应。预览和实判共享属性、难度常量及加成顺序：先做软边界，再加次数增益，最后夹到 `[10%, 99%]`。分开核对成功、失败、无奖励和离开；有外门和内箱的事件将奖励记在真正领取的节点。
- `status_effects.json` 按 `type` 更新现有条目，不能直接在末尾追加同名状态。`Definition` 按键取最后一条，`AllDefinitions` 会把重复行全部显示在图鉴中。
- **发布前按目标版本核对物品**：从待发布节点收集固定奖励、随机抽取分支和供奉候选，逐个查同一暂存树 `Content/ColdSteelData/items.json` 的顶层键。`ColdSteelProfileRuntime` 按顶层键注册，旧条目可省略 `id`，有 `id` 时应与键一致。显示名、图标或拾取代码中出现同名字符串不代表已注册；`AppendDungeonReward` 遇到未知物品会拒绝整笔结算。共享物品表只合入缺失且属于本次事件的条目，另记饮用效果等宿主依赖。
- 客户端缺材料置灰只是提示。权威端重查数量、前置状态和可用选项，先在候选档分摊随身堆叠，再与判定次数、费用及奖励一起保存。详见[客机结算、掉落与旧包保护](../../ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md)。
- **失败不等于拒绝**：M4 断桥失败保留节点；实际失败才推进 `BridgeAttemptCount`。力量失败先确认伏兵齐全并提交适用次数，再锁门、扣血；精神失败把费用和次数一起提交。余额不足、波次不全或保存被拒时不推进随机序列。伏击存活期间同时拦截交互与服务端重试。
- **回滚范围**：记录本轮生成前的怪物数和临时让位组件的碰撞状态。失败只销毁本轮新增成员并恢复碰撞。真伤保留死亡/复活回调，仅当仍为同一 Pawn、未死亡且当前血量恰等于原值减本次伤害时才回补。完成标记、锁门、道具消失、唤醒特效均随提交成功发布。
- **晚加入**：种子建图、房间进度和节点复制可乱序。`OnRep_RoomProgress` 和建图完成时均补读 M4 已修复态，旧进度不能把桥改回断裂。静态节点低频复制（2 Hz），关键变化 `ForceNetUpdate`；只有游走研究员需要 8 Hz，停止游走后降回低频。

## 9. 纯动作红色事件、外侧附生支线溶洞与三层触发区（`mimicCaller`，`2026-12-12`）

- **附生洞室生成判定（承接 §6 藏宝库方法）**：宿主变体由 `Content/ColdSteelData/mimic_caller_hosts.json` 驱动（每间纯喀斯特宿主房 `L/R` 双侧各一套 `Shell/Terrain/Dressing`，原位替换 `_Shell/_Terrain`，Dressing 取原 `_Shell` 条目变换）；仅 `BranchTag = Left/Right` 的过渡房可用，溶洞方向须与「主路折线最近点 → 本房」外向量夹角 ≤ 60°（选最外向的可用侧），OBB（+115/+90 cm）对全部房间、入口预留盒与矿道 OBB 链零相交；与已排 `treasureVault` 洞室 OBB 相交时保留藏宝库、清空本事件；洞口半径与洞室 OBB 内 HISM 杂物全部剔除。
- **纯动作事件拆分**：`ADungeonRandomEventNode(mimicCaller)` 只做洞口红色地图钉与完成记账（无道具、无光柱、`CanInteract=false`、`ResolveChoiceOnAuthority` 直接拒绝；进度子系统按红色事件标记但**不封门**，`bHasCrimsonEventLock=false`），玩法全部由 `AMimicCallerEncounter`（洞室深处）承担，结算后调用 `CompleteExternalEventOnAuthority(PC)`；火焰结局再生成金色交互节点 `mimicCallerRemains`（焦骸 + 光柱 + 掉落）。
- **三层触发与防穿岩**：外层半径按洞口距离自适应 `clamp(d+4.5 m, 15, 20 m)`；8 m 异变区与 3/4 m 核心区只统计**位于洞室 OBB 内**的玩家，避免邻房隔岩触发；火系魔法以 5 类火焰 Actor（火球/冲击波/野火/火龙卷/陨星）距目标 3.4 m 判定，伪装体挂查询胶囊让火球在其身上引爆。
- **玩家侧状态**：`UMimicCallerPlayerComponent`（服务端按需创建、复制）——警戒步行同时作用于两端 CMC（`GetMaxSpeed ×0.55`、`UpdateFromCompressedFlags/PerformMovement` 清除冲刺位），镜头层经角色镜头管线 `GetCameraMotion` 叠加；心悸/幻觉/弹反镜头走 `Client` RPC；心悸用运行时 SoundMix（默认 SoundClass 低通+降音）并让心跳走独立 SoundClass 不被压低。
- **音频占位规则**：计划音频包（`S_MimicCaller_*`）未入库前全部回退到工程现有声音，预载只登记 `DoesPackageExist` 为真的包，避免请求缺失包。

## 同房强制交谈与双信物试炼（2026-12-13）

- 试炼类房间分别保存「已花掉选项」「正在等交谈」「全队结盟」三种事实。生成失败先撤回本次增量，不应消耗事件或锁门。生成成功也要等档案提交后才封门。以交谈解锁的试炼不能把投降者记入待击杀名单。
- 强制交谈由服务器按房间和存活状态维护参与者。只在等待确认期间复查名单，加入或退出时分别通过本人控制器发可靠请求。给新参与者一并发送交谈分支，避免控制器 RPC 比事件配置先到。先更新完整名单再调用 RPC，监听主机可能同步回调。确认时重验房间、存活和名单，结算幂等，超时、销毁及切图清定时器。退场通知按事件实例匹配，避免关闭其他房间的对话。
- 多件信物各有独立复制标记，生成新局时一起清零。决战读标记组合，只将实际首领计为目标；分别给友军找不重叠的战位。延迟退场回调再次检查各自存活状态。单一标记、双标记、无标记以及交谈期间离场/死亡是独立场景。
- 本机实现可查 [矿洞双信物](../../../Docs/Dungeons/lost-spellbook-20261212.md)。以上是实现与审查要点，双端运行结果仍须单独记录。

## 10. R8 入口营地瞬态工位、紫渊漩涡门、常驻判定加成与渲染/壳体红线（`2026-12-13`）

- **零存档污染的地牢营地原生工位（`AMineCavernCampStation`）**：地牢安全营地提供与主城完全一致的工作台（`UColdSteelWorkbenchWidget`）和篝火（`AColdSteelCampfire` + `UColdSteelCampfirePanel`）时，在权威端创建瞬态 `AVoxelBuildWorld::SetTransientDungeonMode(true)` 挂载复制工位并隐藏静态占位模，严禁写入玩家个人建造存档。
- **入口/返程紫渊漩涡传送门与防误触距离**：无石框纯特效紫渊漩涡门（`SM_PurpleVortex_{CoreLens,RimMist,Motes}`）作为 `TRANSLUCENT / ADDITIVE` VFX 保持 Non-Nanite、全关阴影/RT/DF/碰撞且专用服跳过视觉构建；入口出生点 `PlayerStart` 必须退离传送门交互触发半径以上（如 `235.5 cm > 210 cm`），避免进图首帧误弹退出卡片。
- **动态营地神像池、双焦点重定向与常驻不耗次判定加成**：
  - 营地神像入场从 `Content/ColdSteelData/shrines.json` 6 神像池随机抽取并全端同步，射线交互同时识别石座与雕像本体（`3.4 m` 重定向至 `AMineCavernCampShrineActor`），接入 NPC 同款绿轮廓高亮与结构化冷钢赐福卡；
  - 芙罗拉「繁花赐福」的 `+5%` 事件判定成功率为**常驻不耗次加成**（`eventCheckRateBonusPct` / `PersistentEventCheckBonusPct`），与次耗型 `mirrorInsight`（`+15%`）在 `DungeonAttributeCheck` 中正交叠加，消费次数分支严禁误扣常驻神像加成；维纳斯新增固定回蓝 `mpRegenFlat +2/s` 汇入 `Derived("mpRegen")`。
- **ClearCoat 折射蓝晶事件资产 Non-Nanite 例外与汇聚房壳体绕序校验**：
  - 复用 `M_BlueCrystalSpider_Crystal`（`MSM_CLEAR_COAT` 双瓣蓝宝石自定义折射像素着色器）的静态晶石事件网格（如 `SM_DungeonEvent_ResonantStalactite*`、`SM_DungeonEvent_ExposedCrystalVein`）按 F 类例外刻意关闭 Nanite 并配 3 级 LOD（`100%/52%/24%`），收尾审计不可盲目重开 Nanite 破坏折射光学；
  - OpenVDB/Blender 导出的多路汇聚溶洞壳体（如 `R_Conv`）若出现内腔双层墙穿模卡人，需做三角面绕序一致性与内外壁隔离审计（参考 `Tools/WorldGeneration/QuarryCavern/fix_rconv_shell_winding_ue5.py`），确保单层水密内壳。

## 11. `mimicCaller` 溶洞装饰合批、研究员伪装解剖动作与多人收尾红线（`2026-12-13`）

- **支线溶洞 HISM 合批与零变体冗余预载**：
  - 溶洞地形贴坡碎石与双端实心钟乳石在 `MineCavernDungeonGenerator` 按 `(MeshPath, bSolid)` 合批为 HISM；非碰撞装饰碎石必须关闭阴影（`bCastShadow=false`）且 `NM_DedicatedServer` 零生成；
  - 7 变体支线溶洞（`M12/M18/M22/M23 L/R`）严禁无条件全量预载，仅按当前种子实际生成的单一变体按需加载（节省 ~106.8 MB 内存）。
- **模块化人形坐姿伪装 + 零偏移 Groom 发束**：
  - 坐地伪装动作（`A_MimicCaller_ResearcherHuddle` / `ResearcherSnap`）优先采用纯解剖学单自由度 FK 铰链（`spine_05=0°`、`|前臂旋前|≤12°`、`腕扭=0°`），严禁盲目世界 IK 造成腕肘/踝靴扭曲；突变抖动严禁在 C++ 对角色施加非均匀缩放抖动或父级旋转，以保证模块化头模 `CopyPoseFromMesh` 与 3 束 Groom 发丝保持 `0.000 cm` 锁头；退出伪装/进战斗/离场时立即销毁临时 Groom 组件。
- **纯动作多玩家三层事件联机与性能闭环**：
  - 异变区追踪必须按玩家集合 `DistortedVisitors` 维护（禁止全局布尔串扰 2–4 人逃离/心悸/低 SAN 幻觉）；角色死亡或解控时自动释放输入锁与 `PalpitationMix`；
  - 落石/烧灼音效在晚加入时不重播；核心暗区 `DarknessBox` 使用 `QueryOnly` 保证 Chaos 局部后处理体积生效；离区必停 `FrictionAudio`、`MutationFlashLight` 关闭体积雾散射、结算 `Finished` 后全端关闭 `Tick`；`MineCavernProgressionSubsystem` 同步 `bEventResolved` 时不解开怪物锁门。
