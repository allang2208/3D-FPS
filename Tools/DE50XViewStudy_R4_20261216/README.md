# DE-50X 外观 V2.2 与 V9 第一人称动作 R4

本次保留 [V2.2 模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_2/DE50X_V2_2.blend) 和 [R3 旧工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R3/DE50X_V9_Study_R3.blend)，仅调整 Blender 演示动画。没有改动 UE 资产、玩法或声音，也没有运行 GMod 或 UE 游戏。

- [R4 工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R4/DE50X_V9_Study_R4.blend) 默认显示待机。手臂用逐帧形态键存储 V9 骨骼和矫正求值结果，手持展示物、单独的活动外观件和摄像机保留独立动画。着色所需贴图已内嵌。归档清单见 [Files.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R4/Files.json)，尚无 NAS 版本记录。
- [换弹主体](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R4/03_Reload_Active.mp4) 为 126 帧、2.10 秒。[包含收势的片段](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R4/03_Reload.mp4) 末尾另有 36 帧待机。完整的[连播预览](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R4/DE50X_V9_R4_60fps.mp4) 沿用 552 帧、60 fps、9.2 秒，静音，输出 1152 × 648。为降低预览渲染的显存用量，仅在临时渲染场景将纹理采样尺寸限制到 1024。保存的工程保留原贴图。检视第 385–390 帧在高显存占用期间由 CPU 接续渲染。
- [待机并排](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R4/Idle_Comparison.png) 均取第 77 帧。[换弹并排](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R4/Reload_Comparison.png) 取相近动作阶段，图中分别标出实际帧号。[慢放](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R4/R3_R4_Slow.mp4) 则从两个换弹片段的同一时刻开始，按三分之一速度播放。

## 来源与调整边界

按用户指示读取 E 盘本地创意工坊包 3529260905 的 decho 动画配置、模型序列描述和基础姿势，以及基础包 2459720887 的视模动画事件处理。普通换弹 Lua 配置的 63/30 秒与编译动画的原始采样范围不同。此处采用配置时长作为主体参考。内嵌事件区分左右手的姿势权重，基础包还会在选中相应参数时进行过渡。静态读取无法确认所有运行时叠加。读取的基础姿势中，左肘到腕的方向与腕到中指根的方向夹角约 28.5°，两腕高度接近。R4 用 V9 骨长独立构造约 29° 的待机姿态，没有复制 MOD 的骨骼轨道或模型。

R3 的手指局部偏移改为整臂求解。R4 在左臂坐标变换时分开处理角色肩部与道具空间，混合局部旋转并按父子关系定位手指。动画道具的可见边缘与主体由同一动画父对象控制。接触修正在皮肤平滑之后执行。

## 制作源

同名工作目录位于工程 Work/DE50XViewStudy_R4_20261216，输入沿用 [R3](../DE50XViewStudy_R3_20261216/README.md)。prepare.py 从 R3 准备表面字段，choreo.py 生成动作缓存，view.py 的 save 保存母版，compact 输出轻量预览，encode.py 和 comparison.py 输出连播、分段和对照。
