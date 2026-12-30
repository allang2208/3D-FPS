# 钟尾棘蟒 · V5 第一期

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

版本 `Motion_V5_Phase1_20261229`。适用于树篱迷宫棘钟石碑广场和开发菜单中的同一角色 `ABelltailSerpentLord`。沿用棘蟒的 36 骨绑定、蒙皮、物理资产、三档 LOD、金属附甲和刚性锤头。原有动画包保留。

## 动作设计

参考 [宝箱蛇 V9 与 Bite_R2](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChestSerpentMimic/) 中箱头、颈部、腹段、尾段的运动节奏。取样过程只读取 FBX 中的运动信息。V5 在棘蟒自身的骨链上编排弯曲、扭转、呼吸、口部动作和惯性。统一半昂首与放松的 S 形支撑，改变运动速度时不重新起算摆动周期。

| 正式序列 | 60 Hz 间隔数 | 用途 |
|---|---:|---|
| A_BT5_Idle | 336 | 观察、呼吸、吐信、尾甲轻颤，锤头允许小幅拖动 |
| A_BT5_Slither | 108 | 低速移动，腹部依次发力，头部保持警戒 |
| A_BT5_Pursuit | 108 | 追击，收窄摆幅并降低头颈，保持同一距离进度 |
| A_BT5_IdleToSlither | 20 | 起步先探身再松开尾部支撑 |
| A_BT5_SlitherToIdle | 42 | 收住前身、沉肩、抬头，后部滞后回稳 |
| A_BT5_FangBite | 87 | 收颈、张口、前送、合牙及卸力，保留原收招加速 |

- [路径与动作时钟](../../Source/FPSGAME/Monsters/BelltailPursuit.cpp) 沿用每 416 cm 一次腹波与服务器相位锚点。缓行和追击按实速在 230 至 390 cm/s 区间平滑切换，保持原移动速度上限。起步可被攻击打断。寻路暂停先保留 105 ms 的制动缓冲，短时间重新起步保留原相位。收身按 42 帧正常速度播放，撤下旧 70 帧的 1.65 倍换算。
- [动作播放器](../../Source/FPSGAME/Monsters/FatZombieAnimInstance.cpp) 只在钟尾棘蟒游动时使用同相位的第二条序列。转向在运行时解算，未添加固定左转、右转片段。六节前颈按实际转速偏转与侧倾，腹段和尾锤在世界空间循迹，转弯响应从近端到远端递减。
- [前后身衔接](../../Source/FPSGAME/Monsters/BelltailTransitions.cpp) 先使用最近两次局部姿态做切换，随后[蛇身跟随与接地](../../Source/FPSGAME/Monsters/BelltailTrail.cpp) 只应用一次。使用上次摆动位置采样地面。混合姿态按尾锤外形的 61 个支撑点估算所需抬升，通过尾节消化高度变化。末段保留刚性和原有俯仰，不改变移动胶囊及伤害范围。对斜坡、台阶及网络修正后的具体表现尚未实测。
- [普通咬击](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 继续由服务器在第 23 帧锁向，第 30 至 34 帧判定。第 29 至 34 帧双牙位置由同一份 60 Hz 蒙皮矩阵生成，首点用于第一段扫掠。保留原伤害倍率、已有近战间距和遮挡逻辑。[音效](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 沿用已选重甲与咬合声，起步音轨提前取样，缓行与追击使用动画的速度混合权重。
- 扑咬、横扫、重砸双咬、共鸣咆哮、十拍连锤、受控及死亡保留原序列。与 V5 的交接时长有所适配。原来取消的蛇主动撞钟未恢复。宝箱蛇角色和资源未修改。

## 制作、恢复与发布

[动作制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase1_20261229/) · [可编辑 Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase1_20261229/Rig/Belltail_Flow_V5.blend) · [六条 FBX 与时点](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase1_20261229/FBX/Animations/) · [采样](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase1_20261229/Samples/) · [正式 UE 包](../../Content/Monsters/BelltailSerpent/Animations/V5/) · [源码入口](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp)

- [参考取样](../../Tools/Monsters/BelltailSerpent/V5/author.py) 与 [动作编排](../../Tools/Monsters/BelltailSerpent/V5/flow.py) 复用 V2 的 paths、choreography、solve、blender_io，以及原始绑定和 geometry.npz。保留 V3 的 FangBite 合牙参考。工程根下使用 Blender 5.1 后台执行 author.py 的 reference，系统 Python 3.11 执行 bake，Blender 再执行 export。控制生成用的 480 Hz 次级响应与最终输出的 60 Hz 动画分开。
- [接触点生成](../../Tools/Monsters/BelltailSerpent/V5/contact_data.py) 生成 [C++ 参数](../../Source/FPSGAME/Monsters/BelltailV5Contact.h) 和 [回执副本](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase1_20261229/contact.h)。若改动原始轨迹应配套更新双牙数据，避免将 V4 J 的旧咬击数据套用到 V5。通过工程的 Invoke-UEPython.ps1 队列调用 [导入脚本](../../Tools/Monsters/BelltailSerpent/V5/import_phase1.py) 恢复到空目录 `/Game/Monsters/BelltailSerpent/Animations/V5/`。新旧程序对普通咬击的姿态映射不同，主客机需同步更新。
- [参考源记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase1_20261229/references.json) · [导出记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase1_20261229/exports.json) · [双牙轨迹](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase1_20261229/fangs.json)。
- [正式编辑器发布批次](../../Saved/BuildEditor/QueueV2/Results/0639341939425933035-39ceaec7a99b452dad303d34b475b8f5.json) 使用 V4.2，93 步，实际链接 UnrealEditor-FPSGAME.dll，已发布至 blue。先前批次在另一武器组件处中断，未改动武器代码。后续独立构建和队列补编期间工程输入发生变化，最后一次涉及 items.json，未发布该补编版本。以正式批次为准。
- [导入票据](../../Saved/BuildEditor/QueueV2/Results/0639341936165220160-69a32d56b6564e638e17f060e533c5a7.json) 的 RuntimeBatch 为 `0639341939425933035-39ceaec7a99b452dad303d34b475b8f5`。[导入回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase1_20261229/import.json) 记录六条已保存的 AnimSequence，绑定 SK_BelltailSerpent_Skeleton。
- 未执行实机、渲染及联机测试，本轮按用户要求只在本机隔离。
