# A762 导轨与夹座 · Contact R1

2026-12-19。本批沿用战术挂点排查（本机资料）的双挂、双挂、单挂方案。

装配图（本地历史图） · 设备夹座（本地历史图） · 前握把（本地历史图） · [Blender 制作源](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Source/) · [发布回执](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/published.json)

| 枪身 | 战术挂位 | 承托与造型 | UE 正式路径 |
|---|---|---|---|
| 原厂 | 左右双挂 | 侧槽键块、双七齿短轨、斜切座、内六角螺钉和握把底座。保存后 LOD0 增加 6076 面 | `/Game/Weapons/A762/Integrated20260920/SK_A762_Manny` |
| 电磁加速导轨枪机系统 | 左右双挂 | 前端原有五齿短轨上加宽夹座，铜色刻度、压边及下方承托件。设备避开线圈窗。保存后 LOD0 增加 5148 面 | `/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny` |
| 魔力紫水晶能量系统 | 底部单挂 | 沿用 18 齿底轨，后段装前握把，前段装一件设备。保留两侧紫晶窗、过载材质与弹匣导能效果 | `/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny` 沿用原包 |

## 生产文件和引用

- D 盘工程的 `Content` 联接至 `F:/FPSGAMEData/Content`。九个同名替换包包括上表前两款枪身、`/Game/Weapons/A762/Accessories05/Meshes/SM_A762_{angled,canted,vertical,tactical_vertical,prism}` 和 `/Game/Weapons/TacticalDevices20260913/DualFit20261008/A762/SM_flashlight_{1,2}`。每包四级 LOD。
- [FactoryTwin.blend](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Source/FactoryTwin.blend) 与 [EMKeeper.blend](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Source/EMKeeper.blend) 保存可编辑轨道、夹板和同坐标参考网格。Source 下五个握把和 light1、light2 的同名工程保留独立可编辑安装件及对应参考体。完整灯体、握持部位和原始材质来自 [Before](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Before/) 的正式资产。握把沿用原来的 WPN_root 变换和四套手部参考，垂直和战术垂直共用动作。保留手电 Emitter 与 AimGuide，手电 LOD0 为 13293 和 13310 面。
- 两款枪身各在末尾追加一槽。五款握把和手电复用原夹座槽位。共用 [4K 金属 PBR 图集](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures/) 与 `/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat`，包含 BC、ORM 与 DirectX 法线。两款镭射通过 [装备选择表](../../../Source/FPSGAME/Weapons/RedLaserAssets.h) 共用现有 RL-01、BL-01 的 QBZ191_argent_1 平底版本。请保留该共享依赖和编辑器全量重导入表。
- [挂位计算](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 给三个枪身五个挂位分别设置红镭射、赐福镭射、手电的定位。绕纵轴旋转以保留镜头方向。[换装刷新](../../../Source/FPSGAME/FPSGAMECharacterProfile.cpp) 在保留同款设备换枪身时重设挂位。
- [枪匠规则](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) 处理读档、改枪预览、工单和归一化。紫晶款保留主槽，仅有副槽时迁入主槽，双挂时卸下副槽并保留已解锁记录。切回其他枪身重新开放双挂。同步工匠界面、图标缓存、装备预载与目录说明。未调整武器数值。

## 接触与手部

- [正式网格读回](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/saved.json) · [定位表和碰撞记录](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/fit.json) · [握持区测量](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/measure.json) · [左手参考关节](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/hand_joints.json)
- 在 UE 保存后读取 LOD0 渲染数据，结合[三款枪身静态帧](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Rails/)、两款镭射的正式 LOD0 与现用骨骼坐标。15 处设备和 15 处握把目标位置无三角面相交，向内试移 0.0006 mm 和 0.001 mm 时分别检测到接触。该值描述数值容差。75 组设备与握把、18 组双挂未检出相交。各枪身设备和握把的最小双向顶点采样间距分别为 25.41、35.26、10.44 mm。最紧组合是紫晶手电与共振二代。
- 拆除原夹脚后保留握把底部握持区，五款在模型局部 Z 小于 18.59 mm 的主体顶点集合均与原件重合。共振二代仅压低 Z 超过 21.5 mm 的上盖。45° 斜握把重做前后夹脚。按[动作制作参考点](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/Game_R1/Receipts/ue_akm_a762_probe.json)对照五款左手，距夹座最近的手指关节点是棱镜止动器的拇指中段，距新夹座约 6.28 mm。各款对应参考关节至握把表面的距离与原件一致。该采样不包含完整手套与实时动作。
- 图片为分色投影。未启动交互式 UE 或进行游戏、换弹、开火、多人及切换 LOD 的实机测试。隔离宿主提示旧的编辑器子系统创建接口和源骨骼网格未被三角面引用的顶点，保留导入日志。

## 复现与恢复

本目录的 stage.py 和 host.ps1 使用独立 [Stage](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Stage/) 与共享 DDC。原始输入在 [Inputs](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Inputs/)。新批次先导出原始安装件，form.py 在 Blender 中建立夹座，author_ue.py 在副本内保存。measure.py、contact.py 与 hand_basis.py、hand_clearance.py 计算新挂点和手部数据。基准表使用本批保存后网格，重新改模应重新定位。工作文件位于 `Work/A762TacticalSeat_20261219`，投影复用前次排查的 project.py。发布使用 publish.ps1，绑定本批路径，只允许替换清单中九个包，遇到编辑器占用或资产版本变化时保留现场。

替换前的准确原包位于 Before 目录的 Replaced_ 文件，R1 成品保存在 Stage/Content 对应位置，以 published.json 的 digest、replacement 和备份路径为准。代码见 [本次改动](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Release/A762_Contact.patch) 和 [文件清单](F:/FPSGAMEData/ArtProduction/A762TacticalSeat_20261219/Contact_R1/Release/sources.json)。恢复按差异逐段合并，保留并行更新。NAS 备份待登记。
