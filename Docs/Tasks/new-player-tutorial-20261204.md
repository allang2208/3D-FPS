# 新手引导主线任务合约：「初入村庄」（2026-12-04）

> 遵循 `FPSGAME/TASK-WORKFLOW.md` 与 D/F 双盘入盘规则（代码/文档落盘 D 盘 `D:/FPS3D/FPSGAME/`，游戏内引用资产仅用 `/Game/...` 包名）。

## 1. 任务身份、空身开局与技能规则

- **Task ID**：`tutorial.village_arrival`
- **Instance ID**：`tutorial.<WorldIdDigits>.<Generation>`（每次开启 F6「新玩家测试」生成全新 `WorldId` 与 `Generation`，保证任务栏划除动画与追踪状态完全重置）
- **任务标题**：`初入村庄` / **区域标签**：`丘陵村庄` / **优先级**：`200`
- **空身零装备开局**：
  - 全新玩家与 F6「新玩家测试」（`BuildFreshStarterProfile(true)`）**不派发任何武器、防具、药水、弹药、灵魂、仓库军械与采集工具**；背包、装备槽、仓库、快捷栏均从空状态起步（审计命令 `bAudit==true` 保留原有夹具，旧存档不受影响）。
- **零技能开局与精通自动习得**：
  - 新玩家初始 `LearnedSkills` 为空（全 44 项技能均未习得、快捷栏不预绑火球术；闪避 `dodge` 与巧手 `dexterousHands` 同步受 `IsSkillLearned` 门禁约束）。
  - **非精通类技能**（魔法 / 武技 / 通用）：技能树不再提供免费点击习得，留待后续任务/导师通过 `UColdSteelStatusModel::GrantSkillFromQuest(FName Id)` 传授解锁；新手任务中铁匠获救后会首次通过该接口传授 **`重击（heavyStrike）`** 与 **`冲刺攻击（dashAttack）`**（并在 `ColdSteelSkillTree::Sanitize` 白名单保留，联机上传不回退）。
  - **10 项精通类技能**（`rifleMastery`、`pistolMastery`、`shotgunMastery`、`machineGunMastery`、`bowMastery`、`twoHandedMastery`、`oneHandedMastery`、`swordMastery`、`bluntMastery`、`shieldMastery`）：在 `UColdSteelStatusModel::PersistState` 中经 `ColdSteelSkillTree::AutoLearnEquippedMasteries` 检测 `Place==1` 已装备武器/盾牌**自动习得 Lv1 并弹出冷钢习得提示**（如装备「锻钢双手剑」自动习得 `twoHandedMastery` 与 `swordMastery`；工具与木火把不触发）。
- **教学期时间静止与修女对话退出恢复**：
  - `MoveAndAttack (1)` 至 `VisitChapel (12)` 全程冻结 `AFPSWeatherManager` 自然时钟（`NaturalDayRate=0`）、天气计划、客户端时钟外推、UDS 天空日照、生存自然消耗、食物腐败与林木生长。
  - 在 `VisitChapel (12)` 阶段与教堂修女完成初次交谈或主动退出修女对话时，立即推进至 `Completed (255)`（永久高位哨兵，后续扩展新阶段不移位旧存档）：同步销毁任何残留空气墙、金色光柱与教程僵尸、`AFPSWeatherManager` 首帧立刻置 `NetworkPublishLeft=0` 恢复正常时间流动并打印 `WEATHER_TUTORIAL_TIME_RESUMED`，并在对话关闭后弹出「初入村庄 · 完成」成功横幅（避免被 NPC 对话界面遮挡）。
- **零经验教程怪与招式演练升级闭环（2026-12-06）**：
  - 第一波 3 只与第二波 2 只（含重复刷新）教程矿工 `ExperienceReward = 0`，并在 `UColdSteelStatusModel::AwardKill` 按 `NewPlayerTutorial::TagMinerZombie` 兜底归零，确保玩家全程保持 `Lv.1` 直至通过招式实战。
  - 通过 `SkillCombatTutorial (7)` 后直接调用 `GrantLevel(1)` 升至 `Lv.2`（获得 3 点自由属性点与原生金字升级横幅），推进至 `TalkBlacksmithLevelUp (8)` 并在 0.45 秒后**强制开启铁匠对话**（绕过 `InReach` 距离门禁，城门附近杀怪后也能稳定入镜），确认后进入 `AttributePointsTutorial (9)` 指导玩家按 `[P] / [Caps]` 打开状态栏、悬停基础属性查看实时数值构成与攻防收益，并点击金色边框内 `+` 按钮分配全部自由属性点。
