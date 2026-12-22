# 树篱迷宫主线与真结局支线剧情定案 · 工程开发计划

> **登记日期**：2026-12-21（2026-12-22 完成「定神熏香油」3-LOD 瓶模/7 步炼金/SAN 减伤/手记卷四、圣泉白鸢尾 V2 + 大过渡房圣泉水渠、**Phase 3C 女祭师圣洁青光态/友军助战 AI/破结界/2.15s 消散/真结局秘宝库**、「秘陵祭卫重铠」Stage 1 高模母版 V3，以及全对话收尾联机/性能/Nanite 终检，编链写入 `UnrealEditor-FPSGAME.dll`〔`2026-12-22 21:13:54`，`BUILD_EXIT=0`，`OUR_STALE=0`〕）  
> **当前状态**：**Item 1 + Phase 1 + Phase 2 + 定神熏香油/圣泉白鸢尾/大过渡房水渠全链路 + Phase 3C（女祭师友军助战 AI 与真结局演出/发奖闭环）+ 收尾 P0 排雷全部落地**；当前按用户指令**暂停于 Phase 3A/3B 怪物与「秘陵祭卫重铠」装备开发（下个会话继续）**：① **装备 `PriestessGuardSet20261222`（「秘陵祭卫重铠」）** 已完成 V3 概念/三视图与 **Stage 1 Blender 5.1 高模精修母版 V3（`3,394,534` 面 / 416 件 / 5 独立组件）**，待拍板后推进 Stage 2 游戏化入库与玩家 7 步防具接入；② **Phase 3A「祭师守卫」** 与 **Phase 3B「黑暗大祭师」** 外模/动作/AI 留待下个会话替换占位（`HedgeMazeProgressionSubsystem.cpp:1121` 与 `:468` 已预留直插口）。  
> **关联工程入口**：  
> - 迷宫生成与房间目录：`Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.{h,cpp}` · `Content/ColdSteelData/hedgemaze_catalog.json`  
> - 进度与首领子系统：`Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.{h,cpp}`  
> - 随机事件节点与池路由：`Source/FPSGAME/Dungeons/DungeonRandomEventNode.{h,cpp}` · `Source/FPSGAME/Dungeons/DungeonEventPoolRouter.cpp`  
> - 离地牢掉落与重置：`Source/FPSGAME/UI/ColdSteelProfilePawn.cpp`（`IsDungeonExitDropItem`）· `Source/FPSGAME/Dungeons/DungeonRoomSubsystem.cpp`  
> - 方尖碑庭院领主档案：`Docs/Monsters/ObeliskCourtLordsConcept20261220.md` · `Source/FPSGAME/Monsters/{LoadbearerLord,ShadowWidowLord}.{h,cpp}`  
> - 炼金系统与手记：`Source/FPSGAME/Building/AlchemySystem.{h,cpp}` · `Content/ColdSteelData/alchemy-recipes.json`  
> - 矿洞友军助战与隐藏首领范式参考：`Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.{h,cpp}`

---

## 1. 世界观与正式剧情定案

### 1.1 前史设定（已融合自洽微调）
1. **领地与黑魔法**：树篱迷宫是**黑暗大祭师**的领地。大祭师痴迷于控制他人心智的黑魔法，但必须借助**方尖碑**放大共鸣才能产生显著效果，且对常人具有**极强且几乎不可逆的心智摧毁副作用**。
2. **暗中阻挠与血祭**：大祭师下属的**女祭师**反对该实验，暗中阻挠仪式却最终败露。大祭师将其儿子捉去作为实验品血祭；女祭师的忠实信徒冒死盗出遗骸，仓促藏匿于迷宫落叶深处（对应事件 **`strangeLeafPile` · 奇怪的落叶堆**）。
3. **囚禁控心与清醒之机**：女祭师被囚禁于**三路汇聚中庭（`HM_HubConv`）**的中央方尖碑下长期承受精神控制（狂化态对应 **`AShadowWidowLord` · 碑影圣母**）。因她在被捕前曾长期微剂量试服自研的安魂药草且精通秘仪，神智仅被锁死在幻境边缘而非彻底崩毁；借助高浓度**「定神熏香油」**可短暂斩断方尖碑共鸣、唤回其本我神志（真结局助战胜利后亦可因长期侵蚀而油尽灯枯、化光安息，既守住「不可逆」悲剧调性，又复用矿洞安娜战后消散演出）。
4. **藏方于槽**：被捕前，女祭师将定神熏香的配方藏匿在荒废石槽中（对应事件 **`witheredLanternTrough` · 枯树悬灯石槽**）。
5. **守门刑徒与真身现世**：**负碑刑徒（`ALoadbearerLord`）**是大祭师早期彻底失智的「首席守门刑徒」，常年镇守 **`HM_Boss`（荆棘圣泉王庭）**；黑暗大祭师本体平时隐匿在圣泉背后的方尖碑结界深处操控迷宫。唯有女祭师恢复清醒并得知儿子已在月光骸骨庭院入土为安后，才会斩断心结、以自身祭礼血契反向震碎隐匿结界，强行逼出**黑暗大祭师**现身王庭（取代负碑刑徒）并与玩家并肩作战。

