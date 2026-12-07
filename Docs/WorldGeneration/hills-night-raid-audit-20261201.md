# 林道村庄夜间入侵审计与开发计划

正式地图 `/Game/GameMaps/L_ForestPathVillage` · 玩法更新于 2026-12-04，归档于 2026-12-07。12 月 4 日源码和逐文件恢复清单见[夜袭发布记录](../Publication/HillsNightRaid20261207/README.md)。

## 12 月 4 日 · 普通波逐项排查与轮换

此前普通波直接按已刷数量取模，固定生成护士、护士、胖子。此次从正式目录读回 **36 条相关记录**，包含 18 个显式普通品阶、6 个无独立品阶字段的固定条目和 12 个运行时未知人形预设。判定同时考虑角色来源、户外出生、可受伤死亡与实际攻击。入池 **29 条**，排除 **7 条**。[逐项决定及原因](../Publication/HillsNightRaid20261207/Evidence/ordinary-pool-audit.json) · [正式类默认对象读回](../Publication/HillsNightRaid20261207/Evidence/normal-defaults.json)

- **17 个固定敌人。** 护士僵尸、胖子僵尸、毒液僵尸、矿工僵尸、独立小皮肤手、僵尸犬、感染犬、安保员、接待员、研究员、男性员工、女性员工 A、女性员工 B、园艺师、搬运工、技术员、鼓囊。三款生活区员工的正式角色均属敌对遭遇。传送门出生的小皮肤手按独立怪记录生命、击杀及清场；巨手召唤的小手仍按原召唤规则管理。
- **12 个未知人形预设。** 近战、枪械、法师、弓手各有 10、20、30 级。运行时配置给出普通品阶。服务器先设置职业、等级、装备种子，再完成出生；同一装备目录版本下，读档恢复原有武器、体型、套装及生命。[职业配置](../../Source/FPSGAME/Monsters/UnknownHumanoidLoadout.cpp) · [夜袭存档](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp)
- **7 个排除项。** 野狼、母鹿、公鹿、野猪、狐狸、乌鸦由生态系统管理。野狼还受生态地图的出生限制。守寝者有移动和挥击，但正式模板标记为 `ModelPreview`，没有可供入侵系统记录的品阶和生命、死亡闭环，故不占用夜袭名额。

普通波以世界种子打乱角色类的顺序，出生条件满足时，18 个出场位轮完再循环。其中未知人形只占一个位置，其 12 个职业/等级预设在该位置独立轮换。成功出生才消耗波次数量；体型、空间或通路不符时换候选，玩家贴门或正在生成导航时等待。v5 夜档保存普通轮换位置；v1–v4 继续恢复已知怪物和既有击杀进度。[普通波调度](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp) · [怪物名册](../../Source/FPSGAME/WorldGeneration/HillsRaidRoster.cpp)

2026-12-04 23:40:31（北京时间），`FPSGAMEEditor Win64 Development` 已链接并落盘 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（67,442,688 字节）。最终构建返回成功，实际 DLL 中已读到普通池标识、轮换游标、装备种子和未知人形预设 ID。编译期间修正了矿点发现通知使用的无效枚举值，采用已有的信息提示 `Info`。未启动游戏或联机实测，恢复版本待备份。[实际链接日志](../../Saved/BuildEditor/avenger-shield-specs-final-20261204.log) · [最终构建回执](../../Saved/BuildEditor/NightRaidNormalPool-Link-20261204-233801.log) · [18 个编译单元回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestVillageNightRaid-NormalPool-20261204-225004/compile-verified.log)

## 12 月 4 日 · 夜袭领主池

精英池扩充后，领主调度仍直接指定盲祷者。本次逐个只读加载了此前目录中判为领主的 11 个正式角色类，全部读到 `Lord`、身体网格和 AI 控制器。领主池使用实际角色类的品阶建池，名单见下表。[角色类、体型和导航逐项读回](../Publication/HillsNightRaid20261207/Evidence/lord-defaults.json) · [名册与导航体型](../../Source/FPSGAME/WorldGeneration/HillsRaidRoster.cpp)

当夜击杀 3 只入侵精英后，可新生成一只领主。领主用世界种子打乱顺序，抽取位置跨夜、跨读档保留。玩家贴门或导航正在构建时继续等待；体型或路线确实不适合时改试下一个候选，成功出生才占用当夜名额。旧档若已刷过盲祷者，恢复同一晚时仍算已出场。领主的种类、生命和死亡记录沿用世界夜袭旁档。[权威调度](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp) · [v4 夜档与兼容读取](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp)

