# M4A1 单战术挂点 · Single R1

2026-12-19，`ue_m4a1` 的原厂、霜穹秘仪和能量加速枪身统一保留一个逻辑槽 `tactical`。红色、赐福镭射与战术手电三选一。M4 使用自身的第一槽资源，经同一刚性变换装到持枪人右侧。其余枪械的槽数不变。挂点数量与模型上可见的导轨条数分开处理。

## 资料与装配

- 原厂护木源（本机资料） · [霜穹秘仪母版](F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/Source/M4_FrostArcane_Master.blend) · [能量加速母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/M4_EnergyAccelerator_Master.blend)。三者均只读，未编辑任何网格、材质或效果。
- [原枪实际装配取样](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Rails/) 取自 M4A1 的原厂与两款传说枪身，分别是 `ue_m4a1__0_1`、`ue_m4a1__1_1`、`ue_m4a1__2_1`。底层是待机第 0 帧的蒙皮后枪体及独立前握把三角面，使用调整前的 WPN_root 基准。复现本版时引用这批原始坐标，不要把已变换后的右侧组件空间再作为旧坐标输入。
- 活动安装件取自 [红镭射 R4 游戏网格](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Fitted/)、[赐福镭射 B 版游戏网格](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/FBX/) 和 原手电适配网格（本机资料）。游戏仍分别使用 `/Game/Weapons/TacticalDevices20260913/` 下的 `RL01_R4`、`BL01_R3` 和 `DualFit20261008/M4/SM_flashlight_1`。工程 Content 联接至 `F:/FPSGAMEData/Content`，本次只更改其中的 [枪匠目录](../../../Content/ColdSteelData/gunsmith.json)。
- [夹座定位与握把净空数据](F:/FPSGAMEData/ArtProduction/M4TacticalSeat_20261219/Single_R1/rail-fit.json)。下表以 WPN_root 局部坐标表示，单位为游戏模型毫米。每款配件分别求解偏移，不能把同一根光轴作为三种不同底座的中心。

| 枪身 | 右侧实际表面 | 三种配件的夹座位置 | 前握把最小采样间距 |
|---|---|---|---|
| 原厂 | 6 个齿，前向范围约 299–357，高度中心 71.8 | 红镭射、赐福 328，手电 326.8 | 12.79 mm |
| 霜穹秘仪 | 原 Blender 配方已有长 60 mm 的侧轨，5 个齿 | 两款镭射 326.5，手电 323.7 | 12.60 mm |
| 能量加速 | 右侧弧面凸台，现有连续带齿轨位于下方 | 沿现有凸台定位，中心约 328–329.5 | 20.81 mm |

每种枪身按 3 款战术件、5 款前握把计算，覆盖 angled、canted、prism、tactical_vertical、vertical。共 45 组待机 LOD0 网格组合，取样中没有发现战术件与枪体或前握把的三角面相交。最小间距为顶点到对面三角面的双向采样值。未覆盖手指、动画或联机运行，未启动游戏。

## 枪匠兼容与恢复

- [挂点资格](../../../Source/FPSGAME/Weapons/TacticalDeviceVariants.h) 和枪匠目录共同停用 M4 第二槽。[旧档读取与解锁](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) 保留原主槽，主槽为空或无效时将有效副槽装到主槽。两槽已经解锁的选项合并到主槽，旧调试安装的标记随实际迁移的设备保留。未直接改写存档文件。
- [实装与投射方向](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 在原坐标系内绕枪管方向转 180 度并分别平移，保持正缩放。光口与方向插座随组件同步移动。原来会因只切换 M4 枪身而跳过重挂的分支已在 [角色资料应用](../../../Source/FPSGAME/FPSGAMECharacterProfile.cpp) 补齐。[目录图装配](../../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp) 也处理旧键。
- [几何读取](mount_shapes.py) · [设备取源](devices.py) · [枪体读取](source_rails.py) · [轨面采样](stations.py) · [设备及握把投影](fit.py) · [刚性配准](seat_solution.py) · [三角面贴合](fit_surfaces.py)。Blender 使用后台模式，Python 的 embreex 沿用 `F:/FPSGAMEData/Caches/Authoring/Weapons/RedLaser_20261219/py`。工作目录为 `Work/M4TacticalSeat_20261219/`。
- [发布与恢复批次](F:/FPSGAMEData/ArtProduction/M4TacticalSeat_20261219/Single_R1/) 中的 Before 为接入前单文件快照，Release 为本批差异。还原按改动块处理，保留其他会话的编辑。NAS 待备份。

## 两款传说的后续建议

本批相关编译单元在 首轮构建（本机资料） 已编译，首轮因并行左轮音效头文件未就绪而中断。依赖落盘后，D 盘正式工程完成 [FPSGAMEEditor 共享增量构建](F:/FPSGAMEData/ArtProduction/M4TacticalSeat_20261219/Single_R1/SharedBuild-163034.log)。[本批改动切片](F:/FPSGAMEData/ArtProduction/M4TacticalSeat_20261219/Single_R1/Release/M4SingleRail.patch) · [交接记录](F:/FPSGAMEData/ArtProduction/M4TacticalSeat_20261219/Single_R1/Release/published.json)。

霜穹秘仪复用现有侧轨。侧轨前端与散热开口相邻，延长或叠轨容易遮住冷却通道，也会让设备再向外偏。[能量加速短轨 R2](EnergyRail_R2/README.md) 已在独立 Blender 副本中局部收平右侧凸台并嵌入短轨，保留下方前握把接口、前端爪环和发光路径。游戏仍沿用 Single R1。

霜穹的 构造脚本（本机资料） 已通过 `make_side_picatinny_rail` 分别生成两侧轨道。能量加速的 构造脚本（本机资料） 已单独制作底轨，后续右侧座应与底轨分开构造。原导轨/护木母版及其脚本本批均未改动。