### 1.2 玩家流程与三态闭环

```mermaid
flowchart TD
    Start["进入树篱迷宫 (HM_Camp00)"] --> EventTrough["事件 #17: 枯树悬灯石槽<br/>(witheredLanternTrough)"]
    EventTrough -->|"获取配方 · 永久写入角色存档"| Craft["回村庄/家园 制药台<br/>熬制并装瓶「定神熏香油」"]
    Craft --> ReEnter["携带「定神熏香油」重入树篱迷宫<br/>触发当局保底: 必含 T1 + 奇怪的落叶堆"]

    Start --> StateA["态 A · 未携带/未点燃熏香"]
    StateA --> HubHostile["HM_HubConv 三路汇聚中庭<br/>击杀狂化女祭师 (碑影圣母)"]
    HubHostile --> BossA["HM_Boss 荆棘圣泉王庭<br/>最终 Boss: 负碑刑徒"]

    ReEnter --> HubCenser{"HM_HubConv 方尖碑香钵<br/>点燃定神熏香油<br/>(支持战前与战中打断狂化)"}
    HubCenser -->|"消耗熏香油 · 女祭师进入和平态"| Peace["女祭师和平态<br/>对话揭示线索 + 大地图标出落叶堆与 T1<br/>三路通道保持畅通可自由折返"]

    ReEnter -.->|"提前探索 (先葬后熏兼容)"| Leaf["事件 #5: 奇怪的落叶堆<br/>获得「女祭师之子遗骸」<br/>(离地牢自动掉落并随重置销毁)"]
    Peace -.->|"循线索折返 (先熏后葬主推)"| Leaf
    Leaf --> T1["T1 主题房: 月光骸骨庭院<br/>1 座主石棺 Actor 交互安葬"]

    Peace -->|"态 B · 仅和平未安葬直接进王庭"| BossB["HM_Boss 荆棘圣泉王庭<br/>最终 Boss: 负碑刑徒<br/>(女祭师留守中庭不参战)"]
    T1 -->|"态 C · 已和平 + 已安葬"| BossC["HM_Boss 荆棘圣泉王庭<br/>隐藏最终 Boss: 黑暗大祭师<br/>女祭师作为友军并肩助战"]
```

---

## 2. 已拍板的核心系统规则（锁定不变）

