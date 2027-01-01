# 枪店个人修炼支线：「枪械组装（M1911）」玩法合同与台词设计案

> **状态**：已完成六步教学闭环与五层屏幕 UI 引导升级，并通过 V4.2 `FPSGAMEEditor Win64 Development` 实际编译链接与原子发布（2026-12-30，回执 [build_receipt_r2.json](../../Work/GunsmithAssemblyQuest_20261228/build_receipt_r2.json)，批次 `0639341930613595290-df07dd581103456996e8d5b2c1855f79`，非复用实链 `116/116`、`LinkActual=Seeded`、`LinkFallback=false`、`IntegrityState=Verified`、`CheckedObjects=2426`、`PublishedSlot=green`、`OUR_STALE_COUNT=0`；未启动编辑器运行实机/联机测试 `runtime_tested = false`）
> **对标范式**：严格 1:1 参照铁匠修炼（`BlacksmithApprenticeship` / `BlacksmithLessonText.h`）与木工修炼（`CarpenterApprenticeship` / `CarpenterLessonText.h`），遵守 [任务与目标标准工作流](../../TASK-WORKFLOW.md) 与 [世界观总纲：「十字路口」与「通道崩溃」](../Gameplay/world-lore-transit-plane-20261128.md)。
> **真实玩法对齐**：直连现役 `UGunAssemblySystem`（[gun-assembly.json](../../Content/ColdSteelData/gun-assembly.json) 配方 `assemble_m1911` → 产物 `ue_m1911`）。

---

## 1. 玩法合同（严格对齐 `TASK-WORKFLOW.md §1`）

