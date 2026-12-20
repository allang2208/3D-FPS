# Dan-Wesson 715 与 RSh-12 · 双持回抬和快速近战声音 Game R3

[制作索引](../../Docs/Production/README.md) · [上版回收动作](../RevolverBasilisk_20261219/README.md) · [声音来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RevolverMotionAudio_20261219/Audio/source.json) · [正式音效](../../Content/Weapons/DanWesson715/BasiliskAudioR3/) · [导入记录](F:/FPSGAMEData/ArtProduction/RevolverMotionAudio_20261219/GameR3/ue_import.json)

## 适用范围

只在双枪状态下让正在装填的那只左轮等弹巢归位再回抬。单持主手、左手单独持枪与原有可见装填的时序保持原样。双持逐发装填与快速装填器共用枪体、手臂和配件的刚性下压，原动画继续播放弹巢、退壳和入弹。合轮后的下一源帧开始平滑回到持枪位置。每只手按自己的时钟运行，不改变入弹、库存事务和总时长。

| 动作 | 源时间依据 |
|---|---|
| 双持逐发开轮 | 解锁 0.25 秒，打开到位 0.48 秒 |
| 双持逐发合轮 | 原装填循环末尾加 0.37 秒 |
| 双持速装器合轮 | 3.05 × 3.85 / 3.60 秒 |
| 快速近战 | 挥击声在接触点之前按动作时钟触发，命中声跟随实际打击或客机预测接触 |

旧的双持开轮借用了 715 快速装填器录音，逐发合轮使用拉机柄释放声。本版从用户的 3529260905 原包提取独立 cylinderopen 和 cylinderclose。按换弹速度反算接触，再减去音频峰值前导。两把枪同时甩开时降低同步声的增益。入弹声、单持录音和开火声不变。

715 和 RSh-12 的快速近战按实际出击手选择声音，挥空也有挥动声。使用本机 2459720887 的三组 MW Base 中型枪械挥击与命中声。单持、双持及独立副手保留原判定和伤害，其他武器保留原触发规则。预载、近战、远端机械声都使用同一组 UE 路径。

## 文件与恢复

- 新音效包位于 /Game/Weapons/DanWesson715/BasiliskAudioR3，实际位置为 F:/FPSGAMEData/Content/Weapons/DanWesson715/BasiliskAudioR3。两种左轮共用，沿用现有打包目录。
- 脚本在 Tools/RevolverMotionAudio_20261219，制作过程文件在 Work/RevolverMotionAudio_20261219。批次、独立宿主和回执位于 F:/FPSGAMEData/ArtProduction/RevolverMotionAudio_20261219/GameR3。原声裁切信息、48 kHz / 24-bit WAV、游戏包及代码恢复副本保存在 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RevolverMotionAudio_20261219。NAS 待备份。
- 在本机授权素材范围内设置 FPS_GMOD_4000 为 Workshop 4000 目录，运行 audio.py、stage.ps1、publish.py、build.ps1 和 archive.py。恢复按 GameR3.patch 的相关段落合并，保留并行修改。没有启动游戏、运行联机或额外试听验收。
