# 钟尾棘蟒 · 音效候选 R1

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29，树篱迷宫 T4 棘钟石碑广场。通过 [制作入口](../../Tools/Monsters/BelltailSerpent/README.md)、当前 C++ 和 F 盘动作样本取时。四组各 41 条 48 kHz 单声道 24 bit PCM WAV。仅供内部试听，待选型，未导入 UE、未修改游戏或场景音效、未实机试听。本轮按用户要求只在本机隔离。

试听和混搭选项（历史） · 快听条（历史） · 十拍对照（历史） · 完整音频目录（历史） · 164 条候选（历史） · [分轨指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/Audition_R1_20261229/manifest.json) · [来源、种子、时点和切片](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio/Audition_R1_20261229/provenance.json)

| 组别 | 音色重点 |
|---|---|
| A 砂鳞低嘶 | 细密的鳞片摩擦、气流和短促尾颤 |
| B 沉铜钟尾 | 铜质尾锤与地砖、甲片碰撞后的衰减 |
| C 幽谷回啸 | 气腔共振、尖啸和声波反馈 |
| D 巨蟒震怒 | 厚重腹腔低吼、强咬合与躯体重量 |

## 试听与挂接依据

快听每 10 秒换一组。完整条 48 秒，各段起点为苏醒 0、待机 2.65、缓行 8.40、追击 10.60、收身 12.65、咬空 13.50、甩尾 14.94、扑咬 16.55、重砸双咬 18.35、尖啸 22.35、共鸣蓄力 24.40、击钟 28.45、三拍反制 30.75、破势 34.35、受击 40.60、击退 41.40、眩晕 42.60、死亡 45.00 秒。完整十拍另存，每组 15 秒。

- [运行时映射](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp) 的 TailGroundSlam 实际使用 A_Belltail_TailSlamDoubleBite。按 [播放倍率](../../Source/FPSGAME/Monsters/BelltailPursuit.cpp) 反算实际秒数，横扫为 1.22 倍，扑咬、近咬和重砸的后段分别为 1.35、1.36 和 1.28 倍。缓行和追击均对应 416 cm 腹部位移一轮，参考速度 205、420 cm/s。Idle、Crawl、Rush、Resonate、Stun 提供循环接缝。
- [攻击窗口](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 按 60 fps。近咬 30–34 帧，横扫 38–50 帧，横扫、后尾、正面落锤分别为 63、58、80 帧，两次追咬为 106–113、146–153 帧。动作、地面接触和伤害接触单独出轨。尖啸从第 18 帧起蓄力，34–77 帧释放，命中反馈独立。
- [尾鼓](../../Source/FPSGAME/Monsters/BelltailDrum.h) 从第 36 帧开始，每隔 90 帧落锤。正常示例按 0.60 秒首锤、1.50 秒间距、接触后 0.25 秒扩散编排。反制示例用三次有效回击、第三拍破势和 6 秒露喉替代余下震波。普通露喉另留 3.6 秒版本。正式接入时按反制掩码、实际中断和碰撞分流。
- [巨钟](../../Source/FPSGAME/Dungeons/HedgeThornBell.cpp) 的原有 SW_ThornBell 只在成功击钟和反制的情境试听使用，未混入任一独立分轨。尾击巨钟第 53 帧为接触点。十拍样例未叠加当前复用的观者砸地声。死亡的腹部和铜尾落地分别提供音效，试听位置仅示范动作衔接。

## 来源与恢复

Colab 离线。本批使用本地项目声音、CC0 生物拟音和录音切片，部分底材是 CC0 MP3 预览，导出 PCM 不会恢复源文件的有损细节。保留来源清单列明的原件，项目素材沿用原许可。

保留 [合成脚本](../../Tools/Monsters/BelltailSerpent/compose_belltail_r1.py)、[选样页模板](../../Tools/Monsters/BelltailSerpent/belltail_audition.html) 和 [共用剪辑函数](../../Tools/Monsters/CandleHusk/compose_candlehusk_r1.py)。恢复到空批次目录时，从工程根使用 `python -B Tools/Monsters/BelltailSerpent/compose_belltail_r1.py --data-root F:/FPSGAMEData`。MP3 导出不覆盖已有文件。
