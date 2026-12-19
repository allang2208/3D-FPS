# M1911、沙漠之鹰与 Pit Viper 2011 · Game R3

2026-12-18 · [项目制作索引](../../Docs/Production/README.md) · [R3 快速近战母版](../DualPistolWhip_20261217/README.md) · [R2 接触和避让](../DualPistolSpin_20261217/README.md) · [R1 独立动作](../DualPistolFit_20261217/README.md)

## 运行入口和版本

- [物品与装备数据](../../Content/ColdSteelData/) · [双持动作分配](../../Source/FPSGAME/Weapons/PistolFamilyR3.h) · [左右手装配](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp) · [动作控制](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.cpp) · [换弹](../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp) · [联机时钟](../../Source/FPSGAME/Multiplayer/ColdSteelPistolAuthority.cpp)
- [新增游戏资产](../../Content/Weapons/PistolFamily/R3/) 使用 /Game/Weapons/PistolFamily/R3。D:/FPS3D/FPSGAME/Content 联接至 F:/FPSGAMEData/Content。独立制作宿主位于 [Stage](F:/FPSGAMEData/ArtProduction/PistolFamily_20261217/Stage/)。[发布清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFamily_20261217/Game_R3/published.json) 记录 190 个新增包，其中 178 条动画、6 个骨骼网格、5 个骨架和 1 个扩容弹匣静态网格。
- M1911 保留 ue_m1911、原价、数值、.45 ACP、标准 7 发及原改造槽。枪体和动作使用夜鹰定稿，包括原枪身刻字、主手 R5 动作和局部蒙皮。新母体修正击锤轴心小件。扩容弹匣以新握把为基准延长，沿用原有扩容数值。图标和部分目录沿用夜鹰源资产名。
- 沙漠之鹰保留 ue_desert_eagle 以及单持 R13 检视与原有其他单持动作。替换双持左右手网格与动作，左手独立支援路径随之更新。
- Pit Viper 2011 保留 ue_pit_viper2011、原来的枪体、材质、配件、射击声音和枪匠安装位置。采用夜鹰单持、主手空置时的左手主握和独立双持动作，映射回 Pit Viper 的原始骨架。扳机对齐，按原枪空仓姿态适配套筒和补偿器。握持、弹匣随动与部件支点使用该枪的制作数据。左右独立近战对原厂、瞄具及长枪口件分别选择适配。
- 旧 ue_nightjar_n9 的独立项目从目录、枪匠、装配台、公式、商店与初始军械库移除。保留夜鹰的上游模型、R5 动作、贴图、音效和图标，以供 1911 继续引用。没有删除制作目录或旧版 UE 包。

## 动作与中断

正式操作以装备的实例 ID 分手处理。R1 单臂拔枪、冲刺、开火、末发与两种换弹按每只手的实际枪型取样。左手在成对拔枪时延后 7/60 秒并应用装配速度；开火可独立打断。R3 以 120 Hz 清晰保留 0.8 秒快速近战，只有主攻侧在 0.18 秒采样接触，非主攻侧使用 R2 退让，前后接回各自待机。武器根和手掌在动作首尾平滑对位。

三款手枪任意同型或混搭时启用双持检视，右手先检视，左手让位，随后交换，重复按键可取消。开火、换弹、快速近战和切换装备按状态清理。涉及其他型号时仍沿用原双持检视开关。双枪分别管理空仓后锁和握持。双持换弹先换的一侧达到普通 75% 或空仓 80% 后再让另一侧开始；服务端和本地使用同一入匣和复进时刻。握持中的枪械视模后坐采用已烘焙的独立轨道，保留原准星、每手扩散、相机与弹药事务。未替换第三人称全身动作系统。换槽由现有装备切换流程接管，不额外强制玩家等待收枪片段。

## 迁移和恢复

- [旧枪转换](../../Source/FPSGAME/UI/ColdSteelInventoryRules.cpp) 在读档与共享物品迁移环节保留实例、装备槽、格位和强化快照。竞赛扳机转为 1911 轻型快速扳机。已装 9 毫米实弹在有归属时进入弹药袋，虚拟弹不增加库存，枪以空仓切换到 .45 ACP。公共箱或地面枪暂存旧弹数，随进入归属库存的正常弹药整理结算。没有批量改玩家存档。
- [制作源和导出清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFamily_20261217/Game_R3/Files.json) · [数据表修改键与哈希](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFamily_20261217/Game_R3/catalog.json) · [旧表副本](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFamily_20261217/Game_R3/BeforeCatalog/20261218_002134/) · [UE 导入记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFamily_20261217/Game_R3/ue_import.json) · [编译回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFamily_20261217/Game_R3/build_receipt.json)。回退时按键恢复相应行，勿用整表覆盖并行修改。R3 以前的正式资产及制作母版均保留。已发生的存档物品迁移不自动逆转。
- 代码和配方位于 Tools/PistolFamily_20261217，工作缓存位于 Work/PistolFamily_20261217。依赖本工程夜鹰、沙鹰、Pit Viper 及 DualPistolWhip_20261217 的既有制作源和骨架缓存。Python 3.11 执行 bake.py，Blender 5.1 后台执行 export.py 和 magazine.py；stage.ps1 在独立工程写包，publish.py 按包名和记录修改数据，when_free.ps1 等待 DLL 空闲后构建 FPSGAMEEditor，archive.py 保存生产记录。UE 5.8 编辑器模块已链接，未启动游戏或进行实机、读档、联机测试。
