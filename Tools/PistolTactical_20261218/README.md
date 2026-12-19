# M1911 与 Pit Viper 单持战术冲刺 · 2026-12-18

[制作索引](../../Docs/Production/README.md) · [前版混搭与实机录像](../PistolField_20261218/README.md) · [R5 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R5/Animation/) · [原动作表](F:/FPSGAMEData/ArtReviews/Weapons/NightjarN9_20261217/R4/03_Movement.json)

## 片段与输入

原先 N9 游戏导出把 sprint 指向 sprint_loop，两个手掌在该段一直保持握持。作品集的战术冲刺对应移动章节 08、09、10。此批直接读取 R5 的局部骨架、道具、相机及握持权重，保持现有 V9 网格、Viper 枪身和活动件。按秒播放，三个片段首尾共享两个采样，合并为一条 60 Hz 的 UE 动画。

| 原动作 | 源样本 | 合并轨帧号 | 播放 |
| --- | ---: | ---: | --- |
| super_sprint_in | 47 | 0–46 | 支撑手放开，持枪手向外抬起 |
| super_sprint_loop | 123 | 46–168 | 按 122 帧跨度循环，自由手摆动 |
| super_sprint_out | 49 | 168–216 | 从当前摆臂过渡到收枪并重新握持 |

[正式动作](../../Content/Weapons/PistolTactical20261218/) 包含 M1911 与 PitViper2011 的 Single 和 Left，各有正常和空仓版本。相机与动画使用同一个时钟。右手单持和主手空置的左手单持适用。握持其他物品、双持和其他枪型保留此前分支。移动、弹药、开火冷却和联机规则不变。保留游戏视野设置，实际画面可能与 Blender 摄影机存在取景差异。

## 接入与恢复

- [播放逻辑](../../Source/FPSGAME/Weapons/PistolTacticalSprint.cpp) 内的时钟放在每个动画实例中。角色在更新相机前推进一次。起步很早松键就沿起步收回，其他情况从当前姿势转入退出段。开镜、开火和换弹按现有优先级接管。
- take.py 从上游母版读取采样，用现有 V9 修形基拟合并提取相机。adapt.py 复用 Game R3 左手镜像和 Viper 机构适配。export.py 在 Blender 后台保存各自骨架动作库和 FBX。相机数据由 Work/PistolTactical_20261218/PistolTacticalCamera.inl 安装到 Source/FPSGAME/Weapons 下。源配方依赖 Nightjar_Game_20261217、IndexFit_20261217、PistolFamily_20261217 和 DualPistolWhip_20261217。
- stage.ps1 在独立 UE 宿主导入，不保存骨架、网格或旧动画。publish.ps1 只安装新路径。when_free.ps1 在正式模块空闲时构建 FPSGAMEEditor。新批次更换版本目录、回执与源数据名。
- [正式包回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolTactical_20261218/published.json) · [制作与恢复文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolTactical_20261218/Files.json)。回退按 Before 和 Release 中的源码差异撤销本批接线，保留并行修改，再构建 FPSGAMEEditor。旧普通冲刺和其他配套动画仍在原路径。前版 GIF 为旧播放逻辑，不作本批效果依据。
