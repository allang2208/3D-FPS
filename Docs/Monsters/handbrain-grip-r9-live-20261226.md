# 手脑 · 千手禁锢 R9 双手锁喉正式接入

正式蓝图 `/Game/Monsters/HandBrain/BP_HandBrain` 通过既有 `SealR5/DA_HB5_ThousandHands` 使用选定的 [R9 双手版](../Publication/HandBrainR9_20261226/README.md)。本次仅替换本地第一人称效果，未接入第三只手。世界鬼手仍用原抓握动画和材质，怪物头冠、地面印记、横抡和其他攻击沿用现有配置。

## 落盘和运行路径

- 正式新包为 `/Game/Monsters/HandBrain/GripR9/A_HB9_ViewGrip` 和 `/Game/Monsters/HandBrain/GripR9/M_HB9_ViewGrip`。更新包为 `/Game/Monsters/HandBrain/SealR5/DA_HB5_ThousandHands`。工程 `Content/` 联接 `F:/FPSGAMEData/Content/`。[三包签收](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/production-packages.json) · [绑定及保留依赖](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/install.json) · [最终绑定日志](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/install-20261226-203834.log)。
- [第一人称驱动](../../Source/FPSGAME/Monsters/HandBrainFirstPerson.cpp) 从同一效果集读取两条 120 Hz、257 点的命中与落空轨迹。交错的左右手采用独立偏移、旋转、握度、透明度和发光值。手部姿势用归档的 [R8 局部骨骼轨道](F:/FPSGAMEData/ArtProduction/HandBrain/ThroatR8_20261226/finger-tracks.json) 重建。两手材质沿用选定版本的掌面处理，手腕延展至画面外侧。
- [效果组件](../../Source/FPSGAME/Monsters/HandBrainEffects.cpp) 读取服务器的落点和受缚目标。近景仅由本地第一人称玩家驱动，第二印时间顺延 0.45 秒。单帧视角与枪身偏移由 角色摄像机 UpdateCamera 和 [受击视角](../../Source/FPSGAME/Characters/FPSPlayerBodyReactions.cpp) 处理。沿用镜头运动设置，瞄准时衰减，移动镜头前做阻挡扫掠。不会写入玩家控制旋转。遮挡、离区、净化、被打断、换视角与自然结束各有清理路径。
- [攻击判定](../../Source/FPSGAME/Monsters/HandBrainSpecial.cpp) 和蓝图本体与接入前的 SHA-256 一致，见 [前后记录](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/source-delta.json)。魔攻 × 1.2，默认 81.6，基础禁锢 0.8 秒。沿用原有减益时长系数、抗性、护盾和每次施法仅命中同一目标一次的规则。

## 检查

- 正式 FPSGAMEEditor Win64 Development 构建 成功。[正式模块检查](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/audit-20261226-204645.log) 53 项通过，0 项失败。[测试源码](../../Source/FPSGAME/Development/HandBrainSealAuditCommandlet.cpp) 在隔离用户目录、临时世界使用实际蓝图与玩家，并用本地控制器接管角色检查相机。复用 R5 检查命令，日志中的 HB5_AUDIT 是沿用的检查前缀。
- 左掌 0.50 秒至 0.80 秒由 90.97 cm 移至 39.72 cm。命中时测得水平视野从 107.512° 收至 91.124°。检查了左右掌分离、第一印和第二印、躲避、净化、镜头与视角切换、准星控制方向、瞄准倍率、击退、恐惧保护、掩体和打断。默认场景结算 81 点伤害，0.78 秒仍受缚，0.81 秒已释放。
- 首轮接入发现并修正了命中前的微小镜头插值和左手横向符号。首轮检测记录已归档，以上以最终检查为准。
- [命中录像](F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_R9Live_20261226/caught.mp4) · [侧移离开](F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_R9Live_20261226/escape.mp4)。在新进程中重新加载正式效果配置，直接使用蓝图和 C++ 生成的两只手。镜头与走位为离屏预设，未运行交互编辑器、实机联机或全武器测试。最终补强的提前净化退出逻辑另以正式模块的控制器检查覆盖。
- 正式检查通过后，将本次临时验证的 10 个私有编译输出移至工程 `trash/handbrain-r9-live-20261226/`，合计 103,289,276 字节，同盘可逆归档，释放 0 字节。[归档清单](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/private-objects-archive.json)。最终归档与恢复以[发布记录](../Publication/HandBrainR9_20261226/README.md)为准。

## 制作与恢复

制作入口为 [Tools/HandBrain/R9Live](../../Tools/HandBrain/R9Live/)。`bake.py` 从 pose.py 的选定动作计算轨迹，`run.ps1 -Mode install` 构建或复用已保存的动作与材质，并在最后一步更新效果集。现有新包按名称复用，更新动画本身时应另建版本。检查入口为 `-Mode audit` 和 `-Mode capture`，录像由 `encode.py` 编码。临时目录为工程 `Work/HandBrainR9Live/`。

[接入前备份及清单](F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/Before/index.json) 位于 `F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226/Before/`。恢复 R5 时先从 NAS 的 Retired 目录补回 M_HB5_GrippingFingers，再还原旧效果集和本次 C++ 改动，移出新增的 HandBrainFirstPerson.cpp 后重新构建。共享相机文件按具体改动回退，保留其他工作。新动画和材质可留作未绑定资产。无需替换没有改动的蓝图或战斗源码。
