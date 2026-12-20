# ASH-12 · Oden 开火及消音 · Shots R1

[制作索引](../../../Docs/Production/README.md) · [Game R1](../README.md) · [正式音频包](../../../Content/Weapons/ASH12/Oden_R1/Shots/) · [声音清单](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Shots_R1/saved.json)

本版只更新原厂、蚀日、蔷薇线共用的开火和消音枪声。保留换弹、检视、机械动作、弹射和传说技能声音，不修改射速、伤害、弹药、后坐、消音器判定或噪声传播。

## 来源与制作

项目本地 GMod 包 2528829149 的 mg_asierra12。SWEP 普通开火使用 `mw19.asierra12.fire`，消音使用 `mw19.asierra12.fire.suppressed`。音效别名登记在 `lua/weapons/mg_base/modules/sounds/mw_sounds_ar_asierra12.lua`，指向 `weap_ash12_fire_plr_01.wav` 和 `weap_ash12_sup_plr_01.wav`。普通 WAV 左右声道不对齐，消音 WAV 前 100 毫秒的右声道比左声道弱约 36 dB。本版选用同包同名的 OGG 组，普通 01 至 04，消音 01 至 06。轮换逻辑使用本项目的非连续重复随机选择。来源许可沿用原素材，本地制作不代表获得对外分发授权。

- [母带处理](master.py) 读取本地 GMA，浮点解码并重采样为 48 kHz。保留起音前约 0.42 毫秒和完整自然尾音。第一人称双声道 35 Hz 高通，远端与炮塔单声道 45 Hz 高通。全部共用一个增益，最高峰留 1.7 dB，输出 24-bit PCM WAV。
- [发布](publish.ps1) 将母带保存到 [F 盘制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/Shots_R1/)，通过项目批次互斥调用 [无界面导入](import_shots.py)，在 `/Game/Weapons/ASH12/Oden_R1/Shots` 创建 20 个非循环 PCM、ForceInline 声音。D 盘 Content 联接 F:/FPSGAMEData/Content，沿用已有 Oden_R1 打包目录。
- [接入](integrate.py) 只替换 ASH-12 的物品开火声、装备默认音、预载和声音库。普通与消音的录音编号分别在 [长枪声音库](../../../Source/FPSGAME/Weapons/LongGunAudio.cpp) 选择。[远端](../../../Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp) 在原有事件校验后切到相同编号的单声道声音。[炮塔](../../../Source/FPSGAME/WorldGeneration/VillageTurretAudio.cpp) 装备时取得同一组空间音源。预载与播放都用 [编号映射](../../../Source/FPSGAME/Weapons/ASH12ShotAudio.h)，无新增网络消息。

## 恢复

[批次目录](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Shots_R1/) 保存逐件回执、源文件散列、集成补丁、配方和构建日志。工作目录为 `Work/ASH12_Oden_Game_20261218/ShotAudio`。恢复旧音色时按 integration.patch 逐处撤回本批修改并重建 FPSGAMEEditor，保留其他并行修改。旧普通声 Audio20260919 和消音声 SuppressedAudio20260920 均原位保留。未试听、未启动游戏或联机验收。NAS 待备份。