- **联机客机准入门禁（教程期禁止客机加入）**：
  - 统一权威查询 `UNewPlayerTutorialSubsystem::ShouldBlockMultiplayerGuestJoin(World, &OutReason)`（覆盖活跃新手教程、房主待完成教程、F6「新玩家测试」三类场景），在三处拦截：
    1. `AFPSGAMEGameMode::PreLogin`（所有游戏模式基类，含 `ATemperateHillsGameMode` / `AFPSNetGameMode`）：握手前直接拒绝远端客机，返回「房主正在进行新手引导，暂不允许客机加入，请待房主完成新手教程后再试」；
    2. `UColdSteelNetWorldSubsystem::OnPostLogin`：兜底拦截无缝切图/异常登录客机并退回主界面（不生成影子档）；
    3. `UTransitLoadingSubsystem::MenuHostRoom`：未完成新手教程的玩家禁止从主菜单「联机终端」创建主机房间；同时 `IsTutorialActive` 与 `PersistStageToLocalProfile` 均屏蔽 `NM_Client`/`NM_DedicatedServer` 本地档回退，确保新玩家客机加入老玩家房间时不误冻结客户端时钟或污染本地进度。

## 2. 阶段与目标列表（Objective IDs，共 12 活跃阶段）

| 阶段枚举 | Objective ID | 左上角任务栏文案 | 计数规则 | 顶部提示栏指引 / 高亮 | 空气墙 | 世界时间 |
|---|---|---|---|---|---|---|
| `MoveAndAttack (1)` | `move_and_attack` | 熟悉移动与徒手出拳，前往铁匠铺 | 无计数 | 指导 `WASD` 移动、`Shift+C/Ctrl` 即时冲刺滑铲（可选勾选项，不卡关）、`鼠标左键` 徒手出拳，沿铁匠头顶**明显金色光柱**前往前方铁匠铺 | 开启 | 停止 |
| `CombatTutorial (2)` | `defeat_miner_zombies` | 击倒围攻铁匠铺的矿工 | `0/3 → 3/3` | 徒手击倒 3 只矿工（`39 HP / 5 DMG / 0 XP`、`bHelmetBlocksFirstHeadshot=false`，Lv.1 徒手实伤 13 精准 3 拳一只），清波自动回满血体；每只击杀落地矿石掉落物；教程期玩家血量锁底 `≥15%` 不意外阵亡 | 开启 | 停止 |
| `LootDropsTutorial (3)` | `loot_miner_drops` | 按 [Z] 键一键拾取战利品 | 无计数 | 指导靠近地面掉落物按 `[Z]` 一键收取附近全部战利品（含防卡关补掉兜底）；铁匠头顶保持金色光柱 | 开启 | 停止 |
| `FirstAidBlacksmith (4)` | `first_aid_blacksmith` | 对倒地的铁匠实施急救 | 无计数 | 靠近金色光柱下倒地的铁匠，准星对准长按 `[E]` 3 秒完成急救（清怪及拾取前锁定急救，获救后撤除金色光柱） | 开启 | 停止 |
| `TalkToBlacksmith (5)` | `talk_to_blacksmith` | 与获救的铁匠交谈并收下赠礼 | 无计数 | 撤除金色光柱并自动弹出铁匠答谢对话，幂等发放 **锻钢双手剑 ×1 + 治疗药水 ×2**，并传授 **`重击` + `冲刺攻击`** | 开启 | 停止 |
| `EquipAndSwitchSword (6)` | `equip_switch_greatsword` | 装备锻钢双手剑并滚轮切换武器 | 无计数 | 开包金色高亮背包内「锻钢双手剑」与顶部空武器槽（槽 6/9），装备即自动习得双手武器精通与剑类精通；关包后滚动 `[鼠标滚轮]` 切至副武器组并**再滚回锻钢双手剑**后无缝开战 | 开启 | 停止 |
| `SkillCombatTutorial (7)` | `practice_heavy_and_dash` | 用重击与冲刺攻击击倒城门增援矿工 | `0/2 → 2/2` + 双招勾选 | 进入阶段 0.6s 缓冲后朝西城门主路 `(-3920,-55)` / `(-4140,65)`（若玩家距该组 `<6 m` 自动切铁匠铺东侧开阔主街 `(-2280,260)` / `(-2060,410)` 防贴脸背刺）刷新 **2 只增援矿工**（`140 HP / 6 DMG / 0 XP`、`bHelmetBlocksFirstHeadshot=false`，普通轻击 ~91 伤需两刀，Lv.1 冲刺攻击 ~164 伤与重击 ~229 伤均稳定一击必杀）；文案明确「保持 `[Shift]` 点 `[左键]`」与「`[右键]` 格挡减伤」；清波升 Lv.2 自动回满血体；未完成任一招式则 1.5 秒后自动再刷 2 只循环至达标 | 开启 | 停止 |
| `TalkBlacksmithLevelUp (8)` | `talk_blacksmith_levelup` | 聆听铁匠讲解升级与属性加点 | 无计数 | 招式实战通过瞬间升至 **`Lv.2`（+3 自由属性点）**，0.45 秒后强制展开铁匠祝贺与属性加点引导对话（客户端/服务端 `InReach` 双端放行并自动收起已开背包/技能树，确保城门杀怪后 100% 入镜） | 开启 | 停止 |
| `AttributePointsTutorial (9)` | `allocate_attribute_points` | 按 [P] / [Caps] 打开状态栏分配自由属性点 | 实时剩余点数 | 指导按 `[P] / [Caps]` 打开/直切角色状态页（抽屉打开时右侧竖栏自动收起，统一指引快捷键直切），在三层同步冷钢 sRGB 金色呼吸边框（「自由属性点」徽章 +「基础属性」分区卡片与胶囊 + 6 项基础属性行与 `+` 钮）内分配全部属性点，并引导悬停属性查看左侧三段式实时收益浮窗（自动避让顶部提示栏） | 开启 | 停止 |
| `PotionBagTutorial (10)` | `use_potion_from_bag` | 在背包中右键使用治疗药水 | 无计数 | 若抽屉仍停在状态页则提示按 `[I] / [Tab]` 直接切至背包页（关包态右侧导航「背包」同步金色脉冲），金色高亮背包内「治疗药水」，右键直接饮用（满血放行） | 开启 | 停止 |
| `PotionQuickbarTutorial (11)` | `use_potion_from_quickbar` | 将药水拖至快捷栏并按键使用 | 无计数 | 未绑定时金色高亮背包药水 + 底部空快捷栏 `[1]~[0]`；绑定后金色高亮该绑定数字槽并提示关包按键饮用，完成即解除空气墙 | 开启（完成即解除） | 停止 |
| `VisitChapel (12)` | `visit_chapel` | 前往村庄西侧教堂打听消息 | 无计数 | 解除空气墙，并在西侧教堂院门入口（`ChapelSite.Entry()`）升起金色光柱引导玩家直抵教堂按 `[E]` 与修女交谈（`[Q]` 任务日志） | 解除 | 停止 |
| `Completed (255)` | — | 全步骤完成 | `Completed`，取消 HUD 追踪保留在 `[Q]` 日志 | 自动隐藏（对话结束后弹出完成横幅） | 解除 | **恢复流逝** |