| 合同字段 | 正式定义 |
|---|---|
| **任务 ID** | `village.gunsmith.apprenticeship`（`GunsmithApprenticeship::TaskId`） |
| **显示标题 / 区域** | 标题：`枪械组装` / 区域：`村庄枪店`（日志内显示 `个人修炼 · 村庄枪店`） |
| **实例 ID** | `ThisProfile`（拥有者角色档案 ID；若触发重置则附加 `CampfireWorldReceipts["village.gunsmith.apprenticeship.reset"]` 修订号，确保完成划线动画隔离） |
| **目标 ID（6 步）** | ① `learn`（学习「制作图纸·M1911」）、② `materials`（前往枪店一楼枪械工作台备料开台）、③ `assemble`（安装 5 件 M1911 组件：套筒/弹匣/击锤/扳机/解脱杆，实时计数 `0/5 → 5/5`）、④ `calibrate`（完成五组跟随校准，实时计数 `0/5 → 5/5`）、⑤ `finish`（领取亲手组装的 M1911 并收下赠弹）、⑥ `ammo_wheel`（装备 M1911、认识弹药袋无限叠加机制，长按 `[R]` 弹出弹药轮盘切换弹种完成出师） |
| **触发前置与范围** | **前置**：村庄已修复「修复枪店」（前置：修复水晶 → 重建铁匠铺 → 修复枪店）；玩家与枪匠交谈选择 **`枪械组装`** 接取。<br>**适用范围**：**个人角色档案任务**（同铁匠/木工/厨艺修炼，每名玩家独立进度，不锁队友、可跨世界保留）。 |
| **真实进度来源** | `FColdSteelProfile::GunsmithApprenticeshipStage` + `FColdSteelProfile::GunAssemblyJob` + `FColdSteelProfile::DesignFolioEntries`；由 `UGunAssemblySystem` 的权威事务（`Start` / `Install` / `Finish` / `Claim` / `Discard`）与 `EquipmentPlans::Use` 在提交前原子更新，HUD/对话纯读快照。 |
| **教学材料与去重** | 接取时由 `ApprenticeMaterials::Grant` 单事务幂等发放（去重收据键 `village.gunsmith.lesson.materials.v1`）：<br>• **装配组件盒 ×1**（`search_assembly_component_box`）<br>• **精密机件组 ×1**（`search_precision_mechanism`）<br>• **铁锭 ×6**（`ironIngot`，严格对齐 `assemble_m1911` `metal_count: 6`）<br>• 若未学会 `craft_plan_assemble_m1911` 且背包无卷轴：同事务发 **`制作图纸·M1911 ×1`**<br>• 若未领过《装备与武器设计图册》且已完成新手教程：沿用三师共享 `EquipmentFolio::Receipt` 免费附赠 1 本（已领过不重复发放） |
| **阶段状态机** | `NotStarted (0)` → `Materials (1)`（未学图显示 1/6「学习图纸」，已学图显示 2/6「备料开台」）→ `Assembling (2)`（3/6 装件 `0..4/5`）→ `Calibrating (3)`（4/6 五组校准）→ `Finish (4)`（5/6 成品待领）→ **`AmmoWheel (6)`**（6/6 出师前终课：认识弹药袋并长按 R 轮盘切弹；枚举值置 6 以 100% 兼容旧档 `Complete = 5`）→ `Complete (5)`（成功切换 `.45 ACP` 弹种并压弹后出师） |
| **容错与异常回退** | ① 中途取消/拆毁 M1911 工件：沿用工作台既有规则（实付材料各退一半、零头舍去），阶段自动回退至 `Materials`，教学材料不重复发放；<br>② 若工作台上正放着另一把非 M1911 枪械工件，或重置前遗留旧 M1911（以 `PriorWorkpieceKey` 隔离）：任务提示「先处理台上旧工件，再选 M1911 开始拼装」；<br>③ 背包空间不足：领取材料或成品时事务完整回滚并保留工件/领料资格，零吞料；<br>④ 第 6 步若玩家意外消耗/焚毁掉第二种 `.45 ACP` 弹药导致无法切换，回找枪匠可一键免费补领试手 `+P` 弹药，防软锁。 |
| **出师前双弹种赠礼** | 成功领取教学 M1911（`Finish → AmmoWheel`）时，在 `UGunAssemblySystem::Claim` 同一权威存档事务内调用 `Model->AddAmmoToState` 发放 **`.45 ACP FMJ × 40`（绿阶标准弹）+ `.45 ACP +P × 14`（蓝阶强化穿透弹）**，**直接进入「弹药袋」（无限叠加、不占普通背包格）**，以去重收据键 `village.gunsmith.lesson.ammo.v1` 防重发；联机经 `QueueInventoryReply` 的 `PouchDelta` + `SendPistolAmmo()` 自动同步。随后装备 M1911 并通过长按 `[R]` 弹药轮盘（或弹药袋切换）完成一次 `.45 ACP` 换弹切换，在单机 `CommitAmmoSwitch` / 联机 `TickPistolAuthority` 权威提交并触发 `AmmoWheel → Complete` 与「出师 · 枪械组装」金卡横幅。 |
| **生命周期与联机** | 跨读档、跨地图永久保存在个人角色档案；联机由服务器权威校验并经 `ClientGunsmithLesson(ProfileId, StageValue)` RPC 同步至拥有者客户端；客机无法伪造进度，专用服零 UI 开销。 |

---

## 2. 任务线走向图

```mermaid
flowchart TD
    Pre["前置: 修复水晶 -> 重建铁匠铺 -> 修复枪店\n枪匠开业并启用一楼枪械工作台"]
    Pre --> Talk["枪匠对话主菜单新增: 3 枪械组装\n聆听 6 节精简教学讲解并点击「接取并领料」"]
    Talk -->|"原子发放: 装配组件盒x1 + 精密机件组x1 + 铁锭x6\n(+ 制作图纸·M1911 + 未领则赠设计图册)"| S1["阶段 1 · 学习配方\n背包右键使用「制作图纸·M1911」\n(高亮卷轴提示; 若已学过自动跳过)"]
    S1 --> S2["阶段 2 · 前往枪械工作台\n枪店一楼对工作台按 E -> 选 M1911 与金属锭 -> 开始拼装"]
    S2 --> S3["阶段 3 · 散件拼装 (0/5 -> 5/5)\n左键拖放 + Q/E旋转 + 滚轮微调\n依次装妥: 套筒 / 弹匣 / 击锤 / 扳机 / 解脱杆"]
    S3 -->|"5件装妥自动切入"| S4["阶段 4 · 五组持稳校准 (0/5 -> 5/5)\n长按鼠标左键, 准星持续跟随移动圆圈\n每组跟随 5 秒, 决定最终工艺评分"]
    S4 -->|"五组完成自动保存成品"| S5["阶段 5 · 领取成品\n按 Enter 返回工作台 -> 点击「领取成品」\n亲手组装的 M1911 入包 (提示弹匣为空需自行装弹)"]
    S5 --> Done["出师完成 (Complete)\n任务栏划线留档 · 随时可回枪匠重温要点"]
    S3 -.->|"中途取消工件(退一半实付料)"| S2
    S4 -.->|"中途取消工件(退一半实付料)"| S2
```

