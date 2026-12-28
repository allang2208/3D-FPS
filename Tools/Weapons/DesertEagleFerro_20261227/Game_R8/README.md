# 霰弹手炮系统 · Game R8 重锤

2026-12-28。选用 [R7 试听版 B「重锤」](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R7/Preview/B.wav)。[原始候选与暴击规则](../Game_R7/README.md) · [制作记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R8/selection.json) · [音频文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R8/Masters/)

| 使用位置 | 文件 | 声道 |
| --- | --- | --- |
| 玩家本机 | S_Ferro_HeavyHammer_1P | 保留所选立体声 WAV |
| 其他玩家与未知人形 | S_Ferro_HeavyHammer_3P | 由所选文件合成单声道，补偿声道合并时的能量损失 |

两份制作源均为 48 kHz、24-bit、0.94 秒，原音高。第一人称和空间声复用已有音量、并发、武器音效分类与距离衰减。单发手炮在未消音时选用重锤，末发同样处理。双持按各手独立判断。霰弹模式、原厂、金色子弹及消音器继续走原有入口。没有改变射击间隔、弹药、枪声警戒范围或其他武器的公共素材。

## 使用位置

- 游戏音频目录为 `/Game/Weapons/DesertEagle/FerroMKIV_20261228/Audio`。工程 `Content` 联接 `F:/FPSGAMEData/Content`，沿用 Ferro 原有烘焙目录。
- `Source/FPSGAME/Weapons/DesertEagleFerroAudio.h` 定义两份音频的软引用。`WeaponOwnershipPreloadSubsystem.cpp` 收集枪身主声。角色和双持组件装配时填充本机缓存，开火事件使用手炮弹丸对应的模式。没有新增网络事件。
- `Characters/FPSPlayerBodyGunEffects.cpp` 在手炮枪身的装备信息中登记声音，服务端按枪身与消音状态处理开火事件。接收端由 `Weapons/LongGunAudio.cpp` 映射到单声道空间声。`Monsters/UnknownHumanoidPresentation.cpp` 读取对应的武器实例。
- 命中和暴击继续用 R7 规则。模式切换后的第一枪及双持远端听感仍待游戏内试听。

## 恢复

使用工程现有 `FPS_ART_DATA` 根，默认 `F:/FPSGAMEData`。执行 `master.py` 从 R7 原选样生成两份母带及导入清单，再使用 `install.ps1` 经项目队列执行音频导入。制作记录位于 `ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R8`。两份新增音效使用独立包名，未覆盖原始 S_DE50_Fire。回退时只撤销[本版源码补丁](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R8/HeavyHammer.patch)对应的改动，保留其他工作和 R7 暴击规则。未创建 NAS 快照。

[导入回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R8/published.json) 记录了两份 0.94 秒声音，使用 FORCE_INLINE。游戏内主观听感留待实机确认。
