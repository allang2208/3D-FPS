# 红色激光镭射 · RL-01 游戏接入 R4

本批采用 [R3 按键、螺钉和 4K 图集](../Model_R3.md)。历史 R2/R3 使用 SVD 和 SVCh 的共享制作源，之前的 19 支枪统计少算了 SVCh。按独立定义计为 20 支。本批把 SVCh 分开装配。正式包位于 `/Game/Weapons/TacticalDevices20260913/RL01_R4`，工程入口（本机资料） 经 Content 联接写入 [F 盘正式库](F:/FPSGAMEData/Content/Weapons/TacticalDevices20260913/RL01_R4/)。沿用已有常驻烘焙目录。旧网格保留，祝福款、手电与配件 ID 不换。

## 装配

- [当前装配表](../../../../Source/FPSGAME/Weapons/RedLaserSeats.inl) 对应 20 个枪械定义、30 个开放安装的枪身版本、49 个挂位。M24 沿用高级枪身门槛，AKM 沿用现代枪身门槛，HK416 两套占用战术槽的枪身不开放。沙漠之鹰和 M249 没有普通红镭射选项。
- [逐项装配记录](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Release/fitting.json) 包含 224 个挂位与前握把组合，覆盖垂直、战术垂直、斜握、棱镜止手器、折角和 PKM、201 的稳固握把。用 [取源入口](../../../../Source/FPSGAME/Development/WeaponRailSources.cpp) 的编辑器后台命令从待机第 0 帧读取蒙皮后的机匣、护木、AKM 现代外壳、M24 底盘与实际前握把。所有位置统一到各槽的挂载坐标，再以激光头的局部轴求表面间距。碰撞范围仅为取样姿态的网格，未覆盖运行时的手指、泵动、换弹、后坐、双设备组合或网络表现。
- 39 处直接使用 R3 夹座。其余 10 处保留贴合枪面的小垫座，分别是 G18、201 第二槽、M16A2 原厂、M24 高级枪身、M870、PKM 第二槽、QBZ191 原厂两槽、Super90、SVD 第二槽。保留前握把与枪体。SVCh 第二槽使用 SVD 翻转轴，独立处理两侧位置。
- [接入选择](../../../../Source/FPSGAME/Weapons/RedLaserAssets.h) 按实际枪身资源选网格，预载和背包路径按定义、枪身与槽选取同一表。普通红镭射不再套用旧 OpticalV2 材质。图集使用 BaseColor、NormalDX、ORM 和 Emissive，715 另用 ShellMask 保留聚合物。三档 LOD 屏占比为 1 / 0.061 / 0.019。保留 Mikk 切线、全精度 UV 和原始顶点法线。导入后的近零切线按 [原始网格修正](../../../../Source/FPSGAME/Development/RedLaserFinish.inl) 处理。
- [光束组件](../../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 已移除相机沿准星先找目标再把射线从发射器弯向目标的逻辑。腰射、开镜和过渡均沿持枪姿态发射，R4 使用 Emitter 与 AimGuide，其他旧件沿用各自的物理方向来源。保留眼到发射器的遮挡、80 m 截止、光点可见性、倍镜抑光、M24 动作与 [远端落点](../../../../Source/FPSGAME/Characters/FPSPlayerBodyLaser.cpp)。准星方向的旧计算仅由历史开发诊断引用，枪弹方向和数值未改。准星与光点允许近距视差，跨过实体边缘时落点距离仍会随真实遮挡变化。
- 第一人称主副战术槽、左手枪、F6、第三人称、背包与改枪台三维装配共用同一物件。静态图标保持原有版本。未启动交互式编辑器或游戏，未实测动态画面、手感与多人同步。

## 恢复和重制

1. [制作批次](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/) 以 `Rails` 保存枪面与各前握把取样，`Fitted` 保留最终带插座的逐槽 FBX、变换与插入件，`Stage` 是独立数据宿主。原始母版与贴图使用 [Model_R3](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R3/)。工程工作文件位于 `Work/RedLaser_20261219/Game_R4/`。NAS 待备份。
2. 批次参数 `-Batch` 指向新的独立批次，`-Source` 指向上述 R3 目录。[gather.ps1](gather.ps1) 与 [rail_jobs.py](rail_jobs.py) 取源。用 Blender 5.1 后台 [stock.py](stock.py) 获取母版三档壳体，Python [solve.py](solve.py) 配合 [geometry.py](geometry.py)、[routing.py](routing.py) 求挂位，再用 Blender 后台 [assemble.py](assemble.py) 制作三档 FBX。各 Python 文件的位置参数依次是批次和 R3 目录，Blender 参数放在双短横线之后。embree 依赖位于 `F:/FPSGAMEData/Caches/Authoring/Weapons/RedLaser_20261219/py`。
3. [stage.ps1](stage.ps1) 分 surface、mesh 执行 [UE 导入](import_rl01.py)。生成的 `routes.inl` 对应工程里的 `RedLaserSeats.inl`，新批次若调整映射需配套构建。日常只构建 FPSGAMEEditor。publish.ps1（本机资料） 只投放未占用的新目录，随后在主工程无界面命令中整理切线和保存，`-Resume` 用于当前批次已投放后的中断续做。现有正式包无需重复发布。
4. [发布回执](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/published.json) · [变更切片与版本快照](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Release/) · [接入前备份](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Before/) · 构建日志（本机资料）。还原时针对本功能按块恢复原引用与枪匠文案并重编译，保留共用文件中其他会话的独立修改。旧包未覆盖。