六种大型领主共用已有的 225 × 450 厘米导航规格，实际出生净空按各自胶囊判定。需要该体型时才在传送门和神像周围生成大型导航；墙外站位也考虑导航体型。各物种沿原生接触窗口或飞行物命中扣耐久。工头和异变巨手的技能召唤物在场时占用同场容量；召唤物不推进夜袭阶级，也不占用第二个领主名额。读档恢复的是正式波次和领主，临时技能召唤物不写入旁档。[动态导航](../../Source/FPSGAME/WorldGeneration/HillsNavigationSystem.cpp) · [工事接近](../../Source/FPSGAME/WorldGeneration/VillageDefenseCombat.cpp) · [客机门禁](../../Source/FPSGAME/WorldGeneration/HillsNightReplicationGate.cpp)

正式 `FPSGAMEEditor Win64 Development` 后台构建返回成功，目标已是最新。只读资产检查退出码为 0，未运行整夜刷怪、攻城或联机实战。源码与文档位于 D 盘，逐类读回存放在本功能 F 盘制作批次，恢复版本待备份。[最终构建回执](../../Saved/BuildEditor/NightRaidLordPool-20261204-220600.log)

## 12 月 4 日 · 露天夜袭精英池

此前夜袭名册只有护士、胖子、螳螂和盲祷者。达到精英门槛后，调度直接取螳螂的类；其他精英未进入抽取流程。图鉴从正式角色的 `EMonsterRank` 读取品阶，`HillsNightRaider` 标记表示这只实例属于本次入侵。[正式生成目录](../../Source/FPSGAME/Development/DevelopmentSpawnComponent.cpp) · [品阶读取](../../Source/FPSGAME/Monsters/MonsterCoreStats.cpp)

| 夜袭类别 | 物种与规则 |
| --- | --- |
| 普通 | 上方列出的 17 个固定敌人和 12 个未知人形预设，共 18 个出场位轮换。 |
| 露天精英 | 突变体-3、提灯矿工僵尸、毒蛆、伏窥者 M-10、螳螂 M-11、百目炉渣 M-12、螺柱 M-14。夜袭直接使用正式生成目录的角色类；预载完成后根据角色默认对象的实际精英品阶建立候选。 |
| 专属栖息地 | 第八种精英悬钟 M-13 需要实体顶面、下方净空及悬挂初始化，保留在具有相应环境的遭遇中。 |
| 夜袭领主 | 僵尸工头、巫婆、异变巨手、手脑、涡电匣 M-30、盲祷者 M-31、缚群 M-32、沉匣 M-33、根冠 M-34、焚骸 M-35、合阙 M-36。每晚最多新生成一只。 |

每夜用世界种子和夜次打乱精英顺序。出生条件满足时轮流出场，每轮可见全部七种。体型或路线不合适时保留这次精英资格，轮到下一个物种再试；玩家贴门和导航构建期间保持等待。读档续接抽取位置、上次出场精英及每只幸存者的真实种类和生命值。v1/v2 旧档保留原有进度和存活螳螂。正式怪物包沿用 F 盘 Content，源码和本文位于 D 盘，恢复版本待备份。[夜袭名册](../../Source/FPSGAME/WorldGeneration/HillsRaidRoster.cpp) · [入场预载](../../Source/FPSGAME/WorldGeneration/HillsNightAssets.cpp) · [抽取与出生](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp) · [读档](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp)

后台只读加载正式目录的 43 个固定条目及其类默认对象，实际读到 8 项 Elite、11 项 Lord、18 项 Normal，另外 6 项没有独立的 Rank 属性。8 项 Elite 与上表七种地面怪加悬钟逐一吻合。另有按职业和等级生成的 12 条未知人形预设，其运行时代码赋予普通品阶。正式 `FPSGAMEEditor Win64 Development` 已后台构建成功，只读检查退出码为 0；未运行夜袭刷怪或联机实战。[43 项逐类读回](../Publication/HillsNightRaid20261207/Evidence/catalog-ranks.json) · [未知人形属性](../../Source/FPSGAME/Monsters/UnknownHumanoidLoadout.cpp) · [构建记录](../../Saved/BuildEditor/NightRaidElitePool-20261204-215500.log)

