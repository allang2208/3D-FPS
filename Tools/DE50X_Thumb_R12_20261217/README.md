# DE-50X × V9　R12 空仓换弹拇指校正

从[制作目录与功能索引](../../Docs/Production/README.md)进入。[标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [R11 基线](../DE50X_Release_R11_20261217/README.md) · [检查与审片](Notes.md)

2026-12-17。R12 在 R11 七段母版上只替换空仓换弹的右拇指动画和对应局部蒙皮校正。保留原始 R11 版本，无 UE 资产变更。

- [Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12/DE50X_V9_Standard_R12.blend) · [完整空仓 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12/SK_R12_Empty_Full.fbx) · [骨架 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12/A_R12_Empty.fbx) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12/Files.json)
- [新旧慢放对照](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Thumb_R12/Thumb_Slow.gif) · [R12 有声播放](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Thumb_R12/Release_R12.mp4) · [检查记录](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Thumb_R12/Notes.md) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Thumb_R12/Files.json)
- 原样恢复使用 Blender 5.1 母版。空仓换弹为第 6322–6730 帧。保留骨架与皮肤形态键的 NLA 配对，枪身上的 R11_CatchLift 和混音沿用原轨。FBX 交换时保留形态键，单独的骨架动画不含指腹、虎口体积修正与杆件形态键。
- 重建依赖 R11 和相邻制作配方、已有工作缓存、原包及 R11 环境。工作区为 Work/DE50X_Thumb_R12_20261217，创建 Project、Show、Review、empty 和 Audio。依次执行 base12.py、path12.py、sculpt12.py next、volume12.py、finish12.py 与 bake12.py。接触修正输入 delta.npy 随配方归档，放在工作区根目录，先于 sculpt12.py 加载。它来自接触区的三角面角度搜索，调整方向，不改变指根和骨长。
- Blender 后台执行 master12.py -- empty、exchange12.py -- empty、set12.py。预览用 film12.py、encode12.py、close12.py 及 Blender still12.py。需要重复检查时执行 Blender touch12.py -- empty 0 409 readback 及 report12.py。publish12.py 只创建新目录。
