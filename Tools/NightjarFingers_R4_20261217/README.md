# 夜鹰 N9 · V9 检视手型 R4

2026-12-17 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [R2 原始握姿](../NightjarN9_20261217/README.md) · [R3 检视基线](../NightjarGrip_R3_20261217/README.md)

## 本轮审片

[本轮合集](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R4/N9_R4_Review.mp4) · [原速有声](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R4/N9_Grip_R4.mp4) · [同镜头修正对比](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R4/N9_Hands_Compare.mp4) · [左拇指源轨迹与 R4](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R4/N9_Thumb_Source.mp4) · [逐帧审片页](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R4/Index.html)

- 待机、空仓待机、进入瞄准、持瞄和退出瞄准均恢复 R2 左腕、掌根、前臂与肘部，手指内侧单独调整。左手指骨原点相对 R2 的最大平移约 1.56 毫米。过渡动作只在握持时叠加这层微调。
- 保留 R3 已认可的右手中指、无名指、小指收拢。以对应片段右食指关节方向与末端标记为基础，调整近端屈曲、收住指尖，保留各指节长度。覆盖普通和空仓的 9 条检视分支。
- 用户提供的 Workshop 3529260905，`mg_iw9_mike2011`。当前原包重新读取 `inspect_empty` 记录 114，30 Hz 共 341 个采样。以 5.33 秒即从零开始的源帧 160 对应目标帧 320。源码中 `j_thumb_le_1…4` 和左手手套辅助骨共同驱动参考。弹匣表面来自该分支实际的 MDL、VVD、VTX。原包拇指在翻匣阶段离开，故不再将指腹锁在弹匣后缘。按各自的接近、松开、回收时机调整，114、115、116 分别对应三种弹匣。
- 对照片左侧为原始骨链和原包弹匣的离线投影。蓝线为其他指节，橙线为拇指，曲线取指端标记到源弹匣面的距离。右侧为保存后从 Blender 读回的 V9 形变。原包标记不等于皮肤表面，图中没有用其他手套伪装原版画面。对比片和骨链片无声，原速片保留 R2 的声音时间表。未改变枪身、道具或镜头时钟。

## 交付与检查范围

[Blender 动作母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R4/Animation/N9_V9_ActionLibrary_R4.blend) · [FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R4/Animation/Exchange/) · [源时间记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R4/Evidence/matching.json) · [交叉记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R4/Evidence/verified.json) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R4/Files.json)

保留 R2 枪体、V9 手模、镜头、已有音频和 R3 动作条边界。共 75 条独立动作、76 个播放入口。对控件原点、动作时钟及武器相机矩阵进行对照，读取保存后的 Blender 母版，检查手指和局部接触。991 个采样时间点包含普通与空仓右手问题窗口 510 次、空仓左拇指窗口 248 次、待机与瞄准 233 次。窗口内未检出右食指与枪架、套筒相交，或左拇指与弹匣相交。沿用 R2 后，双手接触处及部分掌指内侧仍有交叠。没有进行 UE 导入或游戏实机验收。

## 重建

工作目录 `Work/NightjarFingers_R4_20261217`，依赖 R2 和 R3 的制作源与本地缓存，使用原项目约定的 Python 3.11、Blender 5.1 及本地 GMA。先运行 origin.py、sourcefit.py，随后运行 solve.py、channels.py。Blender 后台依次运行 master.py、exchange.py。需复查本次标记时，运行 samplemesh.py，Blender 执行 contacts.py、readback.py、readfocus.py、verify.py，Python 执行 evidence.py。原速片按 film.py、storyboard.py、slow.py、assemble.py 的顺序制作。对比片由 compare.py 和 reference_movie.py 读取 CloseRead 缓存，最后执行 entry.py、deliver.py。正式交付分支为独立 R4，历史版本保留。
