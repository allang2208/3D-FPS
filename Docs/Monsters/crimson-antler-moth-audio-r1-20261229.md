# 赤角飞蛾 R1 音效制作与接入

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

树篱迷宫 T8 领主，2026-12-29。当前采用下列混搭，共 20 条正式音效。

## 音效定稿 R1

2026-12-29，按用户选定的混搭取 20 条独立音效。定稿保留试听分轨的 48 kHz、单声道、24 bit PCM、各自增益、峰值位置和循环接缝。未使用整组展示条中的庭院反射、固定命中时刻或示例飞行距离。

| 音色 | 正式声部 | 包名前缀为 `SW_CAM_` |
|---|---|---|
| A 绒翼低掠 | 悬停、追击、绯尘翼风、风压波前、复飞 | Hover、Chase、Gust、WindFront、Recover |
| B 枯叶甲鸣 | 翼爪双扫、折翼俯冲、爪击命中、两条受击、眩晕、击倒、倒地挣扎 | Sweep、Dive、ClawHit、Hurt1、Hurt2、Stun、Knockdown、Downed |
| C 琥珀梦潮 | 眠雾、催眠礼赞、琥珀波前 | Pollen、Lullaby、AmberWave |
| D 赤角凶鸣 | 警觉、赤角重撞、角撞命中、死亡 | Alert、Ram、HornHit、Death |

### 动作和联机

- [音频播放](../../Source/FPSGAME/Monsters/CrimsonAntlerMothAudio.cpp) 和 [飞行动画](../../Source/FPSGAME/Monsters/CrimsonAntlerMothAnimInstance.cpp) 共用四拍循环的频率及相位。悬停与追击按飞行混合权重交叉淡化。屏外停止动画更新时保留声音相位推算，重新可见时跟回姿态。
- [角色状态和判定](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) 沿用 `StateRep` 的动作序号、服务器起时和冻结进度。用动作剪辑位置除以母带制作倍率得到声音偏移。初始进入、暂停恢复和延迟到达按此位置切入。只有 Hover、Chase、Stun、Downed 开循环。空中与地面死亡沿用当前姿态对应的死亡入口。已落稳尸体不补播。
- 赤角重撞用独立重撞接触，双扫和俯冲用爪击接触。服务端在有效损血后每段只发一次命中音，取消旧的 `S_MeleeHit_Quick` 播放，保留公用资源。受击两条变体均来自 B 组，按次交替，最小间隔 0.23 秒。短音多播超过 0.32 秒不补播。专服只处理事件，不创建声源。
- 两次翼风分别有自己的空间声源。波前沿复制的起点、朝向、范围和服务器时间前进，眠雾在首波到达后的实际落点保留 2.8 秒。已释放的波与雾独立于当前动作，角色死亡和卸载时停止。礼赞蓄力被击断时取消后续发射音。
- 角色复用现有 Tick 和地牢预载入口。每只飞蛾最多使用六个可控声源，两个飞行循环、一个动作层、两个波前和一个眠雾。共享异步加载的声音组，无额外逐帧音频网络消息。

### 位置与恢复

[20 条正式母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Audio/AudioR1_20261229/FinalMasters/) · [声部、来源和哈希](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Audio/AudioR1_20261229/provenance.json) · [导入清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Audio/AudioR1_20261229/import_spec.json) · [正式包目录](F:/FPSGAMEData/Content/Monsters/CrimsonAntlerMoth/Audio/R1/) · [导入回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/AudioR1_20261229/import_receipt.json) · [构建回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/AudioR1_20261229/build_receipt.json)

