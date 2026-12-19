# DE-50X 外观 V2.2 与 V9 第一人称接触修订 R3

本次以用户的[检视标注](../../SourceAssets/DesertEagleConcept20261216/V2_2/Inspect_Redline.png)和[换弹标注](../../SourceAssets/DesertEagleConcept20261216/V2_2/LeftPalm_Redline.png)作为画面依据。动作沿用项目 R2 的 60 fps 手部表演和镜头，没有迁移 GMod 原动画轨道。所有调整只用于游戏展示。

## 本版

- [分件模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_2/DE50X_V2_2.blend)。沿用 R2 的整体比例、下沿弧度、已有 UV 和[两套 4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_2/Maps/)。局部内收手掌覆盖的外观轮廓，主要握持区侧视方向最大缩减约 10%，厚度方向最大缩减约 8.5%。原始 V9 皮肤和权重保留。
- [展示动画工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R3/DE50X_V9_Study_R3.blend)。右手使用外壳表面约束校正掌根和手指，左手把携带段的手指姿势和展示道具放入同一坐标系。底部饰边随展示道具一起移动。离手后单独调整手指回收的路径。演示工程里的手部是逐帧绝对形态键，模型与相机保留关键帧。模型合并只发生在演示场景。
- [完整播放](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R3/DE50X_V9_R3_60fps.mp4) 为 1440 × 810、60 fps、9.2 秒静音预览。[三分之一速度对照](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R3/R2_R3_Slow.mp4) 和 [两个关键帧](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R3/R2_R3_Contact.png) 均为左侧 R2、右侧 R3。检视比较第 131–200 帧，换弹比较第 443–494 帧。两版逐帧同序号并排，未补帧。
- [装备](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R3/01_Equip.mp4) 1–96 帧，[检视](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R3/02_Inspect.mp4) 97–390 帧，[换弹](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R3/03_Reload.mp4) 391–552 帧。未导入 UE、未运行游戏。

## 制作源与恢复

工作目录为工程 Work/DE50XViewStudy_R3_20261216。沿用 [R2 绑定及手势输入](../DE50XViewStudy_R2_20261216/README.md) 和原时间轴。R2 的 motion.npz、bind.npz 是本批输入，可由 R2 配方恢复。remodel.py 读取 V2.1 生成独立外观副本，field.py 从外观建立表面采样，correct.py 生成手部与道具表演缓存。view.py 保存场景和渲染，encode.py 与 comparison.py 生成视频及并排画面。修订文件清单见 [Files.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R3/Files.json)。

上一版 [V2.1](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_1/DE50X_V2_1.blend) 和 [R2](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R2/DE50X_V9_Study_R2.blend) 均保留。未登记 NAS 快照。
