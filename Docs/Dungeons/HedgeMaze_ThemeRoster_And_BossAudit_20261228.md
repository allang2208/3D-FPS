# 树篱迷宫全房间怪物接入、门禁对齐与首领审计（`ThemeRosterAndBossAudit_20261228`）

- **日期**：2026-12-28
- **工程**：`D:/FPS3D/FPSGAME`（UE 5.8.2）
- **备份与构建回执**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/ThemeRosterAndBossAudit_20261228/`（`Before/manifest.json` 15 文件 SHA-256 备份 + `build_receipt.json`）

## 1. 全房间怪物接入总表（对齐《树篱迷宫.xlsx》）

| 编码 | 房间 Key | 中文名 | 接入怪物 | C++ / BP 类 | 数量与规格 | 刷怪锚点 / 门禁 | 备注 |
|---|---|---|---|---|---|---|---|
| `T1` | `HM_Theme_Ossuary` | 月光骸骨庭院 | 提灯观者 | `AChainWatcherMonster` | 1× Lv8 Lord (2200 HP, Z+147) | `E_Elite=(900,0)`；入室 `>=155 cm` 离门落闸 | 击杀掉落 `horrific_eyeball`；避让祭坛亭与东北主石棺 |
| `T2` | `HM_Theme_BriarCloister` | 哭泣荆棘回廊 | 烬角圣鹿 | `AAshenHornbearerLord` | 1× Lv9 Lord (2800 HP, Z+106) | `E_Elite=(740,0)`；入室 `>=155 cm` 离门落闸 | 避让中心八角水池与 10 根石柱 |
| `T3` | `HM_Theme_SunkenFountain` | 沉陷圣泉迷苑 | 溺水修女 | `ADrownedNunLord` | 1× Lv9 Lord (2200 HP, Z+106) | `E_Elite=(780,0)`；补齐 `>=155 cm` 离门落闸与击杀通告 | 既有 `PollSunkenFountain` 加固 |
| `T4` | `HM_Theme_ThornBell` | 棘钟石碑广场 | 蛇 | `ABelltailSerpentLord` | 1× Lv9 Lord (2600 HP, Z+108) | `AHedgeThornBell` 托管（绑定 `BindBell`）；补齐 `>=155 cm` 离门落闸与黑烟 | 避免重复接入破坏撞钟联动 |
| `T5` | `HM_Theme_WhisperGarden` | 低语界碑花园 | 千唇聆渊者 | `ASteleCantorLord` | 1× Lv9 Lord (2600 HP, Z+128) | `InteriorCenter`；补齐 `>=155 cm` 离门落闸与击杀通告 | 保留四象限诡雾界碑与团灭重置 |
| `T6` | `HM_Theme_ObsidianSundial` | 黑曜日晷中庭 | 手脑 | `/Game/Monsters/HandBrain/BP_HandBrain.BP_HandBrain_C` | 1× Lv12 Lord (4200 HP, Z+106) | `E_Elite=(760,0)`；`Aggro>=3200 / Leash>=4800` | 严格走 BP 且先验 `VisualMesh != nullptr` 再封门；死判走 `Combat->IsDead()` |
| `T7` | `HM_Theme_BrokenWingCourt` | 断翼鸦庭 | 枯枝兜帽剪刀怪 | `ABriarHoodMonster` | 3× Lv5 Normal (300×3=900 HP, Z+98) | 错峰分布 `E_Elite/SpawnA/SpawnB`（间距 `>=240 cm`） | 3 怪全数观测死亡后开闸；动态续锁活体目标 |
| `T8` | `HM_Theme_CanopyRest` | 沉眠之庭 | 飞蛾 | `ACrimsonAntlerMoth` | 2× Lv6 Elite (680×2=1360 HP, Z+152) | 错峰间距 `>=520 cm` 适配 R8 3× 巨体型胶囊 `62×148` | `Aggro>=3600 / Leash>=5400`，防双蛾翼展重叠 |
| — | `HM_Camp00` / `HM_HubSplit` / `HM_TreasureVault` / `HM_HiddenPassage_Vault` | 营地 / 分流 / 宝库 | `/`（无固定战斗怪） | — | — | 安全区 / 宝箱解锁受首领门禁控制 | 符合表格 |
| — | `HM_HubConv` | 三路汇聚中庭 | 碑影圣母（狂化女祭师） | `AShadowWidowLord` | 1× Lv7 Lord (900 HP) | 3 进门 Entry-Only + 东出口 `BossVaultLock` 初始锁闭 | 战斗击杀或点燃「定神熏香油」安抚开闸 |
| — | `HM_Boss` | 荆棘圣泉王庭 | 默认：`负碑刑徒`；隐藏（真结局）：`黑暗大祭司` + 协战女祭师 | `ALoadbearerLord` / `ADarkHighPriestBoss` + Allied `AShadowWidowLord` | Lv9 Lord | 西门 `BossEntry` Entry-Only + 东门 `BossVaultLock` 初始锁闭 | State C（安抚 + T1 安葬幼子）自动切换真结局首领与真结局宝箱配置 |
| — | `HM_HiddenPassage_R01` / `HM_HiddenPassage_Boss` | 隐秘前厅 / 隐藏首领殿堂 | 魔眼菌丝树精 | `ARootseerLordMonster` | 1× Lv9 Lord (2600 HP) | 保留锚定在 `HM_HiddenPassage_Boss` 中段 `(5780, 0, -360)`，带 `BossEntry` + `BossVaultLock` | 表格将「魔眼菌丝树精」填在第 15 行 `HM_HiddenPassage_R01`（该行备注为“通道过渡（无固定刷怪）”），而第 16 行 `HM_HiddenPassage_Boss` 注明 Boss 锚定 `(5780,0,-360)`，已保留在隐藏首领殿堂并提请用户确认 |

## 2. 默认首领、隐藏首领与中庭领主排查修复

1. **防脱战满血重置（Aggro / Leash 对齐 41.6×38.4 m 王庭尺寸）**：
   - `ALoadbearerLord`（默认首领）补齐 `GetMonsterAggroRange() = 3600 cm`、`GetMonsterLeashRange() = 5800 cm`（原走基类默认 `1800 / 3200 cm`，东侧 `+980` 追到西侧易触发 `3200 cm` 脱战回原位满血）。
   - `ADarkHighPriestBoss`（真结局隐藏首领）补齐 `GetMonsterLeashRange() = 5800 cm`，`AggroRadius` 提升至 `3800 cm`（原 `3200 cm`）。
   - `UMonsterCombatComponent::LeashRange()` 为 `AShadowWidowLord` 补齐 `IsPlayerAlly() ? 5800.f : 3600.f`（原落入 `2400 cm` 兜底，真结局协战女祭师在王庭跨场追击易触发脱战拉回）。
2. **真结局隐藏首领韧性错配与 0 经验修复**：
   - `MonsterToughnessProfiles.cpp` 原未登记 `ADarkHighPriestBoss`，因其继承 `ANurseZombie` 而误命中 `"nurse"` 档（`lord=400`）；现已前置注册 `"dark_high_priest"`（`lord=600 / boss=1000`），并同步补齐 `"drowned_nun"` 与 `"briar_hood"` 及 `Content/ColdSteelData/monster-toughness.json`。
   - `ADarkHighPriestBoss::ExperienceReward` 由 `0` 修正为 `850`（高于默认首领 `ALoadbearerLord` 的 `680`）；`AShadowWidowLord` 敌对构造默认由 `0` 修正为 `620`（`ConfigureAsTrueBossAllyAuthority` 仍清零为 `0`，安抚态无敌，杜绝刷经验）。
3. **杜绝假通关 / 非致死销毁误判与团灭防破门**：
   - `AHedgeMazeDungeonGenerator` 新增 `ResetBossRoomGatesAfterWipe(RoomCode)`：团灭/空场 8 秒重置时仅重开 `IsEntryOnlyGate()` 入口闸门，严格保持东侧 `BossVaultLock` 锁闭。
   - `HM_HubConv`、`HM_Boss`、`HM_HiddenPassage_Boss` 均改为**先生成验证再锁门**；生成失败或异常非致死销毁绝不再误判击杀开宝库，而是安全重置并重试；战斗期间若当前锁定玩家阵亡/离场，自动续锁室内剩余活体玩家（真结局同步保持协战女祭师锁定黑暗大祭司）。
   - 补齐 `HM_Boss` 真结局 HUD 与通关通告中的「黑暗大祭司」正式名称及 T1–T8 全部主题房专属 HUD 目标文案。
4. **全量异步预载防首刷卡顿**：
   - `MonsterPreloadRegistry::GatherHedgeMazePaths()` 覆盖全部 12 种表内怪、叶穴祭师守卫、灯/烛构装体、地升铁闸、黑烟 VFX 与刷怪/落闸音效；`AHedgeMazeDungeonGenerator::BeginPlay()` 与 `ADungeonRandomEventNode::BeginPlay()` 在树篱迷宫关卡自动按 `Encounter:HedgeMaze` 预载，不再误载采石场矿洞资产。

## 3. 编译与校验回执

- **编译队列**：V3.5 `Build-Editor.ps1`（Batch `0639340697702995035-146926ebcf58432a8590132d42307cc9`），`FPSGAMEEditor Win64 Development` 实际链接（`Reused=false`, `LinkedModule=true`, `62/62`, `ExitCode=0`）。
- **产物校验**：`UnrealEditor-FPSGAME.dll` SHA-256 `2EF0C9416D05896A2148539047E8F4372F19C6F4B3F43855387AA3DCE1DB0E64`，全部改动源文件 `STALE=0`；`monster-toughness.json` 与 `hedgemaze_theme_anchors.json` JSON 语法校验通过。
- **运行态说明**：`runtime_tested=false`（按工程规则未主动启动编辑器/PIE 交互式试玩）。
