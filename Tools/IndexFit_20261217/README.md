# V9 右食指 · 夜鹰 R5 与沙漠之鹰 R13

2026-12-17 · [制作目录](../../Docs/Production/README.md) · [GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [夜鹰 R4](../NightjarFingers_R4_20261217/README.md)

## 动作与审片

- 夜鹰 N9 [R5 Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R5/Animation/N9_V9_ActionLibrary_R5.blend) · [空仓](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R5/N9_R5_inspect_empty.mp4) · [普通](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R5/N9_R5_inspect.mp4) · [半速](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R5/N9_Index_Half.mp4) · [同帧图](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R5/N9_Index.png)
- 沙漠之鹰 DE-50X [R13 Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R13/DE50X_V9_Standard_R13.blend) · [普通](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R13/DE50X_R13_Inspect.mp4) · [半速](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R13/DE50X_Index_Half.mp4) · [同帧图](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R13/DE50X_Index.png)
- 对比片为离线局部跟拍，左侧为上版，右侧从保存后的 Blender 母版读回形变，使用相同镜头和时间。原速全幅有声，半速无声，GIF 截取其中的重点片段。均未导入或运行 UE。

## 变更和恢复

夜鹰以 R4 的 75 条独立动作与 76 个播放入口为底稿。用户提供的手枪包已在 R2 至 R4 重定向，本轮沿用实际采样。仅 6 条普通检视和 3 条空仓检视有骨骼和形态键修改，频率 60 Hz。空仓第 124 帧和普通第 156 帧按片段起点为零。根据 V9 原始手形提取沿指骨的横截面，用共同弯曲轴重排三节，保留近节与中节骨长。目标姿态两处关节依次为 14°、5°，用形态键补偿蒙皮后的截面和指腹。普通片段第 76 至 221 帧和空仓第 56 至 201 帧渐入渐出。R5 独立手材质使用与沙鹰同源的 4K 局部皮纹，减轻了指褶深度。其余姿势和道具、声音、镜头不变，沿用旧版的非食指接触。

夜鹰还原时沿用 Animation/Poses 及 Animation/Bind.npz。先按 V9_Index.npz 中的 zone、delta 与每段 index_weight 叠加静止网格偏移，再应用骨骼蒙皮。Blender 中 V9_Fit_* 是与 N9_* 对应的形态键动作，剪辑时同步移动两条 NLA 轨。Exchange 中主网格及 9 条检视 FBX 已重导，检视文件附带手网格和 V9_Index 形态通道。骨骼单独播放会缺少表面补偿，以 Blender 为准。未做引擎导入测试。

沙鹰保留 Thumb_R12 全套动作、镜头和音轨。仅替换普通检视从零计第 123 至 737 帧的右食指局部形态，使用原关节轨迹与 180 Hz 时间轴。第 600 帧对应母版第 5445 帧。V9_Index_R13.npz 存放修订顶点。既有 UE Game R1 仍用 R12。

## 右食指专项检查

逐帧检查夜鹰 9 × 146 帧及沙鹰 615 帧。按三角形平均食指权重大于 0.5 选区，检查该选区与其余手面、非邻接自身面、枪架、套筒及双匣的相交，沙鹰还包括 Accent。结果记录在 Evidence/detail.json，首列为片段帧号，其后是各对象相交对数，末两列为自交与其他手面。未检出相交。仅涵盖列出的离线几何和修订时段，不代表整手或运行时结论。Evidence/result.json 包含两套母版合计 563 个采样的食指顶点回读误差。

## 重建位置

制作脚本位于 Tools/IndexFit_20261217，工作缓存位于 Work/IndexFit_20261217。恢复可直接取两套母版。重建依赖项目原 V9、夜鹰 R2 与 R4 制作源、沙鹰 R10 缓存和 Thumb_R12 母版，以及已有 R2、R4 和沙鹰离线渲染缓存。使用 Python 3.11 和 Blender 5.1。在本脚本目录先运行 prepare.py、channels.py，Blender 后台运行 master.py、de13.py、exchange.py。重做食指检查时运行 samples.py，再由 Blender 运行 clearance.py -- full、readfocus.py、read13.py，然后运行 compare_points.py。media.py 默认输出夜鹰对比，加 de 切到沙鹰，加 full 切到原速。loop.py 输出局部 GIF。正式清单归档在各版 Files.json。
