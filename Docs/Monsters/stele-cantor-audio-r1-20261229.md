# 千唇聆渊者音效制作与接入 R1

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29。树篱迷宫 T5 低语界碑花园领主及随机事件中的同一角色。31 条声音已经保存到 UE，导入批次 `0639341151145934817-738e19d831504ed996a7bcd198497433`。

## 音效定稿 R1

按 2026-12-29 用户选择冻结原始增益、起音和循环边界。只使用独立的 48 kHz 单声道 24 bit PCM 音轨。展示条里的早期反射、固定命中、示例飞行和铜环落地时间不作为游戏触发器。

| 来源 | 数量 | `SW_SC_` 之后的名称 |
|---|---:|---|
| A 耳畔千语 | 3 | Idle、Windup、Down |
| B 沉铜回响 | 14 | Walk1–4、Run1–4、Right、RingHit、Backstep、Knockdown、GetUp、RingFall |
| C 黑潮呛鸣 | 5 | WideSpray、Pin、Hurt1、Hurt2、Stun |
| D 群口嘶吼 | 9 | Alert、Combo、Left、ClawHit、Flight、Land、Whiff、Catch、Death |

### 动作与网络

- [音频实现](../../Source/FPSGAME/Monsters/SteleCantorAudio.cpp) 复用 [角色预载和动作表现](../../Source/FPSGAME/Monsters/SteleCantorLord.cpp)。每个本地实例用两路可打断声源，Idle、Down、Stun 循环，其余为单次。专服不加载声音。按动作序号和同一动作的当前年龄播放，重复的网络进度更新不会重开音轨。原地倒地循环使用真实进入时间，落稳旧尸体不补播死亡。
- 巡行和追击读取已变速的动画进度。走路第 37、81 帧，跑步第 24、51 帧。按相位跨帧计数，离地、静止和过期步点跳过。右环单扫对应 B，左爪单扫和整段二连对应 D。右环命中 B、左爪命中 D 分开触发。服务器执行每段 [伤害和抓取逻辑](../../Source/FPSGAME/Monsters/SteleCantorAttacks.cpp) 后，命中只在损血时触发，每段至多一次。警觉、受击、挥击接触和实际扑空落地采用带时戳的短音事件。
- 飞行的 0.62 秒母带适配服务器给出的 0.48–0.78 秒滞空时间。只有实际起跳并触地时才播放扑空落地重音，成功擒住后改用按地声。渊潮和擒压喷射跟随 DNW2 的时间。三次近身喷射保留母带中的 1.26、1.82、2.38 秒峰值，伤害跳数不额外叠声。
- [物理资产](../../Source/FPSGAME/Monsters/SteleCantorPhysics.cpp) 未给装饰性前臂铜环单独建立碰撞体。死亡转布娃娃后按本地右前臂或手部首次接触地面播放，保留原有碰撞结构。不保证各端物理接触时间完全相同。未实机或联机试听。

### 制作文件与恢复

[31 份母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Audio/AudioR1_20261229/FinalMasters/) · [来源和哈希](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Audio/AudioR1_20261229/provenance.json) · [导入清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Audio/AudioR1_20261229/import_spec.json) · [正式资产](F:/FPSGAMEData/Content/Monsters/SteleCantor/Audio/R1/) · [导入回执](F:/FPSGAMEData/ArtProduction/SteleCantor/AudioR1_20261229/import_receipt.json) · [构建回执](F:/FPSGAMEData/ArtProduction/SteleCantor/AudioR1_20261229/build_t5.json)

