# DE-50X · V9 目标骨架 A

[制作目录与功能索引](../../Docs/Production/README.md) · [绑定说明](Rig.md) · [原项目 R5.2](../DE50XHero_R52_20261217/README.md)

目标资产位于 [V9_Retarget_Base_A](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V9_Retarget_Base_A/)。恢复原件时取用 [Blender 工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V9_Retarget_Base_A/V9_DE50X_Target_A.blend)、[无动画绑定 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V9_Retarget_Base_A/SK_V9_DE50X_Target_A.fbx)、[静态校准数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V9_Retarget_Base_A/Target.json) 与 [文件清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V9_Retarget_Base_A/Files.json)。未登记 NAS 版本。

## 制作

本批次仅处理自有目标端，不读取外部游戏动画。用项目 V9 的原始蒙皮与形态键、R5.2 的静态接触姿势及两个外观实例重建可编辑的 Blender 目标绑定。位置基准是已有 R5.2 初始接触姿势，关节方向根据蒙皮影响拟合。V9 的原始绑定轴与新姿势轴不同，不应把 FBX 直接当作现有 UE 骨架的可替换副本。保留成品原有网格表面与 UV，校正形态键在新局部坐标中可调。未添加任何动作片段。

工程 Tools/DE50X_V9_Target_20261217 下 calibration.py 依赖项目 R4 的 V9 模块、bind.npz、V9 手模制作源和 R5.2 pads.npz 及首帧缓存。使用 Python 3.11、NumPy 和 SciPy 生成新的静态骨架数据。rig.py 由 Blender 5.1 后台执行，读取工程 Work/DE50X_V9_Target_20261217 下的校准数据与原有 R5.2 工程并另存。publish.py 仅向尚不存在的本批次目录归档。若工作目录已经清理，恢复原件即可，使用已归档的 surface.npz 和 Target.json 也能重建静态绑定。

未进行动作测试、UE 导入或运行验收。
