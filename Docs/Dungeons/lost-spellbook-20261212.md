# 白崖深窟 · 遗失的魔法书

版本 `QuarryCavernLostSpellbook_20261212`。矿洞专属金色事件 `lostSpellbook` 与 `brokenCrystalDagger` 分别占用一个蓝晶过渡房。沿用无放回事件池、房型匹配、五点贴地、出入口铁闸和矿洞事件对话框。两者各自最多出现一次，随机抽取不保证同局出现。

[2026-12-13 收尾记录](../Production/MineCloseout_20261212.md) · 试炼等待期间动态维护同房参与者，安娜同步跪地与淡出时钟。正式构建完成，书本补至三级 LOD。下文旧批次的编译占用已经解除。

## 玩家选择

| 选项 | 提示 | 结果 |
|---|---|---|
| 修复魔法书 | 进入一场极难的战斗 | 召唤侵蚀魔法师。生命降至 51% 时停战并无敌，单膝跪地后强制交谈。 |
| 摧毁魔法书 | 进入一场简单战斗 | 蓝晶矿石蜘蛛 ×2、蓝晶研究员 ×1。清场开门，帕维尔不加入。 |
| 暂时离开 | 可以稍后折返 | 保留事件。 |

`LostSpellbookDestroy_20261212` 将第二项「销毁魔法书」改为「摧毁魔法书」，复用晶牙匕首的伏击编队。服务器生成两只 `ABlueCrystalOreSpider` 和一名 `ABlueCrystalResearcher`（血条显示「蓝晶受控研究员」）。若未能完整生成，撤回本次已生成的伏兵，保留魔法书和选项，不锁门。

摧毁分支原始批次只修改 D 盘事件节点和文档。13:02 已编译 `DungeonRandomEventNode.cpp.obj`，13:08 运行中的 UE 仍占用 `UnrealEditor-FPSGAME.dll`，当时待常规链接，已包含在后续收尾构建中。未中断 PIE，未进行游戏测试。

安娜在封面上写下「给我亲爱的帕维尔」，帕维尔在匕首上刻下「给我的最爱，安娜」。两段清醒对话各自交代另一件信物。沿用安娜原有的 50% 停战点。

## 本局进度和决战

- 服务器按本次生成的地牢记录两次结盟，分别复制给客户端。节点全队共享。强制交谈仅对同房存活玩家打开，由参与者确认，保留 60 秒防卡门计时。重新生成地牢清除结盟状态，未增加跨局存档字段。
- 复用追踪目标 `mine_cavern.event_combat.<房间编号>` 和 `mine_cavern.convergence.boss`。结盟在首次进入 R12 前生效。两项均未修复时保留常规首领池。任一结盟后生成一尊魔晶构造体，仅该首领计入击败目标。
- 安娜近战，帕维尔对构造体施放火球。两人都结盟时分别寻找落点。决战后独立判断生死，仅幸存者淡出。

## 单机或房主控制台

在白崖深窟内逐条执行。各自选第一项，结束清醒对话，再前往下一间。最后一条送至首领门前，从正门进入决战。

```text
fps.MineCavern.TeleportRoom LostSpellbook
fps.MineCavern.TeleportRoom BrokenCrystalDagger
fps.MineCavern.TeleportRoom R_Conv
```

优先定位本局原事件。缺失时，调试命令会优先选用蓝晶房，必要时使用其他过渡房并替换本局事件。已结算的信物不会重置。要重走另一条分支请开新局。

## R12 友军 AI 修复 · `QuarryCavernKeepsakeAI_20261212`

12 月 12 日的现场日志记录了种子 `914163`，M22 修复魔法书，12:36:38 帕维尔和魔晶构造体进场，12:36:50 构造体死亡。旧日志无法辨别帕维尔是否开火或命中。这一场未召唤安娜。