包名为 `/Game/Monsters/CrimsonAntlerMoth/Audio/R1/SW_CAM_*`，沿用现有怪物烹饪目录。优先恢复已保存包。母带缺失时使用 [选样脚本](../../Tools/Monsters/CrimsonAntlerMoth/select_audio_r1.py) 和参数 `--data-root F:/FPSGAMEData` 从原始 80 条候选中恢复上述 20 条。仅在本批正式包均不存在时通过 `Tools/Build/Invoke-UEPython.ps1` 以 `-nullrhi` 提交 [导入脚本](../../Tools/Monsters/CrimsonAntlerMoth/import_audio_r1.py)，不自动删除或覆盖已有包。未进行游戏及主客机试听，本轮按用户要求只在本机隔离。

## 四组原始候选

四组各 20 条，48 kHz 单声道 24 bit WAV。下列展示条用于内部选样，未作为整段声音导入。

四组轮听和分项选择（历史） · 快速对照 WAV（历史） · 快速对照 MP3（历史） · 完整试听文件夹（历史） · 分轨（历史） · [分项指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Audio/Audition_R1_20261229/manifest.json) · [来源及配方](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Audio/Audition_R1_20261229/provenance.json)

| 组 | 重点 |
|---|---|
| A 绒翼低掠 | 翼面展开、沉重低风、柔软回拍 |
| B 枯叶甲鸣 | 干叶、鳞粉和密集甲壳摩擦 |
| C 琥珀梦潮 | 胸腔共振、空灵气声与催眠波 |
| D 赤角凶鸣 | 强冲压、尖利嘶声与骨节断响 |

## 编排依据

本机 R8 速度与体型记录 · [动作时钟](../../Source/FPSGAME/Monsters/MothStroke.h) · [技能与波前](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) · [动画相位](../../Source/FPSGAME/Monsters/CrimsonAntlerMothAnimInstance.cpp) · [动作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/FBX_UE5_CM/)

- 每组 30 秒。悬停 0、警觉 2.48、追击 3.70、赤角重撞 5.35、翼爪双扫 7.05、俯冲 8.96、绯尘翼风 10.75、琥珀催眠礼赞 14.80、受击 17.55、眩晕 19.15、击倒 21.15、挣扎 22.62、复飞 24.58、死亡 26.64 秒。快听版每 9 秒换一组。
- 悬停、巡飞共用四次振翅相位。悬停和全速追击按每轮 96 帧 / 0.68 倍和 72 帧 / 0.816 倍制作，源动画每秒 60 帧。选定后需跟随实际动画相位及移动混合。悬停、追击、眩晕、挣扎四条保留循环衔接。
- 攻击、倒地及死亡已经按 0.82 倍换算为真实秒，受击与眩晕按 0.85 倍。后续挂载避免重复减速。双扫两次出手约 0.463、0.951 秒，翼风发出约 0.671、1.171 秒，礼赞蓄力从 0.326 秒开始、1.748 秒释放。
- 命中、波前和眠雾为独立音轨。试听条有成功接触示例，分轨中的挥击不含接触。后续命中应按服务器实际结算分流，避免叠加现有命中提示。眠雾为首道翼风抵达后留下的 2.8 秒区域声，按当前技能制作。死亡段按 R5 翼缘、胸腹、另一侧翅膀与腿节的顺序编排。

## 来源和恢复

采用工程内已有扑翼、破风、草叶、树皮、骨节、怪物反应和魔法音效分层，使用 Still North Media 的 CC0 破风音。项目素材沿用各自许可，未授权另行分发。Colab 离线，Sound 补充音源未保存成功，未用于候选。

保留 [配方](../../Tools/Monsters/CrimsonAntlerMoth/compose_moth_r1.py)、[页面模板](../../Tools/Monsters/CrimsonAntlerMoth/moth_audition.html)、[共用音频剪辑函数](../../Tools/Monsters/CandleHusk/compose_candlehusk_r1.py) 和来源记录列明的项目录音。恢复到空的批次目录时，从工程根运行 `python -B Tools/Monsters/CrimsonAntlerMoth/compose_moth_r1.py --data-root F:/FPSGAMEData`。MP3 输出不覆盖已有文件。
