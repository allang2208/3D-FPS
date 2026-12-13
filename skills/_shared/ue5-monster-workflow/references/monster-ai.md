# Behavior Tree 怪物 AI 约定

用户于 2026-09-11 选定 Behavior Tree 统一怪物决策。正式实现和重建命令见工程 `Docs/MonsterAIWorkflow.md`。

## 从行为设计到接入

1. 先读当前控制器、Blackboard、执行组件、角色攻击时钟和源动画。写出行为表：模式名称、进入条件、目标/位置来源、优先级、退出条件、能否打断、冷却与失败处理。把期望看到的表现写成测试场景。 原因：AI 决策依赖真实执行状态，行为表明确入口和退出才能避免仅按动画名拼流程。
2. 区分感知输入与动作模式：视觉/听觉/受伤改变已知事实；追击、调查、攻击等由树选择。不能把“听见枪声”直接写成绕过控制和死亡判断的 MoveTo。 原因：感知更新事实，行为树决定动作，直接 MoveTo 会绕过死亡和控制优先级。
3. 为新模式选择最小扩展位置：新事实进入 Blackboard；组合规则放树分支/Decorator；短期动作放 Task；伤害、控制和技能时序留在执行组件/角色。只有重复出现的差异才抽公共接口，不预建所有怪物体系。
4. 定义中断合同：死亡最高优先，受控中止移动及可打断攻击；技能结束、任务 Abort、目标失效均释放自己拥有的移动/动画/输入控制。不可打断攻击也必须允许死亡终止。恢复时重新评估事实，不固定退回 Idle。 原因：动作未正常结束也会离开当前状态，资源占用、费用和待结算结果必须有明确收尾。
5. 配置导航体型和目标接受距离，先用独立障碍场景验证有效路径、实际位移和阻挡；再放入村庄检查坡地、狭窄通道和返回位置。路径不可达时按本模式选择等待、重新规划或放弃目标，并验证不会持续顶墙。
6. 在任务指定的怪物范围内完成行为接入，数值保留来源和单位，只改相关蓝图、实例和动画引用并保存。需要跨怪物复用或运行检查时，按用户指定范围继续。原因：单角色制作不自动授权新增第二个接入对象或启动游戏。
7. 验收覆盖正常循环与抢占：看到/听到目标、最后位置调查、目标消失、路径失败、前摇被击中、连续控制、恢复攻击、死亡取消伤害。对已实现范围记录通过/失败和实拍；尚未实现的巡逻、搜索或飞行分支列为后续工作。

行为表示例（设计模板，不代表所有分支已实现）：

| 模式 | 进入条件 | 退出与抢占 | 验收重点 |
|---|---|---|---|
| 追击/调查 | 有目标或最后已知位置 | 进入攻击范围、记忆过期、受控、死亡 | 绕障、到达后重新决策 |
| 攻击 | 距离/遮挡/冷却满足 | 技能完成、允许的打断、死亡 | 接触帧、去重、取消后不补伤害 |
| 受控 | 硬直或眩晕触发 | 到期或死亡 | 不播放 Idle、连续命中不缩短控制 |

**枪械默认不硬直（2026-09-17 用户规则）**：枪械伤害走 `ColdSteelSkills::ApplyHit` → `UColdSteelStatusModel::ApplySkillWeaponHit`，只有目录条目写 `"hit_stagger": true` 时才用默认倍率；否则以 `UMonsterCombatComponent::ApplyHitWithReactionScale(0.f, …)` 关闭闸门，`ReceiveHit` 只记住攻击者后直接返回——不累加韧性、不眩晕、不切 Stagger、不停止移动、不重播受击片段。近战与技能（各自伤害类型）仍按原倍率造成硬直与击退；新增"能打断怪物的枪"必须显式在目录开这个开关，不能靠改回受击端默认值实现。

