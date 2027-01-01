---
name: ue5-monster-workflow
description: 按怪物标准工作流开发、迭代和接入 FPSGAME 的 UE5 怪物。涵盖造型、绑骨、动画、行为树、受击死亡和刷怪。默认接入体积互斥、智能寻路与巡路、攻击距离判定及提前量。持续近战按招式处理攻击垫步、连击分段跟步和范围攻击预判。第一人称手臂另走专用技能。
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**多段怪物攻击**　多段攻击从实际接触轨迹分段结算，伤害回调后复核中断。装备抵抗每次只走一次，保留玩家反制。[钟尾棘蟒与魔偶实例](references/hedge-serpent-combat-closeout.md)。

**怪物标准工作流默认接入（用户指定，2026-12-30）。** 新建、迭代或接入战斗怪物时，先读[默认战斗接入](references/monster-combat-defaults.md)，落实体积互斥、智能寻路与巡路、标准攻击距离和提前量。用户只说「按照怪物标准工作流开发」即适用。仅制作素材、预研或指定局部修改时遵守本次边界。

**持续近战默认接入。** 开发近战怪物或调整接敌、攻击距离、连击和范围技时，接着读[近战垫步、分段跟步与范围判定](references/monster-melee-footwork.md)。逐怪、逐形态、逐招落实攻击距离判定、接触前垫步、连击分段跟步和范围攻击提前量。保留互斥与躲避窗口，已有位移或预判不重复叠加。混合型按招式分流，远程主力不批量套用。涉及击退、连招或落点预警时，同步遵循该文的联机位移和锁点规则。

涉及突进、固定法阵、落地武器或击杀掉落，先读[突进接触、受控时钟与共享掉落](references/combat-contact-and-loot.md)。按接触帧计算可达距离，区分服务器判定、近景表现和真正可拾取的物品。

**多段施法、护盾和登场同步。** 感知刷新可能在起手后清空当前目标。服务器保存本次施法目标的弱引用，到锁定时再取位置、算提前量、检查遮挡。目标失效按该招规则取消或保留已锁定落点，不能临时换人。结束、打断和死亡都清引用。护盾只扣一次减伤后的伤害，溢出部分进入生命与受击流程。区分满吸收、溢出、破盾和处决旁路。

复制施法序号、服务器起始时间、锁定落点及结束状态。状态与施法数据可能乱序到达，统一从两条回调尝试恢复当前进度。同序号更新只改目标，不重开动作、预警或声音。已结束的旧序号不得复活。晚加入按时间跳过已结束的一次性事件。头目被击倒时让物理接管，避免重新播放死亡段。

涉及范围抓取、双手锁喉、分节握指或镜头恢复时，读[怪物抓取与玩家第一人称反馈](references/first-person-capture.md)。

怪物服装使用[写实成衣流程](../_shared/ue5-clothing-workflow/references/garmentlab-production.md)，覆盖制版、实缝、多层落布、分件烘焙、重拓扑和湿旧。保持战斗骨架、衣物显示面、单层模拟面和受击碰撞相互独立。角色死亡交接时保留布料输出。水盾拦截、独立流血、动作时钟和专服边界见[双怪物收尾记录](../../SourceAssets/DrownedNun/Closeout_R15.md)。

涉及链式刚体、独立可破坏武器、持续攻击减伤或破韧免控时，先读[负碑刑徒的物理武器、攻击时钟和状态同步](../_shared/ue5-monster-workflow/references/loadbearer-physics-and-channel.md)。

涉及伪装领主、蛇身跟随与长袍施法时，参阅[伪装领主、蛇身跟随与长袍施法](../_shared/ue5-monster-workflow/references/lords-encounter-lessons.md)。

