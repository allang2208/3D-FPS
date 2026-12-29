# 近战与位移逐项记录

来源为生成目录、蓝图引用、原生继承及技能实现。距离为厘米。身体前缘是站立包络在正前方的投影，不是伤害距离。蓝图默认值不能代替动画和关卡运行情况。野生动物按物种配置动态调整，狐狸和乌鸦保留轻型例外。

| 入口 | 名称 | 实现 | 前缘 | 路径或例外 | 源码 |
|---|---|---|---|---|---|
| FatZombie | 感染者 | AFatZombie | 66.0 | 感染者继承基础跟步，使用自身接触时间 | NurseZombie（本机记录） WindupStep |
| Mutant3 | 突变体-3 | AMutant3 | 56.0 | 爪击连段与预测扑落 | Mutant3Feral（本机记录） GuardTravel |
| NurseZombie | 护士僵尸 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| MinerZombie | 矿工（十字镐） | AMinerZombie | 56.0 | 普通镐击短步，按原武器距离接触 | MinerZombie（本机记录） WindupStep |
| HammerMinerZombie | 矿工（短锤） | AHammerMinerZombie | 56.0 | 轻重锤原位移，排除第二次跟步 | HammerMinerZombie（本机记录） ClampMeleeLungeDelta |
| LanternMinerZombie | 提灯矿工 | ALanternMinerZombie | 56.0 | 镐击继承矿工，保留抛灯 | LanternMinerZombie（本机记录） Super::ProcessAttackContact |
| DemolisherMinerZombie | 爆破专家 | ADemolisherMinerZombie | 56.0 | 镐击继承矿工，保留炸弹 | DemolisherMinerZombie（本机记录） Super::ProcessAttackContact |
| ForemanZombie | 僵尸工头 | AForemanZombie | 64.0 | 独立鞭击与法术时钟 | ForemanZombie（本机记录） ProcessAttackContact |
| CrystalCorruptedMiner | 晶体侵蚀的矿工（首领） | ACrystalCorruptedMiner | 56.0 | 基础矿工，加速狂乱转向推进单独制动 | CrystalCorruptedMiner（本机记录） GuardTravel |
| SupportBeamBrute | 矿井搬运工 | ASupportBeamBrute | 66.0 | 扛梁及空手分段，冲锋判定玩家表面 | SupportBeamBrute（本机记录） GuardTravel |
| BlueCrystalOreSpider | 蓝晶矿石蜘蛛 | ABlueCrystalOreSpider | 96.0 | 原扑砸和躯体制动 | BlueCrystalOreSpider（本机记录） ClampMeleeLungeDelta |
| BlueCrystalResearcher | 蓝晶受控研究员 | ABlueCrystalResearcher | 64.0 | 独立施法和近身接触时钟 | BlueCrystalResearcher（本机记录） ProcessAttackContact |
| FreshlyCorruptedResearcher | 刚被侵蚀的研究员（精英） | AFreshlyCorruptedResearcher | 58.0 | 独立施法和近身接触时钟 | BlueCrystalResearcher（本机记录） ProcessAttackContact |
| BlueCrystalKnight | 侵蚀骑士·安娜 | ABlueCrystalKnight | 75.0 | 剑盾突进和旋转追赶 | BlueCrystalKnight（本机记录） GuardTravel |
| ScorchedFireMage | 侵蚀魔法师·Павел（首领） | AScorchedFireMage | 64.0 | 火法近身拳和施法分开 | ScorchedFireMage（本机记录） ClampMeleeLungeDelta |
| BlueCrystalSeveredHand | 被侵蚀的左手 | ABlueCrystalSeveredHand | 28.0 | 独立悬浮、滑墙和飞拳，保留友军分支 | BlueCrystalSeveredHand（本机记录） LimitAttackStep |
| MagicCrystalConstruct | 魔晶构造体 | AMagicCrystalConstructBoss | 83.0 | 阶段锁位、近身砸击与范围技 | MagicCrystalConstructBoss（本机记录） ExecuteCrystalSlamImpact |
| MagicCrystalObelisk | 魔晶方尖碑（首领） | AMagicCrystalObelisk | 118.0 | 固定召唤及施法，无追击位移 | MagicCrystalObelisk（本机记录） CanAttackTarget |
| SymbioticHeart | 共生心脏（隐藏首领） | ASymbioticHeartBoss | 80.0 | 踢击和独立抓取推进 | SymbioticHeartGrabComponent（本机记录） ClampMeleeLungeDelta |
| AbyssalChoirMatriarch | 深渊鸣母（首领） | AAbyssalChoirMatriarch | 229.0 | 独立攻击选择与停距 | AbyssalChoirMatriarch（本机记录） CombatStoppingRange |
| GantryWinchJuggernaut | 绞骸铁魔（首领） | AGantryWinchJuggernautBoss | 84.0 | 钩扫和砸击，保留独立停距 | GantryWinchJuggernautBoss（本机记录） CombatStoppingRange |
| MimicSprite | 拟态魔晶（首领） | AMimicSpriteBoss | 56.0 | 剑击与捕获区，抓住后单独锁位 | MimicSpritePounce（本机记录） GuardTravel |
| ChestSerpent | 宝箱蛇（领主） | AChestSerpentElite | 98.0 | 扑咬和尾扫 | ChestSerpentElite（本机记录） ClampMeleeLungeDelta |
| ShadowWidow | 碑影圣母（领主） | AShadowWidowLord | 67.0 | 独立法术接触时钟 | ShadowWidowLord（本机记录） ShadowSundial.inl |
| WitchRebuilt | 巫婆 | AWitchRebuiltMonster | 56.0 | 瓶投与施法，禁用徒手接触窗 | WitchMonster（本机记录） ReleaseSpell |
| LanternHusk | 提灯畸偶 | ALanternHuskMonster | 52.0 | 原近身弧线与法术 | LanternHuskMonster（本机记录） EvaluateMeleeArc |
| CandleHusk | 持烛魔偶 | ACandleHuskMonster | 52.0 | 长柄转向前刺 | CandleHuskMonster（本机记录） GuardTravel |
| BriarHood | 枯枝兜帽（园艺剪） | ABriarHoodMonster | 52.0 | 冲刺和侧闪后队友保护 | BriarHoodAttacks（本机记录） ClampMonsterStepToPlayers |
| DrownedNun | 溺亡修女（领主） | ADrownedNunLord | 60.0 | 突刺和月牙轨迹按起手原点锁定 | DrownedNunAttacks（本机记录） DriveReach |
| SteleCantor | 千唇聆渊者（领主） | ASteleCantorLord | 76.0 | 近身踏步与飞扑，不改抓住后压制 | SteleCantorAttacks（本机记录） GuardTravel |
| BelltailSerpent | 钟尾棘蟒（领主） | ABelltailSerpentLord | 66.0 | 蛇身自定义包络和蓄力冲击，撞钟有独立目的地 | BelltailAttacks（本机记录） AdvanceStrike |
| ChainWatcher | 提灯观者（首领） | AChainWatcherMonster | 68.0 | 灯鞭弧线与范围砸击 | ChainWatcherMonster（本机记录） EvaluateLanternWhipArc |
| EyelessWatcher | 无眼观者（首领） | AEyelessWatcherMonster | 68.0 | 无眼变体继承灯鞭和砸击 | ChainWatcherMonster（本机记录） EvaluateLanternWhipArc |
| RootseerLord | 魔眼菌丝树精（首领） | ARootseerLordMonster | 78.0 | 扎根和行走阶段分离 | RootseerLordMonster（本机记录） RootedAnchorLocation |
| PriestessGuard | 秘陵祭卫（祭师守卫·领主） | APriestessGuardLord | 40.0 | 原动作位移及长兵器接触 | PriestessGuardLord（本机记录） ClampMeleeLungeDelta |
| AshenHornbearer | 烬角圣鹿（领主） | AAshenHornbearerLord | 132.0 | 冲锋、刹车滑行、挑飞和火径 | AshenHornbearerLord（本机记录） GuardTravel |
| CrimsonAntlerMoth | 赤角飞蛾（精英） | ACrimsonAntlerMoth | 110.0 | 独立有限前冲 | CrimsonAntlerMoth（本机记录） ClampMeleeLungeDelta |
| Loadbearer | 负碑刑徒（领主） | ALoadbearerLord | 113.0 | 抛石垫步和跳跃落点 | LoadbearerLeap（本机记录） GuardTravel |
| DarkHighPriest | 黑暗大祭司（隐藏领主） | ADarkHighPriestBoss | 76.0 | 独立唱诗时钟 | ChoirContact（本机记录） ProcessAttackContact |
| FleshHand | 异变巨手 | AFleshHandMonster | 82.0 | 手掌冲锋前缘扫掠，猛砸范围独立 | FleshHandMonster（本机记录） ResolveChargeHit |
| FleshHandMinion | 小皮肤手 | AFleshHandMinion | 32.0 | 接触伤害和轻型包络 | FleshHandMonster（本机记录） ContactDamage |
| HandBrain | 手脑 | AHandBrainMonster | 82.0 | 砸地和抓持分开 | HandBrainMonster（本机记录） SlamTriggerRange |
| PoisonMaggot | 毒蛆 | APoisonMaggotMonster | 78.0 | 远程喷吐 | PoisonMaggotMonster（本机记录） CanSpit |
| Wolf | 野狼 | AWolfMonster | 80.0 | 旧狼按口部半径补步和弧线飞扑 | WolfMonster（本机记录） WindupStep |
| ForestWolf | 森林狼（新版） | AForestWolfMonster | 80.0 | 侧掠、前冲、滑行及避让 | ForestWolfMonster（本机记录） ClampMonsterStepToPlayers |
| GrizzlyBear | 灰熊（精英） | AGrizzlyBearMonster | 305.0 | 追击留距与允许玩家贴近分开，扑击保留 | GrizzlyBearCombat（本机记录） YieldSpace |
| WildlifeDeerDoe | 母鹿（野生） | AColdSteelAnimal | 66.0 | 物种配置驱动，独立追赶制动和跨帧接触，保留逃跑与飞行 | WildlifeAnimal（本机记录） TryContact |
| WildlifeDeerStag | 公鹿（野生） | AColdSteelAnimal | 70.0 | 物种配置驱动，独立追赶制动和跨帧接触，保留逃跑与飞行 | WildlifeAnimal（本机记录） TryContact |
| WildlifeBoar | 野猪（野生） | AColdSteelAnimal | 74.0 | 物种配置驱动，独立追赶制动和跨帧接触，保留逃跑与飞行 | WildlifeAnimal（本机记录） TryContact |
| WildlifeFox | 狐狸（野生） | AColdSteelAnimal | 0.0 | 物种配置驱动，独立追赶制动和跨帧接触，保留逃跑与飞行 | WildlifeAnimal（本机记录） TryContact |
| WildlifeCrow | 乌鸦（野生） | AColdSteelAnimal | 0.0 | 物种配置驱动，独立追赶制动和跨帧接触，保留逃跑与飞行 | WildlifeAnimal（本机记录） TryContact |
| ZombieDog | 僵尸犬 | AWolfMonster | 80.0 | 旧狼按口部半径补步和弧线飞扑 | WolfMonster（本机记录） WindupStep |
| InfectedDog | 感染犬 | AInfectedDogMonster | 80.0 | 沿用预测犬科和共享空中截断 | WolfMonster（本机记录） ClampMonsterStepToPlayers |
| FacelessSecurity | 安保员 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| FacelessReceptionist | 接待员 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| FacelessResearcher | 研究员 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| LivingStaffMale | 男性员工 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| LivingStaffFemaleA | 女性员工A M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| LivingStaffFemaleB | 女性员工B M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| EcologyGardener | 园艺师 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| CargoPorter | 搬运工 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| CargoTechnician | 技术员 M-01 | ANurseZombie | 56.0 | 基础徒手和 M01 共用前摇跟步，最后一段锁向 | NurseZombie（本机记录） WindupStep |
| NightWardenRig | 守寝者 M-01（巨臂挥击） | ANightWardenMonster | 52.0 | 举臂前跟步，原前臂扫掠 | NightWardenMelee（本机记录） WindupStep |
| BellowSacLobber | 鼓囊 M-09 | ABellowSacLobber | 90.0 | 远抛及近身推击分段 | BellowSacLobber（本机记录） ShoveRange |
| LurkerM08 | 伏窥者 M-10 | ALurkerM08Monster | 86.0 | 犬科扑咬及墙面攀爬、换面跳 | LurkerM08Traversal（本机记录） LimitAttackStep |
| MantisM27 | 螳螂 M-11 | AMantisM27Monster | 56.0 | 镰刀接触及飞扑 | MantisM27Pounce（本机记录） GuardTravel |
| HundredEyedSlag | 百目炉渣 M-12 | AHundredEyedSlagMonster | 78.0 | 横扫、砸击前追赶和眼部光束 | HundredEyedSlagMonster（本机记录） GuardTravel |
| HangingBellM09 | 悬钟 M-13（天花板） | AHangingBellM09 | 91.0 | 天花板寻路，保留悬挂和独立爪击 | HangingBellM09（本机记录） TickCeiling |
| SpiralPillarM14 | 螺柱 M-14 | ASpiralPillarM14 | 118.0 | 咬击跟步，独立喷吐、旋风和树干砸击 | SpiralPillarM14Attacks（本机记录） WindupStep |
| VortexCofferM25 | 涡电匣 M-30 | AVortexCofferM25 | 229.0 | 独立近身选择和范围技 | MonsterCombatComponent（本机记录） M25->CanAttackTarget |
| BlindSupplicantM07 | 盲祷者 M-31 | ABlindSupplicantMonster | 72.0 | 双手和施法分段 | M07MagicAttack（本机记录） BeginAttack |
| BoundCongregate | 缚群 M-32 | ABoundCongregate | 229.0 | 咬击跟步、连打和触手捕获分开 | BoundCongregateMelee（本机记录） WindupStep |
| M10Mawcrawler | 沉匣 M-33 | AM10Mawcrawler | 229.0 | 颈部前伸与咬击位移，保留身后毒气 | M10BiteLunge（本机记录） LimitAttackStep |
| RootCrownRig | 根冠 M-34 | ARootCrownRigPreview | 179.0 | 近斩、根须和针刺 | RootCrownSlash（本机记录） CanAttack |
| IncineratorBossM66Rig | 焚骸 M-35（拢灰指扫） | AM66IncineratorMonster | 108.0 | 原爪击扫掠和喷火 | M66ClawSweep（本机记录） CanAttack |
| HeQue | 合阙 M-36（重夹／碾扫／压鸣／恸鸣／跃砸） | AHeQueMonster | 229.0 | 原地垂直跳砸，无水平突进 | HeQueJumpSlam（本机记录） LaunchCharacter |
| UnknownMelee10 | 未知 Melee 10 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownMelee20 | 未知 Melee 20 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownMelee30 | 未知 Melee 30 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownGun10 | 未知 Gun 10 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownGun20 | 未知 Gun 20 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownGun30 | 未知 Gun 30 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownMagic10 | 未知 Magic 10 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownMagic20 | 未知 Magic 20 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownMagic30 | 未知 Magic 30 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownBow10 | 未知 Bow 10 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownBow20 | 未知 Bow 20 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| UnknownBow30 | 未知 Bow 30 | AUnknownHumanoid | 52.0 | 按实际武器触及和移动前摇判断，远程角色原战术 | UnknownHumanoid（本机记录） CanPursueDuringSwing |
| 目录外 | AMirrorPhantomBoss | AMirrorPhantomBoss | — | 人形武技前冲和跳跃 | MirrorPhantomBoss（本机记录） GuardTravel |
| 目录外 | AObeliskResearcher | AObeliskResearcher | — | 独立施法和近身接触时钟 | BlueCrystalResearcher（本机记录） ProcessAttackContact |
| 目录外 | ARootseerSummonedEye | ARootseerSummonedEye | — | 悬浮召唤物，随主体移动，无近战 | RootseerSummonedEye（本机记录） TickFollowAndCombatServer |
| 目录外 | AWitchMonster | AWitchMonster | — | 瓶投与施法，禁用徒手接触窗 | WitchMonster（本机记录） ReleaseSpell |
