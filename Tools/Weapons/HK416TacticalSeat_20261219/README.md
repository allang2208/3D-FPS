# HK416 战术挂点与 M4 轨面贴合 · Contact R1

2026-12-19。按[前期排查](F:/FPSGAMEData/ArtReviews/Weapons/HK416TacticalReview_20261219/README.md)落地。原厂 HK416 右主左副。寂静猎手使用护木右侧一条内嵌短轨，保留原消音器及底轨。液压重锤利用原底轨前段，保留侧面、顶部机构和枪口改造。M4A1 原厂、霜穹秘仪、能量加速均保持右侧单挂。

两种镭射 14 个接触位置（本地历史图） · [三角面装配记录](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/fit.json) · [制作源](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Source/) · [更新清单与原件指纹](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/published.json) · [变更前备份](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Before/)

## 资产和代码

- [寂静猎手分件工程](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Source/HK416_SH_Rail.blend) 在前段右侧加强筋上增加内嵌枪铁色座、七道齿、沉头紧固件和深色衬层。正式骨骼网格（本机资料） 继承现有手臂、骨架、脉冲材质和武器动画。新增几何绑定 WPN_root，沿用槽 8 的原金属图集。新增 8684 个 LOD0 三角面，保留四档 LOD。[UE 回执](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/rail.json)。
- [主槽手电](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Source/HK416_lamp_1.blend) · [副槽手电](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Source/HK416_lamp_2.blend) 取现用 HK416NativeRailCorrection 的 FBX，修形原夹爪，补中央承面和两道肩部。保留灯头、玻璃及 Emitter、AimGuide 的位置。游戏仍按 DualFit HK416（本机资料） 的 SM_flashlight_1、SM_flashlight_2 加载。[UE 回执](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/lights.json)。
- [设备定位](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 根据机匣和设备分别使用刚性变换，副槽翻转、液压底挂转角各只应用一次。保留原有基于发射口的光轴和双激光属性优先级。猎手隐身时暂停独立发光效果，现身恢复。M4 的调整同时覆盖原厂、霜穹和已上线的能量加速 R6。
- [枪匠归一化和槽位选择](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp)、[寂静猎手](../../../Source/FPSGAME/Weapons/HK416SilentHunter.h)、[液压重锤](../../../Source/FPSGAME/Weapons/HK416HeavyHydraulic.h)、[枪口锁](../../../Source/FPSGAME/Weapons/IntegratedMuzzleRules.h) 共用主槽。换到单槽机匣时，若两槽都有设备则保留主槽，只有副槽时迁到主槽。恢复原厂会重新显示副槽，未自动复原之前卸下的设备。保留原有解锁记录。
- [配件说明](../../../Source/FPSGAME/UI/M4GunsmithSelectedDetails.cpp)、[图标](../../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp)、[资源选择](../../../Source/FPSGAME/UI/ColdSteelIconResources.cpp)、[装备预载（定向补丁）](../../../Docs/Publication/TacticalRelease_20261220/Integration/01-WeaponOwnershipPreloadSubsystem.patch) 与 [枪匠选项](../../../Content/ColdSteelData/gunsmith.json)、[设计图说明](../../../Content/ColdSteelData/items.json) 同步。普通枪身仍为双槽。

## 装配复核

使用原厂待机网格、特殊改造的实际编辑源、手电导出后重读的几何和两种已发布镭射的 LOD0。能量加速使用 [R6 写入骨骼的低模部件](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/Export/)。以下为设备与五款前握把之间的最小双向顶点至三角面采样间距，单位为游戏模型毫米。数值用于说明握把避让，不代表夹座离开导轨的距离。

| 枪身及槽 | 红色镭射 | 赐福镭射 | 手电 |
|---|---:|---:|---:|
| HK416 原厂主槽 | 28.73 | 27.18 | 29.38 |
| HK416 原厂副槽 | 32.27 | 30.09 | 21.85 |
| HK416 寂静猎手 | 25.29 | 24.40 | 20.72 |
| HK416 液压重锤 | 22.15 | 23.58 | 13.50 |
| M4 原厂 | 12.76 | 13.29 | 16.26 |
| M4 霜穹秘仪 | 12.59 | 12.82 | 15.70 |
| M4 能量加速 R6 | 23.38 | 24.36 | 26.85 |

- 共 7 个挂位 × 3 种配件。21 处与枪体未检出相交，分别沿接触方向再移动 0.00025 mm 都进入三角面相交状态，作为首次接触间距的数值上界。采用三角形边与面检测，夹座不需要下沉到齿槽底面。报告的 sampled_gap_mm 是离散顶点采样，在两条边相切时会高估间距，不作为贴合结论。
- 五款握把为 angled、canted、prism、tactical_vertical 和 vertical。105 组静态装配未检出相交。原厂双挂的 9 种配对均无设备间穿插，最小采样间距约 55.87 mm。没有进行实际游戏、手指全动画、液压往复全程、切换 LOD、隐身或多人运行测试。此图为网格接触投影，不代表 UE 最终渲染或材质。

## 重制和恢复

[隔离宿主](stage.py) 从当时的活动包提取依赖，只发布三件。重制应使用 [Before](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Before/) 的三个原包，避免重复追加短轨。保留 [参考网格](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Inputs/)、[M4 旧装配取源](F:/FPSGAMEData/ArtProduction/M4TacticalSeat_20261219/Single_R1/)、双侧原生手电（本机资料）。[Blender 制作](form.py) → [归一化坐标](mounts.py) → [表面求解](solve.py) → [三角面贴合](contact.py) → [对照图](report.py)。重新求解后按 fit.json 的 delta_ue_mm 同步设备偏移。工程工作目录为 `Work/HK416TacticalSeat_20261219`。

[导入脚本](author_ue.py) · [命令行入口](host.ps1) · [隔离 UE 日志](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/ue_import.log) · 发布入口（本机资料） · [代码和数据改动切片](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Release/HK416_M4_Contact.patch)。回退前按发布回执比对资产指纹并保留后续版本，三个网格和本批代码、数据按变更块配套恢复，禁止以整份旧源码覆盖别人的并行修改。NAS 待备份。

[本批 FPSGAMEEditor 构建](F:/FPSGAMEData/ArtProduction/HK416TacticalSeat_20261219/Contact_R1/Release/build-20261219-185141.log) 成功，目标已是最新。寂静猎手和主、副槽手电三个正式资产包已替换。源 FBX 的灯罩预览引用跨盘原始图片，游戏网格绑定既有 HK416 玻璃与灯体材质。
