# DE-50X × V9　R10 普通检视右食指

从[制作目录与功能索引](../../Docs/Production/README.md)进入。[R9 七条动作基线](../DE50X_Last_R9_20261217/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)

2026-12-17。新版本保留七条动作，仅更新检视段的右食指骨骼和蒙皮。局部皮纹使用共用的 V9 材质。旧文件和 UE 工程内容没有替换。

- [可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R10/DE50X_V9_Standard_R10.blend) · [检视完整 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R10/SK_R10_Inspect_Full.fbx) · [骨骼 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R10/A_R10_Inspect.fbx) · [测量与接触记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R10/Fit.json)
- [审片记录](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R10/Notes.md) · [局部动态对照](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R10/Index_Compare.gif) · [检视动作](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R10/inspect_Clean.mp4) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R10/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Index_R10/Files.json)
- 从 Blender 5.1 母版可直接恢复。时间轴 180 Hz，检视从第 4845 帧至 5763 帧，标注位置在第 5445 帧。请保持骨架动作和蒙皮形态键轨同步。FBX 仅导出更新的检视，骨骼文件不含蒙皮残差，完整 FBX 需保留形态键，不能自动复制 Blender 的着色图与声音条。T_R10_IndexDetail.png 为线性纹理，红通道是以 0.5 为中心的高度，绿通道为褶皱遮罩，蓝通道为关节肤色变化。母版内已打包。
- 如需按配方重建，将本脚本目录放在工程 Tools 下，沿用 R9 的工作缓存、原包及依赖。准备 Work/DE50X_Index_R10_20261217/ 的 Project、Audio、Show、Review、inspect 子目录。依次执行 base10.py、profile10.py、bake10.py、dermis10.py。用 Blender 后台执行 master10.py 和 export10.py，各传入 -- inspect，再运行 set10.py。独立渲染脚本 still10.py、films10.py inspect Wide、audio10.py、pair10.py。需要再次量取检视手型时执行 batch10.py inspect 和 fit10.py。publish10.py 仅在新的版本目录归档。
