# NIGHTJAR N9 夜鹰 · R2

2026-12-17 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [原始外观 R1.1](../Daemon1911_20261217/README.md)

## 审片

[按动作选择、变速和逐帧查看](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/Index.html) · [38 秒精简片](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/N9_Edit.mp4) · [4 分 14 秒完整连播](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/N9_All.mp4) · [四分之一速度](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/N9_Quarter.mp4) · [枪身](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/N9_Hero.png) · [握片上沿](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/N9_Grip.png)

打开 Index.html 时保留同目录的媒体文件。用左右方向键查看上一帧与下一帧，上下方向键切换动作，L 键循环本段。完整片按 30 fps 播放，慢放片从 60 Hz 骨骼轨道抽取，原包音效保留音高。切段用于审片，包含不同起始姿态的独立动作。精简版压缩了待机展示时间，完整片保留完整呼吸周期。动画预览按重定向姿势、相机和本项目网格绘制，环境为离线审片场景，开火闪光为预览效果。

| 组 | 内容 | 段数 |
|---|---|---:|
| [01](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/01_Standard.mp4) | 首次装备、待机、瞄准、开火、两种换弹、末发、后锁、检视和收枪 | 14 |
| [02](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/02_Handling.mp4) | 普通、快速、空仓拔收枪及另一种首次装备 | 7 |
| [03](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/03_Movement.mp4) | 步行、慢跑、冲刺、战术冲刺及其进出、起跳、下落、着地 | 13 |
| [04](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/04_Melee.mp4) | 三组近战挥空与命中 | 6 |
| [05](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/05_Reloads.mp4) | 快速、扩容、加长及补偿型换弹分支 | 13 |
| [06](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/06_Inspect.mp4) | 普通和空仓检视的其他分支 | 7 |
| [07](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/07_ADS.mp4) | 瞄准末发及瞄准换弹端点 | 16 |

共 76 个入口。标准组和拔收枪组共用一次普通收枪，实际有 75 条独立命名的动作文件。包括同源不同播放速率、输入端点和派生空仓状态。逐段范围见 [视频时间表](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/N9_Timeline.json) 与 [Blender 时间表](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Animation/Timeline.json)。

## 模型与动作源

- [可编辑外观](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Model/N9_1911_Master_R2.blend) · [静态 PBR](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Model/Exchange/N9_1911_PBR.glb) · [4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Model/Maps/)。沿用项目 M1911 的主体和握点。木片在金属罩下方让位，收窄罩体并调整两端。枪身两侧使用 NIGHTJAR、N9 和新编号，握片换成分翼形 N 徽记。仅为本版自拟名称，未做商标检索。
- [V9 动作库母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Animation/N9_V9_ActionLibrary.blend) 内含绑定、手臂、枪体、活动件、备用弹匣、展示弹、相机和声音。[FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Animation/Exchange/) 分为主模型含 V9、备用弹匣、单独展示弹以及 75 条动作。道具在静止绑定位置会重合，按各自轨道控制显隐。声音、逐帧相机和变速信息另存。原项目武器及 UE 内容不变。
- 原包来自用户提供的 Workshop 3529260905。依据 `mg_iw9_mike2011` 的 `vm_iw9_mike2011.mdl` 和 Lua 播放映射。原包名称仅用于来源追溯。保留 68 条原序列与 96 个输入记录。静止基准、偏移和自动叠加层按宿主动作合成。战术冲刺循环采用进入动作末姿作为基准，避免全权重偏移移出视野。普通换弹与快速换弹分别沿用各自的 A/B 轨迹，末发叠加原包的后锁偏移。扩容和加长分支只调整 N9 弹匣下段，补偿型仅移植动作，未制作额外枪口外观。两根匿名活动骨按原版网格分布适配握把保险和解脱杆，属于目标端推定。
- [姿势与记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Animation/Library.json) · [音效清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Animation/SoundEvents.json)。武器专属事件使用 334 个本地音频源，共 468 次匹配。按真实序列帧与各自调用帧率计算，Lua 的 Length 单独记录。共享的三档 Viewmodel、落匣碰撞、近战挥空与命中预设未在本包解析到对应声音。未额外补造。沿用 [M1911 原始来源](../../SourceAssets/M1911P9Retarget20260913/CREDITS.md) 和项目认可的 V9，未核实第三方素材对外发行许可。

## 恢复

优先按[正式制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2/Files.json) 与[外观及动画审片清单](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R2/Files.json)恢复，保留工作目录 Work/NightjarN9_20261217。原始项目 M1911 工作数据为 original.npz、origin.json、host.json。依赖上轮 GMod/study.json、本地 GMA、V9_Retarget_Base_A、DE50XReview_R51_20261217 下的 V9.npz、atrium.png 及 Python OpenGL 环境。重新制作使用 Blender 5.1 和 Python 3.11。

1. 从原 1911 制作数据重建时，Blender 后台依次执行 sculpt.py、unwrap.py 带 --tight。Python 运行 relief.py 和 bake.py。随后 Blender 执行 publish_model.py、exterior.py 带 final --rebake Hero Grip、readmesh.py。
2. Python 依次执行 ingest.py、library.py、audio.py、channels.py。Blender 后台执行 master.py、exchange.py。动作源、附加层和逐段输入在 Source 与 Animation 两个目录，动作数据使用厘米。
3. Python 运行 film.py、storyboard.py、slow.py、assemble.py 和 deliver.py。deliver.py --publish 按当前制作目录创建独立版本，不覆盖同名异值文件。当前仅离线交付，尚未导入 UE，未做实机或逐帧碰撞验收。
