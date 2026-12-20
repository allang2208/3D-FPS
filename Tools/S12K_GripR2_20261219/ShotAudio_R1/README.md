# S12K 开火试听 R1

[切换试听](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/ShotAudio_R1/S12K_Listen.html) · [整段 MP3](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/ShotAudio_R1/S12K_R1_AB.mp3) · [分层制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/ShotAudio_R1/) · [来源与输出记录](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/ShotAudio_R1/manifest.json)

2026-12-20 已选定 R1，试听页保留。首段为普通开火，3.98 秒后为消音。两段各单发、四连发。按 gunsmith.json 原厂 220 毫秒间隔排布。AKM_R2 的基准 fire 动画中，枪机在 240 Hz 采样的第 8 帧达到最大行程，第 20 帧回位。音频只对齐两次轻微碰击，不叠加完整拉栓或退壳落地声。普通声强调短促的低频和室外反射，消音声缩短压力声与环境尾声，保留动作细节。两组各四个轻微变体，候选为 48 kHz、24 位立体声，分轨保留同一相对增益。

## 取材

- 主声来自 [Kobrakon47 的 Saiga 12K 录音](https://freesound.org/people/Kobrakon47/sounds/569309/)，消音层使用 [UnderlinedDesigns 的设计音](https://freesound.org/people/UnderlinedDesigns/sounds/188499/)。消音版本为游戏混音，未取得同型号装消音器的独立现场录音。
- [TotallyPhilip 的机械音](https://freesound.org/people/TotallyPhilip/sounds/755495/)仅截取瞬态。[moosegravy 的室外枪声](https://freesound.org/people/moosegravy/sounds/431825/)用于反射层。上述均为 CC0 页面提供的高质量 MP3 预览。低频辅助使用项目保留的 [Free Firearm Sound Library](https://opengameart.org/content/the-free-firearm-sound-library) 中 Mossberg N_26P 的三个片段，CC0，贡献者详见清单。制作输出的采样格式不代表原始音源全部无损。
- 检索参考包括 [Saiga-12 专业素材库](https://pole.se/product/saiga-12-12g-solid-slug/)、[Range Toyz 消音录制视频](https://www.youtube.com/watch?v=i0QiAMm6HHM) 和 [PUBG 的 S12K 消音片段](https://www.youtube.com/watch?v=XP2rMli0qrA&t=521s)，未使用这些视频或商业库的音轨。

## 游戏接入 · 2026-12-20

用户选定第一版的普通和消音开火声，范围仅限 S12K。[正式声音包](../../../Content/Weapons/Saiga12K/Shots_R1/) · [正式母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/ShotAudio_R1/FinalMasters/) · [声音发布回执](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/ShotAudio_R1/published.json) · [源文件变更记录](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/ShotAudio_R1/changes.json) · [构建记录](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/ShotAudio_R1/build.json)

- R1 的八条 48 kHz、24 位立体声直接保留试听版 WAV。每一条另生成 L/R 均值的空间单声道版。全套存为 16 个独立的非循环 PCM SoundWave，随装备预载。播放时沿用游戏原有总线、衰减、并发和响度系数。
- 只有 `ue_saiga12k` 使用 `/Game/Weapons/Saiga12K/Shots_R1/S_S12K_Open_01…04` 和 `S_S12K_Suppressed_01…04`。玩家本地按现有轮换逻辑选取，远端按同一编号映射到 `_World`，挂载炮塔按同一套空间音源轮换。更换枪口时按实际装配选组。M870、Super 90 继续引用原来的声音。没有改动射速、击发动作、换弹和其他霰弹枪资源。
- [玩家和挂载武器音源](../../../Source/FPSGAME/Weapons/LongGunAudio.cpp) · [远端预载与播放](../../../Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp) · [炮塔声音](../../../Source/FPSGAME/WorldGeneration/VillageTurretAudio.cpp) · [默认音源路径](../../../Source/FPSGAME/Weapons/Saiga12KWeaponAssets.h)

### 制作和恢复

- 试听阶段使用本目录 `compose.py`、`audition.py`。选定的 Candidates 和 FinalMasters 保留在 F 盘制作源。制作源归档含输入、授权记录及本目录脚本。主工程的 Content 联接 F:/FPSGAMEData/Content。
- `master_approved.py` 取用已选文件并配对空间声。`import.ps1` 从母带导入 F 盘本批 Native 独立宿主。`publish.ps1` 仅发布此前不存在的本批包。工作日志在 D:/FPS3D/FPSGAME/Work/S12K_GripR2_20261219/ShotAudio_R1。
- [回退资料](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/ShotAudio_R1/)的 Before、After 及 S12K_R1.patch 都以同一个修改时点为准。回退时仅逆向应用本次音效相关差异，再构建 FPSGAMEEditor。若文件有并行修改则按差异合并，保留后续工作。旧普通声 `/Game/Weapons/Saiga12K/GameDevAudio20261018/S_Saiga12K_Fire` 和共享消音声 `/Game/Weapons/CommonShotgun/Suppressor20261015/Audio/S_Super90_Suppressed` 均未覆盖。NAS 待备份。
- 未启动 PIE，未做游戏内试听或多人验证。
- 编译归属见 build.json。共享 FPSGAMEEditor 模块包含本批普通、消音和变体路径。随后再构建时，怪物代码 AshenHornbearerLord.h 的 StateSerial 蓝图类型错误使 UHT 停止，未修改该文件。
- 15:36 共享构建在链接前停止。怪物、树篱迷宫、采石场及工人模块报错，具体文件见 build.json。S12K 的正式音效和已链接模块的记录保留。
