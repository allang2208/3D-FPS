# QBZ-191 人体工学握把检视交接

[制作索引](../../../../Docs/Production/README.md) · [手臂实现](../../../../Source/FPSGAME/Weapons/ResonanceGripR2.inl) · [握把安装基准](../../../../Source/FPSGAME/Weapons/ResonanceData.inl) · [本机恢复目录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/QBZ191Inspect_20261229/)

## 适用范围

同一条 A_QBZ191_MW19_inspect 源动作由下列枪身共用，按各自绑定的 HRX-8M 安装坐标计算。入口沿用第一人称左手占用判断和实际握把网格检查。

| 枪身 | 枪匠标识 |
|---|---|
| QBZ-191 原厂枪身 | false |
| 碳纤维螺旋过热系统 | qbz191_obsidian_system |
| 散热鳞甲枪机系统 | qbz191_argent_system |

检视原片的起手位置在裸护木上。工程留存的握把参考采样中，原厂起点相对已装人体工学握把的腕点约有 11 厘米差距。旧的通用距离判断可能在动作刚开始时提前松手，随后经过多余的横向路径。

## 调整

采用 60 Hz 原片帧号计算交接进度。第 1–7.5 帧逐步松指，保持在握把近端。第 3.75–17 帧向外下方让开，衔接原有下撤轨迹。第 17–253 帧保留原动作，检视途中经过握把附近也保持脱离。第 253–264 帧从当前手位回到已装握把，第 262–271 帧合指。第 271 帧后沿用握持姿势直到待机。检视之外仍用既有流程。

不修改检视长度、枪身、相机和换弹时钟。没有更新模型、动画包、枪械属性、存档或网络协议。仅调整 QBZ-191 的 angled_foregrip，其他握把和枪种保持原有路径。

## 来源与恢复

工作源为 D:/FPS3D/FPSGAME/Source/FPSGAME/Weapons/ResonanceGripR2.inl。原片 /Game/Weapons/M4A1_MW19_R8/QBZ191/Animations/A_QBZ191_MW19_inspect 与握把 /Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_QBZ191 位于工程 Content 联接的 F:/FPSGAMEData/Content。参考输入为 F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Input/qbz191_0_motion.gz。恢复时仅按本批 rollback.patch 对应段落还原，不覆盖同文件其他枪的变更。按项目队列重新编译 FPSGAMEEditor。未新建 NAS 快照。
