# 红色激光指示器 · RL-01 概念 R1

2026-12-19，供审图。枪匠目录 [gunsmith.json](../../../Content/ColdSteelData/gunsmith.json) 中的普通 `laser`（红色激光镭射），展示以 M4 左右适配组的第一件为基准。`RL-01` 是概念铭牌，未更改物品名称或 ID。

## 现有模型与设计取舍

- 原 M4 适配件（本机资料） 与 [挂载记录](../../../SourceAssets/DualTactical20261008/FitReview/Repaired/manifest.json) 对应 `/Game/Weapons/TacticalDevices20260913/DualFit20261008/M4/SM_laser_1`。运行选择见 [TacticalDeviceVariants.h](../../../Source/FPSGAME/Weapons/TacticalDeviceVariants.h) 和 [TacticalDeviceComponent.cpp](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp)。早期造型资料见 [TacticalDevices20260913](../../../SourceAssets/TacticalDevices20260913/README.md)。
- 旧版前框轮廓和旋钮边缘不规整，顶面细节不清。保留约 85 mm 的短方壳、双旋钮、后置尾键和原适配件的贴合面。新稿用窄红环、内凹镀膜镜片、分体前罩、滚花、下沉铭牌和橡胶压键区分主次。主体为清洁石墨黑阳极氧化铝，压键、密封圈和光学区域分离。
- 采用前侧角度作为主图，能同时辨认红色前窗、侧壁和顶控。正、侧、顶三个正交机位共用一份几何和相同比例。对照图左侧取原适配件的实际网格，改用中性棚拍材质展示轮廓，不代表 UE 里原来的颜色或光效。
- Blender 场景采用毫米，展示时把安装面转至下方。保留原接触面顶点、发射口和方向参考。新壳、压键、刻度、紧固件及铭牌为本轮外观提案。未进行游戏导出、逐枪适配、导入或测试，未修改枪身、准星、射线、特效、数值或祝福镭射。

## 恢复入口

- [R1 可编辑 Blender 概念源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Concept_R1/RL01_concept.blend) 内保留旧件参考集合，默认隐藏。
- [主图](F:/FPSGAMEData/ArtReviews/Weapons/RedLaser_20261219/Concept_R1/RL01_01_Concept.png) · [三视图](F:/FPSGAMEData/ArtReviews/Weapons/RedLaser_20261219/Concept_R1/RL01_02_Orthographic.png) · [同机位对照](F:/FPSGAMEData/ArtReviews/Weapons/RedLaser_20261219/Concept_R1/RL01_03_Comparison.png) · [各机位透明底原图](F:/FPSGAMEData/ArtReviews/Weapons/RedLaser_20261219/Concept_R1/Views/)。
- 工程脚本 [concept.py](concept.py) 和 [plates.py](plates.py) 从工程与传入目录取源。工作文件在 `Work/RedLaser_20261219/Concept_R1/`。新图与概念源 NAS 待备份。正式资产沿用原版本，无需回滚。
- 重出时从工程根执行以下 PowerShell 示例。使用新批次目录，保留原始 R1。

```powershell
$batch = 'Concept_' + (Get-Date -Format 'yyyyMMdd-HHmmss')
$feature = "Weapons/RedLaser_20261219/$batch"
$source = "F:/FPSGAMEData/ArtProduction/SourceAssets/$feature"
$reviews = "F:/FPSGAMEData/ArtReviews/$feature"
$work = "Work/RedLaser_20261219/$batch"
New-Item -ItemType Directory -Path $source,$reviews,$work -Force | Out-Null
& 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 --python 'Tools/Weapons/RedLaser_20261219/concept.py' -- $source $work
if ($LASTEXITCODE -eq 0) {
    python 'Tools/Weapons/RedLaser_20261219/plates.py' $work $reviews publish
}
```