## 当前规则 · 36 只同场的调度与攻城

- **普通波和增援分开重试。** 领主与精英各自保留出场资格和重试时间。增援受阻时让普通波继续尝试，普通出怪成功不会清除增援的失败记录。特殊怪可尝试门口两侧，连续受阻后再检查城门外的备用落点。每次调度只处理一个种类，不叠加两套出生寻路；备用位置仍要避开玩家、通过体型净空检查并有通向神像或工事的完整路径。[出怪调度](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp)
- **攻城寻路分帧。** 已在场入侵怪的攻城选路队列每个服务端世界每帧至多做 2 次同步路径测试，未完成的搜索排回队尾。同一导航体型、同一神像、相近位置可共享候选墙段；每只怪按自己的位置确认通路、接近点和攻击。开门、破墙、重建或卸载会更新候选。出门前的路径准入和普通追击移动独立执行。[攻城队列](../../Source/FPSGAME/WorldGeneration/VillageSiegeRoutes.cpp) · [进攻目标](../../Source/FPSGAME/Monsters/MonsterNightRaid.cpp)
- **索敌与感知。** 未锁定玩家的入侵怪每隔至少 0.25 秒才做一次兜底视野搜索，同次决策复用已确认的视线。视听及受击事件保持原有触发时机。[怪物控制器](../../Source/FPSGAME/Monsters/MonsterAIController.cpp) · [感知回调](../../Source/FPSGAME/Monsters/MonsterAwareness.cpp)
- **群杀保存。** 普通怪和精英当帧的生成、击杀及待出数量合并到该世界帧末保存。领主出场、领主死亡、神像失守和退出世界仍立即写档；一次即时保存会一并写入此前排队的变更。[夜袭存档](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp)
- **黎明清残。** 剩余 1–3 只时，时间线提示其中一只已落地活怪的大致区域，帮助玩家找到最后的残敌，恢复村门和车队。等待从存档恢复的怪不发布位置。[战况时间线](../../Source/FPSGAME/UI/ColdSteelHUDTimeline.cpp)

2026-12-01 23:29 的共享 `FPSGAMEEditor Win64 Development` 后台构建成功链接正式模块。此次没有启动游戏、测试联机或采集 36 怪同场帧耗，实际性能收益待实机测量。源码与文档待备份。[正式链接记录](../../Saved/BuildEditor/shield-audio-mp-perf-20261201.log)

## 按击杀刷新精英与领主

