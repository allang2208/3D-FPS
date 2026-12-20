# 共振二代 · 四指握持与左腕调整 R2

2026-12-20。ASH-12、M4A1 原厂第一人称待机样板，沿用[三指 R1](../ThreeFinger_R1/README.md)的安装面、尺寸基准和手部骨长。原版保留。此批次仅制作可编辑副本，没有改写游戏。

四指侧面与斜面（本地历史图） · 前臂与手腕（本地历史图） · 同角度三指与四指（本地历史图）

| 原厂枪身 | 四指样板 | 三指样板，沿用 R1 握把并调整腕部 | 手腕弯折（旧三指 → 新三指 → 四指） |
|---|---|---|---|
| ASH-12 | [四指](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2/ash12_0_FourFinger_R2.blend) | [三指](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2/ash12_0_ThreeFinger_Wrist_R2.blend) | 16.9° → 7.5° → 7.1° |
| M4A1 | [四指](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2/m4a1_0_FourFinger_R2.blend) | [三指](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2/m4a1_0_ThreeFinger_Wrist_R2.blend) | 16.7° → 5.6° → 6.4° |

## 处理范围

- 小指从历史四指参考动作取初始关节方向。四指沿斜梁依次闭合，拇指保持外侧。以不挤压指间为约束，比较 R1 和不同内孔。最终选用 T274，调整内孔侧缘、底部圆角和下框。相对三指 R1，下缘降低 12.43 mm，最大局部顶点位移约 17.06 mm。顶部接合面和配件安装坐标保持原位。
- 腕部弯折取前臂骨轴与手部中性轴的夹角。保持手部目标，重新定位肘和肩，保留上臂、前臂和指骨长度。前臂旋转由肘部、两根辅助骨过渡到手掌。三指新版也使用该解算。
- [静态接触记录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2/contact.json)以裸手与手套的接触区三角面为准。四指与握把、手与护木、不同手指之间均未测出交叉。手套掌部和拇指仍有局部网格自身交叠，M4 原夹座和护木已有的嵌合保留。未实测服装、瞄准、开火、换弹、战术冲刺和多人状态。
- Blender 文件内的左臂可编辑。默认显示裸手与前臂，可切换手套。握把保留原 UV 和形态键，色块供几何对照，未制作新的材质包。若接入游戏需要处理共享握把引用、枪身差异、松手回握和动作混合。

## 文件和恢复

脚本在本目录。D 盘工作数据为 `Work/ResonancePose_20261220/FourFinger_R2`，上游是全枪族读取和 ThreeFinger_R1 批次。F 盘制作批次为 [FourFinger_R2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2/manifest.json)。以各自的 blend、native.npz、pose.json、arm.json 和接触记录恢复。三指腕部样板另有 three_arm.json。原游戏资源与 R1 样板没有被覆盖。
