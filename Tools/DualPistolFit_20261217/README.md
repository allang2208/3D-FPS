# 双持手枪 R1 · 夜鹰 N9 与沙漠之鹰

[制作索引](../../Docs/Production/README.md) · [夜鹰与沙鹰游戏基线](../Nightjar_Game_20261217/README.md) · [审片页](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R1/Index.html) · [Blender 场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R1/Master/Dual_V9_R1.blend)

本次交付为第一人称离线动作预览，未改变 UE 正式资产、伤害、输入、弹量、存档或联机事务。移动镜头中的枪口火光、热烟、照明与场景来自独立预览渲染器。背景、屏幕标记与枪口粒子未写入 Blender。该文件包含四组骨骼动作、相机、武器、弹匣、弹壳和立体声。场景选择器切换组合，关键帧起点为第 1 帧，动作表和时间码从 0 计。指套皮肤和握把几何来自项目 V9 和两把枪的现用母版，枪械的两边使用相同实体结构。

| 原速起点 | 左手 | 右手 | 场景 |
|---|---|---|---|
| 00:00.00 | 沙鹰 | 夜鹰 | Crossfire，拔枪、独立点射、交替、掩护换弹、齐射和后锁 |
| 00:17.40 | 夜鹰 | 沙鹰 | Recovery，空仓装备、错峰空仓换弹、复进与另一手继续射击 |
| 00:32.13 | 夜鹰 | 夜鹰 | Traverse，走跑、急停衔接、左右近战和空仓冲刺 |
| 00:43.90 | 沙鹰 | 沙鹰 | Mass，交替让位检视、重型后坐、空仓近战和收枪 |

- 动作层。用项目既有左右手独立动作做底，直接读取 Nightjar_Game_20261217 与 DesertEagle_Game_20261217 中项目骨架、两枪定稿单持的握姿和开火机械轨道。用户提供的 Workshop 3529260905 原包未提供可直接使用的整套双持序列。此次双持为项目适配和分手编排。与单持检视、双手换弹区分，保留基本扳机、击锤、锁止通道。每侧按腕点和双骨 IK 解手肘，前臂分配扭转，手指随握柄变换。横挥按现有近战弧线调整，回握段保持手掌与枪接触。
- 避让层。用手掌、护圈、前端包络预估交叉，按左右动作优先级向外分配位移，邻帧渐入渐出。近战与检视期间非活动手提前撤开。该处理用于预览轨迹，并未做全网格无穿模保证。
- 换弹层。沿用 DualPistolReloadTiming 的前段 Hermite 曲线和项目 1.33 倍时长，保留出匣、入匣、空仓复进接触。旧匣脱离后受重力下落，取新匣与入匣在镜头下沿完成。首次普通换弹相差 143 帧，首次空仓换弹相差 145 帧。这里展示的是指定时序下的动作，尚无游戏内自动排程。
- 声音。两侧使用对应武器的现有 48 kHz 玩家声音，按手别声像与动作时间轴混合。补充运动衣料声和落壳层，慢放同步降速。预览使用独立短段，单独设置各段开局剩余弹量，未模拟弹药消耗。

## 制作与恢复

入口为 Tools/DualPistolFit_20261217，缓存为 Work/DualPistolFit_20261217。[审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R1/Files.json) 与 [制作清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R1/Files.json) 分开归档。R1 保留新动作的世界空间矩阵、每段局部键、可编辑场景与音轨。沿用项目既有工作源和本地素材目录，未覆盖夜鹰 R5、沙鹰 R13 及已接入的版本。

用 Python 3.11 依次运行 solve.py、mix.py、pack.py。Blender 5.1 后台运行 blender.py。预览执行 movie.py、edit.py、highlights.py，deliver.py --publish 发布新版本。依赖项目 Work 下两把枪的已登记缓存、DE50XReview_R51_20261217 的 GPU 工具和摄影棚底图、BareSkinV9M4_20261017，以及两把枪各自 Game_R1/Export 中的贴图和音效。