**状态跳伤同样不硬直**：流血与灼烧走 `UCombatStatusFormula::Apply`、中毒走 `UColdSteelPoisonComponent::Pulse`，两处都在结算外包 `ApplyHitWithReactionScale(0.f, …)`；伤害类型保持原样（毒/流血 `UCombatDirectDamage`、灼烧 `UFireballDamage`），避免改变 `IsMagic` 判定带来的减伤差异。新增任何持续伤害来源都要走同一条闸门，否则会出现"每秒打断怪物一次"。
| 返回 | 超过活动范围或丢失目标 | 抵达出生点或死亡 | 可达路径、恢复规则、重新感知 |

## 半速游荡与两条发现路径（2026-10-12）

未警觉游荡复用 Idle 行为树任务，持续保留一次目的地与步态相位，到点随机休息；方向偏好和边界回转只影响选点。半速叠乘当前物种/状态速度，不缓存回写 MaxWalkSpeed；墙面和天花板物种沿自身连续支撑路径移动，不塞进地面 NavMesh。选点和群体广播使用共享每帧预算，失败退避，不每帧重寻路。

主动发现、首次受击确认共用锁敌入口，但保留不同前置条件：主动看见按本物种范围/视野/遮挡确认；首次未警觉受击延迟 1～2 秒，连续受击不重置截止时间，期间视觉缓存不跳过反应，同伴明确预警可抢占。确认后以触发者为中心做有限半径、同遭遇区域的空间查询，接收者不转播，防止全图递归警觉；死亡不广播。

普通听觉只给发生地点和短期调查记忆，不能凭声音持续读取玩家坐标。声敏感物种可明确选择枪声直接确认；单持和双持上报同样的声音标签，普通物种仍保留原听觉上限，消音枪另限距离。区域入场只建立共同封门/完成条件，不给整区怪物直接锁敌。确认后的玩家位置追踪、记忆时限、攻击遮挡和控制规则分开处理。 原因：声音触发和空间归属决定听感，重复播放或错误衔接会产生额外声源与断点。

本次 `MonsterWander.cpp` / `MonsterAwareness.cpp` 已接入并构建，未运行验收；详见工程同名开发记录。此节补充原基础树，不继承下文历史运行通过结论。

## 已验证的实现经验

- 行为树独占待机、追击、调查、返回和攻击选择。角色的攻击/受击枚举只记录执行阶段，不再从 Tick 自行追击或重置 Idle；不并行运行另一套 StateTree 决策。
- 共用 MonsterAIController、MonsterBTNodes、MonsterCombatComponent；当前组件通过明确的护士/手脑适配访问执行接口。新怪物扩展适配或抽取接口，不能宣称任意骨架自动通用。 原因：共用控制器仍依赖明确执行接口，骨架不同的怪物不会自动获得适配。
- 控制与死亡优先于攻击和移动。受击取消尚未生效的伤害窗口，停止路径跟随，播放专用受击片段。结束后交回行为树重新判断，弱命中不得缩短未到期的眩晕。 原因：控制状态需要维持既定时长，普通受击不能重启攻击或提前解除眩晕。
- 攻击保持一个权威时钟和命中去重。动画不能成为第二个伤害定时源。保留已接受的接触时刻、嚎叫跳数和死亡布娃娃合同。 原因：用户认可的是具体母版和观感，换成另一版本会改变已有接触或外观基线。
- AI Perception 处理视听；伤害入口同步记忆攻击者。只缓存事件会在目标清空后漏掉持续可见玩家，应从当前视觉感知缓存重新获取。
- 使用 NavMesh 路径跟随，按怪物体型配置 Supported Agents。生成 NavMeshBoundsVolume 时必须建立真实 UModel/Polys/BrushComponent；Build 返回 true 但 Brush 空时范围仍为零。读回非零范围，再验证路径及实际绕墙位移。 原因：刷怪和寻路必须使用相容的身体尺寸，否则可生成的位置未必能够通行。
- 蓝图默认控制器正确不代表关卡实例正确：保存后分别读取 CDO、放置实例和运行中控制器、Behavior Tree 引用。
- 受击骨骼轴不能假设 local X 就是后仰轴；先查看参考姿态，将模型空间的目标旋转轴转换到每根骨骼空间，完成导入；用户要求验证时再查看片段和游戏画面。 原因：骨骼局部轴由绑定姿态决定，local X 不必然等于模型后仰方向。
- 使用隔离角色档案和怪物夹具。近战预期扣血遵循当前防御规则，复活校验当前 MaxHealth；不要以过期固定值误判 AI，也不要直接移除失败断言。 原因：测试输入需要遵守真实产品条件，修改生产规则迁就夹具会改变用户行为。
- 新怪物至少验证真实枪击、控制期限、恢复追击、有效绕墙路径、攻击去重/躲避/打断、死亡和回收。记录实际运行报告日期；历史通过不替代本次回归。

