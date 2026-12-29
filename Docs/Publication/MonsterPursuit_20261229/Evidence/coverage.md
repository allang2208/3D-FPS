# 逐项索敌与受击入口

按当前 F6 构造表展开武器组和等级。蓝图根据包内的原生类引用归类，受击沿 C++ 继承和 Super 调用展开。只表示静态路径，不代表运行时 CDO、放置实例或实战结果。

| F6 ID | 名称 | 原生类 | 决策 | 受击实现 |
|---|---|---|---|---|
| FatZombie | 感染者 | AFatZombie | 共享行为树 | AFatZombie → ANurseZombie |
| Mutant3 | 突变体-3 | AMutant3 | 共享行为树 | AMutant3 → ANurseZombie |
| NurseZombie | 护士僵尸 | ANurseZombie | 共享行为树 | ANurseZombie |
| MinerZombie | 矿工（十字镐） | AMinerZombie | 共享行为树 | AMinerZombie → ANurseZombie |
| HammerMinerZombie | 矿工（短锤） | AHammerMinerZombie | 共享行为树 | AMinerZombie → ANurseZombie |
| LanternMinerZombie | 提灯矿工 | ALanternMinerZombie | 共享行为树 | AMinerZombie → ANurseZombie |
| DemolisherMinerZombie | 爆破专家 | ADemolisherMinerZombie | 共享行为树 | AMinerZombie → ANurseZombie |
| ForemanZombie | 僵尸工头 | AForemanZombie | 共享行为树 | AMinerZombie → ANurseZombie |
| CrystalCorruptedMiner | 晶体侵蚀的矿工（首领） | ACrystalCorruptedMiner | 共享行为树 | AMinerZombie → ANurseZombie |
| SupportBeamBrute | 矿井搬运工 | ASupportBeamBrute | 共享行为树 | ASupportBeamBrute → AMinerZombie → ANurseZombie |
| BlueCrystalOreSpider | 蓝晶矿石蜘蛛 | ABlueCrystalOreSpider | 共享行为树 | AMinerZombie → ANurseZombie |
| BlueCrystalResearcher | 蓝晶受控研究员 | ABlueCrystalResearcher | 共享行为树 | AMinerZombie → ANurseZombie |
| FreshlyCorruptedResearcher | 刚被侵蚀的研究员（精英） | AFreshlyCorruptedResearcher | 共享行为树 | AMinerZombie → ANurseZombie |
| BlueCrystalKnight | 侵蚀骑士·安娜 | ABlueCrystalKnight | 共享行为树 | ABlueCrystalKnight |
| ScorchedFireMage | 侵蚀魔法师·Павел（首领） | AScorchedFireMage | 共享行为树 | AScorchedFireMage → AUnknownHumanoid |
| BlueCrystalSeveredHand | 被侵蚀的左手 | ABlueCrystalSeveredHand | 独立飞行 | ABlueCrystalSeveredHand |
| MagicCrystalConstruct | 魔晶构造体 | AMagicCrystalConstructBoss | 共享行为树 | AMagicCrystalConstructBoss |
| MagicCrystalObelisk | 魔晶方尖碑（首领） | AMagicCrystalObelisk | 固定施法 | AMagicCrystalObelisk |
| SymbioticHeart | 共生心脏（隐藏首领） | ASymbioticHeartBoss | 共享行为树 | ASymbioticHeartBoss |
| AbyssalChoirMatriarch | 深渊鸣母（首领） | AAbyssalChoirMatriarch | 共享行为树 | AAbyssalChoirMatriarch |
| GantryWinchJuggernaut | 绞骸铁魔（首领） | AGantryWinchJuggernautBoss | 共享行为树 | AGantryWinchJuggernautBoss |
| MimicSprite | 拟态魔晶（首领） | AMimicSpriteBoss | 共享行为树 | AMimicSpriteBoss → AMantisM27Monster → ANurseZombie |
| ChestSerpent | 宝箱蛇（领主） | AChestSerpentElite | 共享行为树 | AChestSerpentElite → AMinerZombie → ANurseZombie |
| ShadowWidow | 碑影圣母（领主） | AShadowWidowLord | 共享行为树 | ANurseZombie |
| WitchRebuilt | 巫婆 | AWitchRebuiltMonster | 共享行为树 | AWitchMonster → ANurseZombie |
| LanternHusk | 提灯畸偶 | ALanternHuskMonster | 共享行为树 | ALanternHuskMonster |
| CandleHusk | 持烛魔偶 | ACandleHuskMonster | 共享行为树 | ALanternHuskMonster |
| BriarHood | 枯枝兜帽（园艺剪） | ABriarHoodMonster | 共享行为树 | ABriarHoodMonster |
| DrownedNun | 溺亡修女（领主） | ADrownedNunLord | 共享行为树 | ADrownedNunLord |
| SteleCantor | 千唇聆渊者（领主） | ASteleCantorLord | 共享行为树 | ASteleCantorLord |
| BelltailSerpent | 钟尾棘蟒（领主） | ABelltailSerpentLord | 共享行为树 | ABelltailSerpentLord |
| ChainWatcher | 提灯观者（首领） | AChainWatcherMonster | 共享行为树 | AChainWatcherMonster |
| EyelessWatcher | 无眼观者（首领） | AEyelessWatcherMonster | 共享行为树 | AChainWatcherMonster |
| RootseerLord | 魔眼菌丝树精（首领） | ARootseerLordMonster | 共享行为树 | ARootseerLordMonster |
| PriestessGuard | 秘陵祭卫（祭师守卫·领主） | APriestessGuardLord | 共享行为树 | APriestessGuardLord |
| AshenHornbearer | 烬角圣鹿（领主） | AAshenHornbearerLord | 共享行为树 | AAshenHornbearerLord |
| CrimsonAntlerMoth | 赤角飞蛾（精英） | ACrimsonAntlerMoth | 共享行为树 | ACrimsonAntlerMoth |
| Loadbearer | 负碑刑徒（领主） | ALoadbearerLord | 共享行为树 | ALoadbearerLord |
| DarkHighPriest | 黑暗大祭司（隐藏领主） | ADarkHighPriestBoss | 共享行为树 | ANurseZombie |
| FleshHand | 异变巨手 | AFleshHandMonster | 共享行为树 | AFleshHandMonster |
| FleshHandMinion | 小皮肤手 | AFleshHandMinion | 共享行为树 | AFleshHandMonster |
| HandBrain | 手脑 | AHandBrainMonster | 共享行为树 | AHandBrainMonster |
| PoisonMaggot | 毒蛆 | APoisonMaggotMonster | 共享行为树 | APoisonMaggotMonster |
| Wolf | 野狼 | AWolfMonster | 共享行为树 | AWolfMonster |
| ForestWolf | 森林狼（新版） | AForestWolfMonster | 共享行为树 | AForestWolfMonster → AWolfMonster |
| GrizzlyBear | 灰熊（精英） | AGrizzlyBearMonster | 共享行为树 | AGrizzlyBearMonster |
| WildlifeDeerDoe | 母鹿（野生） | AColdSteelAnimal | 野生动物状态机 | AColdSteelAnimal |
| WildlifeDeerStag | 公鹿（野生） | AColdSteelAnimal | 野生动物状态机 | AColdSteelAnimal |
| WildlifeBoar | 野猪（野生） | AColdSteelAnimal | 野生动物状态机 | AColdSteelAnimal |
| WildlifeFox | 狐狸（野生） | AColdSteelAnimal | 野生动物状态机 | AColdSteelAnimal |
| WildlifeCrow | 乌鸦（野生） | AColdSteelAnimal | 野生动物状态机 | AColdSteelAnimal |
| ZombieDog | 僵尸犬 | AWolfMonster | 共享行为树 | AWolfMonster |
| InfectedDog | 感染犬 | AInfectedDogMonster | 共享行为树 | AWolfMonster |
| FacelessSecurity | 安保员 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| FacelessReceptionist | 接待员 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| FacelessResearcher | 研究员 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| LivingStaffMale | 男性员工 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| LivingStaffFemaleA | 女性员工A M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| LivingStaffFemaleB | 女性员工B M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| EcologyGardener | 园艺师 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| CargoPorter | 搬运工 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| CargoTechnician | 技术员 M-01 | ANurseZombie | 共享行为树 | ANurseZombie |
| NightWardenRig | 守寝者 M-01（巨臂挥击） | ANightWardenMonster | 共享行为树 | ANightWardenMonster |
| BellowSacLobber | 鼓囊 M-09 | ABellowSacLobber | 共享行为树 | ABellowSacLobber → AWolfMonster |
| LurkerM08 | 伏窥者 M-10 | ALurkerM08Monster | 共享行为树 | AWolfMonster |
| MantisM27 | 螳螂 M-11 | AMantisM27Monster | 共享行为树 | AMantisM27Monster → ANurseZombie |
| HundredEyedSlag | 百目炉渣 M-12 | AHundredEyedSlagMonster | 共享行为树 | AHundredEyedSlagMonster |
| HangingBellM09 | 悬钟 M-13（天花板） | AHangingBellM09 | 共享行为树 | AHangingBellM09 |
| SpiralPillarM14 | 螺柱 M-14 | ASpiralPillarM14 | 共享行为树 | ASpiralPillarM14 |
| VortexCofferM25 | 涡电匣 M-30 | AVortexCofferM25 | 共享行为树 | AVortexCofferM25 |
| BlindSupplicantM07 | 盲祷者 M-31 | ABlindSupplicantMonster | 共享行为树 | ABlindSupplicantMonster → ANurseZombie |
| BoundCongregate | 缚群 M-32 | ABoundCongregate | 共享行为树 | ABoundCongregate |
| M10Mawcrawler | 沉匣 M-33 | AM10Mawcrawler | 共享行为树 | AM10Mawcrawler |
| RootCrownRig | 根冠 M-34 | ARootCrownRigPreview | 共享行为树 | ARootCrownRigPreview |
| IncineratorBossM66Rig | 焚骸 M-35（拢灰指扫） | AM66IncineratorMonster | 共享行为树 | AM66IncineratorMonster |
| HeQue | 合阙 M-36（重夹／碾扫／压鸣／恸鸣／跃砸） | AHeQueMonster | 共享行为树 | AHeQueMonster |
| UnknownMelee10 | 未知 Melee 10 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownMelee20 | 未知 Melee 20 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownMelee30 | 未知 Melee 30 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownGun10 | 未知 Gun 10 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownGun20 | 未知 Gun 20 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownGun30 | 未知 Gun 30 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownMagic10 | 未知 Magic 10 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownMagic20 | 未知 Magic 20 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownMagic30 | 未知 Magic 30 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownBow10 | 未知 Bow 10 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownBow20 | 未知 Bow 20 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |
| UnknownBow30 | 未知 Bow 30 | AUnknownHumanoid | 共享行为树 | AUnknownHumanoid |

## F6 以外的类及召唤物

- AMirrorPhantomBoss　共享行为树　AUnknownHumanoid
- AObeliskResearcher　共享行为树　AMinerZombie → ANurseZombie
- ARootseerSummonedEye　随主体悬浮　ARootseerSummonedEye
- AWitchMonster　共享行为树　AWitchMonster → ANurseZombie

## 控制器蓝图

- Content/Monsters/AI/BP_MonsterAIController.uasset　BT_Monster
- Content/Monsters/FleshHand/BP_FleshHandAIController.uasset　BT_Monster
- Content/Monsters/M10Mawcrawler/BP_M10AIController.uasset　BT_Monster
- Content/Monsters/VortexCofferM25/BP_M25AIController.uasset　BT_Monster