---

## 3. 枪匠对话与教学全套文案设计（贴合枪匠性格与「十字路口」世界观）

> **角色声线校准**：沿用现役枪匠（壮实干练中年匠人，胸口插黄铜小锤、重实用与手感、不浮夸说教），并自然呼应「十字路口立不住现代化兵工厂、好枪靠旧商队机件与手工装配校枪」的世界观设定。

### 3.1 枪匠主菜单与问候微调（对齐铁匠 / 木匠四项结构）
- **枪匠主选项栏**（由 3 项扩展为 4 项，与铁匠/木匠完全同构）：
  1. `购买枪械`
  2. `改造装备`
  3. **`枪械组装`**（新增，待领料/首次接取时亮金标 `✦`）
  4. `闲聊`
- **枪匠常规问候（微调 1 句自然带出新服务）**：
  > 「门刚开，枪架上的家伙都校过准星。先挑把趁手的、把随身枪械拿上台子改改配件，还是想学两手亲手组装枪械？」
- **E 交互浮窗副文案**：`交谈 · 枪械交易、改造与组装`

### 3.2 教学课堂 6 拍正文（`GunsmithLessonText.h`，结构对齐 `BlacksmithLessonText.h`）
> 按当前阶段自动跳过已完成节拍，玩家出师后重点「枪械组装」显示出师结语，支持手动翻页与 `← 上一句` 回看。

1. **拍 1 · 小标题：`选材与装配品质`（`GunsmithLessonText::Quality()`）**
   > 「十字路口立不住大兵工厂，店里能打硬仗的好枪，靠的都是把现成机件和好钢料手工装实、校稳。头一回上手，我教你从头装一把最皮实的 M1911。
   > 金属锭定底子，铁锭原样起步，换好锭最高先添 10% 伤害；拼装对位和持稳校准够稳，工艺还能再多出 15%。两头加在一起，最高能比白板高出 25%。」
2. **拍 2 · 小标题：`第一步 · 学习图纸`（`GunsmithLessonText::Learn()`）**
   > 「一套练手料我都替你配齐了：一盒装配组件盒、一组精密机件组，外加六块铁锭。要是你还没学过 M1911 的图样、身上也没卷轴，我就一并给你一卷。
   > 按 Tab 打开背包，右键使用『制作图纸·M1911』。图纸用掉并收进图册后，枪械工作台才会列出这把枪。」
3. **拍 3 · 小标题：`第二步 · 上台开装`（`GunsmithLessonText::Materials()`）**
   > 「图纸学会后，到一楼枪械工作台前按 E，选中『M1911』。
   > 第一把直接用我给的六块铁锭、装配组件盒和精密机件组就行——日后自己攒够银锭、金锭，还能挑更好的金属料提底子。选妥后点『开始拼装』。」
4. **拍 4 · 小标题：`第三步 · 散件拼装`（`GunsmithLessonText::Assemble()`）**
   > 「底架已经稳稳夹在台面上了，旁边摊着五件散件：套筒、弹匣、击锤、扳机和解脱杆。
   > 按住左键拿取零件，把圆心拖进对应的明亮安装圈里；长按 Q、E 连续旋转，滚轮微调朝向对正 0°，松开左键就能卡实落位。小件不好点可以按 Tab 轮流选中，拿错了点右键放回托位就行。」