本次基础树未涵盖巡逻、多点搜索、掩体/EQS、飞行或联机验收；后续行为应在同一决策入口下扩展。 原因：统一决策入口能保持行为优先级，基础树未覆盖的能力不能凭复用宣称完成。

## 攻击距离与死亡交接（2026-09-15）

- 用户试用后要求将前轮放大的攻击距离收敛为原始基数的 1.5 倍，并让手脑（用户称首脑）保持原范围。`MonsterCombatTuning::AttackDistance` 对护士、胖子、毒蛆的现有怪物/蓝图/实例距离基数乘 1.5，不在 BeginPlay 重写属性；起手、停步、近战命中和毒蛆弹体行程同步应用。手脑的砸地触发、中心前移、伤害半径、嚎叫半径及对应预警全部恢复原始值，退出这一倍率调整。
- 有死亡片段的胖子、手脑和毒蛆统一在片段时长的 60% 交接布娃娃；采样交接时刻并刷新骨骼后开启物理，不再跳到死亡末帧或等待落地。无死亡片段时沿用原有直接物理或延迟回退。
- 本轮代码与数值说明见工程 `Docs/monster-range-ragdoll-20260915.md`。未进行游戏测试或画面验收，由用户测试。

## 弹反即时打断（2026-09-14）

- 弹反在伤害回调内完成攻击取消、硬直姿态采样和首次带碰撞击退，不能只登记参数等待下一次组件 Tick 或行为树服务。后续位移只消费剩余距离，控制时钟保留完整时长。 原因：动作未正常结束也会离开当前状态，资源占用、费用和待结算结果必须有明确收尾。
- 受击反应的前 0.1 秒为起势；弹反直接采样该后仰姿态，零增量刷新骨骼，并在后续表现采样中保持偏移。普通受击保留起势。 原因：弹反直接进入峰值表现，普通受击仍需起势，两者不能使用相同采样起点。
- 胖子使用专用 `A_FatZombie_Stagger`（0.9 秒），在 BeginPlay 预加载。用户随后要求改善直接切入的僵硬感：从弹反触发节点倒放当前攻击 0.3 秒，再用 0.08 秒过渡接入硬直；倒放与混合由同一受控时钟推进，击退仍立即发生，原 1 秒控制包含倒放。去除胖子倒放阶段的共用 0.1 秒表现偏移，避免一开始跳帧；死亡与后续状态清除待接片段。该修订仍待用户实测，不作为已通过案例。
- 弹反只会在怪物攻击命中入口触发，因此还需对齐可见挥击与伤害时刻。胖子正式动作的右手在约 0.65～0.7 秒挥过，原 1.00～1.18 秒窗口已落到随挥阶段；本轮改为 0.65～0.78 秒，不全局套用到其他怪物。
- 弹反方向在中断前记录；不能复用最近一次伤害方向，因为弹反不一定经过怪物 TakeDamage。伤害回调可能同步改变攻击者状态，返回后必须退出已被中断的攻击分支，避免继续命中或重新显示预警。
- 本轮修改说明见工程 `Docs/monster-parry-response-20260914.md`；未进行游戏测试或画面验收，由用户测试。

