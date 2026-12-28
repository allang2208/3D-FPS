# 秋林飞雉 · 装弹孔外观 R6 / Motion R4

[静态母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R6/AutumnPheasant.blend) · [动画母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Motion_R4/AutumnPheasant_Motion.blend) · [同机位前后对照](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R4/Pocket_Before_After.png) · [三种装填状态](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R4/Pocket_States.png) · [逐帧审片](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R4/Review.html)

## 变更

2026-12-28。原版两个孔位上有圆形封片、实体退壳圆盘和连续背板，固定银件还遮挡下方空腔。R6 移除整面封片，用带两个内环的可见端面、实模倒角、深色内壁与埋入式暗底表现空仓。游戏道具保留深处封底，未建完整贯通的真实机械内构。两侧弧形件仍跟随各自的退壳骨骼。金属 4K 图集按折开姿势局部烘焙。外部轮廓、银雕、R5 水滴形顶杆和后方小钮保持不动。

动画使用 Motion R3 的 32 段动作和 60 Hz 时钟，保留新弹出场与旧壳离场，调整四个弹药道具贴近孔口时的局部位置，避免装好后黄铜底悬高。未改手臂、镜头、机械动作或声音时序。Grip.json 是 R1 传下的握持校正记录，不能用它代替此次装弹孔检查。

## 检查范围

- 三档展示网格为 63,112 / 31,096 / 17,940 三角面。修改的网格检查边界边、不一致边和退化面，见 R6.json。
- PocketSightlines.json 记录从第一人称相机指向孔中心及四个邻近采样点的射线结果，距离为模型归一化美术单位。单发补装检查 F389、453，空仓双装检查 F622、669、720，快速补装检查 F1037、1082，快速双装检查 F1204、1255。F622 的原视野与近景来自 Blender Cycles。前后对照和三态对照用同一套 GPU 审片着色器。
- 未接入 UE、未做游戏内测试。R5 和 Motion R3 保留。

## 恢复

脚本位于 `Tools/Weapons/AutumnPheasant_20261227/R6`。工作文件位于 `Work/AutumnPheasant_20261227/R6`。依赖 [R5](../R5/README.md) 的制作输入、旧姿态与贴图。按顺序运行 Python 的 open_faces.py、bake.py、production.py prepare，Blender 5.1 后台运行 apply.py，再重开动画母版后台运行 motion_frames.py、inspect_pockets.py -- render。通过 details.py、top.py、production.py 和 production.py slow 输出审片。bundle.py 打包，publish.ps1 仅写新的版本目录。
