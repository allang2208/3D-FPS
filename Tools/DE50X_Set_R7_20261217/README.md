# DE-50X × V9　正式动作套装 R7

从[制作目录与功能索引](../../Docs/Production/README.md)进入。[标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [R6 重定向基础](../DE50X_Retarget_R6_20261217/README.md) · [V9 骨架](../DE50X_V9_Target_20261217/README.md) · [原版离线视模](../DE50XCompare_R52_20261217/README.md)。

2026-12-17。仅保留首次装备、动态待机、普通检视、标准换弹各一条。R6 及更早版本留作恢复。正式资产在外置制作源，本轮没有写入游戏 Content。

- [母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Standard_R7/DE50X_V9_Standard_R7.blend) · [时间轴](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Standard_R7/Timeline.json) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Standard_R7/Files.json) · [制作源目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Standard_R7/)
- [左右同步播放](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Standard_R7/Index.html) · [审片说明](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Standard_R7/Notes.md) · [视频和抽帧清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Standard_R7/Files.json)
- 直接恢复使用完整 Blender 母版。180 Hz 单骨架 NLA 与 V9 蒙皮前的形态键轨配对，移动、裁剪时保持相同起点与长度。各段按时间轴独立取用，片段边界均含尾帧。
- A_R7_* 只包含骨架动画。SK_R7_*_Full 包含相应网格、骨骼和形态键。需要复现贴合时保留对应形态键曲线。FBX 不承载 Blender 场景、可见性驱动、相机实体或打包的材质贴图。镜头骨单独保留，副弹匣离场与显隐按母版处理。未在 UE 导入验证。
- Recipe 存放脚本快照。QA 存放双手接触深度（厘米）、三角面检查和读回记录。Media.json 是各组原速帧与相应对照帧的解码记录。Work/DE50X_Set_R7_20261217 为中间缓存，不要把原始运动缓存、临时场景或握姿候选作为正式版本。

## 需要重新计算时

依赖本次提供的 gmpublisher.gma（可设 FPS_GMOD_PISTOLS）、V9_Retarget_Base_A、R5.1/R5.2 与 R6 制作源和工作缓存。依赖版本沿用 R6 的 Python 3.11、NumPy、SciPy、Numba、OpenCV、Pillow、ModernGL、PyAV、NVENC 和 Blender 5.1。先将快照放回工程 Tools/DE50X_Set_R7_20261217，与相邻工具一起使用。GModMotion/study.py 使用 observe_local 读取本地骨骼。Blender 脚本用后台模式，参数置于 -- 之后。

1. 创建工作目录及 Project、Review。sample.py 校对 v_decho.mdl SHA-256 和序列索引。draw_first 取 78，idle 取 75，叠加带权的 a_idle_active P0 记录 57，inspect 取 117，reload 取 79。源 30 Hz，在局部空间插值后求世界变换。所有片段共用待机校准。
2. generate.py equip idle inspect 处理三段。retained.py 从 R6.npz 延用标准换弹，按左手到握持姿态的距离混合收束。calibrate.py 定义左腕到前臂及指节的分配权重。bake.py idle 后用 Blender master.py -- idle 生成待机表面。
3. 对 equip1 和 inspect1 分别运行 Blender intersect.py。polish7.py equip inspect 后对第 2 版同样生成接触记录，refine.py equip inspect 后对第 3 版重复。随后执行 finalize.py 和 fine.py。touch7.py idle inspect reload 与 depth.py 得到手间采样深度，compression.py 两轮只减轻装备与普通检视的短时挤压。
4. bake.py equip inspect reload 后分别以 Blender master.py 求值。用 set.py 合并成一套，exchange.py 分动作导出 FBX。每条动作运行 films7.py，video.py 生成连播，hold.py 出同机位对照，Blender stills.py 输出母版抽帧。需要重复本轮穿插检查时使用 batchcheck.py，支持 BLENDER_EXE。
5. publish7.py 仅创建新的版本目录并记录文件清单。已有版本使用其清单和母版恢复，避免覆盖。原 GMA 不随版本归档。
