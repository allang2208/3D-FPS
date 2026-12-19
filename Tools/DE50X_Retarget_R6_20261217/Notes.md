# DE-50X R6 · V9 标准换弹重定向

[同步播放页](Index.html) · [加宽原速](DE50X_R6_Wide_1x.mp4) · [加宽慢放](DE50X_R6_Wide_Slow.mp4) · [原视野参数原速](DE50X_R6_NativeFOV_1x.mp4) · [原视野参数慢放](DE50X_R6_NativeFOV_Slow.mp4) · [R6 无字幕](DE50X_R6_Clean.mp4)

## 本次内容

只处理本次提供的 GMA 中 mg_iw9_decho 的标准 reload、P0、记录 79。左侧按原模型的骨骼关系在本地离线播放，手臂用 GMod 的 HEV 手臂。右侧由原始动画轨道驱动项目的 DE-50X 和 V9。未使用 R5.2 手编时间轴。沿用 R5.2 的外观、绑定参考和材质。

上臂、前臂、扭转、腕、掌骨和各节手指按同侧关系映射。手指结合原始指节与手套辅助骨的姿态，转换到 V9 的关节轴和参考握姿。主体、上部、饰件和两个独立弹匣都使用各自的源变换。此分支上部相对主体没有独立行程，未另加空仓分支的运动。相机使用原始镜头骨的平移与转动，保持原来的时机，没有额外合成抖动。

## 时间与构图

- 原始 66 个采样点，30 fps，首尾跨度 65/30 秒。左右从同一个采样点开始，首尾同时结束。源采样之间按父骨局部空间做平移插值与旋转球面插值。
- 两档速度都输出 60 fps。原速取 131 帧，慢放取 391 帧。计时器显示动作本身的时间。慢放的每第三个采样与原速相同。
- 两侧共用布景和同一视野。默认加宽观察用 90，原视野参数用 64。第 1.000 秒可以同时看到两个弹匣。加宽版更便于审看左手从画面下沿进入的全过程。
- 底部角速度按动作原速计算。离线视角峰值两侧均约 58.46°/s，累计角度均约 18.21°。这只说明镜头轨道的同步情况。[镜头数据](sync.json)

## 复核范围

Blender 工程保存后重新打开，逐帧读回 391 个姿势的手部顶点、骨骼和相机。把手部接触修正作为骨骼之前的独立形态键层。每个采样检查了左右手相交、同手非相邻三角面自交、手与五组道具表面、双弹匣之间的交叉，受检采样未检出相交。没有做连续时间碰撞证明。视频已全部解码，并以原速帧与慢放对应帧进行对照。

素材尺寸、指腹和手套厚度、网格轮廓均不同，进行了绑定位姿和接触补偿，不能逐像素重合。原版一侧是离线 MDL 求值，未录制游戏运行时的额外呼吸、动态视野或相机效果。成片为静音，使用 GPU 离屏渲染。另附 Blender 工程的 Cycles 抽帧。未接入 UE。

[Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6/DE50X_V9_R6.blend) · [完整 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6/SK_DE50X_R6_Full.fbx) · [仅骨骼 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6/A_DE50X_Reload_R6.fbx) · [逐帧表](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6/Sampling.csv)

动画母版包含可编辑的 R6_DE50X_Reload_P0 骨骼动作和同步的 R6_Contact 表面修正动作，不依赖 PC2。完整 FBX 导出骨架、网格、动画和形态键，未嵌入材质。仅骨骼 FBX 不携带表面修正。FBX 没有 Blender 摄影机实体或布景，保留摄影机骨骼。尚未验证外部导入器如何还原这些通道，画面以 Blender 母版为准。