5. **拍 5 · 小标题：`第四步 · 五组持稳校准`（`GunsmithLessonText::Calibrate()`）**
   > 「五件散件全装妥，工作台就会切入校枪试稳——一共五组校准，每组先看清黄圈准备，进绿圈后按住鼠标左键，把准星稳稳套在移动圆圈里持续跟满五秒。
   > 组间会歇两秒喘口气，别急躁。准星在圈里跟得越紧，最后评出的工艺分和伤害加成就越高。」
6. **拍 6 · 小标题：`第五步 · 领取成品`（`GunsmithLessonText::Finish()`）**
   > 「五组校准走完，按 Enter 回到台面点『领取成品』。你亲手装出来的第一把 M1911，自然归你带走——记住了，刚下台的枪弹匣都是空的，出门迎敌前别忘了给它压满子弹。
   > 要是中途手滑想拆掉重来，台面会按你实付的材料退回一半，零头舍去。」

- **出师后重访台词（`Stage == Complete`）**：
  > 「那把 M1911 装得利落！套筒行程顺滑、扳机干脆，才配得上这台子。往后搜刮到新枪图纸或是好机件，随时借我这工作台开工——顺手记得常擦枪油。」

### 3.3 按钮文案、状态提示与反馈语
- **底部操作按钮**（与铁匠/木匠完全一致）：
  - 未接取：`接取并领料`（未领图册时：`领取图册与教学材料`）
  - 仅补领图册：`补领设计图册`
  - 已接取/领料后退回交谈：`返回交谈 [Esc]`
- **正文下方单行轻注（按阶段动态切换）**：
  - `NotStarted`：`从读图到亲手组装一把 M1911`
  - `Step 1 (未学图)`：`在背包右键使用「制作图纸·M1911」`
  - `Step 2 (Materials)`：`备齐装配组件盒 ×1、精密机件组 ×1、同种金属锭 ×6，前往一楼枪械工作台`
  - `Step 3 (Assembling)`：`在一楼枪械工作台拼装 M1911 五件散件`
  - `Step 4 (Calibrating)`：`完成五组持稳校准，锁定 M1911 装配工艺评分`
  - `Step 5 (Finish)`：`在枪械工作台点击「领取成品」收入 M1911`
  - `Complete`：`已完成枪械组装教学`
- **领料成功反馈（沿用 `ApprenticeMaterials::Grant` 格式）**：
  - `已放入背包 装配组件盒 × 1、精密机件组 × 1、铁锭 × 6、制作图纸·M1911 × 1。请打开背包，右键使用「制作图纸·M1911」。`

### 3.4 左上角任务追踪栏与 `[J]` 任务日志文案
- **追踪栏标题**：`枪械组装`（区域：`村庄枪店`）
- **5 条稳定步骤摘要与提示**：
  1. `learn`：`学习「制作图纸·M1911」` — 提示：`按 Tab 或 I 打开背包，右键使用「制作图纸·M1911」（若在仓库请先取回）。`
  2. `materials`：`在一楼枪械工作台开始拼装 M1911` — 提示：`对准枪店一楼枪械工作台按 E，选「M1911」与铁锭 ×6（或更高阶金属锭）开始拼装。`
  3. `assemble`：`拼装 M1911 散件`（计数 `0/5 → 5/5`）— 提示：`左键拖拽零件对准明亮安装圈，长按 Q/E 旋转、滚轮微调至 0° 松手安装（套筒/弹匣/击锤/扳机/解脱杆）。`
  4. `calibrate`：`完成五组持稳校准`（计数 `0/5 → 5/5`）— 提示：`进圈后长按鼠标左键持续跟随移动圆圈（绿色计分，黄色为准备/休息）。`
  5. `finish`：`在枪械工作台领取成品 M1911` — 提示：`按 Enter 返回台面点击「领取成品」收下亲手组装的 M1911（空弹匣需自行装弹）。`