## 3. UI 统一提示栏、金色光柱与防卡关保障

- **上方提示栏统一与左右延展（2026-12-06）**：
  - 取消独立方框 `UColdSteelTutorialBanner` 挂载，将全部新手教程指引合入玩家默认顶部无底板提示栏 `UColdSteelProgressNotification`：与正常升级/事件提示共享完全一致的 `22px`/`18px` 加粗描边阴影字号与语义配色，并自动让位给瞬态横幅。
  - 将默认提示栏横向宽度由旧 `820 px` 延展至最高 `1480 px`（按视口宽自适应避让左上角任务栏与顶部罗盘/时钟，移除 `InteractionNotice` 的压缩 `SScaleBox`），长句保持 1–2 行舒展排布；在 4 个右侧抽屉交互阶段（阶段 6/9/10/11）开面板时平滑左移至左侧空闲区。
- **拯救前铁匠头顶与阶段 12 教堂入口金色光柱**：
  - `MoveAndAttack (1)` 至 `FirstAidBlacksmith (4)` 在倒地铁匠头顶生成纯本地瞬态金色光柱（复用已常驻 Cook 的 `/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar`，零碰撞、无阴影暖金柔光、`NM_DedicatedServer` 自动跳过），急救苏醒进入 `TalkToBlacksmith (5)` 立即销毁；`VisitChapel (12)` 解除封锁后同步于教堂院门入口（`ChapelSite.Entry()`）点亮同款金色光柱指引路线，修女对话退出即撤除。