- 19:00 至次日 06:00 持续刷怪，每晚累计不限量。普通怪、精英和领主合计最多同时存活 **36 只**；达到上限就等有空位再刷。普通波每波 3 只、波间隔 30 秒，按当前世界的普通怪池轮换。
- 默认每击杀 **8 只普通入侵怪**，获得 **1 次露天精英出场机会**；当夜累计击杀 **3 只入侵精英**后，解锁当夜唯一一次领主出场机会，按跨夜顺序从 11 种领主中选取。门址可用且有空位时，领主优先于待出的精英，两者都可以在普通波之间出场。成功出怪才消耗该次机会。
- 同一夜最多新生成一只领主。击杀领主后，普通波和每 8 次普通击杀刷精英的循环持续到黎明。只有服务器登记的入侵怪真实死亡才计数；当晚击杀此前遗留的普通怪或精英也计入当晚进度。白天清残敌不积攒下一夜的进度。
- 跨午夜保留同一夜次。中途重进可恢复击杀数、待出的精英、领主出场和死亡记录，以及活怪原种类与生命。旧版夜档缺失的历史击杀从零开始，之后实际击杀照常计数；原有领主从存档恢复不会再消耗或额外生成一只新领主。
- 配置节为 `[TemperateHills.NightRaid]`，`NormalsPerElite` 与 `ElitesPerLord` 分别控制两级门槛，`MaxAlive` 仅控制同时存活数量。玩法源码、配置和此文档位于 D 盘；精英和领主复用 F 盘现有正式怪物包，恢复版本待备份。[夜袭配置](../../Config/DefaultGame.ini#L1093) · [调度与击杀](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp) · [怪物名册](../../Source/FPSGAME/WorldGeneration/HillsRaidRoster.cpp) · [夜档](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSave.h) · [时间线](../../Source/FPSGAME/UI/ColdSteelHUDTimeline.cpp)

同场上限从 12 调至 36 后，`FPSGAMEEditor Win64 Development` 已完成后台构建并链接正式模块，包含夜袭调度、存档、HUD 和联机兼容清单。未运行游戏或联机测试。[本次构建日志](../../Saved/BuildEditor/NightRaidAlive36-20261201-215338.log) · [联机兼容清单](../../Source/FPSGAME/FPSGAME.Build.cs)

以下为引入击杀晋阶前的修复与审计记录。

## 12 月 1 日四项修复

下文“现行玩法”和“审计发现”记录修复前的调查。此轮保持 19:00–06:00、每夜 36 只、同时 12 只及原有七成补运规则。

- **活怪恢复。** 每次尝试一只，失败后排到队尾。优先从原位置及周围恢复，持续失败则尝试城门外适合该怪体型的导航地面。单只累计失败 30 轮后保留种类、生命与位置，延至下一夜再尝试；延期期间不占白天残敌数。重开可续接队列，出怪额度与正常死亡奖励仍按原规则计算。[队列与存档](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp) · [恢复字段](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSave.h)
- **七成补运。** 停供日与满级车队的补运资格一并写入世界主档；次日 12:00 前解除警戒后，按据点、日期和个人收货回执结算。女巫小屋的研究物资跟随木车。旧档缺少新字段时不会把历史已结算日猜成欠货。[世界补运记录](../../Source/FPSGAME/WorldGeneration/VillageOutpostPersistence.cpp) · [存档字段](../../Source/FPSGAME/WorldGeneration/TemperateHillsWorld.h)
- **资源与联机入场。** 正式林图的快速与完整入场均读取夜袭资源状态。本机资源连续失败三次可在加载界面重试或返回。晚加入的客机需要完成本机预载并得到服务端确认，服务端在该连接能够接收夜袭怪后才生成其玩家角色。[林图放行](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp) · [出生门槛](../../Source/FPSGAME/WorldGeneration/TemperateHillsStreamingPreparation.cpp) · [每连接确认](../../Source/FPSGAME/WorldGeneration/HillsNightReplicationGate.cpp)
- **村门与时间线。** 首次装配或修复店门遇到未知战况时等待，服务端完成夜档和时钟处理后首次下发开关。时间线从常驻复制神像读取当夜进度、余敌和赐福状态，可区分等门、预热、出怪、末波和黎明清剿；天气筛选只计天气。魔法商店二层阳台仍沿用原有独立开关。[权威战况](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp) · [受管门](../../Source/FPSGAME/WorldGeneration/VillageHouseDoors.cpp) · [时间线](../../Source/FPSGAME/UI/ColdSteelHUDTimeline.cpp)

**交付状态。** 四项修复已落在 D 盘正式工程，`FPSGAMEEditor Win64 Development` 后台增量构建成功并链接 `UnrealEditor-FPSGAME.dll`。本轮没有运行游戏或联机测试，也没有改写现有玩家存档。源码与文档待备份。[构建日志](../../Saved/BuildEditor/NightRaidFourFixes-20261201-210351.log)

## 修复前审计结论

夜袭已在正式林图运行。12 月 1 日同一世界、第 28 夜的三份既有记录显示，累计出怪从 1 只增至 3 只，跨午夜后读到了当夜上限 36 只；最后一次读档成功还原 1 只存活怪。审计时优先排定读档阻塞、车队补运、资源失败与战况提示四项。新增怪种可以沿用现有怪物 AI 和城防体系。

## 12 月 1 日修复前的玩法

- **触发与范围。** 正式入口和 Cook 配置均指向林道村庄。代码另保留旧丘陵 `L_TemperateHills_Initial` 分支，本次 F 盘正式 `Content/GameMaps` 没有该地图包。服务端约每秒读取权威天气时钟，达到 19:00 进入夜袭，次日 06:00 截止，无概率抽签。午夜沿用前一夜夜次；直接跳到另一夜时重置新夜预算与神像，跳过的夜晚不会补刷。在地牢、主场景和独立样板中没有这套调度。[地图分支](../../Source/FPSGAME/WorldGeneration/ForestVillageMap.h) · [正式入口](../../Source/FPSGAME/SceneTestPortal.cpp#L107) · [时间与预算配置](../../Config/DefaultGame.ini#L1093) · [跨夜调度](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L282)
- **出门与波次。** 每夜一个门址。服务端在东西城门外优先筛选 22–38 米范围内的林道路点，也尝试空地，排除积水、陡坡、障碍及距玩家 35 米以内的位置。落地后紫门用 8 秒展开，开门 12 秒开始出怪。缺省每波 3 只、波起点间隔 30 秒，成功后至少隔 2 秒再出下一只；顺序固定为护士、护士、胖子。全夜最多 36 只，成功刷满对应 24 护士、12 胖子，同时最多 12 只活怪，含前夜幸存者。[林道选址](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L148) · [波次循环](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L350) · [门表现](../../Source/FPSGAME/WorldGeneration/HillsNightPortal.cpp)
- **生成失败与寻路。** 怪物须有足够的胶囊空间，以及到神像外围或可攻工事的一条完整导航路线。距有效出口 6 米内有玩家时暂停。失败通常隔 3 秒重试，不扣额度；地面连续 6 次不合适就重选门址，导航构建最多享受开门后 90 秒宽限，一般生成失败连续 10 次后换址并续刷原波。达夜间额度后停止生成，现存紫门通常留到黎明。玩家持续守住有效出口可压住出怪，但村庄仍然警戒。[生成条件](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L223) · [等待与换址](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L362)
- **攻防双方。** 护士与胖子沿既有感知追玩家；没有有效玩家目标时推进神像，神像路线不通时选可接近的工事。起手和接触按实际表面、距离及遮挡判定。玩家修建的城防器械可自动索敌或由玩家操作，铁匠与木匠沿各自驻点警戒，精灵法师在有敌人且工事破口或敌人进入村内警戒区时防守。这些守方可以响应其他敌人，夜袭残敌计数只统计夜袭子系统登记的怪。[怪物目标切换](../../Source/FPSGAME/Monsters/MonsterAIController.cpp#L323) · [攻城目标](../../Source/FPSGAME/Monsters/MonsterNightRaid.cpp#L17) · [工事选路](../../Source/FPSGAME/WorldGeneration/VillageDefenseCombat.cpp) · [器械](../../Source/FPSGAME/WorldGeneration/VillageSiegeEngine.cpp#L675) · [工匠](../../Source/FPSGAME/NPC/ArtisanDefenseComponent.cpp) · [精灵法师](../../Source/FPSGAME/NPC/VillageElfMageDefense.cpp#L430)
- **神像、黎明与结果。** 神像有 1800 耐久，夜间接受存活夜袭怪的有效伤害。归零后既有赐福暂停、不能新领，怪物仍可追玩家或在神像周围搜索。06:00 关门停刷、清待刷波次并恢复神像与已有赐福；工事损伤有独立持久化，活怪继续留场。村庄解除警戒的条件是白天且活怪清零。现有收益包括击杀经验、保住赐福和补给；本次在夜袭调度与存档中未发现独立守夜胜负回执或通关奖励。[神像扣血与恢复](../../Source/FPSGAME/WorldGeneration/ChapelShrine.cpp#L88) · [赐福与领取](../../Source/FPSGAME/Dungeons/DungeonShrine.cpp#L97) · [工事耐久](../../Source/FPSGAME/WorldGeneration/VillageDefenseSection.cpp#L486) · [击杀](../../Source/FPSGAME/Monsters/NurseZombie.cpp#L447) · [解除条件](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L88)
- **村门、补给、信息。** 受管店门在警戒时自动关、解除时自动开；法师二层阳台门有独立规则。运木、运石和研究员的出发、避险、返营与供给读取同一警戒条件，但运输阶段有各自规则。被判作停供的日期，满级车队可在次日中午 12:00 前解除警戒后补运 70%，女巫小屋跟随运木车结算。地图分别显示两条补给线的受阻情况和残敌数。城门通车、商店门动作、神像恢复各有自己的触发点。[受管门](../../Source/FPSGAME/WorldGeneration/VillageHouseDoors.cpp#L288) · [木车](../../Source/FPSGAME/WorldGeneration/LumberMillOperationsSubsystem.cpp#L856) · [石车](../../Source/FPSGAME/WorldGeneration/QuarryOperationsSubsystem.cpp#L966) · [研究员](../../Source/FPSGAME/WorldGeneration/WitchHutOutpostSubsystem.cpp#L1100) · [地图](../../Source/FPSGAME/UI/ColdSteelWorldMapData.cpp#L934)
- **保存与复制。** 世界主档保存村庄与据点进度，夜袭另存 `HillsNight_<WorldId>.sav`。夜袭档校验版本、世界 ID 与种子，保存天气、夜次、已刷量、剩余波次、随机流、相对延迟、门址、神像和活怪种类/生命/位置。正常退出、出怪、死亡及神像倒下均有检查点，平时约 5 秒保存一次。联机由服务器出怪、扣血和写档，门复制开闭时间，神像复制耐久；每个远端连接确认资源就绪后才会收到夜袭怪。晚加入、主机重开、换一个世界是三条不同路径。[保存格式](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSave.h) · [保存与续局](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp#L17) · [连接就绪](../../Source/FPSGAME/WorldGeneration/HillsNightReplicationGate.cpp#L18)

## 已有证据

**节奏推算。** 按默认一日 36 分钟，19:00 到次日 06:00 共 16 分 30 秒现实时间。若 19:00 立即开门、持续清怪且没有生成等待，12 波的最后一只最早约在开门后 5 分 46 秒出现（12 秒预热＋11 个 30 秒波间隔＋末波两次 2 秒间隔）。这样仍可能有约 10 分 44 秒只剩夜间警戒。是否让熟练玩家提前守胜，对体验的影响可能大于再增加一种敌人。这里给的是默认值推算，实际会受玩家、导航、存活上限和服务器调度影响。[日长](../../Source/FPSGAME/FPSWeatherManager.h#L101) · [波次时序](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L350)

12 月 1 日三次记录均为同一世界的正式林图、编辑器内单机网络模式、同一夜次的独立续局。游戏内约 19:28 读取到已刷 1、待刷 2、存活 1；约 19:58 读取到已刷 3、待刷 0、存活 2；次日约 00:52 读取到已刷 36、待刷 0、存活 1，三次神像均为 1800。最后一段出现活怪恢复完成及胖子死亡。20:22 退出时保存的夜袭档可读到游戏内第 29 日约 05:20、夜次 28、累计 36。这个样本截至黎明之前，不能用来判定 06:00 清场结果、战中补运或完整联机表现。当时引用的两份备份日志已不在原目录，20:15 的活动日志已轮转。此处保留 12 月 1 日审计时摘录的数值。

11 月 18 日旧丘陵记录覆盖真实 UDP、60 ms 延迟、2% 丢包及已有一波 2 护士、1 胖子时的新客机加入。现林图有独立导航抽样及其他联机记录，覆盖范围里没有当前版本整夜、补运及晚加入联合场景。本次还按当前预载清单逐一核对了 21 个显式依赖包，F 盘 21/21 在位，包括门框、光幕、光柱、两类怪物、控制器及受击动作；文件在位不能证明 Cook 产物或客户端加载成功。[旧图联机记录](hills-lifecycle-network-20261118.md#L24) · [现林图导航与联机范围](forest-village-network-performance.md) · [预载清单](../../Source/FPSGAME/WorldGeneration/HillsNightAssets.cpp#L19)

## 审计发现

1. **高优先 · 一只坏落点可卡住整组恢复。** 恢复按顺序处理。当前怪在原位置及周围共 25 个点均失败后直接返回，下一秒仍从同一条开始。后面的怪无法恢复，也不能开新波；待恢复条目还算入村庄残敌数，白天店门和车队可一直处于警戒。旧林图门址虽有迁址判断，已保存的活怪没有对应的迁址或跳过重试机制。本次正常样本未出现卡死。[恢复循环](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp#L87) · [待恢复计数](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L92) · [新波前置条件](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L328)
2. **高优先 · 满级车队的七成补运资格会在重开时丢失。** 判停供时先把结算日写进主世界档，待补运日 `PendingRescueDay` 只在运木、运石两个运行中的子系统保存，清理时归零为无待办（`-1`）。同一世界重开后，原日期已算处理过，不能重建待办；即使次日上午按时清怪，也可能拿不到木材、石料及随木车补发的研究物资。仓库容量不足后的个人暂存发生在发货之后，不能补救本问题。[木车标记与核销](../../Source/FPSGAME/WorldGeneration/LumberMillOperationsSubsystem.cpp#L891) · [木车清理](../../Source/FPSGAME/WorldGeneration/LumberMillOperationsSubsystem.cpp#L453) · [石车对应逻辑](../../Source/FPSGAME/WorldGeneration/QuarryOperationsSubsystem.cpp#L1004) · [世界结算日](../../Source/FPSGAME/WorldGeneration/TemperateVillagePlans.cpp#L592)
3. **高优先 · 正式林图可以在夜袭资源失败后放行玩家。** 预载清单解析失败 3 次后本 World 停止尝试。原丘陵准备流程会把失败反馈给玩家；正式林图走独立入场函数，检查角色、地面和交互，未消费该夜袭失败状态。主机失败时可触发夜间警戒却出不了怪；若只有一名客机失败，该连接一直无法确认就绪，服务器仍可对其他人运行夜袭。此项是失败分支的源码证据，12 月 1 日样本记录的是加载成功。[重试终点](../../Source/FPSGAME/WorldGeneration/HillsNightAssets.cpp#L81) · [地图分流](../../Source/FPSGAME/WorldGeneration/TemperateHillsWorld.cpp#L475) · [林图放行](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp#L245) · [原丘陵提示](../../Source/FPSGAME/WorldGeneration/TemperateHillsStreamingPreparation.cpp#L620) · [连接过滤](../../Source/FPSGAME/WorldGeneration/HillsNightReplicationGate.cpp#L49)
4. **已观察 · 夜档初次装门短暂用了白天状态。** 建筑装配时立即查询夜袭，届时初值为无威胁。20:14:58.958 记录按无入侵更新 10 扇门，20:15:06.295 又按入侵更新 10 扇，相隔约 7.3 秒。已证实的是两次权威写入，玩家是否在加载遮罩消失后看到开门，还需另证。应在夜袭摘要可读后再首次应用门状态，同时保留后生成门和修复门的同步。[装门时读取](../../Source/FPSGAME/WorldGeneration/VillageHouseDoors.cpp#L300) · [恢复后分发](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L401)。两次写入的时间取自当日审计摘录，活动日志现已轮转。
5. **信息与规则 · 全村警戒已有，玩家看不到完整战况。** 开门前、出怪中、额度刷满且已杀光三个夜间阶段都会封锁，白天有残敌也封锁。事件时间线的入侵栏初始化为“暂无入侵情报”，未找到按夜袭状态更新文字的写入；地图能显示的是两支车队的局部信息。玩家不易判断该守门、找残敌，还是只需等天亮。当前夜袭存档也不单列“本夜神像是否曾失守”，跨黎明后恢复满耐久会丢失这一战报依据。[警戒条件](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L102) · [时间线](../../Source/FPSGAME/UI/ColdSteelEventTimeline.cpp#L112) · [现有地图文案](../../Source/FPSGAME/UI/SColdSteelWorldMap.cpp#L1706) · [夜袭存档](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSave.h)
6. **维护与负载 · 后续扩波前需处理的边界。** 当前暂停开关在 Tick 开头返回，天气的跨会话读写又在夜袭旁档内；若用 `Enabled=False` 做停袭活动，须先解开对世界时间保存的依赖。怪物缺控制器时实际折叠为 `spawn_rejected`，现有 `missing_monster_controller` 分支不能从该入口返回。每次刷怪及击杀都同步写档，选点最多探 3 个出口、每处最多试 4 个神像目标，失败再尝试可达工事；尚无本轮帧耗数据。旧持续性与后加入脚本仍写死已下线的旧地图。[总开关与生成结果](../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp#L275) · [控制器判定与同步落盘](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp#L79) · [工事候选](../../Source/FPSGAME/WorldGeneration/VillageDefenseCombat.cpp#L40) · [旧续局脚本](../../Tools/WorldGeneration/HillsContinuity/Run.ps1#L11) · [旧后加入脚本](../../Tools/WorldGeneration/HillsNetLoad/Run.ps1#L10)

## 12 月 1 日拟定的开发顺序

1. **第一批，保住夜档和补运。** 夜袭恢复逐条排队，某条失败时先恢复其他条目；同一条持续失败则转到已准备好的村外导航落点，按原种类、生命和已耗额度恢复。恢复门址也重新核对现地支撑与占位。给两据点的世界档增加待补运日和核销状态，沿用个人交付回执去重，木车与研究物资共用同一次调度。旧档保留已知夜袭预算；旧世界只有“已结算日”时，不据此猜测哪一天欠货。交付标准是单个阻塞点不能卡后队，符合条件的同一车补运跨重开仍只结算一次。
2. **第二批，统一入场与战况。** 服务端发布带世界 ID、夜次、阶段、已刷量、活怪数和神像状态的轻量快照，区分“恢复中”和“已安全”。店门、事件时间线、地图和车队各自读取所需字段，保留现有运输时刻与独立阳台门。正式林图处理主机与单个客机各自的资源失败，给出重试或返回入口；健康连接照常推进。交付标准是夜档初次装门只应用正确状态，晚加入者可直接看到开门预热、入侵、黎明清剿或解除。
3. **第三批，给策划可调的波次与战报。** 先将现行 2 护士＋1 胖子、12 同存、36 总量原样登记为默认配方。下一步才增加按夜次或人数选取的编组、波间歇和提示；新怪逐种指定导航代理、出生净空、对工事的有效攻击和可恢复身份。若需要整夜战报，先保存“神像曾失守”“本夜来源”“正常击杀与其他销毁”，再决定是否给奖。扩种前应一并处理存档仅识别 `fat`、其他值按护士恢复，以及神像/门导航调用者只预热前两个代理的问题。[怪种与恢复](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp#L100) · [导航代理](../../Source/FPSGAME/WorldGeneration/HillsNavigationSystem.cpp#L53)
4. **验证安排。** 第一批开发时先把旧夹具的地图、世界主档名和场景前置条件改为正式林图；使用隔离用户目录和世界档。后续安排四组场景：19:00、午夜、06:00 与直接跳时；出口被玩家占用、胖子无路、神像归零及黎明残敌；坏落点、次日上午清怪、退出重开及 12:00 补运边界；监听服已有怪时晚加入、断线重连及单客机资源失败。对照夜次/已刷量/残敌、门状态、神像与个人收货回执；需要扩量时再测 12 活怪攻城的寻路和存盘耗时。这些是后续验证条件，本次没有执行。

**需要拍板的玩法选择。** 建议前两批沿用“整夜警戒、黎明残敌清零后解封”，先把原因显示给玩家。若希望允许提前守胜，可在末波发完且所有夜袭怪死亡时开放商门，并单独决定运输是否仍等次晨。整夜奖励、随人数加量和新怪种均放到第三批，不影响前两批修复。

**维护项随对应批次处理。** 第一批让不兼容或不可读的夜袭档显示“本次进度无法保存”，沿用原档禁止覆写的保护。第二批在失败回执中区分控制器缺失、生成被拒、导航未就绪；若将来开放暂停夜袭选项，先把世界天气的保存与活动开关解耦。第三批扩量前按相同波次记录同步寻路与保存的耗时，再决定是否合并检查点。

## 文件安置与恢复

- **D 盘**保存代码、配置、本报告和正式功能索引。夜袭旧制作源沿用 `SourceAssets/HillsNightRaid20261115/`；实际游戏存档在 `Saved/SaveGames/`。本次仅只读提取存档与日志证据。[制作源](../../SourceAssets/HillsNightRaid20261115/) · [夜袭专用技能参考](../../skills/ue5-save-load-replication/references/hills-night-readiness-and-progress.md)
- **F 盘**为活动 Content。已确认工程 `Content` 联接到 `F:/FPSGAMEData/Content/`，地图、夜袭专属包和复用怪物分别在 `GameMaps/`、`WorldGeneration/HillsNightRaid/` 与 `Monsters/`，运行时用 `/Game/…`。后续若制作大型原件或独立宿主，分别按规则进入 F 盘制作源和所属功能批次。现林图的制作脚本已指向正式地图；旧作者脚本保留作历史恢复用途。[林图导航制作入口](../../Tools/WorldGeneration/ForestVillage/author_map.py) · [存储规则](../../WORKFLOW.md#41-存储分配与文件操作边界)
- **恢复版本。** 12 月 1 日初审只读分析已有证据。随后落盘的四项修复、波次和怪池构建见本文上半部分。12 月 7 日归档的版本、逐类清单和文件恢复位置见[夜袭发布记录](../Publication/HillsNightRaid20261207/README.md)。[林图夜袭历史批次](hills-night-raid-20261115.md#forest-village-night-raid)
