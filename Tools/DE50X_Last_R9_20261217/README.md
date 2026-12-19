# DE-50X × V9　R9 末发、空仓换弹与弹匣修正

[制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [R8 恢复基线](../DE50X_Motion_R8_20261217/README.md)

2026-12-17。正式动作共七条。普通换弹和空仓换弹各保留标准弹匣 P0 一条。后锁来自末发上的空仓附加层，延续到下一段，未另做替代动作。生产源与审片在 F 盘保留新版本，UE Content、玩法设置及历史母版未修改。

- [母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/DE50X_V9_Standard_R9.blend) · [母版时间轴](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Timeline.json) · [制作清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Files.json) · [音效事件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/SoundEvents.json)
- [有声审片](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R9/Index.html) · [检查 GIF](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R9/LastEmpty.gif) · [制作说明](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R9/Notes.md) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R9/Files.json)
- 直接恢复使用 Blender 5.1 母版。可见网格、指腹接触形态键、道具和相机轨、声音条保留在同一工程，动作编辑时按 Timeline.json 移动配对轨道。独立交换文件中 A_R9 为骨架动画，SK_R9_*_Full 包含网格和形态键。末发与空仓在 Last 和 Empty 两段内。待机沿用已选待机动作，配新网格保存在母版。独立 FBX 的音频、渲染显隐逻辑、场景相机与材质需按母版和记录单独适配。没有游戏实机或外部发行许可结论。
- [手部和音画抽样](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Report.json) · [双手重叠记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Overlap.json) · [游戏模型外形记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Prop.json) · [声音文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Audio/)

## 配方恢复

本目录依赖已登记的 R7、R8 和上游 V9 制作源、对应工作缓存、用户提供的 3529260905 本地包、Blender 5.1 与 R8 的 Python 3.11 环境。Work/DE50X_Last_R9_20261217 下创建 Project、Review、Audio、Show。脚本用项目 Tools 相对关系读取依赖。以下 Blender 后台脚本参数放在 -- 之后。

1. sample.py 校对 MDL 与输入记录。fire_last 105 和 reload_empty 81 分别按 60、30 Hz 映射到 180 Hz。empty_offset 的附加输入使用记录 66。shell9.py 更新一套网格、法线及对应用于接触求解的表面距离场，size9.py 记录比例。两个实例共用新尺寸和旧 UV。没有分发原始 GMA 或源骨骼缓存。
2. last9.py 先处理末发。emptybase.py、empty9.py 2 和 empty9.py 3 分别生成 empty1、empty2 和 empty3，每次生成后用 Blender intersect.py 记录相交面。contact9.py 和 polish9.py 均传 empty reload inspect，每步的 Fit、B 版也各自记录相交面。settle.py 生成 emptyC，接着 final9.py 处理接缝。steady.py 和 padfinal.py 用于 reload、inspect，前者的 S 版仍需相交记录。各阶段只保留最终动画。
3. promote.py fire=R8 equip=R7 读取既有动作。pressure9.py empty last fire reload 保留计算前的输入并调整双手接触。再用 edge9.py 修正左右手最后交错的指腹区域，所需 edge_mask.npz 随 Recipe 保存，重建时放入工作目录。每个变更动作分别运行 bake.py、Blender master.py 与 exchange.py。sound9.py 在制作源生成 WAV，set9.py 在 Blender 后台组合七段 NLA，打包声音并重开抽查。
4. films9.py 传动作名与 Wide 生成原版同步片，idle9.py 渲染待机，scale9.py 生成跟随片。show9.py chain empty inspect reload fire equip idle combine 输出双栏和单栏有声视频，gifs9.py main detail 转出无声检查图。若复查，batch9.py 传七个动作名，随后运行 depth9.py、qa9.py。publish9.py 只写新版本目录。