| 规则维度 | 拍板结论 | 代码落点与说明 |
|---|---|---|
| **持久化与重玩粒度** | **药品设计图道具学习后永久解锁配方**（参考装备/改造件设计图，事件发放绿色腰线设计图道具，背包右键/双击消耗一卷永久习得，重复可售）；**熏香消耗 / 遗骸获取 / 石棺安葬 / 女祭师和平态按局重置** | 新增 `AlchemyPlans`（`Source/FPSGAME/Items/AlchemyPlans.{h,cpp}`），绿绳腰线资产 `MI_AlchemyGreen` + `Icons/WovenScroll/alchemy_blueprint_green.png`；首款已落地 `alchemy_plan_brew_calming_incense_oil`（`药品设计图·定神熏香油`）。 |
| **地牢道具离场掉落销毁** | 统一复用现有机制作用于地牢事件物（`horrific_eyeball`、`priestess_son_remains` 等）：**离开地牢自动掉落地牢地面，地牢无人后随地牢重置销毁**；`calming_incense_oil`（村里炼金成品）离场**不掉落** | `UColdSteelStatusModel::IsDungeonExitDropItem()`（`ColdSteelProfilePawn.cpp:641`）已支持物品 ID 匹配与 `drop_on_dungeon_exit: true` JSON 标记，直接接入即可。 |
| **主题房与事件联动保底** | ① **结构强联动（无条件）**：任意一局只要随机事件池抽中 `strangeLeafPile`（奇怪的落叶堆），二阶段固定点求解器 **100% 自动拉入 `T1 HM_Theme_Ossuary`（月光骸骨庭院 · 主石棺）**，彻底杜绝「拿到遗骸却无石棺可葬」断链；② **携熏香保底**：任意进入队友携带 `calming_incense_oil` → 强制锁定 `T1` + `strangeLeafPile`；③ **未学配方保底**：任意队友未学配方且未携设计图/熏香 → 强制锁定 `witheredLanternTrough`；④ **`T3` 自然轮转 + 大过渡房水渠补刷圣泉白鸢尾**：`T3 HM_Theme_SunkenFountain` 保持自然 6/8 轮转不强绑定，同时在三路较大（`6×5` / `6×6`）过渡庭院嵌入 T3 同款下沉矩形圣泉石渠（每局 4~6 间、每渠 3 株、全图额外 12~18 株可采 `sunken_spring_iris`）；旗标附带 `OnRep_SeedGuarantees` 联机 1:1 确定性同步 | `SolveLayout()` 2-Pass 固定点 + 隔离 `PinRng` + 矩形石渠零冲突求解器（[HedgeMazeDungeonGenerator.cpp](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp)）；已通过 400 局无头压测零冲突 + UE 5.8 D3D12 实拍验证。 |
| **动线与双向顺序兼容** | 同时支持「先熏后葬（主推）」与「先葬后熏」；`HM_HubConv` 和平后三路入口门畅通可折返；女祭师和平对话后在大地图高亮标记 `strangeLeafPile` 与 `T1` 位置 | `HM_HubConv` 仅在狂化开战时落闸，和平转态瞬间全闸升起并向全队推送地图标记与任务目标更新。 |
| **最终 Boss 三态因果** | **态 A（未用熏香）**：击杀狂化女祭师 → 战负碑刑徒；**态 B（仅和平未安葬）**：女祭师留守不参战 → 仍战负碑刑徒；**态 C（和平 + 安葬）**：女祭师破结界逼出**黑暗大祭师**并友军助战 | 由 `UHedgeMazeProgressionSubsystem` 服务端权威判定 `bPriestessPacified` 与 `bSonBuried` 决定 `HM_Boss` 刷怪分支。 |
| **制药台装瓶形态** | 命名为「定神熏香油 / 安魂香瓶」（`calming_incense_oil`），**100% 复用现有制药台熬煮→装玻璃瓶流程与 3D 动作**，到达 `HM_HubConv` 香钵处点燃化作熏香 | 零修改制药台 3D 骨架动画；补齐炼金系统「配方锁定/解锁」机制与《炼金手记》V2 第 12 页/隐藏插页。 |
| **事件选项来源** | 「奇怪的落叶堆」重新设计事件选项，「枯树悬灯石槽」补齐正式选项——**均等待用户后续提供设计表格后严格按表开发** | 本阶段先定义事件产出/触发接口契约，数值、检定档位与文案待表格交付后精确落盘并同步 Excel。 |
| **联机边界与 T1 石棺** | ① `HM_HubConv` 方尖碑香钵**支持战前及战斗中随时点燃熏香油打断狂化转和平**（防队友抢先开怪锁死）；② 剧情状态全队权威复制（兼容中途加入/重连）；③ `T1` 仅将 **1 座主石棺**改为可交互 Actor（带微光与铭文），其余 2 座保留静态 HISM | 服务端 `HasAuthority()` 校验背包并扣除道具，结果广播至全队与 `Rep*` 同步字段；DedicatedServer 零视效开销。 |

---

## 3. 分阶段开发计划（Phase 1 → Phase 2 → Phase 3）

### Phase 1：树篱迷宫主线闭环（`HM_HubConv` + `HM_Boss` + 秘宝库通关）
> **目标**：把当前已完工但仅接在 F6 的 `AShadowWidowLord`（碑影圣母）和 `ALoadbearerLord`（负碑刑徒）正式接入树篱迷宫，跑通「普通路线完整通关 + 秘宝库发奖 + 撤离传送」闭环。

