# 战术挂件原安装面重制 · Direct R3

[前后同角度对照](F:/FPSGAMEData/ArtReviews/Weapons/RailLock_20261219/Direct_R3/DirectFit_R3.png) · [17 个 Blender 工程](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/Source/) · [UE 包和安装记录](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/release.json)

| 枪系 | 挂位 | 安装面版本 |
|---|---|---|
| [M4A1](F:/FPSGAMEData/ArtReviews/Weapons/RailLock_20261219/Direct_R3/DirectFit_M4.png) | 原厂、霜穹秘仪、能量加速各一处 | 9 |
| [HK416](F:/FPSGAMEData/ArtReviews/Weapons/RailLock_20261219/Direct_R3/DirectFit_HK416.png) | 原厂双挂，寂静猎手侧挂，液压重锤底挂 | 12 |
| [QBZ-191](F:/FPSGAMEData/ArtReviews/Weapons/RailLock_20261219/Direct_R3/DirectFit_QBZ191.png) | 原厂和碳纤维螺旋过热双挂，散热鳞甲底挂 | 15 |
| [A762](F:/FPSGAMEData/ArtReviews/Weapons/RailLock_20261219/Direct_R3/DirectFit_A762.png) | 原厂和电磁加速双挂，魔力紫水晶底挂 | 15 |

## 制作

- 每种挂件只使用一个完整静态网格和一个显示组件。取消 R2 独立夹板组件及其位移。替换挂件最下方的平底座、旧夹脚和旧紧固件。新底部从外壳向下收成带回边的 U 形截面，每侧仅一对星形紧固件。齿轨的止动块进入凹槽，A762 电磁款利用枪身原有的平面安装座。未占用的轨齿外露。
- 以 [RL-01 与 BL-01 现役外壳、A762 手电轻量灯体](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/donors.json) 为母件。删去旧安装件上的 7228、7604、2028 个 LOD0 三角面。原生网格的 UV、外壳材质、Emitter 与 AimGuide 保留在各母件局部空间。挂件整体位置按新底部重新匹配。两种镭射的外壳纹理与夹爪使用已有 4K PBR 资源，手电沿用 A762 表面材质。新夹爪使用 [共用金属图集](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures/)。每件两个材质槽，四级 LOD。
- 工程根目录的 `Content/` 联接至 `F:/FPSGAMEData/Content/`。新网格位于 `/Game/Weapons/TacticalDevices20260913/DirectFit20261219/SM_Direct_<枪系>_<枪身>_<槽号>_<RL|BL|FL>`。一个挂位只按当前选择预载对应的整件。保留原单双挂限制、前握把位置、左手动作与镭射逻辑。AKM 仍暂停。
- 制作源在 Source，按 17 个挂位各保存一个 Blender 工程。Outliner 中独立切换 RL、BL、FL 集合，导轨为参考。Blender 灯体使用原始 FBX 和便于观察的深色材质，正式包保留 UE 减面版及原材质。制作引用不进入游戏。侧视图为结构分色，青色表示重做的安装面。

## 接入和恢复

- [显示和定位](../../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) · [资源路由](../../../../Source/FPSGAME/Weapons/RailLockAssets.h) · [挂位变换](../../../../Source/FPSGAME/Weapons/RailLockOffsets.inl) · [源码差异](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/Release/R3.patch)
- 依赖 [R2 基准网格](../../../../Tools/Weapons/RailLock_20261219/README.md) 和 [R3 副本输入](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/Inputs/)。stage.py 与 host.ps1 使用独立的 Stage。strip.py 分离旧安装面，forge.py 生成连续夹爪，seat.py 解算接触位置，masters.py 留存可编辑场景。author_ue.py 组合并保存。publish.ps1 按清单发布整批新增包。临时文件位于工程 Work/RailLock_20261219/Direct_R3。
- [R3 首次发布清单](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/published.json) 和 [最终回执](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/release.json) 保留包哈希与构建记录。[正式挂位导出](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/Game/) 使用后台导出工具。[模型接触结果](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/game_fit.json) 按 LOD0 静态三角面及 0.001 mm 计算容差记录。没有启动交互编辑器或游戏，动态握持、换弹、各档 LOD 过渡和多人表现未实机测试。
- [R2 退役清单](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Direct_R3/retirement.json) 记录旧夹板包的实际位置及哈希。R2 组件已停用。收尾时工程编辑器正在运行，旧夹板包保留原位，未移动或删除。回退须一起恢复对应网格和代码，按 Before 及差异逐段合并，避免覆盖并行编辑。R3 正式网格副本留在 Stage/Content 的同名包位置。NAS 备份尚未登记。
