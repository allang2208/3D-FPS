# V9 双持 R2 · 快速近战转枪

[制作目录](../../Docs/Production/README.md) · [R1](../DualPistolFit_20261217/README.md) · [近战时钟](../../Source/FPSGAME/Weapons/DualPistolQuickCombatMotion.h) · [原始转枪配方](../../SourceAssets/DualPistolQuickCombat20260920/SpinRecoveryV5/recovery_solver.py)

## 审片

[原速专项 13.6 秒](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R2/Dual_R2_Spin.mp4) · [四分之一速专项](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R2/Dual_R2_Quarter.mp4) · [整套双持](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R2/Dual_R2_FirstPerson.mp4) · [逐帧审片](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R2/Index.html) · [Blender 六场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R2/Master/Dual_V9_Spin_R2.blend)

原速 60 fps。前两个场景先右夜鹰配左沙鹰，再交换左右。各展示两次正常快速近战、依次末发、两次空仓快速近战与收枪。后四个场景沿用 R1 的射击、换弹、行走、冲刺、检视和双枪组合，双夜鹰与双沙鹰的快速近战同样使用 R2 回收段。慢放对前两段的八次出手分别取 120 Hz 姿态，以 30 fps 播放。转角为绕食指支点的相对旋转，不含手臂摆动和视角偏转。慢放帧号以一次挥击的开始为零，每个单位相当于 1/60 秒。

## 制作说明

- 使用工程原有的左右快速近战骨骼动作和 SpinRecoveryV5 的分层思路。保留 0.8 秒动作时钟和 0.18 秒接触标记。主攻手序号由现有角色逻辑决定。没有新增打击判定。
- 在挥击后的回收段稳定腕部，以各枪护圈内的食指指腹为支点，把套筒、扳机、弹匣和其他随枪零件作为一个刚性组转一圈。不同枪、左右手及后锁状态使用各自旋转平面。拇指先接柄，随后中指、无名指与小指分批回握。手臂使用 R1 的定长解算，非主攻侧先下收再恢复。近战挥动声来自项目 QuickCombatSwingAudio20260918，回转另加较轻的掠过声和接柄声。
- 夜鹰背部 N9 / Backplate 小件在 R1 的渲染缓存中随套筒移动。R2 按其轴心位置绑定到 WPN_Hammer，仅改本次作者网格和渲染数据。场景为原厂枪型，未对全部枪匠配件单独制作避让。fit_axis.py 为姿态制作时的近似包络工具，未做逐三角形全动作验收。
- 本轮仅为离线制作，未改 UE 包、角色时钟、原始模型或游戏输入。场景中保留两侧本地动作键、相机、弹匣、弹壳与混音。离线预览额外使用摄影棚背景、短曝光、枪口光效和状态栏。游戏内效果未验收。

## 制作与恢复

工程 Tools/DualPistolSpin_20261217，工作文件 Work/DualPistolSpin_20261217。R1 的 render.py、effects.py 是共享预览模块。其余工程依赖沿用 R1。执行 Python 3.11 的 solve.py、mix.py、pack.py、clips.py，Blender 5.1 后台执行 blender.py，再执行 movie.py、edit.py、extras.py 和 deliver.py --publish。恢复已交付场景可直接打开母版。

[制作清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R2/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R2/Files.json) · [动作切片](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R2/Master/QuickCombat/Beats.json)。八组动作按主攻枪、手侧及空仓状态区分，每组含双臂与镜头的 49 个采样。场景时间轴使用 Blender 第 1 帧为起点，切片索引为零起点。R1 另存保留。
