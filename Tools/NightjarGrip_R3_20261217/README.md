# NIGHTJAR N9 夜鹰 · V9 握姿和检视修正 R3

2026-12-17 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [R2 基线](../NightjarN9_20261217/README.md)

[重点动作原速](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R3/N9_Grip_R3.mp4) · [同机位慢放](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R3/N9_Hands_Compare.mp4) · [三处关键帧](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R3/N9_Hands_Close.jpg) · [待机与瞄准](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R3/N9_Support.jpg) · [完整审片页](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R3/Index.html)

[Blender 动作母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R3/Animation/N9_V9_ActionLibrary_R3.blend) · [独立 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R3/Animation/Exchange/) · [动作时间表](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R3/Animation/Timeline.json) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R3/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R3/Files.json)

## 修正范围

保留 R2 的模型、手模拓扑、相机、武器、弹匣、动作长度、音效与事件。75 条独立动作共用 R3 手部修正，76 个审片入口沿用 R2 编号。开火及其他动作仅在共用持握姿势时接入左手修正。标准检视和其他检视变体使用各自的动作时间与弹匣轨道。R2 保留在原目录。

- 支撑手参考沙鹰定稿沿用的 R7 动态待机，将前臂、掌根、指节的差量转换到 N9 枪身坐标，持握接触解除后平滑退出。待机与瞄准时左腕沿枪身横轴内收约 3.9 毫米。瞄准进出时保持同一参考。修正 Blender 动作条边界，前一段末帧不再占用下一段首帧。
- 普通检视第 156 帧与空仓检视第 124 帧，采用同段翻转前后仍握稳的姿势限制无名指和小指外张。对中指、无名指和小指整链调整间距，保留原有食指和腕部动作。普通检视 6 条、空仓检视 3 条均覆盖。
- 空仓检视第 320 帧，按活动弹匣的局部表面求解拇指对掌弧线与接触。按照弹匣长度给掌根留位，通过指节旋转、软过渡和边缘间隙修正处理接触与释放。保留原始翻转节奏。
- 帧号均为本段从 0 开始、60 Hz 的采样。首尾和事件的时钟详见 Timeline.json。视频逐帧为 30 fps。对比片在三个截图位置短暂停留，左右共用裁切和摄像机，左侧为 R2，右侧由已保存的 R3 母版读回。

## 本次检查

- [读回结果](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R3/Evidence/matching.json) 涵盖 118 个抽样帧，手部表面与制作姿势最大顶点差小于 0.001 毫米。待机、持瞄、瞄准进出及 9 条检视的道具、镜头和采样时间与 R2 一致。
- [局部三角面交叉记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R3/Evidence/verified.json) 共 991 个采样时间点。检视右手问题窗口 510 次，空仓左拇指窗口 248 次，待机及瞄准 233 次。包含标准分支半帧插值。右手窗口未检出食指至小指与同手非邻面、枪架及套筒相交。拇指窗口未检出拇指与弹匣相交。标准空仓检视 5.33 秒，指腹采样到弹匣最近距离由 22.87 毫米降到约 0.29 毫米。
- 掌指贴合区仍有双手之间的网格相交，个别过渡样本有少量同手非邻面接触。交叉对数不表示侵入深度。未做全库每帧零穿插验收，未导入 UE 或运行游戏。

## 恢复

首选 R3 母版和 Animation/Exchange。按配方重建时使用工程上级目录 Work/NightjarGrip_R3_20261217、[R2 的本地制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/)、R2 原有制作缓存及工具、DE50X_Set_R7_20261217/idle/motion.npz。Python 3.11 执行 solve.py、channels.py。Blender 5.1 后台执行 master.py、exchange.py，再用 readback.py、readfocus.py 读回。局部检查用 Python samplemesh.py 和 Blender contacts.py、verify.py。预览按 Python compare.py、film.py、storyboard.py、slow.py、assemble.py、deliver.py 执行。deliver.py --publish 以新目录发布，遇到同名异值文件不覆盖。
