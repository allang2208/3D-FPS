# M4A1 能量加速 · 右侧短轨 R2

2026-12-19，Blender 5.1.2 可编辑评审版。游戏仍使用 [Single R1](../README.md) 的挂点和原网格。R2 没有导入 UE、修改游戏挂点或进行运行测试。

## 编辑与恢复

- [短轨 R2 工程](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyRail_R2/M4_Energy_RH_Rail.blend) 在原护木右侧局部收平凸台，保留原有 UV，另建六齿短轨、银钛肩沿、铜色定位标和两端内沉螺钉。新增部分使用 Blender 材质，未烘焙成游戏贴图。
- [原始母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/M4_EnergyAccelerator_Master.blend) 保持不变。[赐福镭射来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/BL01_Fitted.blend) 使用能量加速款的 LOD0 和原 4K 贴图。装配位姿仅供本版展示。
- 集合 01 为短轨，02 为可切换的赐福镭射。查看原护木时先隐藏 01、02 和 `M4Energy_Body_root`，再显示 03。04 保留设备定位参考，不增加游戏槽位。
- [建模脚本](make_rail.py) 从原母版派生评审副本。[出图脚本](render.py) 直接打开保存的副本。两者按顺序接收 R2 工程目录、D 盘工程下的 `Work/M4TacticalSeat_20261219/EnergyRail_R2`、下方原图目录和赐福镭射源目录。只需出图时运行后者即可。

## 评审图

[原图目录](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyRail_R2/) 中保留聚能核心的常亮效果，隐藏放电电弧。银钛和铜色根据游戏材质参数在 Blender 中表现。

- 同机位右视图 原护木（本地历史图） · 加轨后（本地历史图）
- 同机位斜视图 裸轨（本地历史图） · 安装赐福镭射（本地历史图）
- 局部 轨齿与螺钉（本地历史图） · 镭射底座（本地历史图）
- 整枪 裸轨（本地历史图） · 带赐福镭射（本地历史图）