1. **`HM_HubConv`（三路汇聚中庭）门禁与领主战接入**
   - [HedgeMazeDungeonGenerator.cpp](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp)：在门禁规划（`L1546+`）为 `convergence_hub` 补齐 4 个入口门铁闸角色（3 路入口 `Entry-Only` + 通往王庭的 `Exit` 门初始封锁或开战落闸），并预留中央方尖碑前「香钵交互点」锚点。
   - [HedgeMazeProgressionSubsystem.{h,cpp}](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp)：接入 `HM_HubConv` 区域入场检测、黑烟生成 VFX/SFX、刷出 `AShadowWidowLord`（狂化女祭师）、击杀后抬闸放行 `HM_Boss` 走廊。
2. **`HM_Boss`（荆棘圣泉王庭）主线 Boss 战与 `HM_TreasureVault` 闭环**
   - [HedgeMazeProgressionSubsystem.{h,cpp}](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp)：接入 `HM_Boss` 遭遇战状态机（预留 `EHedgeMazeBossRoute::NormalLoadbearer` / `TrueDarkHighPriest` 分支口）：
     - 当前先接通普通线：入场锁 `BossEntry` 铁闸 → 固定锚点 `E_BossSpawn` 刷出 `ALoadbearerLord`（负碑刑徒）→ 击败后升起 `BossEntry` 与 `BossVaultLock` 铁闸 → 解锁 `HM_TreasureVault` 领主宝箱与返回营地/主城传送门。
   - 同步更新 `UHedgeMazeProgressionSubsystem` 左上角 HUD 追踪与 J 键日志状态（区分汇聚中庭领主、王庭领主、秘宝库各阶段）。
3. **Phase 1 验收门禁**
   - `FPSGAMEEditor` 零错编译；单机 + 联机（Listen/DedicatedServer）无头验证：`HM_HubConv` 落闸/刷碑影圣母/击杀开闸、`HM_Boss` 落闸/刷负碑刑徒/击杀开 `HM_TreasureVault` 宝箱、无人重置后零残留 Actor。

---

### Phase 2：真结局支线解锁链（炼金解锁 + 两事件 + T1 石棺安葬 + 女祭师和平与线索）
> **目标**：打通从「枯树悬灯石槽得配方 → 制药台熬定神熏香油 → 带熏香保底进图 → 方尖碑香钵和平女祭师 → 落叶堆得遗骸 → `T1` 主石棺安葬 → 触发 `bTrueBossRoute` 标记」的完整支线数据流与联机闭环。

