# 持续近战与攻击垫步逐项记录

F6 名单按实际蓝图和原生类解析。表中位移为临时平地场景里调用共享函数的样本，使用各自的胶囊和互斥轮廓，从包络外设置统一的起始余量。目标按每秒 337.5 厘米向后移动，分别按 15、60、120 Hz 步进。每个入口采用代表性前摇时间，具体招式继续读取其实际接触时钟。野狼在非丘陵地图受限，临时场景使用原生狼和对应蓝图的动作集、胶囊与咬击配置。

标有“接触”的项目另外执行了实际起手与命中回调，三档分别计数。支撑链记录为正式骨架的关节与骨长检查，未渲染动作。没有给独立贴身、飞行、法术和已有范围预警强加地面位移。

| F6 入口 | 角色 | 处理 | 逐招边界 | 临时场景 |
|---|---|---|---|---|
| FatZombie | 感染者 | 徒手 | [按感染者较短的独立接触时钟收步。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 194.3–212.6 cm，接触 3/3，支撑链 2 |
| Mutant3 | 突变体-3 | 爪击 | [每段爪击重新分配前移，保持原扑落弹道。](../../Source/FPSGAME/Monsters/Mutant3Feral.cpp) | 通过，前移 118.3–137.9 cm，支撑链 2 |
| NurseZombie | 护士僵尸 | 徒手 | [按本人的接触时刻跟步。临近挥击停止转向。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 434.8–453.4 cm，接触 3/3，支撑链 2 |
| MinerZombie | 矿工（十字镐） | 长镐 | [从原镐击距离和有效前摇计算补步，不改变镐尖触及判定。](../../Source/FPSGAME/Monsters/MinerZombie.cpp) | 通过，前移 163.5–183.2 cm，接触 3/3，支撑链 2 |
| HammerMinerZombie | 矿工（短锤） | 原位移补差 | [轻锤和重锤保留原冲量，只补玩家拉开后剩余的空隙。](../../Source/FPSGAME/Monsters/MinerZombie.cpp) | 通过，前移 140.6–160.2 cm，支撑链 2 |
| LanternMinerZombie | 提灯矿工 | 长镐 | [仅继承近身镐击，不移动抛灯落点。](../../Source/FPSGAME/Monsters/LanternMinerZombie.cpp) | 通过，前移 163.5–183.2 cm，支撑链 2 |
| DemolisherMinerZombie | 爆破专家 | 长镐 | [近战按矿工跟步，投弹、引线和爆炸独立。](../../Source/FPSGAME/Monsters/DemolisherMinerZombie.cpp) | 通过，前移 163.5–183.2 cm，支撑链 2 |
| ForemanZombie | 僵尸工头 | 长鞭 | [仅鞭击接触前，按鞭长留距。嚎叫、召唤保持原样。](../../Source/FPSGAME/Monsters/ForemanZombie.cpp) | 通过，前移 131.2–147.5 cm，支撑链 2 |
| CrystalCorruptedMiner | 晶体侵蚀的矿工（首领） | 长镐 | [基础挥击继承矿工，狂乱有独立加速和制动。](../../Source/FPSGAME/Monsters/CrystalCorruptedMiner.cpp) | 通过，前移 163.5–183.2 cm，支撑链 2 |
| SupportBeamBrute | 矿井搬运工 | 重击 | [扛梁横挥、断梁后的拳砸独立判断。普通挥击继承矿工，冲锋单独处理。](../../Source/FPSGAME/Monsters/SupportBeamBrute.cpp) | 通过，前移 212.9–232.3 cm，支撑链 2 |
| BlueCrystalOreSpider | 蓝晶矿石蜘蛛 | 保留 | [常态远距抛晶，近身扑砸已有预测和预警圈。](../../Source/FPSGAME/Monsters/BlueCrystalOreSpider.cpp) | 保留 |
| BlueCrystalResearcher | 蓝晶受控研究员 | 保留 | [投针、晶脉和近身脉冲，不拖动脉冲预警。](../../Source/FPSGAME/Monsters/BlueCrystalResearcher.cpp) | 保留 |
| FreshlyCorruptedResearcher | 刚被侵蚀的研究员（精英） | 保留 | [投针、晶脉和近身脉冲，不拖动脉冲预警。](../../Source/FPSGAME/Monsters/BlueCrystalResearcher.cpp) | 保留 |
| BlueCrystalKnight | 侵蚀骑士·安娜 | 原位移补差 | [只处理普通斩。盾突、突刺、追旋不额外推进。](../../Source/FPSGAME/Monsters/BlueCrystalKnight.cpp) | 通过，前移 102.7–121.4 cm，支撑链 2 |
| ScorchedFireMage | 侵蚀魔法师·Павел（首领） | 保留 | [远程火法，原左拳自带突进。](../../Source/FPSGAME/Monsters/ScorchedFireMage.cpp) | 保留 |
| BlueCrystalSeveredHand | 被侵蚀的左手 | 保留 | [独立飞行，手臂出拳、跟随、滑墙使用原三维路径。](../../Source/FPSGAME/Monsters/BlueCrystalSeveredHand.cpp) | 保留 |
| MagicCrystalConstruct | 魔晶构造体 | 保留 | [阶段锁位与范围施法，保留重剑、砸击和弹幕范围。](../../Source/FPSGAME/Monsters/MagicCrystalConstructBoss.cpp) | 保留 |
| MagicCrystalObelisk | 魔晶方尖碑（首领） | 保留 | [固定施法和召唤，不移动。](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) | 保留 |
| SymbioticHeart | 共生心脏（隐藏首领） | 重击 | [近身踢击前随动，冲抓、捕获和压制单独处理。](../../Source/FPSGAME/Monsters/SymbioticHeartBoss.cpp) | 通过，前移 164.2–183.8 cm，支撑链 2 |
| AbyssalChoirMatriarch | 深渊鸣母（首领） | 重击 | [咬击、耙击各用自己的接触帧。声波、翼射保留。](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp) | 通过，前移 190.5–209.7 cm，支撑链 2 |
| GantryWinchJuggernaut | 绞骸铁魔（首领） | 重击 | [钩扫前摇跟步，重砸和吊钩技能保持原位置。](../../Source/FPSGAME/Monsters/GantryWinchJuggernautBoss.cpp) | 通过，前移 190.5–209.7 cm，支撑链 2 |
| MimicSprite | 拟态魔晶（首领） | 双刃 | [影袭已有冲量，双刀两次斩击分段追步，压制飞扑不改。](../../Source/FPSGAME/Monsters/MimicSpriteBoss.cpp) | 通过，前移 144.7–163.8 cm，支撑链 2 |
| ChestSerpent | 宝箱蛇（领主） | 原位移补差 | [近身咬击补差，尾扫、砸地和伪装不跟进。](../../Source/FPSGAME/Monsters/ChestSerpentElite.cpp) | 通过，前移 102.7–121.4 cm |
| ShadowWidow | 碑影圣母（领主） | 保留 | [施法型，不套用徒手前移。](../../Source/FPSGAME/Monsters/ShadowWidowLord.cpp) | 保留 |
| WitchRebuilt | 巫婆 | 保留 | [瓶投和法术不移动。](../../Source/FPSGAME/Monsters/WitchRebuiltMonster.cpp) | 保留 |
| LanternHusk | 提灯畸偶 | 斧钩 | [左斧和右钩按各自接触起点移动，法球不改。](../../Source/FPSGAME/Monsters/LanternHuskMonster.cpp) | 通过，前移 137.8–157.2 cm，支撑链 2 |
| CandleHusk | 持烛魔偶 | 原位移补差 | [双刺分别计算，横钩短步，连续冲刺仍由原技能控制。](../../Source/FPSGAME/Monsters/CandleHuskMonster.cpp) | 通过，前移 106.6–124.7 cm，支撑链 2 |
| BriarHood | 枯枝兜帽（园艺剪） | 连斩 | [短斩及连斩按切入帧分段。冲刺仍用原曲线。](../../Source/FPSGAME/Monsters/BriarHoodAttacks.cpp) | 通过，前移 112.9–131.4 cm，支撑链 2 |
| DrownedNun | 溺亡修女（领主） | 保留 | [常规远程弹幕，突刺、月牙与祭盏的攻击原点已固定。](../../Source/FPSGAME/Monsters/DrownedNunAttacks.cpp) | 保留 |
| SteleCantor | 千唇聆渊者（领主） | 重击 | [组合挥击只补差，单次左右横扫前跟步。喷吐和飞扑压制不变。](../../Source/FPSGAME/Monsters/SteleCantorAttacks.cpp) | 通过，前移 181.1–200.0 cm，支撑链 2 |
| BelltailSerpent | 钟尾棘蟒（领主） | 咬击 | [短咬受竞技场边界约束。盘身冲刺、尾锤、音波、撞钟仍有独立轨迹。](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) | 通过，前移 157.7–175.4 cm |
| ChainWatcher | 提灯观者（首领） | 长鞭 | [只推进提灯鞭击，预警地砸和眼部光束不变。](../../Source/FPSGAME/Monsters/ChainWatcherMonster.cpp) | 通过，前移 204.2–222.2 cm，支撑链 2 |
| EyelessWatcher | 无眼观者（首领） | 长鞭 | [只推进提灯鞭击，预警地砸和眼部光束不变。](../../Source/FPSGAME/Monsters/ChainWatcherMonster.cpp) | 通过，前移 204.2–222.2 cm，支撑链 2 |
| RootseerLord | 魔眼菌丝树精（首领） | 保留 | [扎根和远距法术，召唤眼独立。](../../Source/FPSGAME/Monsters/RootseerLordMonster.cpp) | 保留 |
| PriestessGuard | 秘陵祭卫（祭师守卫·领主） | 原位移补差 | [优先使用自带动作踏步。仅无踏步和位移曲线的普通攻击可补差，旋风和冲刺保留。](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp) | 通过，前移 121.3–140.8 cm，支撑链 2 |
| AshenHornbearer | 烬角圣鹿（领主） | 双击 | [前蹄两次发力分别跟进，只动支撑后腿。冲锋、火径和转身后踢保留。](../../Source/FPSGAME/Monsters/AshenHornbearerLord.cpp) | 通过，前移 176.3–193.5 cm，支撑链 2 |
| CrimsonAntlerMoth | 赤角飞蛾（精英） | 保留 | [飞行冲角使用三维路径与原有起落限制。](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) | 保留 |
| Loadbearer | 负碑刑徒（领主） | 重击 | [横劈、下劈、伸斧在原瞄准锁定前跟步。抛石、摆链和跃击独立。](../../Source/FPSGAME/Monsters/LoadbearerAxe.cpp) | 通过，前移 221.0–238.8 cm，支撑链 2 |
| DarkHighPriest | 黑暗大祭司（隐藏领主） | 保留 | [以唱诗施法为主。](../../Source/FPSGAME/Monsters/ChoirContact.cpp) | 保留 |
| FleshHand | 异变巨手 | 范围起手 | [按后退速度收紧砸地起手距离。警示圈亮起后不追踪，冲锋保留。](../../Source/FPSGAME/Monsters/FleshHandMonster.cpp) | 范围起手 |
| FleshHandMinion | 小皮肤手 | 保留 | [持续触碰伤害，无独立攻击前摇，保留原追击和接触。](../../Source/FPSGAME/Monsters/FleshHandMonster.cpp) | 保留 |
| HandBrain | 手脑 | 范围起手和横扫 | [固定砸地只调起手，左右手臂扫击可跟步。封印抓持与嚎叫不变。](../../Source/FPSGAME/Monsters/HandBrainSpecial.cpp) | 通过，前移 145.0–164.0 cm |
| PoisonMaggot | 毒蛆 | 保留 | [喷吐与毒区不变。](../../Source/FPSGAME/Monsters/PoisonMaggotMonster.cpp) | 保留 |
| Wolf | 野狼 | 咬击 | [普通狼与僵尸犬按各自嘴部碰撞和咬击接触距制动，扑跳保留。](../../Source/FPSGAME/Monsters/WolfMonster.cpp) | 通过，前移 97.7–116.4 cm，支撑链 2 |
| ForestWolf | 森林狼（新版） | 原位移补差 | [普通、奔跑咬和双咬分开。保留侧掠、空中修正与滑行。](../../Source/FPSGAME/Monsters/ForestWolfMonster.cpp) | 通过，前移 40.3–57.7 cm，支撑链 2 |
| GrizzlyBear | 灰熊（精英） | 保留 | [沿用已认可的 R12 至 R14 跟步、后掌支撑、横扫追扑，无二次驱动。](../../Source/FPSGAME/Monsters/GrizzlyBearCombat.cpp) | 保留 |
| WildlifeDeerDoe | 母鹿（野生） | 保留 | [环境动物独立追赶、逃跑、反击或飞行。](../../Source/FPSGAME/Monsters/WildlifeAnimal.cpp) | 保留 |
| WildlifeDeerStag | 公鹿（野生） | 保留 | [环境动物独立追赶、逃跑、反击或飞行。](../../Source/FPSGAME/Monsters/WildlifeAnimal.cpp) | 保留 |
| WildlifeBoar | 野猪（野生） | 保留 | [环境动物独立追赶、逃跑、反击或飞行。](../../Source/FPSGAME/Monsters/WildlifeAnimal.cpp) | 保留 |
| WildlifeFox | 狐狸（野生） | 保留 | [环境动物独立追赶、逃跑、反击或飞行。](../../Source/FPSGAME/Monsters/WildlifeAnimal.cpp) | 保留 |
| WildlifeCrow | 乌鸦（野生） | 保留 | [环境动物独立追赶、逃跑、反击或飞行。](../../Source/FPSGAME/Monsters/WildlifeAnimal.cpp) | 保留 |
| ZombieDog | 僵尸犬 | 咬击 | [普通狼与僵尸犬按各自嘴部碰撞和咬击接触距制动，扑跳保留。](../../Source/FPSGAME/Monsters/WolfMonster.cpp) | 通过，前移 97.7–116.4 cm，支撑链 2 |
| InfectedDog | 感染犬 | 原位移补差 | [仅地面咬击。预测扑跳保留。](../../Source/FPSGAME/Monsters/WolfMonster.cpp) | 通过，前移 61.9–79.5 cm，支撑链 2 |
| FacelessSecurity | 安保员 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 176.3–193.1 cm，接触 3/3，支撑链 2 |
| FacelessReceptionist | 接待员 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 434.8–453.4 cm，接触 3/3，支撑链 2 |
| FacelessResearcher | 研究员 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 434.8–453.4 cm，接触 3/3，支撑链 2 |
| LivingStaffMale | 男性员工 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 176.3–193.1 cm，接触 3/3，支撑链 2 |
| LivingStaffFemaleA | 女性员工A M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 434.8–453.4 cm，接触 3/3，支撑链 2 |
| LivingStaffFemaleB | 女性员工B M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 434.8–453.4 cm，接触 3/3，支撑链 2 |
| EcologyGardener | 园艺师 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 434.8–453.4 cm，接触 3/3，支撑链 2 |
| CargoPorter | 搬运工 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 176.3–193.1 cm，接触 3/3，支撑链 2 |
| CargoTechnician | 技术员 M-01 | 徒手 | [读取本人蓝图接触时间与攻距，保留原角色出招节奏和扇面。](../../Source/FPSGAME/Monsters/NurseZombie.cpp) | 通过，前移 176.3–193.1 cm，接触 3/3，支撑链 2 |
| NightWardenRig | 守寝者 M-01（巨臂挥击） | 前臂 | [朝向冻结仍按原时钟，直线短步只到前臂扫掠之前。](../../Source/FPSGAME/Monsters/NightWardenMelee.cpp) | 通过，前移 295.7–313.5 cm，支撑链 2 |
| BellowSacLobber | 鼓囊 M-09 | 保留 | [远抛为主，保留近身推击和原落脚。](../../Source/FPSGAME/Monsters/BellowSacLobber.cpp) | 保留 |
| LurkerM08 | 伏窥者 M-10 | 原位移补差 | [地面咬击可补，攀墙、换面跳与原接触解算不改。](../../Source/FPSGAME/Monsters/WolfMonster.cpp) | 通过，前移 73.7–93.3 cm，支撑链 2 |
| MantisM27 | 螳螂 M-11 | 镰刀 | [显形地面挥镰跟步，排除隐身和扑击阶段。](../../Source/FPSGAME/Monsters/MantisM27Monster.cpp) | 通过，前移 137.9–157.4 cm，支撑链 2 |
| HundredEyedSlag | 百目炉渣 M-12 | 原位移补差 | [横扫和掌砸只在追赶结束后按手掌接触前摇补差，眼部光束不动。](../../Source/FPSGAME/Monsters/HundredEyedSlagMonster.cpp) | 通过，前移 136.3–153.7 cm，支撑链 2 |
| HangingBellM09 | 悬钟 M-13（天花板） | 保留 | [倒挂天花板，使用既有悬挂接触和移动约束。](../../Source/FPSGAME/Monsters/HangingBellM09.cpp) | 保留 |
| SpiralPillarM14 | 螺柱 M-14 | 咬击 | [近身咬击按口部时钟跟步，远吐、树干落地和旋风不追人。](../../Source/FPSGAME/Monsters/SpiralPillarM14Attacks.cpp) | 通过，前移 258.0–260.0 cm，支撑链 8 |
| VortexCofferM25 | 涡电匣 M-30 | 咬击 | [仅咬击组件，保持口部实际接触和原魔法。](../../Source/FPSGAME/Monsters/M25BiteComponent.cpp) | 通过，前移 180.1–197.0 cm，支撑链 32 |
| BlindSupplicantM07 | 盲祷者 M-31 | 爪击 | [左右扫爪按锁定目标前移，施法分支提前返回。](../../Source/FPSGAME/Monsters/BlindSupplicantCombatMagic.cpp) | 通过，前移 180.1–196.4 cm，支撑链 2 |
| BoundCongregate | 缚群 M-32 | 咬击和连打 | [咬击及连打分段跟进，前两对攻击肢和触手拖拽保留。](../../Source/FPSGAME/Monsters/BoundCongregateMelee.cpp) | 通过，前移 163.7–183.4 cm，支撑链 6 |
| M10Mawcrawler | 沉匣 M-33 | 原位移补差 | [短咬补差，原颈部伸展和冲量保留，背后毒气不变。](../../Source/FPSGAME/Monsters/M10Mawcrawler.cpp) | 通过，前移 185.4–204.2 cm，支撑链 8 |
| RootCrownRig | 根冠 M-34 | 近斩 | [近斩接触前补步，根围和针刺不移动。](../../Source/FPSGAME/Monsters/RootCrownSlash.cpp) | 通过，前移 336.8–355.3 cm，支撑链 3 |
| IncineratorBossM66Rig | 焚骸 M-35（拢灰指扫） | 爪击 | [仅拢灰指扫，喷火锁向与落地冲击波保留。](../../Source/FPSGAME/Monsters/M66ClawSweep.cpp) | 通过，前移 303.2–322.9 cm，支撑链 2 |
| HeQue | 合阙 M-36（重夹／碾扫／压鸣／恸鸣／跃砸） | 重击 | [重夹和碾扫按不同起点。压鸣、恸鸣和垂直跃砸保留。](../../Source/FPSGAME/Monsters/HeQueSideCrush.cpp) | 通过，前移 487.4–506.6 cm，支撑链 2 |
| UnknownMelee10 | 未知 Melee 10 | 移动近战 | [按实际近战武器前摇，仅补寻路速度不足的部分。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 通过，前移 106.2–124.5 cm |
| UnknownMelee20 | 未知 Melee 20 | 移动近战 | [按实际近战武器前摇，仅补寻路速度不足的部分。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 通过，前移 106.2–124.5 cm |
| UnknownMelee30 | 未知 Melee 30 | 移动近战 | [按实际近战武器前摇，仅补寻路速度不足的部分。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 通过，前移 106.2–124.5 cm |
| UnknownGun10 | 未知 Gun 10 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownGun20 | 未知 Gun 20 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownGun30 | 未知 Gun 30 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownMagic10 | 未知 Magic 10 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownMagic20 | 未知 Magic 20 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownMagic30 | 未知 Magic 30 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownBow10 | 未知 Bow 10 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownBow20 | 未知 Bow 20 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |
| UnknownBow30 | 未知 Bow 30 | 保留 | [枪、法、弓及弓手临时切双刀保留原机动和掩体决策。](../../Source/FPSGAME/Monsters/UnknownHumanoid.cpp) | 保留 |

## 目录外分支

镜像幻影按实际武器切换战术，普通持械近战沿用未知人形，专属冲刺、旋风与跳劈保留。方尖碑研究员和女巫基类使用法术。树精召唤眼由本体驱动飞行和激光。以上都不新增独立追击循环。
