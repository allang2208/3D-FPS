# 钟尾棘蟒 · 附甲摩擦音效 R2

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29。树篱迷宫 T4 棘钟石碑广场。按用户对金属附甲和地面接触的要求重做。四组各 41 条独立候选，每组另有 10 对用于拆听的接地和甲片层。R1 保留。候选原档供内部试听。正式选型已按下文混合版接入，未改模型、材质和动画资产。未作实机听感验收，本轮按用户要求只在本机隔离。

选样页（历史） · 四组移动对照（历史） · D 组旧版和重制（历史） · 移动与攻击快听（历史） · 十拍尾鼓（历史） · 完整音频（历史）

## 造型与动作

参考 [四视图](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/MeshyViews/00_BelltailSerpent_Turnaround_4View.png)、[绑定母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V3_20261224/Rig/BelltailSerpent_Anims_V3.blend)、[蒙皮顶点与动作](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V3_20261224/Samples/) 和 [材质导入](../../Tools/Monsters/BelltailSerpent/import_v3.py)。金属度来自 MR 蓝通道，作为录音层的权重。宽幅重叠腹甲、尾段关节、青铜锤头承担不同的声音。

- 按 91,766 个顶点、36 根骨骼的蒙皮矩阵重建 60 Hz 采样，估算各段离平地的距离、靠近地面的表面积和纵横向滑速。权重在离地 0 至 3.5 cm 内衰减。这里是平面上的拟音依据，未读取真实关卡地形或测量碰撞力。
- 游动腹甲下缘约 0.26 至 0.35 cm，尾段关节最低处约 8 cm，尾锤下缘约 1.93 至 8.43 cm。腹甲提供持续拖磨，两个侧向发力段提高粗糙感。悬空尾环只给关节活动声。盘身扑咬第 35–46 帧腹甲离开近地层，在第 47 帧附近重新拖地。直线扑咬和横扫示例采用无障碍推进假设。
- 游动仍按每 416 cm 一个周期，缓行 205 cm/s 和追击 420 cm/s 分开制作。保留 [原版时序与反制分流](belltail-audio-r1-20261229.md)。受击、击退、砸地、尾锤撞地和死亡叠加不同轻重的甲片碰撞。场景巨钟声只在情境试听出现。

## 选样与恢复

| 组别 | 设计重点 |
|---|---|
| A 厚铜拖行 | 较厚重的连续摩擦，弱化碎响 |
| B 叠甲错扣 | 甲片逐节错动，突出前后传递 |
| C 刃缘刮石 | 突出边缘短刮和石材阻力 |
| D 重甲猎行 | 低频承重、铜质擦响和急停顿挫 |

每个 COMPARE 文件前 6 秒旧版，后 6 秒重制，按同一响度目标混音。MOVE_ABCD 每组 6 秒，顺序为起步、缓行、追击、收身。PREVIEW_ABCD 每组 10 秒。完整主条各 48 秒，十拍另存各 15 秒。

候选（历史） 已含全部声部。分层试听文件（历史） 为单独调整电平的展示版，不应直接叠加到候选之上。[材料与切片](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/Armor_R2_20261229/provenance.json) · [分项指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/Armor_R2_20261229/manifest.json) · [滑动数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/Armor_R2_20261229/armor_motion.npz) · [摘要](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/Armor_R2_20261229/armor_motion.json)。金属层主要使用工程的重甲 CC0 录音库及现有拖磨音源，部分工作文件由 MP3 预览转制，来源质量与许可按清单保留。

重建需保留 R1 脚本、候选、来源、V3 绑定与贴图、V4 D/I 动作样本和共用音频剪辑函数。按顺序从工程根运行 [接地采样](../../Tools/Monsters/BelltailSerpent/armor_contact_r2.py) 与 [声音合成](../../Tools/Monsters/BelltailSerpent/compose_belltail_armor_r2.py)，均加参数 `--data-root F:/FPSGAMEData`。[页面模板](../../Tools/Monsters/BelltailSerpent/belltail_armor_r2.html) 通过合成脚本填入波形与分轨。恢复时使用空输出目录，MP3 不自动覆盖。

## 附甲混合版 AudioR2_20261229

