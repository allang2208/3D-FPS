# DE-50X × V9　R8 检视修正、普通单发与原包音效

[制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [R7 基线](../DE50X_Set_R7_20261217/README.md)

2026-12-17。正式套装共五条。装备、动态待机、标准换弹沿用 R7。更新普通检视，新增普通单发。只对原版空仓换弹做差异对照，未增加第二条正式换弹。未更改 UE Content、游戏配置或历史制作源。

- [Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8/DE50X_V9_Standard_R8.blend) · [同步片与播放器](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R8/Index.html) · [说明](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R8/Notes.md) · [制作清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R8/Files.json)
- [时间轴](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8/Timeline.json) · [声音来源及触发时间](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8/SoundEvents.json) · [声音素材](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8/Audio/) · [R8 交换文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8/)。独立 FBX 仅更新检视与普通开火。A_R8 为骨架动画，SK_R8_Full 含网格与形态键。配对使用手部校正和扳机形态键。音轨随 Blender 和 WAV 交付，FBX 另按事件表配音。
- 母版可直接恢复。保持 NLA 骨架轨、接触轨与声音条的相对时间。检视关键帧为 5445。单发为 6155–6281，之后保留声音衰减时间。旧版作为恢复基线保留。

## 需要重建时

本目录依赖相邻 R7 配方和工作缓存、R6 与早期项目源。setup8.py 按文件名复用 R7 脚本，不改动原件。使用 Blender 5.1 后台、Python 3.11 和 R7 环境，音频另需 SoundFile 及 imageio-ffmpeg。工作目录为 Work/DE50X_Motion_R8_20261217。只读解析用户提供的 3529260905，不执行包内脚本。

1. 准备工作目录及 Project、Review、Audio、Show。scan8.py 读取目录与事件。sample.py 锁定原始 MDL 和输入序号，按模组播放率映射普通单发时间。
2. finger.py 处理双侧食指。fire8.py 在枪身空间求值，独立映射扳机、套筒与击锤。bake.py inspect fire 反算局部骨骼及蒙皮残差。对每个动作分别用 Blender 后台 master.py 和 exchange.py，脚本参数为 -- inspect 或 -- fire。
3. sound8.py 由包内 OGG 生成声音数据，随后 Blender 执行 set8.py 组合五段动作并打包声音。stills8.py 出 Cycles 关键帧。batchcheck.py 对两条新动作检查手部三角面，含独立运动的扳机。
4. films7.py 分别传 inspect Wide 和 fire Wide，contrast.py 制作原版换弹差异，detail8.py 出同机位图。show8.py fire diff equip reload idle inspect combine 生成有声成片。av8.py 从成片读回音轨。publish8.py 创建新版本目录。原包、原始动画缓存和临时握姿不进入发布清单。