- **日志导语（`Out.Introduction`）**：
  > 「向枪店枪匠领取练手材料与『制作图纸·M1911』，在背包右键学会配方。前往枪店一楼枪械工作台，依次完成套筒、弹匣、击锤、扳机与解脱杆五件散件的精准对位，再通过五组持稳校准，亲手装配并领取一把属于自己的 M1911 手枪。」
- **日志奖励（`Out.Reward`）**：
  > 「装配组件盒 ×1、精密机件组 ×1、铁锭 ×6（未学且未持有时附赠制作图纸·M1911 ×1）；亲手完成组装可获成品 M1911 ×1。新手教程后，铁匠、木匠与枪匠三位师傅合计赠送一本《装备与武器设计图册》。」

---

## 4. 实际代码落点清单（已实现）

| 模块 | 新增 / 修改文件 | 改动摘要 |
|---|---|---|
| 任务核心 | `Tasks/GunsmithApprenticeship.{h,cpp}` · `Tasks/GunsmithLessonText.h` | 6 步状态机（新增 `AmmoWheel = 6` 保持 `Complete = 5` 旧档兼容）、`FMJ × 40 + +P × 14` 直入弹药袋、防软锁补领、`AmmoSwitched` 单机/联机毕业回调、7 拍枪匠台词与 `ClientGunsmithLesson` 双里程碑横幅 |
| 角色档案、联机与换弹权威 | `UI/ColdSteelInventoryTypes.h` · `UI/ColdSteelProfileRuntime.cpp` · `UI/ColdSteelAmmoRuntime.cpp` · `Multiplayer/ColdSteelPlayerState.h` · `Multiplayer/ColdSteelPlayerProfileAdmission.cpp` · `Multiplayer/ColdSteelPlayerProfileSync.cpp` · `Multiplayer/ColdSteelInventoryRequests.cpp` · `Multiplayer/ColdSteelPistolAuthority.cpp` | `GunsmithApprenticeshipStage` 持久化与同步；单机 `CommitAmmoSwitch` 与联机 `TickPistolAuthority` 权威切弹触发出师并即时推送 `ClientGunsmithLesson` |
| 枪械工作台与 3D 实操指引 | `Building/GunAssemblySystem.{h,cpp}` · `UI/ColdSteelGunAssemblyWidget.{h,cpp}` · `UI/GunAssemblyActionWidget.cpp` | 工作台 `Start/Install/Finish/Claim/Discard` 联动；升级冷钢暗金教学指引卡 `LessonHintCard`（含 6 步与弹药页提醒）；3D 拼装/校准/完工底栏教学提示 |
| 顶部横幅、背包/弹药袋高亮与轮盘指引 | `UI/ColdSteelProgressNotification.cpp` · `UI/ColdSteelInventoryPresentation.cpp` · `UI/ColdSteelInventoryWidget.cpp` · `UI/ColdSteelHUDWidget.{h,cpp}` · `UI/ColdSteelCharacterSheetRefresh.cpp` · `UI/ColdSteelAmmoPouchWidget.{h,cpp}` · `UI/ColdSteelAmmoWheel.cpp` | 全 6 步 `Badge+Headline+Subline+KeysHint` 顶部横幅（抽屉开启自动左让位）；Step 1 图纸高亮、Step 6 M1911+武器槽+「弹药袋」页签金色脉冲高亮；弹药袋自动展开 `.45 ACP` 并展示「无限叠加/不占背包格」教学卡；长按 R 弹药轮盘底部叠加金色终课指引 |
| 对话、追踪与调试重置 | `NPC/ChapelDialogueComponent.{h,cpp}` · `NPC/ChapelDialogueSmithTraining.cpp` · `UI/ColdSteelNpcDialogueCatalog.cpp` · `UI/ColdSteelNpcDialogue.cpp` · `UI/ColdSteelNpcDialogueActions.cpp` · `UI/ColdSteelNpcDialogueQuests.cpp` · `UI/DevelopmentPanelTools.cpp` | 枪匠菜单 4 项入口、7 拍课堂、三师共享图册、6 步 HUD 追踪与 `[J]` 日志、F6 一键重置 |