包名为 `/Game/Monsters/SteleCantor/Audio/R1/SW_SC_*`。恢复时优先取回已保存包。若需要重新提取母带，用 [选样脚本](../../Tools/Monsters/SteleCantor/select_audio_r1.py) 加 `--data-root F:/FPSGAMEData` 从 124 条候选取回指定 31 条。如果本批正式包全部缺失，才经 `Tools/Build/Invoke-UEPython.ps1` 以 `-nullrhi` 提交 [导入脚本](../../Tools/Monsters/SteleCantor/import_audio_r1.py)。已有同名包时脚本拒绝覆盖。V3.9 构建批次 `0639341146560310530-5e0f724fddaa4a0d86b93e8327b83e64` 已实际链接并放行。另有 T5 [花园重选目标时的编译修正](../../Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp)，房间边界沿用原判定的 110 cm 扩展量。本轮按用户要求只在本机隔离。

## 选型阶段

四组各 31 条分轨，48 kHz 单声道 24 bit PCM WAV。以下为原始试听版本，保留作为选型依据与恢复来源。

分项轮听和混搭（历史） · 40 秒快听 WAV（历史） · 快听 MP3（历史） · 完整试听条（历史） · 124 条分轨（历史） · [声部时长和音量](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Audio/Audition_R1_20261229/manifest.json) · [切片、种子和来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Audio/Audition_R1_20261229/provenance.json)

| 组别 | 设计重点 |
|---|---|
| A 耳畔千语 | 将不同长短的低语和呼吸前后错开，保留唇齿开合与突然安静的间隙 |
| B 沉铜回响 | 右前臂铜环的制动、内腔共振和第二次轻碰 |
| C 黑潮呛鸣 | 液体在喉腔里翻涌，压力上升后出现分段喷溅 |
| D 群口嘶吼 | 数个不同音区的嘶声在发力时叠合，倒下后逐一消散 |

## 试听时间

快听版每 10 秒换一组，包含闭面待机、警觉、环爪二连和飞扑擒压。整组各 40 秒。待机 0、巡行 3.35、警觉 6.30、追击 7.80、环爪二连 9.65、右手单扫 12.30、左手单扫 13.95、渊潮横扫 15.60、扑空 19.25、擒扑 21.80、按压 23.32、后撤 26.92、受击 28.30、眩晕 29.73、击倒 31.35、倒地 32.70、起立 34.80、死亡 37.32 秒。

## 同步与恢复

- 依据 [60 fps 动作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Rig_V1_20261223/Animations/)、[战斗时钟](../../Source/FPSGAME/Monsters/SteleCantorAttacks.cpp)、[动画播放](../../Source/FPSGAME/Monsters/SteleCantorLord.cpp) 和 [流体发射](../../Tools/Monsters/SteleCantor/sc_fluid_v4_60hz.py) 制作。巡行起落帧 37、81，追击 24、51，试听采用 165/155、435/390 倍率。实际使用时按当下动画进度触发。
- 单扫接触窗 0.62 秒。二连右环 0.60 秒、左爪 1.20 秒。单扫试听挥空，二连示范命中。接触分轨只供实际命中使用。渊潮横扫连续喷射 0.92–2.56 秒，流体压力峰为 1.08、1.66、2.24 秒。
- 飞扑蓄力 0.90 秒。飞行示例 0.62 秒，实际为 0.48–0.78 秒。扑空落地、回收、抓取按地、按压喷射和后撤分别成轨。按压 3.60 秒，三次爆发位于 1.26、1.82、2.38 秒。死亡与铜环触地分轨。展示条中的示例时间不能取代碰撞和权威命中。
- Colab 本次未连接。用项目已有的低语、气声、水流、金属和 CC0 生物拟音素材分层。项目音源沿用原许可，未授权单独分发。保留 [配方](../../Tools/Monsters/SteleCantor/compose_stele_cantor_r1.py)、[选样页模板](../../Tools/Monsters/SteleCantor/stele_cantor_audition.html)、[共用剪辑函数](../../Tools/Monsters/CandleHusk/compose_candlehusk_r1.py) 和来源清单所列录音。恢复至空的同名批次目录时，从工程根运行 `python -B Tools/Monsters/SteleCantor/compose_stele_cantor_r1.py --data-root F:/FPSGAMEData`。MP3 导出不会覆盖现有文件。
