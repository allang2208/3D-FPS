# 钟尾棘蟒 · 攻击判定与动作衔接

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

版本 `CombatAlignment_20261230`。树篱迷宫 T4 领主和开发菜单生成的同类角色共用[角色入口](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp)。本次调整保留 V5.1 六条攻击、第四期七条受控与死亡动作、原音效及敲钟反制。苏醒替换为 `/Game/Monsters/BelltailSerpent/Animations/V5/A_BT5_Awaken`。旧苏醒包完整保留。

## 排查依据

用无界面 UE 读取正式工程内 19 条序列共 2,996 帧，对照 [V5.1 牙尖与横扫数据](../../Source/FPSGAME/Monsters/BelltailV51Strikes.h)、[口部与十拍锤心数据](../../Source/FPSGAME/Monsters/BelltailV51Resonance.h) 及[判定代码](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp)。另读取新苏醒序列 151 帧。坐标是角色局部空间。数值反映离线动画与数据表是否一致，实际命中还受移动、遮挡、目标体型、抗性和网络时序影响。

| 招式 | 60 Hz 源帧 | 排查结论及处理 |
|---|---|---|
| 普通撕咬 | F17 锁向，F24–28 伤害 | 双牙取样最大偏差 0.0007 cm。原来按 357 cm 中心距二次过滤，但站立玩家触及上限约 361 cm。现在按真实牙尖扫掠结算，仍在攻击前垫步 |
| 盘身扑咬 | F14 锁向，F35 收步，F36–42 咬，F51–53 身后落锤 | 牙尖偏差 0.0009 cm。原 423 cm 截断可能错过约 427 cm 的接触。选招及执行考虑实际减速和前移，收步同步位置。尾锤是身后独立落点，不应再次打中正面被咬的角色 |
| 尾锤横扫 | 1.22 倍速，F35–47 横扫，F60–62 落地 | 锤心偏差 0.0008 cm。原中心距上限 360 cm 截断侧向扫掠。增加基于正式骨位的两端小范围扫掠，保留中心冲击和同段去重。落地独立判定 |
| 重砸双咬 | F70–72、F96–103、F136–143 | 保留[分段跟步](belltail-double-bite-follow.md)和中段击退处理。两口最大取样偏差均 0.0008 cm，分别在 F95 和 F135 前完成移动。震地外缘仍有离开撕咬范围的机会 |
| 声波咆哮 | 0.8 倍速，F34、44、57、67 发射 | 口部偏差 0.0008 cm，朝向偏差 0.0005°。原扇形边缘仅考虑目标中心，现计算胶囊与扇形边界交弦及实际波峰的交集。仍按 72°、9.6 米、四波一次伤害、8 秒基础致残处理 |
| 持续砸地 | F36 起每 90 帧落锤，共十拍 | 370 个下落样本锤心偏差最大 0.0012 cm，十次触地锤心重合。服务器确认反制窗口结束才放波，24 米半径不变。命中和反制逐拍去重，三次连续反制维持 6 秒弱点暴露 |

三个单独落锤位置使用最低锤刺表面中心再探地，距锤体几何中点约 4–5 cm，属于设计差异。真实判定不以特效、尾锤光晕、声音或客户端碰撞作触发器。玩家以服务端 TakeDamage 返回的有效扣血结算后续效果，避免同帧回血遮掉已生效的攻击。免疫、躲闪、遮挡和完整吸收仍可令攻击无效。

## 状态与联机

- 原苏醒末帧相对待机首帧的头部差约 71 cm、锤心差约 361 cm。保留原开眼、昂身、落锤节奏，调整后段放松动作。新苏醒末帧与待机首帧的头、锤心和锤尖差距均小于 0.001 cm。
- 六招收势、受击、击退、弱点暴露、眩晕恢复和停止的末帧与警戒姿态衔接。核对起步与缓行、缓行和追击的各自循环、倒伏与眩晕循环、眩晕与恢复的关键骨位。追击转向、游动中制动或任意时刻被打断，仍从实时姿态过渡，无固定起点可代替实机表现。
- [局部姿态过渡](../../Source/FPSGAME/Monsters/BelltailTransitions.cpp) 对中途取消撕咬留出回收时间，并给迟到的状态包留出过渡。短眩晕在倒伏结束时若已解除直接起身。死亡沿用 F70 身躯着地、F114 尾锤落地、F120 后交给本地软体解算的方案。终态物理可能受各端地形和预算影响。
- 服务器使用同一动作时钟处理推进、逐帧扫掠和伤害。接触时点、命中音、声波原点、十拍反制与放波掩码按既有序号同步。客户端只还原表现，不能提前推断未确认的放波。主客机需要相同版本。

## 复现与恢复

- [UE 原始取样脚本](../../Tools/Monsters/BelltailSerpent/V5/read_alignment.py) · [逐帧记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CombatAlignment_20261230/sequences.json) · [数值对照和锤轴生成](../../Tools/Monsters/BelltailSerpent/V5/combat_alignment.py) · [对照结果](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CombatAlignment_20261230/alignment.json) · [锤轴 C++ 输入](../../Source/FPSGAME/Monsters/BelltailHammerAxis.h)。原始取样脚本固定保留旧苏醒作为比较基准。
- [苏醒编排](../../Tools/Monsters/BelltailSerpent/V5/awaken.py) 读取 V3 苏醒和 V5 待机，Python 3.11 执行 bake，Blender 5.1 后台执行 export。F 盘[可编辑制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/CombatAlignment_20261230/) · [动画母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/CombatAlignment_20261230/Rig/Belltail_Awaken_V5.blend) · [导出记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CombatAlignment_20261230/exports.json)。
- [导入脚本](../../Tools/Monsters/BelltailSerpent/V5/import_awaken.py) 由 `Tools/Build/Invoke-UEPython.ps1` 排队，只向空缺的新包名导入。工程[逻辑入口](../../Content/Monsters/BelltailSerpent/Animations/V5/) 对应 [F 盘正式库](F:/FPSGAMEData/Content/Monsters/BelltailSerpent/Animations/V5/)。[保存记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CombatAlignment_20261230/import.json) · [新苏醒取样](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CombatAlignment_20261230/awaken.json)。
- 本次只进行静态路径排查、正式资产取样、数值比对及构建。未进行 PIE、游戏战斗、画面渲染或真实联机测试。本轮按用户要求只在本机隔离。
- [原序列取样](../../Saved/BuildEditor/QueueV2/Results/0639342219294518583-ed63c7b82a3c4355a40107221f89dd2d.json) · [苏醒导入](../../Saved/BuildEditor/QueueV2/Results/0639342221222019602-55a24d142de54481ace43f860adc7bb5.json) · [正式发布](../../Saved/BuildEditor/QueueV2/Results/0639342225006635013-d1957707111e41e7875fe6f32841c996.json) · [构建回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CombatAlignment_20261230/build_receipt.json)。V4.2 共 10 步，实际链接 FPSGAMEEditor 模块并发布到 blue，无链接回退。
