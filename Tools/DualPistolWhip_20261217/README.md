# 双持 R3 · 原项目 V5 发力与转枪

[制作索引](../../Docs/Production/README.md) · [R2 作者版](../DualPistolSpin_20261217/README.md) · [SpinRecoveryV5](../../SourceAssets/DualPistolQuickCombat20260920/SpinRecoveryV5/README.md) · [项目快速近战时钟](../../Source/FPSGAME/Weapons/DualPistolQuickCombatMotion.h)

## 审片

[原速同步对比](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R3/V5_R3_1x.mp4) · [四分之一速](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R3/V5_R3_Quarter.mp4) · [R3 单画面](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R3/R3_Clean_1x.mp4) · [逐帧播放器](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R3/Index.html) · [R3 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R3/Master/Dual_V9_Whip_R3.blend)

对比片左侧读取原项目 M1911 的 SpinRecoveryV5 compact 正常、空仓两组左右手动作和原枪各组件。两侧统一绑定 V9 手模，同一场景、同一镜头运动、同一时钟。右侧为夜鹰和沙鹰的 R3。每组 2.45 秒，正常和后锁各两组，各枪轮换一次左右手，共八次。镜头下方的时间以本次动作开始为零，原速 60 fps，每两帧原始采样输出一帧并混合少量短曝光。慢放把每秒 120 个姿态按 30 fps 播放，原音同步降速。对比为离线三维渲染，未改 UE 资产或游戏代码。

| 组 | 左手 | 右手 | 状态 | 先手 |
|---|---|---|---|---|
| 01 | DE-50X | N9 | 通常 | 右 |
| 02 | N9 | DE-50X | 通常 | 左 |
| 03 | DE-50X | N9 | 后锁 | 右 |
| 04 | N9 | DE-50X | 后锁 | 左 |

## 动作移植

直接从项目 SourceAssets/DualPistolQuickCombat20260920/SpinRecoveryV5/M1911 下两份 QuickCombat_Editable.blend 读取每个动作的 97 个姿态（含首尾）。主攻肩、上臂、肘、腕位置轨迹来自这组采样。用手腕注册各自枪根，R2 手指、食指支点、枪型旋转平面和非主攻臂退让继续生效。V5 第 0.18 秒接触、0.32 秒随挥结束，0.435 至 0.675 秒按原五次平滑曲线转动整圈，第 0.8 秒结束。接柄后额外加一段绕手腕的角度衰减，夜鹰时间短，沙鹰下压稍大，末端权重归零。仅保留原厂枪型；未制作附加瞄具或长枪口件的新轨迹。

镜头取自 QuickCombatPresentation.cpp 的双持分支、QuickCombatImpactShake.h 和 FPSGAMECharacterCamera.cpp，使用默认 0.45 强度及 75 度垂直视场，位置按 120 Hz 指数回稳。比较中按接触时刻触发一次冲击，视模型随相机运动。默认静止场景不模拟网络、移动、实际击中目标或其他叠加反馈。声音共用工程 S_QuickCombatSwing 和 S_MeleeHit_Quick，另叠轻微旋转与回握提示音。Blender 工程内含新动作、相机和分段声轨，审片环境与标签由离线渲染脚本生成。

## 恢复

- 工程入口 Tools/DualPistolWhip_20261217，工作缓存 Work/DualPistolWhip_20261217。[制作回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolFit_20261217/R3/Files.json) · [预览回执](F:/FPSGAMEData/ArtReviews/Weapons/DualPistolFit_20261217/R3/Files.json)。R1、R2 与游戏中的既有版本保留。
- 依赖 R1、R2 制作缓存、本地 V5 工程、M1911Hero20260913 贴图、项目 V9 手模和两枪既有制作源。运行 Blender 5.1 后台 read_v5.py，再用 Python 3.11 运行 whip.py、sound.py、pack.py。Blender 后台执行 blender.py。原速和慢放使用同一批 capture.py 样本，随后执行 edit.py 和 teaser.py。deliver.py --publish 只向新版本目录归档。
- Master/QuickCombat 中八个 npz 含右手 r、左手 l、映射名称、视角、时钟和接触参数。骨骼为厘米制相机局部空间矩阵，view 为单独的相机反馈。场景子目录下的 r.npy、l.npy 已经施加视角跟随，勿再乘一次。V5_ 开头的子目录用于左侧对照片。
