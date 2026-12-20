# S12K · 双侧短轨和前握把顶座 R3

2026-12-20。沿用 [双侧战术挂件排查](../S12KTacticalReview_20261220/README.md) 的枪身和手部空间，在现用 S12K 专用静态网格上改造。上次排查图为改造前及试排记录。此次未重拍或验收。

[Blender 装配源](F:/FPSGAMEData/ArtProduction/S12KDirectFit_20261220/Game_R3/Source/S12K_DirectFit_R3.blend) · [源包清单](F:/FPSGAMEData/ArtProduction/S12KDirectFit_20261220/Game_R3/jobs.json) · [发布与恢复散列](F:/FPSGAMEData/ArtProduction/S12KDirectFit_20261220/Game_R3/published.json) · [旧包](F:/FPSGAMEData/ArtProduction/S12KDirectFit_20261220/Game_R3/Before/Content/Weapons/)

## 现用装配

- 设备由 [RedLaserSeats](../../../Source/FPSGAME/Weapons/RedLaserSeats.inl) 和 [RedLaserAssets](../../../Source/FPSGAME/Weapons/RedLaserAssets.h) 解析。战术位Ⅰ、Ⅱ各有红色镭射 RL-01、赐福镭射 BL-01、战术手电 FL-01。短轨、夹爪、止动块和托座与每个设备合为一件。只在对应槽已装设备时显示短轨，卸下后露出原护木。保持旧槽位、共用设备逻辑、光学材质和原 UV。外壳沿局部坐标平移，Emitter 与 AimGuide 同步平移，光轴方向不变。
- 五款前握把移除旧转接块。新顶座取护木下表面，分别连接人体工学、45° 侧倾、垂直、战术垂直和棱镜五个原有握持区域。仅收整原件顶部。人体工学使用 [ResonanceGripR2](../../../Source/FPSGAME/Weapons/ResonanceGripR2.inl) 最终应用的 FourFingerR2 模型，其他四种经 [Saiga12KAttachments](../../../Source/FPSGAME/Weapons/Saiga12KAttachments.h) 解析。保留原有抓握区、手腕、动作、枪机、弹匣及战术冲刺曲线。
- 全部 11 件使用原包名。装配仍由 WPN_root 驱动。新增金属面使用既有 M_Q191_Seat 和相应图集，原 3 或 4 级 LOD 改为每件 4 级。没有修改上盖、枪身骨架、枪械音效、其他枪的挂件、公共材质或代码。不需要编译或打包。
- 首次装配由 [TacticalDeviceComponent](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 和 [M4HandstopVisual](../../../Source/FPSGAME/Weapons/M4HandstopVisual.cpp) 按原有武器类型选用本批资源。包名与路径见发布清单。D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。

## 制作与恢复

[独立制作批次](F:/FPSGAMEData/ArtProduction/S12KDirectFit_20261220/Game_R3/) 保存 Input、Source、Stage、Before 和 Release。D 盘脚本位于本目录，临时文件位于 Work/S12KDirectFit_20261220。Blender 中按集合切换左右设备与五款前握把。外壳和枪身使用几何参照，导入时原始材质和插槽由 UE 资产提供。

制作依次使用 stage.py、host.ps1 的 input 阶段、shape.py、Blender 后台 model.py、host.ps1 的 repair 阶段以及 publish.ps1。重做时以 Before 和原始输入为准，避免在成品上重复裁切。当前宿主已保存成品。NAS 待备份。

主工程关闭时可从工程根执行 `pwsh -NoProfile -File Tools/Weapons/S12KDirectFit_20261220/publish.ps1 -Restore`。将逐包比对原件与成品，仅在版本匹配时恢复原来的 11 件。去掉参数可重新接入成品。若有后续改动，应先保留新版本再单独合并。未启动 PIE 或进行游戏内检查。
