# 钟尾棘蟒 · 共鸣咆哮 R1

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29 · ResonantRoarR1_20261229 · 树篱迷宫 T4 和独立生成的钟尾棘蟒共用。保留 SonicShriek 动作标识和原骨架。主动敲钟仍停用，十拍尾锤与玩家敲钟反制不变。

## 动作和伤害

[原始骨骼样本](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V3_20261224/Samples/A_Belltail_SonicShriek.npz) 为 111 个间隔，60 Hz。现行[动作时钟](../../Source/FPSGAME/Monsters/BelltailPursuit.cpp) 以 0.80 倍读取，约 2.31 秒。锁向第 26 帧约 0.54 秒。随后蛇头压低，先迎面咆哮，再沿张口方向扫过两侧。[发射参数](../../Source/FPSGAME/Monsters/BelltailShriek.h) 和 [权威攻击结算](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 共用同一组采样。

| 声浪 | 原动作帧 | 释放时间 | 相对朝向 |
|---|---:|---:|---:|
| 正面起声 | 34 | 0.708 秒 | 1° |
| 右侧高峰 | 44 | 0.917 秒 | 45° |
| 回扫 | 57 | 1.188 秒 | 7° |
| 左侧尾声 | 67 | 1.396 秒 | −44° |

- 每一道从对应上下唇中点出发，水平半角 36°，沿射线以 23.04 m/s 前进。以锁向时的角色位置计算最大平面距离 960 cm，起手距离上限 925 cm。原版分别为 645 和 610 cm。冷却保持 9 秒，伤害倍率仍为魔攻 ×1.05。整招共享受击名单，成功躲避会消耗这一轮的接触，后续波峰不会追加伤害。
- 服务器按连续跨过的弧带与目标胶囊半径相交判断，保留高度差、房间边界、原有视线检查，另从对应唇部位置判断到目标的遮挡。被掩体挡住时不受这一道伤害。表现按场地边界、深度与距离渐隐，不依据每块障碍物实时切割整片网格。
- 锁向时复制释放基准、房间范围、序号和起始时间。[表现组件](../../Source/FPSGAME/Monsters/BelltailShriek.cpp) 依据动作年龄重建在途波峰，近口气雾跟随头部，已经吐出的波峰固定在各自原方向。角色死亡、打断或卸载时清理。受击画面的短暂边缘折射继续由服务器通知实际受击的本地玩家，自定义强度开关 `fps.Belltail.ShriekBlur` 保留。主客机需同版。
- 三档弧形网格源分别为 5676、2260、766 个三角形。弧面、破碎肩缘、贴地尘雾和碎屑共用一个材质槽。保留一个口部吐息组件和一盏无阴影喉部光。四道声浪预分配，专服不创建表现组件。
- [声音映射](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 保留已选的 C 组尖啸及 R2 金属层，重采样到新的时间轴，加入工程已有低鸣、兽吼和气流。四次呼气与四次发射同步，正式 WAV 为 48 kHz 24 bit 单声道。远端 Colab 当时不可用，本批使用本地录音，部分 CC0 录音为预览转制，原有素材许可沿用原记录。

## 制作与恢复

Blender 母版及三档 FBX（历史） · [新吼声](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/ResonantRoarR1_20261229/Audio/SW_BT_ResonantRoar.wav) · [音源与参数](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/ResonantRoarR1_20261229/Audio/provenance.json) · [UE 包目录](../../Content/Monsters/BelltailSerpent/Shriek/RoarR1/) · [几何生成记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/ResonantRoarR1_20261229/mesh.json) · [资产导入回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/ResonantRoarR1_20261229/install.json) · [音频回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/ResonantRoarR1_20261229/audio.json)。

原尖啸只保留 R2 母带。由 [声音制作](../../Tools/Monsters/BelltailSerpent/V4/roar_voice.py) 生成新版声音，用 [R1 导入器](../../Tools/Monsters/BelltailSerpent/V4/install_roar.py) 导入吼声与命中后处理。表面由 [V5 导入器](../../Tools/Monsters/BelltailSerpent/V5/import_phase3.py) 负责，当前动作从 V5.1 取用。

## 交付记录

[编辑器构建回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/ResonantRoarR1_20261229/build_receipt.json)。V4.2 首轮合并批次 `0639341335791090674-4a00c5965eb24c868bd6a7feb73ee322` 编译了本次源码，链接阶段触发 LNK1318 符号库容量限制。工程队列完整链接批次 `0639341343707351359-17bf88fe25fb4257ae072fa03aca50d6` 第 19 步重链 UnrealEditor-FPSGAME.dll 并发布。恢复请求 `0639341343714573056-4197c3fde79b4faa83aebd4634ca05b5` 的 UBT 目标已最新，零动作，未复用成功回执，未重复链接，发布至 green。后台导入使用 NullRHI，未运行画面渲染、游戏或联机测试。本轮按用户要求只在本机隔离。