用户选定 D 重甲猎行的承重和擦地，叠加 B 叠甲错扣的金属关节和甲片。共 41 条，其中 25 条从限幅前的原层重混，16 条沿用选定候选。整段试听、巨钟示范声及单独增益的分层试听文件均不进包。

| 主声部 | 用途 |
|---|---|
| A | 待机、尾颤 |
| B | 横扫、扫中、横扫落锤、后尾落锤、正面落锤、蓄力与收势、击钟鞭甩、尾鼓提锤和三条落点变化、死后尾锤落地 |
| C | 尖啸和受击者耳内反馈、两级回击、破势、普通与破势露喉、眩晕进出和维持 |
| D | 苏醒、起步、缓行、追击、收身、咬击与咬中、盘身扑咬、重砸双咬、扩散波、两种受击、击退、死亡与躯体落地 |

### 时序和网络

- [声音播放](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 和 [动画](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp) 共用动作序号、服务器起始时间和游动相位。缓行和追击随速度交叉淡化，离地和停下淡出。五条循环为 Idle、Crawl、Rush、Resonate、Stun。横扫和三种加速收招已按实时时长制作，播放时不重复变速。
- [攻击接触](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 的三种落锤由服务器判定地面，空场落地仍能听到。蛇牙和横扫由实际伤害触发。同一段群体攻击只发一声，重砸后的两咬分别计数。短接触和受击通过带服务器时间的非可靠多播传递，丢包可略过，超过 300 ms 的旧声丢弃。尖啸的耳内反馈沿用[原受击玩家通知](../../Source/FPSGAME/Monsters/BelltailShriek.cpp)。
- [尾鼓](../../Source/FPSGAME/Monsters/BelltailDrum.cpp) 保持 0.60 秒首拍、1.50 秒拍距。落锤、反制、扩散分别按拍去重。服务器记录反制掩码、最近一拍的迟击毫秒数和已经放出的波。提前反制等到接地，迟击按实际时差，未反制的波等满 0.25 秒再发。第三次连续回击切入 6 秒露喉，普通露喉用 3.6 秒版。移除原借用的观者砸地声。场景钟仍由 AHedgeThornBell 发声。
- 死亡先停活体声。各端在[软体模拟](../../Source/FPSGAME/Monsters/M14SoftBodyDeath.cpp)中分别取身躯和尾锤的首次有效接地位置与速度，随各端尸体姿态发声，落点和时刻可能略有差异。仅棘蟒启用尾锤分组。无软体名额时跟随原死亡动画的 1.165 和 1.897 秒。中途加入看到旧尸体不追播，专服不建播放组件。

### 恢复

保留 [最终母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/AudioR2_20261229/FinalMasters/)、[分层来源与哈希](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/AudioR2_20261229/provenance.json) 和 [导入清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/AudioR2_20261229/import_spec.json)。需重新合成时从工程根运行 [选样和混音](../../Tools/Monsters/BelltailSerpent/select_audio_r2.py) 并传入 `--data-root F:/FPSGAMEData`。在空包目录恢复时，通过 [项目 UE Python 队列](../../Tools/Build/Invoke-UEPython.ps1) 调用[导入脚本](../../Tools/Monsters/BelltailSerpent/import_audio_r2.py)。脚本只接受本批新包，不覆盖已有资产。目标包 `/Game/Monsters/BelltailSerpent/Audio/R2/SW_BT_*`，沿用父目录烘焙配置。

[正式包](../../Content/Monsters/BelltailSerpent/Audio/R2/) 已保存 41 条 SoundWave，其中 5 条循环、36 条单次。[构建回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/AudioR2_20261229/build_receipt.json) 记录批次 `0639341177366164799-64826a5dbbad4dd2b46815bde1abe2a3`，FPSGAMEEditor Win64 Development 33 步，实际重链 UnrealEditor-FPSGAME.dll。首张导入票在 UE 启动前因无可用版本被拦下。构建完成后由 V4.0 队列批次 `0639341188149651399-d807b3cf04d1473eab8422d943c6eaf3` 通过当时已批准的版本完成导入。[导入回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/AudioR2_20261229/import_receipt.json) · 导入日志（历史）。未开展实机、主客机或中途加入试听。本轮按用户要求只在本机隔离。
