# G18 · X13 Auto 装备音效

1. 从[制作目录与功能索引](../../Docs/Production/README.md)的 G18 条目进入，按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)区分制作源、正式资产及回执。正式包位于 `/Game/Weapons/G18/X13Equip_20261218`。[制作源与恢复版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18X13_EquipAudio_20261218/)含原始 OGG、48 kHz / 24-bit 双声道 WAV、UE 文件、修改前后源码及回执。工作目录为 `Work/G18X13_EquipAudio_20261218`。
2. [R2](../G18X13_Game_R2_20261218/README.md) 原装备声 `S_G18_Equip` 的导入源为 M4AnimationAudit 的 equip.wav。首次装备还使用了原 G18 换弹用的 ChargePull、ChargeRelease，分别源于 M16 charge_pull.wav 和 M4 bolt_release.wav。保留所有旧文件及换弹、检视、射击绑定。
3. 采用用户本地 Workshop 3529260905 中 `mg_iw9_golf18` 的 `vm_iw9_golf18.mdl` 事件 5004。通过 `weapon_iw9_pi_golf_plr.all.lua` 解析到三条 `zeron/golf/p24_pi_golf17_*.ogg`。名称带 golf17，实际由 X13 使用。本地未找到 SWEP 额外引用的 `MW19_P320.Raise*` 别名注册，不叠加替代层。`Viewmodel.Small` 沿用已导入的基础包小幅装备轻响 `gear_rattle_weap_small_01.ogg`，来源见 `Work/AKM_MW19_Game_20261218/audio_manifest.json`。未改动共享资产。

| 现有动作 | 30 Hz 源帧与声音 |
|---|---|
| 单持首次有弹装备 draw_first | 0 提枪，7 拉动，10 轻响，19 复进，20 轻响 |
| 常规及空仓拔枪 draw | 1 提枪 |
| 独立左手、双持及混搭的 equip / equip_empty | 各自第 1 帧提枪，沿用各手的启动时间及装备倍率 |

- 去掉旧音频的 225 ms 跳头，保留新波形完整前导和音高。母带仅对超出峰值余量的片段衰减，增益及原始 SHA-256 见 `source.json`。装备轻响以项目 0.42 倍混入。
- 使用原动作时钟，按装备速度与加速效果换算一次。沿用各手打断停止、机械音预载、联机声音清单和现有 `/Game/Weapons/G18` 打包目录。没有更改装备动作或换弹机制。
- 恢复时依次使用 Python 3.11 的 `prepare.py`、隔离 UE 5.8 的 `stage.ps1`、新增包发布 `publish.ps1`。按 `runtime_files.txt` 合并源码，用 `when_free.ps1` 构建 FPSGAMEEditor，最后用 `archive.py` 归档。已有版本直接按归档文件恢复，勿覆盖其他批次改动。未启动游戏或进行试听。
