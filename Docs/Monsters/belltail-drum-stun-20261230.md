# 钟尾棘蟒 · 震波漏判和眩晕同步

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

版本 `DrumStun_20261230`，接续[攻击与状态衔接](belltail-combat-alignment-20261230.md)。限定钟尾棘蟒的震波和落锤结算。没有改通用装备、随机抵抗、技能免控、伤害量、眩晕时长、敲钟窗口、攻击动作或音效。

## 排查结果

2026-12-30 11:02:22–11:02:35 UTC 的试玩记录有十笔间隔约 1.5 秒的 25 点伤害。11:03:28–11:03:42 的下一轮有九笔同额伤害，其中一次间隔约 3 秒，期间有移动和翻越输入。旧伤害日志没有记录逐拍接触、跳跃高度、免疫与装备抵抗的结果，不能据此判断某一拍究竟因何未晕。

[普通眩晕处理](../../Source/FPSGAME/Combat/CombatStatusFormula.cpp) 在服务器读取受击者自己的装备眩晕抵抗，按概率豁免，再套用减益时长修正。有效伤害与眩晕是两次不同的结算。保留玩家选择的随机抵抗，未额外抽取或重试。客户端使用既有[状态复制](../../Source/FPSGAME/Multiplayer/FPSStatusReplicationComponent.cpp)与[输入锁截止时间](../../Source/FPSGAME/Movement/PlayerGuardBreakComponent.cpp)，不另行施加眩晕。

## 修复范围

- [十拍砸地](../../Source/FPSGAME/Monsters/BelltailDrum.cpp) 之前只用当前胶囊位置和整数帧波圈比较，快速迎向波峰或较长帧间隔可能漏过整段接触，跳跃也可能按帧末高度误判。现在服务器保留上一次玩家与接触体的位置和半高，按本拍实际传播区间裁剪，解算玩家胶囊与扩张圆的首次相交时间。在该时刻插值脚底高度，仍使用原 48 cm 门槛。无有效历史、换乘、跨房间、异常大位移或间隔超过半秒时使用当前位置。每拍每人最多结算一次。
- 继续保留反制、无敌、闪避、跳跃、掩体和完整吸收。服务器确认放波后才有伤害。每拍基础眩晕仍为 1 秒，拍距仍为 1.5 秒。成功敲钟抵消的拍次不放波。
- [其他落锤入口](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 和十拍共用眩晕提交函数。状态生效时立即发布一次目标的已有状态快照，让图标、剩余时间与输入锁随同一次命中同步。重砸双咬首击基础眩晕仍为 0.75 秒，横扫落锤和扑咬身后落锤各自时长不变。

## 逐拍日志

服务器或单机控制台输入 `fps.Belltail.TraceStun 1` 开启，`fps.Belltail.TraceStun 0` 关闭。默认关闭。按 `BelltailStun`、动作序号和拍号查找。

- `released` 为服务器放波，`countered` 为敲钟反制，`no_crossing` 为本拍未记录到交点。
- `height_or_protected`、`invulnerable_or_dodge`、`cover` 与 `damage_rejected_or_dead` 分别表示高度或不可受伤、无敌或闪避、掩体、未接受伤害或目标死亡。
- `stunned` 为新生效，`immune` 为免控，`resisted` 为未处于眩晕、无硬免疫的玩家在普通眩晕处理后仍未进入眩晕。若此前已晕，记录 `already_active`，不据此推断本次是否刷新或抵抗。

正式代码在 [D 盘角色头文件](../../Source/FPSGAME/Monsters/BelltailSerpentLord.h) 和上述两个战斗文件。F 盘沿用 [BelltailSerpent](F:/FPSGAMEData/Content/Monsters/BelltailSerpent/) 和 `/Game/Monsters/BelltailSerpent/` 既有资源。未开启游戏、PIE 或联机测试，本轮按用户要求只在本机隔离。

[正式共享发布批次](../../Saved/BuildEditor/QueueV2/Results/0639342265572785753-7fc56db9892c4fc4a3c519af7e83b228.json) · [V4.2 合批回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/DrumStun_20261230/build_publish.json)。前序构建因工程输入变动未发布。最终 5 步实际链接 FPSGAMEEditor 模块并发布至 blue，无链接回退。