共用流程读取仓库发布快照：[ue5-monster-workflow](../_shared/ue5-monster-workflow/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

鼓囊 M-09 的原骨架动作、单时钟抛射、屏边爆炸方向提示、事件音效和混合版本恢复读 [鼓囊与爆炸物提示](references/bellow-sac-lobber.md)。其制作与构建状态不代表游戏验收；逐足地形适配继续看 [M 系列移动与动作时钟](references/m-series-locomotion.md)。 为什么：「鼓囊与爆炸物提示」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

根冠的原生动画图、攻击时钟、地雷命中和混合版本恢复读 [根冠接入经验](references/root-crown-native-animation.md)；园艺师实体服装见 [无面职员衣物](references/faceless-staff-clothing.md)。 为什么：「根冠接入经验」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

M66 焚骸的不对称绑定、侧倒/起身地形支撑、缩放根骨和权威尸体交接，读 [M66 焚骸](references/m66-incinerator-boss.md)。V23 已编入原生模块，但最后的画面/主客机复查中断并由用户叫停，不能引用早期通过结果替代新修正验收。 为什么：「M66 焚骸」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

异形承重招式、链条连续软体、原生击退与悬心弱点，读 [合阙制作与控制合同](references/heque-weighty-combat.md)；与 [最终 Boss 遭遇](references/dungeon-boss-encounter.md) 配合，区分击杀、搜刮和撤离。 为什么：「合阙制作与控制合同」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

守寝者的智能绑骨、整身联动、支撑脚与平台重采样问题读 [守寝者重定向失败经验](references/night-warden-retarget-lessons.md)。V18 已被用户否定并转待办，不能作为已认可模板。 为什么：「守寝者重定向失败经验」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 按模型校准命中体积、肩口连续性和受击碰撞同步：读取 [model-hit-volumes](references/model-hit-volumes.md)。 为什么：「model-hit-volumes」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 设施主题刷怪分派、出生范围和漏刷排查：读取 [facility-spawn-routing](references/facility-spawn-routing.md)。 为什么：「facility-spawn-routing」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 程序化长软鞭（`UDynamicMeshComponent` + XPBD + McMillen-Goriely 滚环波）、矿工族三层防卡寻路与群体激励状态栏/脚下光环：读取 [程序化长软鞭与矿工族模式](references/procedural-whip-and-mine-zombie-patterns.md)。 为什么：线性蒙皮长鞭与单一 NavMesh 路径极易产生拧结瞬移、平地空气墙定格及未预挂组件静默丢 Buff。
- Meshy 重甲+柔体闭合流形测地绑骨、晶石/静态首领 1:1 剪影采样解析碎裂爆炸死亡、60 Hz 真粒子无头 D3D12 实拍与无头 `StaticMeshEditorSubsystem` 避坑：读取 [矿洞首领闭合流形测地绑骨与解析碎裂死亡](references/mine-bosses-geodesic-rig-and-shatter-death.md)。 为什么：Meshy 碎片断缝易致攻击拉丝、普通下沉死亡表现单薄，且无头命令列 `get_editor_subsystem` 返回 `None` 会静默丢弃 LOD。
- 全游怪物词条标签（僵尸/魔晶/构造/大体积的圣光克制、异常免疫、韧性翻倍与魔晶 25% 掉锭）、艾尔登法环 150% 升级经验曲线与怪物固定经验/半额灵魂模板：读取 [怪物词条标签与固定经验曲线规范](references/monster-traits-and-fixed-xp-curve.md)。 为什么：词条规则与经验公式由唯一真源统一消费，避免技能/掉落硬编码类名白名单与同档面板撕裂。
- 新怪默认防卡死寻路与多状态机/Boss 联机防冻帧契约（`IMonsterAIContract` + `AMonsterAIController` 自动兜底 `BT_Monster`、四层寻路与物理通道 Context Steering、起手扣 CD、短控不冻客机与 60 Hz 热路径缓存）：读取 [怪物默认 AI 契约与防卡死规范](references/monster-ai-contract-and-anti-stuck.md)。 为什么：把寻路、避障、打断与脱战收拢到统一接口可避免后续新怪遗漏 `Cast` 分发、卡拐角或出现零冷却连招与客机冻帧。
- 树篱迷宫构装体（提灯/持烛魔偶）的 V3.7b 破布法袍 Chaos Cloth、180 cm 长柄旋转胸框避障与矿工标准攻距/冰墙破障、方案 C V2 衰减 SLERP 布娃娃与掉落武器、以及 `Unitless k=7.0` 法球光与世界朝上烛台火苗：读取 [树篱迷宫构装体、长柄动力学与方案 C 布娃娃规范](references/husk-constructs-polearm-ragdoll-and-icewall.md)。 为什么：穿袍双持/长柄怪在跨步、挥击、破冰墙与死亡交接中最易出现裙穿腿、长柄切胸、贴冰墙罚站与火苗倒烧问题。
- 多阶段浮空→永久扎根首领（`RootseerLord V10`：+40% 首领 `NavAgentProps` 绑定、`trunk_mid` 360° 零跳变旋转与内收根防糖纸拧结、腰部 `WaistJitterVec` WPO 同频抖动同步、二阶段死亡姿态锁定、技能五 3 变体畸形荆棘+贴地网+UV1 根笼）及矿洞全复用方案 C V2 衰减式 SLERP 写实布娃娃（专服零物理短路 + 客机 `UHumanoidRagdollBudget` 预算对齐）：读取 [多阶段扎根首领与方案 C 写实布娃娃规范](references/rootseer-phase2-rooted-boss-and-scheme-c-ragdoll.md)。 为什么：浮空转扎根首领极易在旋转/死亡时出现腰部脱节、弹空回正或专服弱点偏移，未纳入预算与专服短路的布娃娃会在多人高并发击杀时拖垮服务端与客机物理帧。
- 根骨 100× 缩放 `UPhysicsAsset` 布娃娃百米拉扯爆炸根治（保留本地 `SetRefFrame` + 必调 `Joint->SetDefaultProfile(C)` + 运行时厘米锚点守卫）、死亡 `CorpseFollow` 零布料尸体切换（必清 `EmptyOverrideMaterials()` + `UMonsterCorpsePoseAnimInstance` 冻结）、变体布料绑定白名单与共享骨架变体模式：读取 [提灯/无眼观者布娃娃缩放、布料尸体与变体规范](references/chain-watcher-ragdoll-scale-and-cloth-lessons.md)。 为什么：剥离 100× 缩放或漏存 DefaultProfile 会导致实机第 2 帧尸体拉飞百米横跨天空，死亡未清动态布料与覆写材质槽会导致浮空黑块与灯笼串色。
- 四足领主分段刚性骨杆蒙皮（禁全局拉普拉斯扩散）、高亏格 Meshy 空壳封洞与外法线门禁、真侧倾倒地与 Chaos 鹿角 `QueryOnly` 防撑地布娃娃、绕背/正前对称攻距门禁与冲刺卡障零穿墙铁律：读取 [四足领主刚性骨杆、空壳封洞、障碍校验与侧倾防撑地布娃娃规范](references/quadruped-lord-rig-combat-and-ragdoll.md)。 为什么：长骨渗染与误用 `recalc_face_normals` 会导致橡胶弯腿和外皮内翻，未撤除鹿角碰撞或缺少卡障截停/绕背转向预算会造成尸体架空、贴背空挥与隔墙出伤。
- 玩家↔怪物四层防穿模体系（`UEntityContactSubsystem` 多珠包络 + `O(1)` 索引表 + CMC `bClientUpdating` 回放隔离 + 蹲伏高度 + 冲刺包络截断 + 客户端独占 `HeadCamShield` + 1P 快收慢回镜头 + `FPawnPassthroughLease` 穿透租约）、包络感知近战攻距与全攻击双端次帧统一兜底击退：读取 [玩家↔怪物防穿模包络、镜头护盾与全攻击统一兜底击退规范](references/player-monster-contact-and-unified-knockback.md)。 为什么：盲目放大根胶囊会破坏 NavMesh 寻路，缺少包络感知攻距与穿透租约会导致宽体怪空挥、冲刺穿身和穿墙，未去重的击退叠加会破坏既有击倒/抓举/弹反手感。
- 熊类等整掌接地的四足先读[灰熊 R2 制作与变形排查](../../SourceAssets/Wildlife/GrizzlyBear/R2.md)。依据静态形体、腕踝位置和掌面分配权重，固定肘膝弯曲方向，支撑与摆动分开求解。保留原始和修正两层曲线，减面后单独处理掌尖。仅在用户要求排查时使用其中的逐帧诊断与渲染工具。骨名、尺寸和相位按物种适配。
- 四足犬科 Rigify `animals.wolf` 模板（禁弧形弯折、口腔重建、去尾白片、非匀速发力与 Scheme X→`M14SoftBodyDeath` 软体交接）、+25% 1P 可读攻距、艾尔登法环三招近战与穿身弧线飞扑，以及 `AWolfMonster` 派生类 6 项避坑清单：读取 [四足犬科 Rigify 模板、法环式战斗与 AWolfMonster 子类避坑规范](references/canine-rigify-and-eldenring-combat.md)。 为什么：长骨弧形权重、近距贴脸出招和 `MonsterCoreStats` 父类提前匹配会造成橡胶关节、穿模进镜、客机变招失同步与面板数值被旧狼覆盖。

- Powered Ragdoll V3 五层防沉地体系（衰减 SLERP 肌张力、阻断客机 220 ms `OnRep_Motion` 剥离碰撞、`TraceBlockingFloor` 过滤全局 `QueryOnly` 体积、花坛隐形实体底板与 `EnforceFloorAntiTunnelGuard`）、中轴裂颅与 60 Hz 恒定拓扑 `DNW2` 流体招式（`frozen_A_eq_B=0` + `CustomSampleRateHz=60`）、以及非 `APawn` 可攻击界碑与四象限单位分解 3D 体积雾：读取 [Powered Ragdoll V3 防沉地体系、60 Hz DNW2 流体招式与四象限 3D 体积雾规范](references/powered-ragdoll-v3-and-stelecantor-patterns.md)。 为什么：普通单射线会被地牢全局后处理体拦截、20 Hz 离散水体易显卡顿固体感，且缺脏缓存与专服休眠的多柱体积雾会白耗渲染线程与服务端 Tick。
- 飞行/有翼精英怪全链路规范（Blender 米制母本内存换算 1.0 cm 零缩骨 FBX 导出、五段式落地击倒与 `NEUTRAL` 闭环、UE 5.8 `USkeletalMeshLODSettings` 3-LOD 持久化与 17 体 `CTF_UseSimpleAsComplex` 骨骼受击碰撞、扑袭零空挥/连段防自断/`MonsterSpellAim` 提前量躲避窗、以及原子 `State+Serial+StartServerTime` 晚进时钟、专服 `AlwaysTickPoseAndRefreshBones` 与 `!IsMonsterDead()` 冰冻击杀守卫）：读取 [飞行/有翼精英怪全链路与战斗联机规范](references/flying-winged-monster-pipeline-and-combat-contracts.md)。 为什么：常规 FBX 缩放会在播动画时缩骨 1/100，未绑定 LODSettings 与空 PhysicsAsset 会导致远景锁死 LOD0 与实弹穿身，而无时钟原子复制和未豁免死亡态的冰冻锁帧会引发晚进尸体复播及死后浮空卡死。
- 穿袍怪死亡布料六重冲突根治（保留物理极限 + 真实骨轴放松 + `UChaosClothingInteractor` 零 `AnimDrive`/1.30× 放宽 + 离屏 48 步兜底 + `RetireCorpseTicks(bLockClothLOD=true)`）、远程人形怪复用 `Walk/Run` 步态配骨盆 `±58°` 扭转与三脊柱反拧 + `0.0000 mm` 上半身独立移动换弹、四足全状态闭环镜头追瞄（`FForestWolfHeadAimNode`），以及 Blender→UE `+Y` 物理弱点坐标校准与客机 `FMonsterNetworkHitHistory` 回溯：读取 [死亡布料、步态上下身拆分、四足追镜与弱点坐标规范](references/death-cloth-strafe-and-head-aim-patterns.md)。 为什么：未模拟骨误按 `-Z` 放松、离屏剔除布料 Tick、硬编码反号 Blender `-Y` 弱点偏移与僵硬螃蟹步均会在实机与联机中直接破坏观感或使正面弱点失效。

## 玩家装备驱动的人形敌人

未知的随机装备、等级伤害、移动战术、弓／双刀切换及共享动作时序，读取 [未知人形战斗合同](references/unknown-player-derived-combat.md)。 为什么：「未知人形战斗合同」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

林图夜袭只出现同一种怪、扩充怪池或调整群怪攻城寻路时，读[林图夜袭怪池与攻城寻路](references/hills-night-raid-roster.md)。

怪物能找到墙却停在近战范围外，或用户要求自主攻城检查时，读取 [村庄攻城与联机边界](../ue5-save-load-replication/references/village-dialogue-and-defenses.md#怪物自主破墙)。

## 矿洞试炼、协战和持续攻击

试炼停战、指定首领索敌、友军禁招和召唤物晚加入见[怪物 AI](references/monster-ai.md)。持续攻击的起音、循环与尾音见[怪物音频](references/monster-audio.md)。光束、旋转门和扩散波共用服务器时钟的做法见[持续魔法联机](../ue5-skill-magic-workflow/references/persistent-magic-network.md)。

多段长身领主的普通身体/要害历史命中、巨钟反击共鸣与软体尸体三档 LOD，读 [钟尾棘蟒历史命中、巨钟共鸣与尸体 LOD](references/belltail-serpent-longbody-drum.md)。

## 本领域的收束

回到认可模型后，确认停用包是否仍进入 AlwaysCook 或被制作目录枚举。同步修订制作索引，再核对保留包的绑定、动作和材料。 具体做法见[分支核对方法](../fpsgame-storage-cleanup/references/branch-checks.md)。专项测试只按用户要求执行。