- 入口与首领锚点相距 44.6 米。友军改为优先从朝向入口的扇区寻找有视线、可落地且彼此分开的站位，安娜优先距首领 7.7 米，帕维尔优先 11.5 米。实际距离随导航和碰撞变化。
- 帕维尔恢复行为树决策与构造体目标锁定。移动和施法共用追击任务，沿用地牢导航，遮挡时换位。火球按实际射程和 14 厘米半径判断能否发射，先瞄准核心，必要时改瞄躯体。发射成功后按起手时间计冷却。友军只使用针对构造体的火球。
- 安娜的攻击预判和实际发动共用招式选择，保留原出招距离与优先级。这也使敌对安娜不再因距离预判偏差空停。友方晶簇齐射瞄准构造体核心，略过己方碰撞并保留掩体。构造体无敌转阶段时，两名友军均暂停起手。
- 新增服务器日志 `R12 construct`（进场距离）、`R12 Pavel launched fireball`（首次发射）、`R12 first ally damage`（按来源和阶段分别记录首次实际扣血）。只在发生对应行为时写入。
- D 盘修复源码包括 `Dungeons/MineCavernProgressionSubsystem.cpp` 与 `Monsters/` 下的 `ScorchedFireMage.{h,cpp}`、`ScorchedFireMageBook.cpp`、`BlueCrystalKnight.{h,cpp}`、`BlueCrystalKnightAttacks.cpp`、`MonsterAIController.cpp`、`MonsterAwareness.cpp`、`MagicCrystalConstructBoss.{h,cpp}`。本次未改 F 盘资产。构建日志 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/LostSpellbook/build-ally-124246.log`，已链接 `Binaries/Win64/UnrealEditor-FPSGAME.dll`。本次检查覆盖旧日志和源码，未运行游戏或联机测试。NAS 待备份。

## 友军索敌与状态切换 · `QuarryCavernAllyStates_20261212`

检查范围为白崖深窟 R12 的帕维尔、安娜和安娜二阶段召唤物。依据为源码与 12:36 的既有战斗日志，旧日志早于 AI 修复，未由本批启动游戏。

| 阶段 | 服务器行为 |
|---|---|
| 友军生成 | 角色保留本场构造体引用。控制器建立或恢复行为树时，从角色取回指定目标。队友、玩家和小怪不替换该目标。 |
| 寻路和遮挡 | 短暂丢失视线保留目标。帕维尔用火球起点和半径判断射线，受阻时换位。安娜沿用追击任务和近战、晶簇齐射的距离判断。 |
| 友军帕维尔 | 仅使用火球。成为友军时清除旧蓄力、未释放次数和爆发记录。在受伤、排队重试、蓄力、释放、特效层禁用 `PavelCrystalNova`。破盾的独立视觉反馈保留，友军破盾不伤玩家。 |
| 敌对帕维尔 | 保留 75%、50%、25% 的蓄力机制。修复魔法书试炼在 51% 先停战，正常只会经过 75% 触发点。 |
| 硬直和转阶段 | 安娜与召唤物按硬直计时及实际控制效果恢复，召唤物不再等待自己的硬直状态先消失。构造体切换形态时暂停新攻击，恢复后继续锁定原目标。 |
| 死亡和退场 | 构造体死亡后清空战斗目标，停止替补索敌。存活者延迟淡出，死亡者走各自死亡流程。安娜死亡或离场时收回召唤物。 |

本批涉及 `Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.cpp` 和 `Source/FPSGAME/Monsters/` 下的 `MonsterAIController.cpp`、`ScorchedFireMage.{h,cpp}`、`ScorchedFireMageBook.cpp`、`ScorchedFireMageNova.cpp`、`BlueCrystalKnight.{h,cpp}`、`BlueCrystalSeveredHand.{h,cpp}`、`MonsterPreloadRegistry.cpp`。安娜硬直恢复和召唤物硬直退出使用敌我共用逻辑。

退场旧日志显示帕维尔的法袍和法杖特效缺少材质使用标记。通过 [事件专用淡出脚本](../../Tools/WorldGeneration/QuarryCavern/UniversalEvents/make_lost_spellbook_fade_ue5.py) 从 `M_ElfRescueDissolve` 复制到 `/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LostSpellbook_Dissolve`，保存骨骼、布料、实例静态网格支持。[F 盘正式包](F:/FPSGAMEData/Content/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LostSpellbook_Dissolve.uasset) · [保存回执](F:/FPSGAMEData/ArtProduction/QuarryCavern/LostSpellbook_20261212/dissolve.json)。原共享材质未改。

首轮编译被探照灯复制宏的参数名阻断。仅修正 `Source/FPSGAME/WorldGeneration/VillageSearchlight.cpp` 中 `GetLifetimeReplicatedProps` 的形参名及引用。最终 `FPSGAMEEditor Win64 Development` 成功链接，见 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/LostSpellbook/build-states-125408.log`。材质保存日志为 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/LostSpellbook/dissolve-125738.log`。NAS 待备份。

[发布范围与归档清单](../Publication/MineKeepsakesObelisk20261213/README.md) · 本文源码路径指完整本机工程，远端缺少的共享前置功能见发布说明。

## 制作与恢复

- D 盘脚本 [Blender 制作](../../Tools/WorldGeneration/QuarryCavern/UniversalEvents/build_lost_spellbook.py) 和 [UE 后台导入](../../Tools/WorldGeneration/QuarryCavern/UniversalEvents/import_lost_spellbook_ue5.py)。开启无界面导入前沿用工程的 UE 批次互斥。
- 复用匕首母版 `BrokenCrystalDagger/SM_DungeonEvent_BrokenCrystalDagger_Master.blend` 中蓝晶簇、宿岩、石台和碎石。闭合书本来自 [Spellbook_Alchemy.blend](D:/FPS3D/FPSGAME/SourceAssets/SpellbookEvildeer20261009/Spellbook_Alchemy.blend)，沿用 [evildeer 的 CC BY 4.0 署名](../../SourceAssets/SpellbookEvildeer20261009/ATTRIBUTION.md) 和原书封材质。展示比例 1.55，霞鹜文楷题字转为网格，未改变随身魔法书。
- [F 盘可编辑母版与两份 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/LostSpellbook/) 和 [导入回执](F:/FPSGAMEData/ArtProduction/QuarryCavern/LostSpellbook_20261212/import.json)。正式目录 `Content/Dungeons/UniversalEvents/MineEvents/` 通过工程联接指向 `F:/FPSGAMEData/Content/Dungeons/UniversalEvents/MineEvents/`。包名为 `Meshes/SM_DungeonEvent_LostSpellbook`、`Meshes/SM_DungeonEvent_LostSpellbook_Book`、`Materials/M_CAV_LostSpellbook_Gold` 和 `Materials/M_CAV_LostSpellbook_Indigo`。NAS 待备份。
- 主要源码位于 [事件节点](../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)、[抽取](../../Source/FPSGAME/Dungeons/DungeonEventPoolRouter.cpp)、[房型与传送](../../Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.cpp)、[对话](../../Source/FPSGAME/FPSGAMEPlayerController.cpp)、[试炼与助战](D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/ScorchedFireMageBook.cpp)（[公开补丁](../Publication/MineKeepsakesObelisk20261213/Integration/companions.patch)）、[决战](../../Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.cpp)。同批恢复 `UnknownHumanoid` 扣血下限与火球命中接口、`ScorchedFireMage` 和 `ScorchedFireMageNova`、`BlueCrystalKnight`、`MonsterPreloadRegistry`、`DungeonAttributeCheck` 以及配套头文件。
