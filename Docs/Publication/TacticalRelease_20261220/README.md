# 战术导轨、一体式挂件与人体工学握把 · 2026-12-20

这次发布覆盖 M4A1、HK416、QBZ-191、A762、ASH-12、M16A2 的战术挂点与枪身切换，红色和赐福镭射的外观及出光轴，现役手电的夹座和资源路由，M4 能量加速 R6 制作，以及 16 款枪械的人体工学握把四指接触。AKM 的新外观停在火长矛 R24 候选。魔晶护盾、AKM 新挂位和外观均未继续开发。

## 使用入口

- [挂件标准及六枪系表](../../../skills/_shared/ue5-weapon-workflow/references/tactical-devices.md) · [枪匠配置](../../../Content/ColdSteelData/gunsmith.json) · [装备选择](../../../Source/FPSGAME/Weapons/RailLockAssets.h) · [显示与出光轴](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp)
- [四指接触](../../../Source/FPSGAME/Weapons/ResonanceGripR2.inl) · [枪身与时序](../../../Source/FPSGAME/Weapons/ResonanceData.inl) · [人物装配](../../../Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp) · [挂位与姿势清单](routes.json)
- [M4 能量加速制作](../../../Tools/Weapons/M4TacticalSeat_20261219/EnergyGame_R6/README.md) · [M16 三种下框与夹爪](../../../Tools/Weapons/M16DirectFit_20261220/README.md) · [审计结果](../../../Tools/Weapons/TacticalCloseout_20261220/README.md) · [逐包数据](../../../Tools/Weapons/TacticalCloseout_20261220/资产明细.csv)

## 仓库与本机的版本差异

本次采用 GitHub main 的 0f7a70f7b0f637391ada82321ffd78870225d4d4 作为初始发布基线。开发工作区与远端分支不同步，且主索引中有大量不属于本次的修改和既存锁。为隔离冲突，在同一仓库 Work 目录下临时建立分离工作树。仅重放本批源码、明确配置项、必要的握持数据和制作工具。未提交共享索引，未把本机整个工作区换成远端内容。

远端主树保留较早的枪匠实现。主树已按其现有 API 移植槽位、显示、选择、装配与联机修复。较新的武器持有预载、工匠工作台和带服务端报价的新版枪匠，须随对应模块的版本恢复。下表为三份独立的配套差异。仅对基线匹配的本机模块使用，不能在当前主树重复套用。各文件采用 UTF-8、LF，原文和目标 SHA-256 见 [bases.json](Integration/bases.json)。

| 补丁 | 适用基线与范围 |
|---|---|
| [01 持有预载](Integration/01-WeaponOwnershipPreloadSubsystem.patch) | 已具备 WeaponOwnershipPreloadSubsystem.cpp 的工作区。按当前枪身和挂件实际选择预载路径。 |
| [02 工坊](Integration/02-ArtisanRefitBench.patch) | 已具备 ArtisanRefitBench.cpp 的工作区。隐藏单挂枪身副槽。 |
| [03 枪匠订单](Integration/03-GunsmithSystem.patch) | 已具备新版工匠授权、价格和服务端订单实现的 GunsmithSystem.cpp。包含原槽迁移、调试标记和已付费解锁处理。 |

在对应模块的干净工作区，核对基线哈希后以 git apply --check 检查单份补丁，再按需应用。若对应逻辑已经集成，跳过或按函数合并。补丁不替代整个跨版本的工匠系统。上游已有的手臂解算与本次握把直接依赖的姿势数据随消费者一起保留。

## UE 资源与本地恢复

只发布可读源码、配方、表和文档。UE 二进制包、Blender 母版、FBX、纹理、字体、外部工具、原始动作、检测画面、缓存、个人存档及 trash 不随公开源码分发。按 [AssetSetup](../../AssetSetup.md) 从有权使用的本机备份恢复资源。各制作脚本记录生产阶段，依赖本机源和对应版本的输入。不要把制作脚本当作一键安装器直接对正式库重跑。

1. 保持开发工程 Content 指向正式资源库，游戏引用仍为 /Game 路径。战术挂件的主要包位于 /Game/Weapons/TacticalDevices20260913 下的 RL01_R4、BL01_R3、FL01_R3 和 DirectFit20261219，四指握把另用 /Game/Weapons/ResonanceGrip20260913/FourFingerR2。M16 的 15 份顶座与 9 份挂件位于 DirectFit20261219/M16A2。
2. 本机制作回执按原有目录保存。先恢复对应枪身、轨道、光学表面及握把，再按 [本次五款原厂枪身 LOD 清单](lod-release.json) 恢复最新的五个原厂包和共用 LOD 策略，防止旧版单级包覆盖远景修复。共享材质、原骨架和动作不能省略。
3. 本轮本机 FPSGAMEEditor Win64 Development 在集成工作区编译成功。实际检查覆盖 394 个包、26 个挂位的 78 条设备路径和 30 条握把配置。没有单独编译本次 GitHub 版本，未进行 PIE、多人实机、丢包模拟或 GPU 帧耗测试。局部检查通过的结果不等于远端源码可在缺少私人资产和其他模块的环境中直接运行。

## 整理与回退

[清理摘要](retired-summary.json) 记录本批原始制作清理结果。同盘移入 trash 不释放存储空间。D 盘以工程根、F 盘以 FPSGAMEData 为相对基准，均在 trash/TacticalRelease_20261220 下保留原相对目录。本机逐文件 SHA-256、来源、去向和处理依据位于 ArtProduction/StorageLayout/TacticalRelease_20261220/final-moves.json。需要复现历史诊断时按哈希恢复指定条目，不覆盖后续版本。临时发布目录与交接材料另有本地回执。资料中的旧本地路径仅供有对应资产的工作区使用。
