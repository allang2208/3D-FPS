# 手枪搭配与改造件覆盖边界 · 2027-01-01

[唯一台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)的“手枪”页记录六枪 49 项制作资料。上一批从六份 [PistolEditions](../../SourceAssets/ProductionMasters_20261228/PistolEditions) 和 [HG01–06 的 completed.json](F:/FPSGAMEData/ArtProduction/StorageLayout/PistolCloseout-20261231-2333) 核定制作入口、跨枪复用、独立重建与处置。回执包含分流入口和动作资源，不能证明逐组合实测、各端表现或所有安装状态。原勾保留。

本次按实际物品、改造目录和代码分支编制以下专项。所有明细初始为待核验。没有启动 UE 或玩法测试，没有改动物品、技能、改造规则或枪械资产。

## 搭配表的 126 行

|编号|主手|副手|行数|应核对的差异|
|---|---|---|---:|---|
|PI-DUAL|六枪|六枪|36|30 种异款有序搭配及 6 种同款独立实例。四把非左轮的配对冲刺和两把左轮的装填分开核|
|PI-MAIN|六枪|弯刀、战斧、匕首、小圆盾、魔法书、火把|36|主枪继续工作时副手的格挡、近战、施法或持火把，切换与恢复|
|PI-OFF|学徒长杖、火把、弯刀、战斧、匕首|六枪|30|独立左枪的姿态、换弹、左手附件与服务端取枪|
|PI-EDGE|魔法书|六枪|6|可放主手，但左枪启用条件未列书。确认预期前不得判为支持或缺陷|
|PI-EDGE|空|六枪|6|独左托持入口分五枪与沙鹰。主手空置也要核对生产工具占手|
|PI-EDGE|小圆盾／六枪|六枪／长杖|12|盾不能置主手，长杖不能置副手。按方向确认拒绝，不当作可用搭配|

- [槽位规则](../../Source/FPSGAME/UI/ColdSteelInventoryRules.cpp#L209)和[武器类型](../../Source/FPSGAME/UI/ColdSteelItemRules.h)分别决定能否放入和实际动作族。两组槽位均须覆盖 6/8、9/11，双手武器占手时检查副手禁用。102 条正向路径不代表任意武器都能混持。
- [双持和左枪](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp#L116)见 116–147、498、544、589、846 行。[混持姿态](../../Source/FPSGAME/Weapons/PistolMixedCarry.h)、[独左](../../Source/FPSGAME/Weapons/LonePistolTwoHandAssets.h)、[配对冲刺](../../Source/FPSGAME/Weapons/PistolFamilyR3.h)、[双持资产](../../Source/FPSGAME/Weapons/DualAkimboMW19Assets.h)各自有适用条件。主手手枪对应的副手由独立组件处理，具体文件和行号列在表内。
- [服务端取武器及安装件](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp#L144)另核。两手同款宜用不同弹量和配件区分实例。记录左右手射击、瞄准限制、战术及空仓换弹、切换、冲刺、近战回握、动作中断、持握接触、挂点、第三人称及远端同步是否适用、实际观测与证据。只有获得对应测试指令后才执行。

## 改造适用性表的 234 行

按宿主、槽位、选项 ID 计数，含枪身、装填器与握把表面，省略出厂空选项。同一公共件供多枪使用就有多条适用关系，退役时仍只处理一份公共源。

|分组|目录拆分|合计|
|---|---|---:|
|PI-MODS 手枪候选|M1911 25，Pit Viper 2011 22，G18 20，沙鹰 21，Dan-Wesson 715 16，RSH-12 24|128|
|PI-MODS 公共项排除|热成像镜、SD-01 副盾分别对应六枪|12|
|PI-OTHER 搭配侧候选|尼泊尔弯刀 22，碳钢战斧 23，晶牙匕首 20，木质小圆盾 10，学徒长杖 17|92|
|PI-OTHER 本体对照|火把与元素炼金魔法书未发现独立改造表，各保留一条占手检查|2|

1. [上轮目录提取](../../Tools/AssetHygiene/SourceConsolidation/Round19/bindings19.py)包括公共候选。实际合并见 [GunsmithSystem.cpp](../../Source/FPSGAME/Weapons/GunsmithSystem.cpp#L182)、[握把表面](../../Source/FPSGAME/Weapons/PistolGripSurface.cpp)及[搭配武器公共库](../../Source/FPSGAME/Weapons/WarhammerGunsmith.cpp#L60)。[热成像镜](../../Source/FPSGAME/Weapons/ThermalScopeAssets.h)和 [SD-01](../../Source/FPSGAME/Weapons/SecondaryShield.h)不适用六枪。手持小圆盾走独立副手槽，不能按 SD-01 一并排除。
2. [RSH-12 前握把](../../Source/FPSGAME/Weapons/GunsmithSystem.cpp#L139)的支撑收益与重量、操控代价分开处理。第 689 行对指定单手状态限制收益。五种前握把分别核，尤其要比较双枪、主手其他武器配副枪、主枪配盾或书、主手空置。智能标记发射器、激光与枪身联动还要区分枪型、左右实例、弹种和互斥槽。
3. 明细是两张独立索引，未穷举全部配件笛卡尔积。执行时用“组合编号＋主副物品实例＋双方枪身、槽位及选项 ID＋动作＋端别”关联原始记录。每条适用关系都要说明适用手位、基线和排除条件。缺实证、仅抽样或有争议均需保留未覆盖项。不能凭目录存在直接勾选。
4. 重新排期时先用 [pistol_scope.py](../../Tools/AssetHygiene/CloseoutBoard/pistol_scope.py) 对照现行输入与旧回执。脚本针对本次六枪基线，遇到新项目须对变化另建差量，禁止覆盖本轮表。按[近期工作流](CloseoutWorkflow.md)登记和结项。