## 螺柱攻击节奏与控制（2026-10-06）

M14 强调蓄势和释放的速度差，不能只整段加速。沿当前母版重排完整动作，保留已修好的接触姿态、支撑和金属跟随；动画、命中时刻与状态起点音效使用同一秒数合同。V21 撕咬为 0.5 秒探出、0.25 秒突伸、0.8 秒闭合命中；V22 下砸为 0.35 秒前摇、0.2 秒砸落、0.55 秒命中，并添加 2 秒眩晕和 500 cm 带碰撞击退。后置控制沿现有目标组件执行，伤害回调返回后先尊重弹反取消、无敌及死亡，不能把完全格挡当作控制成功。制作入口与实际保存／构建状态见工程 `Docs/Monsters/SpiralPillarM14BiteV21.md`、`Docs/Monsters/SpiralPillarM14SlamV22.md`；当前修订未游戏测试，不能记为用户已认可。 原因：作者母版与运行网格承担不同用途，保留母版才能重做细节、烘焙和距离档位。

## 自动跨阶与可见模型（2026-09-12）

2026-10-06 M 系列补充：M10/M14/M25 宽体接地改用原生胶囊查询，保留共享过高踏面拒绝、扫掠跨阶与 Mesh 高度平滑；跨阶和导航统一 40 cm。原来的平底盒体不能直接扩大到跨度覆盖多级台阶的身体。支持高度在每次地面移动子步前刷新。M14 使用独立 125/300 cm 导航，不再借用 M10 的 225/450 cm；新增规格要同步保存主地图和随机地牢动态导航模板。源码、后台生产入口和未测试边界见工程 `Docs/Monsters/m-series-ground-traversal-20261006.md`。此修订尚无游戏验收，不能引用下方旧三种怪物的通过数字。 原因：刷怪和寻路必须使用相容的身体尺寸，否则可生成的位置未必能够通行。

- 基础怪物使用 `UMonsterCharacterMovementComponent`，沿用玩家的原生扫掠跨阶；`MaxStepHeight` 与 Supported Agents 的 AgentStepHeight 同步为 40 cm。用户要求跨角色验证时，不同宽度的胶囊分别记录结果。原因：胶囊尺寸影响可通行范围，护士的结果不能覆盖手脑或毒蛆。
- 只将成功跨阶/贴地的离散高度修正补偿到现有 Mesh，以 cm/s 线性收敛；不替换攻击时钟，不额外推进角色。死亡禁用移动后冻结补偿，分离或物理模拟的 Mesh 不再修改；传送清除补偿。 原因：离散高度补偿只负责 Mesh 的表现连续性，继续推进角色或修改已分离、模拟中的 Mesh 会干扰移动和死亡状态。
- 宽胶囊的圆角可能把高台边缘当成地面。采用原生平底接地与踏面高度判定时，射线回退的支持高度用胶囊底部减 `LineDist`，因为 UE `SetFromLineTrace` 保留了原扫掠的 `ImpactPoint`。避免引用正在被 `FindFloor` 改写的候选作为自身高度基准。
- 用正式模型验证上下楼梯、连续与密集矮障碍、临界高度、停止、斜坡、空中落地和死亡；同时检查真实 NavMesh 路径和 Mesh 世界位置曲线。整体平滑不等于逐脚/手掌贴地 IK。重建、运行与本轮结果见工程 `Docs/monster-stair-movement-20260912.md`。

## 死亡期行为树防重入崩服、防卡墙转向与真实位移防太空步（2026-12-09）