1. **炼金系统配方锁定/解锁机制 + 药品设计图道具体系 + 《炼金手记》V2 扩展**
   - **已完成底座（2026-12-21）**：已新建 `AlchemyPlans`（绿色腰线 `MI_AlchemyGreen` + `Icons/WovenScroll/alchemy_blueprint_green.png`）、接入背包/夹层右键与双击学习、联机 `LearnCraftPlan` 权威同步、世界掉落 3D 绿绳卷轴、商店出售、F6 刷取，并在 `UColdSteelAlchemySystem` / 制药台 UI / 《炼金手记》接入 `requiresUnlock` 锁态过滤，同时落地首款道具 **`alchemy_plan_brew_calming_incense_oil`（药品设计图·定神熏香油）**。
   - **Phase 2 待补项**：在 [items.json](file:///d:/FPS3D/FPSGAME/Content/ColdSteelData/items.json) 与 [alchemy-recipes.json](file:///d:/FPS3D/FPSGAME/Content/ColdSteelData/alchemy-recipes.json) 新增成品 `calming_incense_oil`（定神熏香油，不加离地牢掉落标记）与配方 `brew_calming_incense_oil`（`"requiresUnlock": true`）、地牢事件道具 `priestess_son_remains`（女祭师之子遗骸，加入 `IsDungeonExitDropItem()` 离地牢自动掉落列表），并补齐《炼金手记》V2 第 12 页/隐藏插页与插画。
2. **携带熏香保底生成与大地图线索标记**
   - [HedgeMazeDungeonGenerator.cpp](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) / `DungeonEventPoolRouter.cpp`：开局检测进入队伍是否携带 `calming_incense_oil`（以及是否尚未解锁熏香配方），触发保底规则：
     - 携带 `calming_incense_oil` → 强制选入 `T1 HM_Theme_Ossuary`，强制事件池纳入 `strangeLeafPile`；
     - 若全队均未学会熏香配方 → 可选保底纳入 `witheredLanternTrough`（加快玩家首次发现节奏）。
   - 地图 UI 扩展：女祭师和平对话完成后，向客户端同步高亮标记 `strangeLeafPile` 所在过渡房与 `T1` 房间图标。
3. **两大随机事件正式内容接入（已按 2026-12-21 更新表格与最新拍板定稿）**
   - **`witheredLanternTrough`（#17 枯树悬灯石槽 · 金灯）**：
     - 选项 1 `简单搜索`（T3 敏捷，Lv20 75%）：成功得随机特殊品质配件设计图 ×1（全解锁保底 800 灵魂）；失败受 `5%` 最大生命伤害 + `5` 层流血；
     - 选项 2 `深入搜索`（无检定 · **四段渐进式强搜链，扣血允许真死**）：第 1/2/3 次分别受 `5% / 10% / 15%` 最大生命伤害且一无所获并询问是否继续/收手，坚持至第 4 次发放道具 **`药品设计图·定神熏香油（alchemy_plan_brew_calming_incense_oil）×1`**（非直接解锁配方，由玩家在背包使用学习，已学重复可在商店出售）；
     - 选项 3 `暂且离开`。
   - **`strangeLeafPile`（#5 奇怪的落叶堆 · 红灯）**：
     - 选项 1 `伸手探入旋涡叶穴`（T3 体质，Lv20 75%）：成功得 `200` 魔法粉尘；失败失去 `20` 点 SAN + `10%` 最大生命伤害；
     - 选项 2 `直接往下跳`（无检定 · **游离封闭密室战斗**）：传送至**不连通树篱迷宫主体的封闭石砖房**（沿用隐藏房间构建方式与相同石砖材质；**探寻寻路与大地图均不揭露该密室，并同步确保隐藏通道守卫石门房间同样不揭露**）；房间内迎战**「祭师守卫」（后续开发，Phase 2 先建密室建筑+传送+返回出口+联机增援/团灭封口逻辑与占位测试怪）**；获胜获得 `女祭师之子遗骸` 并开启单向返回主迷宫通道；
     - **密室联机持续增援规则（已拍板）**：只要密室中**仍有存活玩家存在**，未参战队友或阵亡于女神像复活的玩家均可再次跑到原「奇怪的落叶堆」交互进入持续增援；仅当密室中**全员团灭（无人存活）**时全员在女神像复活且本局封口不可再入；
     - 选项 3 `绕道避开，暂不触碰`。
4. **`T1 月光骸骨庭院` 主石棺可交互 Actor**
   - 将 `T1` 角落 3 座 `SM_HM_T1_BrokenSarcophagus` 中的 **1 座主石棺**由静态 HISM 拆出为可交互 Actor（`AHedgeMazeOssuarySarcophagus` 或事件节点子类），附带微弱月光/青光提示与碑文。
   - 交互逻辑（Server 权威）：
     - 无遗骸时：展示石棺碑文与隐约线索；
     - 背包携带 `priestess_son_remains` 时：消耗遗骸 → 播放安葬对话、光效与音效 → 在 `UHedgeMazeProgressionSubsystem` 标记 `bSonBuried = true`（复制到全队）→ 更新 HUD / 若女祭师已和平则推送「女祭师已动身前往荆棘圣泉王庭」通告。
5. **`HM_HubConv` 方尖碑香钵交互 & 女祭师和平态**
   - 在 `HM_HubConv` 中央方尖碑前生成「方尖碑香钵」可交互 Actor：
     - 战前或**战斗中任意时刻**，背包携带 `calming_incense_oil` 的玩家互动 → Server 扣除 1 瓶 → 播放青烟弥漫与方尖碑暗影退散 VFX/SFX → 立即中断 `AShadowWidowLord` 敌对 AI、清仇恨、切换无敌和平态 → 全部门闸升起可自由折返。
     - 和平女祭师开放对话交互：讲述前史与儿子线索（并点亮地图标记）；若玩家已先安葬再和平，直接衔接出真结局集结台词并开启 `bTrueBossRoute = true`。
6. **Phase 2 验收门禁**
   - 覆盖全部 4 条路径无头/联机验通：① 拿配方→跨局回村制药→带熏香进图验证 100% 含 `T1`+`strangeLeafPile`；② 队友 A 先开怪 + 队友 B 战中点香钵强行和平；③ 「先熏后葬」与「先葬后熏」双向均可置位 `bTrueBossRoute`；④ 携遗骸离地牢自动掉落、地牢无人后重置销毁。

---

### Phase 3：隐藏最终 Boss「黑暗大祭师」与女祭师友军合流
> **目标**：完成隐藏最终 Boss「黑暗大祭师」与封闭密室怪「祭师守卫」全流程美术/程序生产，并实装女祭师友军助战 AI，完成真结局最终决战闭环。

1. **Phase 3C · 女祭师友军助战 AI、王庭破结界与真结局秘宝库（✅ 已交付，2026-12-22）**
   - **外观与零显存开销圣洁青光态**：复用 `AShadowWidowLord` 骨骼与动作，新增零贴图 Fresnel 叠加母材 `M_SW_SacredTealOverlay` + 3 枚猩红泪槽切孔雀石玉环 `M_SW_Malachite0..2` + 头顶光轮/升腾光粒与玉青日晷光带（`+0 MB` 显存）。
   - **友军助战 AI 与零友伤**：移除 `"Enemy"` 标签、注册 `MonsterTargeting::RegisterPlayerAlly`、`IsValidSpellVictim`/`GatherSpellAreaVictims` 严锁敌方 Boss、`FPSFireballProjectile` 友方穿透玩家直击 Boss、每 14 s 为存活玩家脉冲 `+8 SAN`、对 Boss 伤害具 `0.45×` 抗性。
   - **态 C 演出与真结局发奖**：进入 `HM_Boss` 清理中庭旧女祭师零重影，在安全锚点（距喷泉 ≥460 cm、距门 ≥200 cm、距 Boss ≥420 cm）延迟生成友军女祭师并触发 `1.95 s` 破结界光环/碎晶演出；`SpawnStageBossActorAuthority` 预留 1 行 3B 黑暗大祭师直插口（当前由 `HedgeMaze.TrueEndingBossPlaceholder` `+35%` HP 占位跑通全流程）；击杀 Boss 后 `1.25 s → 2.15 s` 触发 `M_CAV_LostSpellbook_Dissolve` 化光安息消散；`HM_TreasureVault` 自动升级 `EMineCavernRewardChestProfile::HedgeMazeTrueBoss`（必掉传奇武器改造件设计图 + `2×` 圣泉白鸢尾 + `10×` 强化石 + `500×` 魔尘 + 高阶耗材），同步清理秘宝库中央金币堆遮挡。
2. **Phase 3A · 封闭密室怪「祭师守卫」× 复用男体防具「秘陵祭卫重铠（`PriestessGuardSet20261222`）」（⏸️ 2026-12-22 暂停交接，下个会话继续）**
   - **定位与双用途设计**：复用 `SK_Jason_Base`（342 骨男体），打造 5 件独立可拆重铠套装（头盔 / 胸甲+罩袍 / 腿甲 / 护手 / 战靴），**既作为「奇怪的落叶堆」封闭密室 `HM_LeafVortex_Vault` 精英怪「祭师守卫」的护甲外观，也面向玩家做成 5 件可装备防具套装**（接入 `ue5-armor-set-workflow` 7 步）。
   - **已完成（本会话定稿交付）**：
     - V3 概念定稿与四面三视图（封闭哥特萨勒特面甲 + 42 支灰色冠羽 + 汇流房海绿水晶青铜项链挂胸 + 4 叠片胯甲 + 深炭灰金绣战裙）：[Concept_V3.jpg](file:///F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Concept_V3.jpg) · [Turnaround_V3.jpg](file:///F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Turnaround_V3.jpg)
     - **Stage 1 · Blender 5.1 高模精修母版 V3（3,394,534 评估三角面 / 416 对象 / 5 独立集合 `01_Helmet_HP`..`05_Boots_HP`）**：[PriestessGuard_V3_HighPoly_Master.blend](file:///F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/HighPolyV3/PriestessGuard_V3_HighPoly_Master.blend) · 源码 `Tools/PriestessGuardSet/HighPolyV3/{hp_core,hp_part1_helmet,hp_part2_cuirass_and_arms,hp_part3_legs_gauntlets_boots,hp_build_and_render}.py` · 9 机位 Cycles 审片板 [HighPolyV3](file:///F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/HighPolyV3/)
     - 资产卫生清理：早期未过审的 V2.1 `60` 份 `.uasset`（`415.47 MiB`）已从 AlwaysCook 目录完整同盘归档至 `F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Archived_V21_UE5_UAssets/`，零残留引用。
   - **下个会话待续步骤**：
     1. 装备 Stage 2：确认 V3 高模形态（或局部微调）→ 分 5 件低模重拓扑 → Cycles 真高模→低模 4K PBR 烘焙 → `Robust Weight Transfer 1.2.0` 342 骨绑权 → `Newton VBD` 垂褶 + UE 5.8 `Chaos Cloth` 罩袍 → 3 级 LOD → UE 5.8 入库与 D3D12 实拍；
     2. 玩家装备 7 步接入：按 `ue5-armor-set-workflow` 补齐属性/强化、2D 背包图标、浮窗、配方、裁剪剪影与图册收录；
     3. 怪物接入：在 `SK_Jason_Base` 上装配成套重铠，补齐武器/战斗动作/AI，替换 [HedgeMazeProgressionSubsystem.cpp](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp#L1121) 中 `HM_LeafVortex_Vault` 的 `AChainWatcherMonster` 占位测试怪。
3. **Phase 3B · 隐藏最终 Boss「黑暗大祭师」（⏳ 待开发，下个会话排期）**
   - 概念设计与三视图评审 → 3D 骨骼模型 / 4K PBR 材质 / 多级 LOD / 死亡演出 → 60fps 战斗动作集 → 特效与 48kHz 音效 → 新建 `ADarkHighPriestBoss` 并在 [HedgeMazeProgressionSubsystem.cpp](file:///d:/FPS3D/FPSGAME/Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp#L468) 的 `SpawnStageBossActorAuthority()` 一行替换 `TrueEndingBossPlaceholder`。
4. **Phase 3 验收与 2026-12-22 收尾排雷记录**
   - Phase 3C 已通过 UE 5.8 D3D12 SM6 5 视角实拍与 22 项状态机验收；2026-12-22 收尾终检再补齐 4 项 P0 修复（密室传送/返回远端客户端 `ClientSetRotation` 朝向同步、`SM_HM_SpringRill_Water` LOD1/LOD2 全槽雨天动态水升级、`AShadowWidowLord::Tick` 友军每 14 s SAN 脉冲与消散渲染态防抖、2 份资产重导入脚本对齐），编链 `BUILD_EXIT=0`（`DLL_TIME 2026-12-22 21:13:54`，`OUR_STALE=0`），`runtime_tested=false`；待 3A/3B 完成后补跑三态实机联机压测。

---

## 4. 关键拍板与待开发清单

1. **「定神熏香油」原料配方（✅ 已拍板并全链路落地）**：`纯净基液 ×1 + 圣泉白鸢尾 ×1 + 复合稳定剂 ×1`，已完成 3-LOD 正式瓶模、7 步制药台小游戏、50% SAN 回复 + 5 分钟 25% SAN 减伤闭环、《炼金手记》卷四与大过渡房圣泉水渠补刷点。
2. **女祭师和平/助战态外观（✅ 已拍板并落地 Phase 3C）**：复用 `AShadowWidowLord` 切圣洁青光态（`M_SW_SacredTealOverlay` + 孔雀石玉环 + 头顶光轮）。
3. **「秘陵祭卫重铠（`PriestessGuardSet20261222`）」装备开发（⏸️ 暂停于 Stage 1 高模母版 V3）**：高模母版 `3,394,534` 面已落盘，下个会话推进 Stage 2 游戏化入库 + 玩家 7 步装备接入。
4. **后续待制作新怪（⏳ Phase 3A / 3B）**：封闭密室精英怪**「祭师守卫」**（装配秘陵祭卫重铠替换 `AChainWatcherMonster` 占位）与王庭隐藏最终 Boss **「黑暗大祭师」**（替换 `TrueEndingBossPlaceholder`）。
5. **前序 2 个待填选项表的树篱迷宫随机事件（⏳ 待用户提供事件设计表）**：`#15 thornWheelbarrow`（荆棘独轮车）与 `#16 gargoyleFountain`（石像鬼喷泉）——模型、Nanite/LOD、碰撞、水体/喷泉效果及过渡房刷新锚点均已入库验收，正式选项/判定档位/奖励待表落地。
