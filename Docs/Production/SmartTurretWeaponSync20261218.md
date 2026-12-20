# 智能机枪塔与玩家枪械同步 · 2026-12-18

## 枪械开发入口

- [长枪开火声](../../Source/FPSGAME/Weapons/LongGunAudio.cpp) 负责普通、消音、末发、连发变体和空间衰减。[装填声](../../Source/FPSGAME/Weapons/LongGunReloadAudio.cpp) 读取各枪动作资源和装填接触时点。玩家装备、背包预载、第三人称和[机枪塔](../../Source/FPSGAME/WorldGeneration/VillageTurretAudio.cpp) 使用这些入口。新声音应加入对应武器的资源定义和共用入口。
- M4A1、HK416 和 QBZ191 走 MW19 声库。AKM 和 A762 共用普通开火录音，各自使用消音声组。物品目录的旧单条 `fire_sound` 仍供其他系统读取，已接入共用声库的长枪在[所有权预载](../../Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp)时跳过这条旧引用。
- [枪械目录](../../Content/ColdSteelData/gunsmith.json) 由 [UGunsmithSystem](../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) 在游戏实例初始化时加载。[挂载计算](../../Source/FPSGAME/WorldGeneration/VillageTurretWeaponStats.cpp) 取当前枪械、已安装配件、弹药、强化和附魔，再叠加工坊等级。目录文件修改后需重建游戏实例，C++ 修改需重新构建并加载模块。
- [武器计算](../../Source/FPSGAME/Weapons/WeaponStatEvaluation.cpp) 维护可装塔长枪清单和共用弹道计算。[物品同步](../../Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp) 仅刷新目录所属字段，保留实例、配件、弹种和加工记录。服务器装枪和村庄读档均执行刷新。[机枪塔面板](../../Source/FPSGAME/UI/SSmartTurretDrawer.cpp) 在挂载数据及工坊变化时重算。

## 联机与范围

[机枪塔本体](../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp) 在服务器扣弹并生成同一轮射击的伤害快照，霰弹按实际子弹数分摊。服务器选取变体和音调，复用开火多播，接收端按挂载标识过滤过期事件。装填声按已复制的结束时间和时长播放。机枪塔使用空间音效，移除武器时释放本地声音和异步加载句柄。

保留守备设施的索敌、无限备弹、工坊与命中反应规则。玩家个人属性、主动技能输入和个人临时层数不转移给塔。M4 半自动放电沿用枪械的零个人蓄能层数计算。QBZ191 保留塔上独立的热量与泄压组件。

空弹匣装塔时执行空仓装填。快速装填器沿用玩家的装填上限和声音。塔自动补入的子弹计入虚拟弹，射击优先扣除虚拟弹。存档、换枪、卸枪、交互拆除和[摧毁掉落](../../Source/FPSGAME/WorldGeneration/VillageTurretDrops.cpp)均取 `MountedSnapshot()`，避免免费备弹通过弹种切换退回弹药袋。

## 恢复范围

2026-12-18 本地源码版，联机两端需使用相同构建。正式音频复用 `/Game/Weapons`，逻辑目录 `Content/Weapons` 对应 `F:/FPSGAMEData/Content/Weapons`。没有新增或重制声音资产，没有新增独立备份。此次核对了 16 个枪械目录项及 68 个开火、115 个机械声音资源文件。未启动游戏或进行双端听音验收。

[FPSGAMEEditor 增量编译记录](../../Saved/BuildEditor/turret-audio-20261218-205615.log) 中 24 个动作完成。编辑器占用期间使用 `-NoLink`，本批未链接或替换模块。滚轮换枪处使用显式 `APawn*` 接收 `GetPawn()`，解决本轮构建中的类型推导错误。