- **状态栏 V2 / 右侧导航 / 背包 / 装备槽 / 快捷栏冷钢金色呼吸高亮与浮窗避让（2026-12-06 同步）**：
  - `ColdSteelCharacterSheet.cpp` + `ColdSteelCharacterSheetRefresh.cpp` + `ColdSteelDetailRow.cpp` 在 `AttributePointsTutorial && AttributePoints > 0` 期间通过共享相位 `FPlatformTime::Seconds() * 4.5`（20 Hz 节流，严格 sRGB 暗金阶梯色）同步驱动 **三层金色呼吸边框**：① 顶部 Hero `88×76`「自由属性点 +N」徽章（副标切「教程加点」）+ 整个「基础属性」分区卡片外框（`1.8 px`）与分区胶囊（`✦ 教程：点击「+」加点 · 剩余 N`）；② 6 项基础属性行自身边框（`1.25 px`，悬停亮金）；③ 6 枚 `26×26` `+` 按钮（`1.6 px`）。非教程期剩余属性点保持静态沉稳暖金，花完最后 1 点瞬间通过同帧 `RefreshCharacterSheet()` 零延迟恢复默认态。
  - `ColdSteelPanelNavigation.cpp` 在关包态除「状态 `[P]`」（`+N` 徽章+金框）外，同步为「背包 `[I]`」在装备大剑/背包饮药/拖拽快捷栏步骤启用金色呼吸边框与右上信标光点。
  - `ColdSteelProgressNotification.cpp` 将开抽屉顶栏停靠阈值放宽至 `LeftFree ≥ 780 px`（自适应左距 `352–396 px`），确保 1600×900 与 1920×1080 抽屉开启时教程提示稳居上方不掉入屏幕中部；`ColdSteelStatusTooltip.cpp` 在加点教程期为左侧三段式详情浮窗预留顶部净空（`Layout.TargetTop + 132 px`），悬停「生命/魔法」等顶行也不遮挡教程提示。
  - `ColdSteelInventoryPresentation.cpp`（与 `ColdSteelInventoryWidget.cpp` 动画驱动）在 `EquipAndSwitchSword` 阶段高亮背包内 `ue_forged_steel_greatsword`（带 `装备` 角标）与顶部武器槽 1/2（`✦ 拖入或右键装备`）；在药水阶段高亮背包/夹层中的药水图标。
  - `ColdSteelQuickSlot.cpp` 在 `PotionQuickbarTutorial` 未绑定时高亮全部空数字槽 `[1]~[0]`，绑定后切换为仅高亮目标数字槽。
- **零软锁与防阵亡兜底**：
  - **15% 锁血保底与自动回满**：`FPSCombatHealthComponent::OnDamage` 在教程激活期将玩家剩余生命钳制至 `≥ ceil(15% MaxHealth)`（保留真实受击反馈，杜绝新手意外阵亡触发重生）；第一波清怪与第二波通过升 Lv.2 时自动回满血量与体力。
  - `LootDropsTutorial` 若地面无掉落物自动补落 `iron_ore ×1`；`EquipAndSwitchSword` 与 `SkillCombatTutorial` 若丢弃大剑自动补发并确保习得 `heavyStrike`/`dashAttack`；`SkillCombatTutorial` 刷怪带 `6 m` 防贴脸安全换点检测，若击杀 2 只增援后尚未成功释放重击或冲刺攻击，1.5 秒后自动再刷 2 只增援并保留已完成招式进度循环至双招均达标；`AttributePointsTutorial` 权威心跳兜底检测 `AttributePoints <= 0` 自动推进；药水阶段满血/满蓝允许饮用且零药水自动补发 `1× hp_potion`。

## 4. 场地坐标与 F6「新玩家测试」零落盘沙盒

- **出生点与死亡重生兜底（酒馆前空地）**：`VillageSite.World(-1264, 1995)`，`Z = Height + 106 cm`，朝向铁匠铺（`143.3°`）；只要空气墙激活或教程尚在封闭阶段，强制锁定 `TutorialStart`，杜绝任何入口选项或死亡重生把玩家刷到空气墙外。
- **空气墙（铁匠铺门口中心）**：`VillageSite.World(-3100, -470)`，半径 `3450 cm`，32 段隐形 `UBoxComponent`（仅阻挡 `ECC_Pawn`）。
- **铁匠与矿工**：铁匠 `(-3140, -330)`（获救前头顶伴生金色光柱）；第一波 3 只 Lv1 矿工 `(-2820, -140)`、`(-3120, -20)`、`(-3440, -150)`（`39 HP / 5 DMG / 0 XP`、`bHelmetBlocksFirstHeadshot=false`，徒手 13 伤精准 3 拳一只）；第二波技能实战 2 只 Lv1 矿工默认刷于朝西城门开阔主街 `(-3920, -55)`、`(-4140, 65)`（玩家距此 `<6 m` 时自动切东侧主街 `(-2280, 260)`、`(-2060, 410)`，`140 HP / 6 DMG / 0 XP`、`bHelmetBlocksFirstHeadshot=false`，Lv.1 重击/冲刺攻击均稳定一击必杀，完全位于空气墙内）。
- **F6「新玩家测试」**：隔离内存全新空身/空技能 1 级档案与内存世界快照，全程屏蔽角色档案、世界存档、昼夜、城防、体素建筑、马匹认领与任务追踪 INI 写盘，退出或点击「退出测试还原」即干净重置。
