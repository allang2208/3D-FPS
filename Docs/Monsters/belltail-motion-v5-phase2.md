# 钟尾棘蟒 · V5 第二期

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

版本 `Motion_V5_Phase2_20261230`，接续[第一期](belltail-motion-v5-phase1.md)。[角色入口](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp) 保留原动作编号和 36 骨绑定。树篱迷宫和开发菜单共用这套角色。三招均从第一期警戒姿态起手并回到同一姿态，保留原预判、位移上限、出伤窗口、伤害倍率、震地范围及连招总时长。主动撞钟仍停用。持续砸地和共鸣咆哮沿用各自原有序列。

## 动作与声音

下表帧号以源序列 60 Hz、首帧 0 计。横扫的 1.22 倍速同时用于动作、瞄准和命中。扑咬自 F61 起、双咬自 F166 起平滑进入原有加速收招，音轨按服务器动作经过的实际秒数播放。

| 动作与间隔数 | 蓄势和命中 | 收势 |
|---|---|---|
| `A_BT5_CoilLunge` · 99 | 侧压折颈，F21 锁向，F42 结束推进，F43–49 双牙扫掠，F46 合牙 | 胸甲先着地，F58–60 身后落锤，颈部卸力后腹段松开 |
| `A_BT5_TailHammerSweep` · 96 | 头颈反向平衡，F26 锁向，F38–50 锤头横扫，F43 过正前方 | 过中线减速，F63–65 落锤，锤颈侧滚，贴地拖回 |
| `A_BT5_TailSlamDoubleBite` · 240 | F45 举锤，F64 锁向，F80–82 震地。F99 和 F139 再锁向，F106–113、F146–153 咬击，F109、F149 合牙 | 下砸末段原来 3 帧的行程分配到 8 帧，落锤后屈颈缓冲。第一咬顺肩卸力，低头换侧接第二咬，末段拖回尾锤 |

- [过渡](../../Source/FPSGAME/Monsters/BelltailTransitions.cpp) 使用上一姿态的局部速度，先接前身，稍后交接远端。中途受控时单独给锤头留出回收时间。[循迹](../../Source/FPSGAME/Monsters/BelltailTrail.cpp) 分别于 F20、F19、F24 退出三招，回收阶段分别在 F70–97、F76–95、F174–230 恢复，覆盖攻击判定的区间由动作独立控制。
- [服务器判定](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 使用本批接触数据（历史）。双牙使用上牙绑定点与头骨蒙皮矩阵，横扫采用锤头两端中点，均从命中窗口前一帧起逐段扫掠。落点 XY 取锤体最低 4 cm 内顶点均值，Z 用锤心高度，再由服务器探地。旧 V4 J 数据仅供历史恢复。
- [声音](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 沿用已选 R2 重甲、甲片、破风与咬合声。独立撞地声由服务器探地确认，直接命中声由实际伤害触发。跨帧扫中多人时用本段最早有效命中。三招通过 [FBelltailMotion](../../Source/FPSGAME/Monsters/BelltailSerpentLord.h) 附带至多三条接触记录，按动作序号和段号去重，换招清空。主机和客户端按动作时钟定位播放，晚到不足 300 ms 从相应位置开始，过期跳过。主客机须同步更新代码与动作包。

## 制作与恢复

- D 盘 [制作脚本](../../Tools/Monsters/BelltailSerpent/V5/) 与 [C++](../../Source/FPSGAME/Monsters/) 配套。制作输入沿用 V2 骨架、几何和求解器，第一期 `A_BT5_Idle.npz` 的首帧、宝箱蛇参考采样，V3 扑咬和横扫、V4 D 重砸双咬的接触姿态。旧资产保留。
- F 盘 [制作批次](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase2_20261230/) 包含 Blender 母版（历史）、[采样和时点](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase2_20261230/Samples/)、FBX（历史）。
- 使用 Python 3.11 执行 [phase2.py](../../Tools/Monsters/BelltailSerpent/V5/phase2.py) 的 `bake`，由 [heavy.py](../../Tools/Monsters/BelltailSerpent/V5/heavy.py) 生成 60 Hz 动画、480 Hz 次级扭转响应及同步的 C++ 数据。再由 Blender 5.1 后台执行 `export`。保留[导出记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase2_20261230/exports.json) 与接触表副本（历史）。
- 原三段早期攻击已退役。用 [V5.1 导入器](../../Tools/Monsters/BelltailSerpent/V5/import_impact.py) 一次导入六个定稿攻击。
- [V4.2 构建回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase2_20261230/build_receipt.json) 对应[合批发布](../../Saved/BuildEditor/QueueV2/Results/0639341952301856221-cfebf47e400c4120958c882a1c99faa5.json)，7 步，实际链接 UnrealEditor-FPSGAME.dll，发布至 blue，未复用既有成功回执。
- [后台导入批次](../../Saved/BuildEditor/QueueV2/Results/0639341952183599207-72a2ed213fcd4cc087e19ec38afac238.json) 使用上述发布版本。[保存回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase2_20261230/import.json) 记录三条新 AnimSequence，绑定现有 SK_BelltailSerpent_Skeleton。
- 未启动交互式编辑器，未做画面、试听及联机实测。本轮按用户要求只在本机隔离。
