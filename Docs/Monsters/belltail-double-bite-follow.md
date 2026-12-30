# 钟尾棘蟒 · 重砸双咬跟步

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

版本 `DoubleBiteFollow_20261230`。基于 [V5.1 出手](belltail-motion-v51-impact.md) 与 [V5 第四期](belltail-motion-v5-phase4.md)，仅修改 [BelltailAttacks.cpp](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 中的重砸双咬衔接与可选诊断。保留原动画、音效、时长、倍率、牙尖半径和目标体积。

## 诊断依据

- 玩家当次 PIE 日志在 2026-12-30 07:35:10.105 UTC 记录一笔 45 点伤害，下一笔在 07:35:13.402。间隔约 3.3 秒。该日志没有逐段招式号、距离与拦截原因，无法从它确认当时具体哪一帧落空。
- [口部轨迹](../../Source/FPSGAME/Monsters/BelltailV51Strikes.h) 中，两口牙尖的最前位置距角色原点约 286 和 284 cm。按站立玩家半径 42 cm、扣除移动余量 10 cm、牙尖半径 5 cm 计算，正面有效中心距上限约 323 和 321 cm，侧偏和高度会进一步缩短。砸点位于前方约 287 cm，震地半径 205 cm，最远可触及正前方中心距约 534 cm 的同层玩家。因此砸中不代表牙齿能接触。旧版跟踪只调朝向，未使用逐拍跟步。
- 原逻辑每一段都会清除上一段的命中记录。玩家的一般眩晕不赋予无敌。保留闪避、免疫、格挡、护盾、掩体与地形判定。

## 动作时钟与权威结算

| 阶段 | 开始跟步 | 锁向 | 收步 | 结算帧 | 倍率 |
|---|---|---|---|---|---|
| 砸地 | 无 | F54 | 无 | F70–72 | 1.60，眩晕 0.75 秒 |
| 第一咬 | F77 | F89 | F95 | F96–103 | 0.85 |
| 第二咬 | F108 | F129 | F135 | F136–143 | 0.85 |

- [通用跟步](../../Source/FPSGAME/Monsters/MonsterMeleeFootwork.cpp) 使用各段独立的局部时间、起始收距额度 132 cm 和 108 cm、22 cm 身体余量。停距使用棘蟒的 `GetMonsterStopRange`，下限 288 cm。实际行程由当前间距、运动速度、地板、减速和阻挡共同决定。瞄准仍由原有 Track 负责。服务器推进角色，客户端使用现有移动复制和动作时钟。
- 砸地与第一口走 [UMonsterComboContact](../../Source/FPSGAME/Monsters/MonsterComboContact.h)，保留近战伤害和本招设计的小击退，禁止额外通用击退。末口保留原有结束击退。没有命中保证，震波边缘、躲闪出轨迹、卡墙或脱离时仍能避开。
- 仅在需要记录时在主机或服务器控制台输入 `fps.Belltail.TraceDoubleBite 1`，用 `fps.Belltail.TraceDoubleBite 0` 关闭。日志前缀 `BelltailCombo`，part 0、1、2 分别代表重砸和两次咬击。记录各段首帧候选数及距离，区分范围高度、牙尖错过、遮挡、免疫或闪避，实际送伤记录原始伤害、返回值和扣血量。默认关闭。

## 交付与恢复

制作源码位于 D 盘 `Source/FPSGAME/Monsters/BelltailAttacks.cpp`。F 盘原动画 `/Game/Monsters/BelltailSerpent/Animations/V5/A_BT51_TailSlamDoubleBite`、V5.1 接触表和音轨均未修改。前序构建遇到并行接口变化及私有链接调试文件错误。[共享完整链接](../../Saved/BuildEditor/QueueV2/Results/0639342144880200353-19f00f088e9d400f9140b3f6a2ceb3e3.json) 发布至 green，随后本任务的 [FPSGAMEEditor 完整链接](F:/FPSGAMEData/ArtProduction/BelltailSerpent/DoubleBiteFollow_20261230/full_link.json) 以 4 步实际链接并发布至 blue。未启动游戏或联机测试。本轮按用户要求只在本机隔离。
