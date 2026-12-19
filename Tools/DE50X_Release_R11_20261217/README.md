# DE-50X × V9　R11 空仓换弹 B

从[制作目录与功能索引](../../Docs/Production/README.md)进入。[R10 基线](../DE50X_Index_R10_20261217/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [动作和声音记录](Notes.md)

2026-12-17。R11 是七条动作的当前制作源。普通换弹保留，空仓只启用拇指解脱 B。R10 留作回退，未替换 UE 资产或进行游戏实机验收。

- [Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Release_R11/DE50X_V9_Standard_R11.blend) · [空仓完整 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Release_R11/SK_R11_Empty_Full.fbx) · [时间表](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Release_R11/Timeline.json) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Release_R11/Files.json)
- [左右同步播放器](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Release_R11/Index.html) · [原速 GIF](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Release_R11/Release_1x.gif) · [慢放 GIF](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Release_R11/Release_Slow.gif) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Release_R11/Files.json)
- 直接恢复打开母版，180 Hz 时间轴。空仓换弹从第 6322 帧至 6730 帧。保持手模校正轨、枪身上的 R11_CatchLift 形态键轨、骨架与嵌入声音条同步。另有适配杆件的装备 FBX。A_R11 只有骨架，复现拇指与解脱杆需要完整网格文件内的形态键和权重曲线，FBX 不包含 Blender 混音与着色图。
- R11 使用 R10 原母版与相邻 R9、R10 配方及工作缓存。运行环境沿用 R10。恢复脚本目录为 Tools/DE50X_Release_R11_20261217，工作缓存为 Work/DE50X_Release_R11_20261217。先准备 empty、Project、Review、Show、Audio 子目录。
- 按顺序运行 common11.py、rocker11.py 和 bridge11.py。用 Blender 后台脚本 padsolve11.py 求取指腹间隙。对 bridge 执行 Blender touch11.py -- bridge 120 352 后运行 contact11.py。对 solved 重复这一步，再执行 volume11.py、finish11.py、polish11.py 与 mix11.py。执行 fit_equip11.py 修正共用杆件的装备接触。bake11.py 与 equip11.py 产生两段骨架与蒙皮数据。用 Blender 后台运行 master11.py -- empty、equip_master11.py -- equip、对应的 exchange11.py 以及 set11.py。
- 按需复查时运行 touch11.py -- empty 0 409 evaluated 与 touch11.py -- equip 0 223 evaluated、levercheck11.py。执行 film11.py、encode11.py、detail11.py 和 report11.py 生成同步片、声音对照与检查记录。publish11.py 只创建新版本目录。