- **禁止在行为树执行栈内同步 `StopLogic()`（根治 `UBTCompositeNode::OnNodeRestart` `Array index 0/0` 闪退）**：`UBTService_MonsterKnowledge::TickNode`、`UBTTask_MonsterAction::ExecuteTask/TickTask/AbortTask` 执行期间调用 `RefreshKnowledge()` 触发死亡并同步 `BrainComponent->StopLogic("Dead")` 会当场清空 `InstanceStack` 引发 UE 5.8 `AIModule` 断言闪退。统一使用 `AMonsterAIController` 的 `BTExecutionDepth` + RAII 守卫 `FScopedMonsterBTExecution` + `RequestStopLogicSafe()`（`BTExecutionDepth > 0` 时清黑板并经 `SetTimerForNextTick` + `TWeakObjectPtr` 延后至次帧停树）。原因：该重入路径覆盖全游 `AMonsterAIController` 体系，局部单怪规避无法保护其他怪物。
- **2D/3D Context Steering 防卡墙与目标提前量复用**：寻路受阻或墙角摩擦卡死时由共享 `MonsterContextSteering`（地面 16 向 / 浮空 3D 多向避障记忆）接管局部绕行；远程弹道与延迟 AOE 统一走 `MonsterSpellAim::LaunchAim` / `PredictTargetPosition`（含掩体回退与胶囊墙面夹紧），不各写一套无遮挡硬算提前量。
- **真实水平位移驱动步态与禁止共用基类计时器字段**：怪物 `Chase` 态严禁仅凭 `GetVelocity().Size2D()` 驱动行走动画（顶墙/急转会产生原地太空步），应取 `FMath::Min(VelSpeed2D, Dist2D/Dt * 1.15f)` 经平滑后切 `Idle↔Walk`，并在 `AlignDot < 0.45` 时快速校偏航（如 `540–640°/s`）防止倒退滑行；子类关闭基类守卫（如 `ShouldRunLowSpeedChaseGuard()=false`）时不得继续读写基类被 `Super::Tick` 清零的 `LowSpeedChaseSeconds`，必须使用子类独立计时字段（参考 `ABlueCrystalResearcher::ResearcherLowSpeedSec`）。

## 凹凸地牢 Boss 范围魔法阵水平锁定、专属音频生命周期与零新增贴图精英复用（2026-12-11）

- **大半径地面预警阵与扩散波必须严格世界水平锁定（参考 `ASymbioticHeartBoss` / `ASymbioticMeteorBarrage`）**：在凹凸不平的矿洞地形上，半径 `280–680 cm` 的地面魔法阵与冲击波若按中心单点 `FindBetweenNormals(UpVector, ImpactNormal)` 贴坡倾斜，微小石块法线即可让外圈偏移 `±50–70 cm` 陷入地底或悬空，严重破坏 2D 范围判定可读性；统一开启 `SetUsingAbsoluteRotation(true)` + `FRotator::ZeroRotator`（`Pitch=0, Roll=0`）并抬高至地面 `+12..+16 cm`（扩散波高出静态阵 `2 cm` 防 Z-fighting），联机客机追踪阵对 `FVector_NetQuantize` 做 `VInterpTo(..., 18.f)` 平滑并在锁点瞬间精准贴死。
- **Boss 专属攻击/觉醒/死亡音频绑定状态生命周期与幂等守卫**：持续引导技（如心脏共振）与疾冲投技的专属长音效由 Boss/组件持有 `TWeakObjectPtr<UAudioComponent>` 附着根节点播放，状态打断/取消/死亡时立即 `FadeOut` 杜绝死后余音，并移除每波脉冲的旧占位音防叠音；觉醒破石与死亡碎裂等关键爆裂音效在 `Multicast` 内加本地布尔幂等标记防首帧重复播放，全部纳入 `MonsterPreloadRegistry` 且在 `NM_DedicatedServer` 严格跳过。
- **零额外贴图显存精英派生工作流（参考 `AFreshlyCorruptedResearcher`）**：通过基类（`ABlueCrystalResearcher`）提供虚拟网格/动作/刚体晶骨钩子，派生精英在 Blender 复用既有 NPC 身体材质与怪物晶石头部材质（`+0 MB` 贴图显存），烘焙 `25` 体混合物理资产（人形受击/布娃娃 + 无约束爆裂晶头）并重定向全部战斗动作，实现零代码复制完整继承三招战斗 AI 与平滑状态机。

