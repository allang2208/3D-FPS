# 岩石采集的碎裂与石粉

本批只改地表采石表现。十字镐的伤害、矿石生命、采尽记录、掉落规则和魔晶特效沿用现有路径。声音按用户选定的 B、C 敲击和 A 至 D 碎裂接入。

## 运行资产

- [普通命中与采尽](../../../Source/FPSGAME/WorldGeneration/TemperateHillsProduction.cpp) 将敲击位置沿表面法线外移，采尽时使用石块中心、接地点和命中点。主机只发送事件参数，表现由各接收端生成。树木、魔晶走原有分支。
- [碎裂组件](../../../Source/FPSGAME/Production/ProductionBreakEffect.cpp) 复用既有碎裂 Actor 和有界并发，采尽时最多 12 块无碰撞的白崖岩片、9 团灰尘。已预加载时按近远距离分级，20 米外降低尘团数，45 米外不生成尘团。专服不播放表现。
- [资源预载](../../../Source/FPSGAME/Production/ProductionHarvestAssets.cpp) 及 [打包目录](../../../Config/DefaultGame.ini) 使用 `/Game/Items/ProductionTools/StoneBreakDust/M_StonePowder`。密度采用 `/Game/Weapons/GunplayFX/T_MuzzleSmokeMantaflowV14` 的 8×8 序列和 [RollingSmoke.hlsl](../../../SourceAssets/ImpactSmokeCorrosion20260924/RollingSmoke.hlsl)，不修改共享原件。实例数据依次为透明度、随机相位、图集年龄。材质沿用纹理 R 通道、相邻帧混合、边缘侵蚀和深度柔化。

## 地表采石声音 · AudioBC_ABCD

- 普通命中在厚重钝击 B 和短促凿击 C 中等概率抽取。采尽仅播放 A、B、C、D 中的一条碎裂声，每条概率 25%。各次独立抽取，可连续命中同一条。
- [工具接触](../../../Source/FPSGAME/Production/ProductionToolComponent.cpp) 对地表岩石跳过本地旧音效。[地表结算](../../../Source/FPSGAME/WorldGeneration/TemperateHillsProduction.cpp) 仅在提交成功后发送[可靠敲击或碎裂多播](../../../Source/FPSGAME/WorldGeneration/TemperateHillsWorld.h)，每个事件携带共同的随机种子。每端按同一事件种子从[预载清单](../../../Source/FPSGAME/Production/ProductionHarvestAssets.cpp) 取同一条，在敲击点附近播放。音频独立于碎片特效的并发限制。专服不加载和播放这组声音。
- 正式目录为 `/Game/Items/ProductionTools/StoneBreakDust/Audio`。6 条单声道短音效保持试听版的音高、时长和峰值，采用 FORCE_INLINE。3.2 米以内全音量，向外衰减 27 米。NetAudioR2 将敲击和碎裂分别设为 8 路，达到上限时在组内替换最早的声音，重触发冷却为零。
- [母带参数](F:/FPSGAMEData/ArtProduction/SourceAssets/Audio/StoneBreakDust_20261220/master_spec.json) 交给 [master_audio.py](../../AudioPipeline/master_audio.py) 重建。[导入参数](F:/FPSGAMEData/ArtProduction/SourceAssets/Audio/StoneBreakDust_20261220/import_spec.json) 由 [import_audio_ue.py](../../AudioPipeline/import_audio_ue.py) 在[独立宿主](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/Host/StoneAudio.uproject) 执行。保留[导入回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/import_receipt.json) 与[选样及正式发布清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/published.json)。试听页保留全部原始候选，选用情况以正式清单为准。

## 联机排查 · NetAudioR2

- [采集请求](../../../Source/FPSGAME/Multiplayer/ColdSteelInventoryRequests.cpp) 按发起者和请求序号去重，[服务器](../../../Source/FPSGAME/Multiplayer/ColdSteelHarvestAuthority.cpp) 重新判断工具、射线和可采集状态并提交。成功后按是否采尽二选一。采集状态同步、补发存档和移除岩石实例均不触发音效。两个人同时敲击同一位置可以产生两次合法命中。
- [采集子系统](../../../Source/FPSGAME/Production/ProductionHarvestSubsystem.cpp) 发现丘陵世界时异步预载六条音效，音频与掉落资源就绪条件分离。加载中的事件按顺序等待，加载完成后每个事件派发一次。退出场景时取消加载并清空队列。客户端和主机应使用同一版网络协议。
- R2 使用[完整导入参数](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/NetAudioR2/import_spec_r2.json)。只升级已有的并发设置时，在隔离宿主 StoneAudioR2 执行 [rock_audio_settings.py](rock_audio_settings.py)，STONE_AUDIO_R2 指向[批次目录](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/NetAudioR2/)，STONE_SET_CONCURRENCY 为 1 时保存两项设置，为 0 时只读。R1 的六条 SoundWave、衰减包及母带保持原样。恢复并发包时按[发布清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/NetAudioR2/published.json) 逐项使用 Before 里的原件。
- [资产回读](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/NetAudioR2/readback.json) 使用独立 UE 命令行进程。[接收端离线检查](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/AudioBC_ABCD/NetAudioR2/receiver_audit.log) 由同目录的 receiver_audit.py 提取项目 C++ 函数，搭配 standins.in 隔离运行。网络、音频设备、加载器和视觉效果采用测试替身，结果只统计播放调用与音效选择。未实机联机试听。

## 重建与试听

- [材质生成器](author_dust.py) 仅在独立 [StoneHost](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/StoneHost/StoneDust.uproject) 执行，环境变量 STONE_OUTPUT 指向该宿主的批次父目录。复制依赖时保持图集包路径。[正式发布记录](F:/FPSGAMEData/ArtProduction/HillsForestPath/StoneBreakDust_20261220/published.json) 记录新增文件的校验值。
- [离屏演示](capture.py) 通过引擎实际的 StartRockShatter 与 AdvanceBreak 执行两次事件。用 UE 5.8 后台命令行启用 AllowCommandletRendering、RenderOffscreen 和 D3D12，设置 STONE_FRAMES 为独立输出目录。每秒 25 帧，共 96 帧。预览台安排两次接触，采尽后显示两个示意掉落物。演示不驱动玩家、存档、联网或真实背包操作。
- [音效配方](audition.py) 参数为[声音制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Audio/StoneBreakDust_20261220/)和[试听目录](F:/FPSGAMEData/ArtReviews/StoneBreakDust_20261220/)。本地合成使用已有石击瞬态、炉锤声、CC0 石子和砂砾拟音以及此前 MMAudio 生成的碎岩素材。逐条来源及种子见 [provenance.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Audio/StoneBreakDust_20261220/provenance.json)。候选为 48 kHz / 24-bit 单声道 WAV。正式母带从单条候选生成，整段演示混音仅用于试听。
- [打包脚本](pack.py) 依次接收帧目录、试听目录和声音制作源，写出 [GIF](F:/FPSGAMEData/trash/DefenseHarvestGit_20261220/ArtReviews/StoneBreakDust_20261220/StoneBreak.gif)、[MP4](F:/FPSGAMEData/trash/DefenseHarvestGit_20261220/ArtReviews/StoneBreakDust_20261220/StoneBreak.mp4)、[可混搭的离线试听页](F:/FPSGAMEData/trash/DefenseHarvestGit_20261220/ArtReviews/StoneBreakDust_20261220/StoneStudio.html)。页面内嵌试听用 PCM 和实际导出视频，未发布到外部网站。
