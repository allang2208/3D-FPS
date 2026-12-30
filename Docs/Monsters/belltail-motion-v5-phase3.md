# 钟尾棘蟒 · V5 第三期

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

`Motion_V5_Phase3_20261230` 接续[第二期](belltail-motion-v5-phase2.md)，覆盖树篱迷宫和开发菜单共用的 [ABelltailSerpentLord](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp)。保留原有 36 骨绑定、战斗动作编号、伤害倍率、出招时长与范围。蛇主动敲钟仍已停用，玩家敲钟反制继续生效。

## 连续砸地

[动作](../../Tools/Monsters/BelltailSerpent/V5/resonance.py) 从 V5 待机首帧开始。腹部先卷起，尾节逐段起拱，抬锤时前身向另一侧压住重心。每拍分别设置拱高、反扭方向与头颈俯仰。锤体下落加速，接触后靠近锤头的柔性节先回弹，前颈稍后缓冲。最后一击结束后从侧面展开，回到原来的 S 形支撑。

- `A_BT5_TailDrum` 按 60 Hz 制作，F0–900，共 15 秒。撤掉旧版播放时对下降和回弹的二次变速。第 36、126、216、306、396、486、576、666、756、846 帧落锤。原有抬锤、落锤、反制与冲击波声沿用 R2。
- 落点取各拍锤头最低 1.5 cm 金属表面重心的平均值。服务器在开招时探地并锁定，十拍共享。下砸辉光从本拍锤头两端中点逐帧插值，落锤后转至地面。维持[巨钟提示和震波 R3](belltail-drum-resonance-r3-20261229.md)。
- [服务器节奏](../../Source/FPSGAME/Monsters/BelltailDrum.cpp) 仍为接触前 15 帧至接触后 15 帧，右端不含。无反制时待窗口结束后放出半径最高 24 米的冲击波，连续三次反制保持 6 秒弱点。客户端依照服务器反制和放波标记显示，不能自行预测成功或失败。

## 声波咆哮

`A_BT5_SonicShriek` 按 60 Hz 制作，F0–111。保留 0.8 倍速，实际每秒 48 个源帧，共约 2.31 秒。先低头压颈，再抬高胸颈、后收吸气。第 26 帧锁向，张口前送，在一次持续呼气中转头扫过两侧。四个重音分别驱动下颌、颈部回弹和口部气流。结束后低头卸力，再恢复警戒。

| 发射 | 源帧 | 起招后时间 | 相对方向 |
|---|---:|---:|---:|
| 正面 | 34 | 0.708 秒 | 0.66° |
| 右侧 | 44 | 0.917 秒 | 44.31° |
| 回扫 | 57 | 1.188 秒 | 6.47° |
| 左侧 | 67 | 1.396 秒 | −43.68° |

- [新特效网格](../../Tools/Monsters/BelltailSerpent/V5/pressure.py) 各有三档 LOD。近口网格按上颌和下颌中点及角度定位，吸气时冷色向内汇聚，起声后切换为向外的金色气流。独立弧形波峰使用折射、翻卷边缘、地面尘带和碎屑。顶点偏移只调整高度。四道波峰沿用预建组件。
- [判定](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 与[声波显示](../../Source/FPSGAME/Monsters/BelltailShriek.cpp) 使用同一轨迹（历史）。服务器锁定的脚底、朝向、房间边界和动作序号用于还原发射。各波峰保留 72 度扇面、23.04 米每秒、距角色最远 9.6 米及整招单目标一次命中。仍由服务器处理遮挡，画面按房间与最大距离裁剪。
- [声音](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 保留[共鸣咆哮 R1](belltail-resonant-roar-r1-20261229.md) 吼声和原有命中声。受击音和局部画面反馈根据首次扫到目标的采样帧计时。主客机更新应同时包含新代码与新资源。
- [姿态衔接](../../Source/FPSGAME/Monsters/BelltailTransitions.cpp) 对受控和正常收尾分别分配前后身过渡时间。[循迹与接地](../../Source/FPSGAME/Monsters/BelltailTrail.cpp) 在砸地第 16 帧、咆哮第 20 帧前退出，在第 869–899 帧、第 84–110 帧恢复。旧版 V4 和 R1 回执仅对应历史轨迹。

## 制作和恢复

D 盘脚本入口 [phase3.py](../../Tools/Monsters/BelltailSerpent/V5/phase3.py)。输入沿用 V2 骨架、几何和解算器，V5 第一期待机及参考动作、第二期曲线工具、V4 I 落锤姿态与 V3 咆哮关键朝向。先以 Python 3.11 执行 `bake`，用 480 Hz 步进计算次级扭转并输出 60 Hz 采样，再以 Blender 5.1 后台执行 `export`。F 盘保留制作母版（历史）、[采样](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase3_20261230/Samples/)、动画 FBX（历史）、[两套特效源及分级网格](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase3_20261230/Surface/)、[接触与口部参数](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase3_20261230/contacts.json)、[网格记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase3_20261230/mesh.json) 和[导出记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase3_20261230/exports.json)。

[导入脚本](../../Tools/Monsters/BelltailSerpent/V5/import_phase3.py) 用项目 UE Python 队列导入四个表面相关资产。依赖 V4 的 install_shriek 工具函数和 V5 的 crest、crest_lift、throat 三个 HLSL 文件。两段攻击使用 V5.1。

[正式合批发布](../../Saved/BuildEditor/QueueV2/Results/0639341966188702123-e129cfc8a0114b4db5697fa96d693a97.json) 及[回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase3_20261230/build_publish.json) 记录 V4.2 合批 5 步，实际链接 UnrealEditor-FPSGAME.dll 并发布到 green。首次编译中的局部枚举别名已修正。[导入批次](../../Saved/BuildEditor/QueueV2/Results/0639341963962592796-0945340c0e7147ed999168834d56ef15.json) 使用同一构建，[保存回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase3_20261230/import.json) 记录两条 AnimSequence、两个静态网格和两个材质。按项目规则未进行渲染、试听、实机或联机测试，本轮按用户要求只在本机隔离。
