# 共振二代 · 原厂三指穿孔握姿 R1

2026-12-20，ASH-12 和 M4A1 原厂。沿用[全枪族排查](../README.md)的 UE 蒙皮与挂点坐标。当前版本用于比较手型和内沿调整，未改游戏资产、动作、正式导轨或源码。

调试结果（本地历史图） · 同角度对照（本地历史图） · 裸手（本地历史图）

## 样板和恢复

[ASH-12 Blender](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/ThreeFinger_R1/ash12_0_ThreeFinger_R1.blend) · [M4A1 Blender](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/ThreeFinger_R1/m4a1_0_ThreeFinger_R1.blend) · [模型和姿势文件](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/ThreeFinger_R1/manifest.json)

D 盘脚本位于本目录，中间数据在 `Work/ResonancePose_20261220/ThreeFinger_R1`。F 盘 `ArtProduction/ResonancePose_20261220/ThreeFinger_R1` 存放独立制作源。每个 Blender 工程包含原握把 UV、可逆内沿形态键、27 关节左臂、裸手和手套、枪身接触区参照。默认显示手套，切换裸手时隐藏手套并显示 Arm。握把上的 Three finger relief 值为 1 时是调试后的造型，0 为原握把。姿态基准是早期三指版左手。原厂参考姿态和最终值在各自的 pose.json 内。原动作未被覆盖，无需回退游戏。Blender 的颜色用于区分部件。

## 接触与取舍

食指、中指、无名指沿斜梁分开穿入，拇指留在外侧，小指收在底部外缘。仅调整腕部和指骨而保留原内孔的尝试仍有穿入。选用 E83 后把顶部接合面锁回原始位置，保留原顶点顺序、面和 UV。内孔两侧和底角随形放宽，最大局部顶点位移约 13.6 mm，螺钉周围按圆形约束。腕部相对旧姿的三维位移为 ASH-12 约 12.3 mm、M4A1 约 10.9 mm。沿用早期肩部和肘部弯曲方向重解前臂，保持骨长。

[接触记录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/ThreeFinger_R1/contact.json)来自两款原厂待机手部三角面。手指之间、手与握把、手与枪身接触区均未检出相交。手套掌部和拇指自身的交叠均来自原模型。M4 夹座与原护木已有的嵌合保留，安装接触区顶点未移动。最近距离为采样点到三角面的距离。手套三指分别为 ASH-12 约 0.80 / 0.77 / 0.71 mm，M4A1 约 0.85 / 1.25 / 0.80 mm。

这是第一人称静态接触样板。未切换正式握姿，没有对松手、回握、换弹、战术冲刺、其他下挂、传说枪身和多人表现做动态结论。推广时需分别接回 ASH-12 的 Oden 后置左臂解算和 M4A1 的 MW19 参考层。