## 局部 3D 掩码微光、防黑屏体积焰与 1 Draw Call 汇聚 VFX 联机闭环（2026-12-11）

- **3D 空间掩码局部自发光（告别全图色相误亮）**：角色/Boss 脸部焦黑裂隙与异色瞳孔等局部幽光严禁凭贴图色相阈值提取（极易误亮唇缝、正常肤色或发丝）；应在 Blender 按 3D 顶点空间坐标光栅化受侵蚀区域与单眼虹膜掩码，输出独立 2K 流式 `_Emissive`（`never_stream=False`），材质内对 `EyeAdaptationInverse` 做硬钳位 `[0.32, 2.15]` 防暗处爆白。参考实现：`Tools/Monsters/ScorchedFireMage/calibrate_head_textures_and_qa.py`。
- **敌方体积焰/龙息喷向镜头防黑屏基线（`M_DragonVolumeFlame_R2` R8.5）**：大范围高自发光体积火焰迎面喷射时，自动曝光与极近消光叠加会引发全屏黑屏；统一在体积焰材质施加四道门禁：`EyeAdaptationInverse` 钳位 `[0.22, 2.80]` + 近镜头 `35–185 cm` 自发光渐隐 + HDR 软肩上限 `14.0` + `30–145 cm` 近镜头消光衰减。参考实现：`Tools/Skills/fix_dragon_breath_camera_blackout_r85.py`。
- **1 Draw Call 汇聚细丝 VFX 丢包/晚进兜底与多人射线隔离（参考 `AScorchedFireMage`）**：蓄力汇聚蓝线等高频动态特效优先合并为单个 `UInstancedStaticMeshComponent`（极低面 64t 8 棱流线保持 Non-Nanite，材质走视角圆柱菲涅尔软边，组件侧关阴影/RT/DF/Decal 并设 `CullDistance=5500`、`BoundsScale=3.5`，`NM_DedicatedServer` 零创建）；针对 `Unreliable` 组播可能丢包或客机晚进入相关性，客户端 Tick 须基于复制字段 `Motion.Started` 补自动续播与去重兜底。多人场景下地面落点与近战墙壁遮挡射线一律用 `ECC_WorldStatic`（严禁用 `ECC_Visibility` 防止队友/弹道截断）；`AUnknownHumanoid` 派生首领须在 `MonsterCoreStats::Get` 补显式 CDO 分支、纳入 `MonsterAIController` `OmniSight` 及 `MonsterPreloadRegistry::GatherQuarryCavernPaths`。
- **攻击间隔近身防太空步与矿工子类换 Tag 五点清查（2026-12-13，参考 `ACrystalCorruptedMiner`）**：
  - `StoppingRange` 在攻击冷却/Recovery 期间（`!AttackCooldownReady()`）**不得小于就绪停步距**（如就绪 `BaseDist-45`、冷却 `BaseDist-30`），防止怪物在 `0.7–0.9 s` 攻击间隔内反复收到微距移动指令导致贴脸原地踏步；客户端 VFX 公告板相机取位须遍历 `GetPlayerControllerIterator()` 优先取 `IsLocalController()`，禁止无条件 `GetFirstPlayerController()`。
  - 矿工派生子类若在构造中移除父类 `MinerZombie` Tag（如改为 `CrystalCorruptedMiner`），必须同步补齐 **5 处跨系统白名单**：① `NurseZombie::EnsureSharedHumanoidAudioLoaded()` 排除通用 `S_Humanoid_Attack` 重叠音；② `HolyLightTargets::IsZombie()` 圣光亡灵克制；③ `MonsterToughnessProfiles::SpeciesOf()` + `monster-toughness.json` 韧性档位；④ `HumanoidKnockdownComponent::IsMinerCorpseOwner()` 矿工尸体接地；⑤ `MonsterCombatComponent` 名称与攻击调度。
