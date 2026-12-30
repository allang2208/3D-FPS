# 怪物标准工作流 · 默认战斗接入

用户只说「按照怪物标准工作流开发」「做一个新怪并接入游戏」或将已有角色转成战斗怪物时，默认实现下列四项。普通怪、精英、领主、首领和换模变种都适用。用户单独要求资产、预研或只改某一招时按指定范围处理。已有特种怪通过原系统实现同等约束，避免叠加第二套驱动。工程根由 `FPSGAME.uproject` 定位，下文源码路径相对于 `Source/FPSGAME`。

**持续近战属于默认接入范围。** 确定角色和招式定位后，按[近战垫步与接触判定](monster-melee-footwork.md)联动处理第 1 至 4 项。逐个确定近战动作的位移来源、各段接触时钟、可起手距离和范围技锁定点。按真实距离补步，给正常后退施加压力，并保留横移、离圈和条件续招失败的空间。

## 1. 体积互斥

- 区分移动胶囊、活体互斥包络、受击查询形体和相机防穿透。根据原点、朝向、实际网格与游玩缩放在 `Movement/EntityBodyContact.cpp` 的 `UEntityContactSubsystem::BuildDefaultProfile` 配置重量、纵横方向节点及竖向区间，调用 `RecomputeBroadphase`。长躯干分胸、腹、臀，突出头颈或肢体用合适的骨骼相机护盾。命中形体覆盖简单及复杂查询。不要靠放大寻路胶囊代替。
- `UMonsterCombatComponent` 已负责胶囊纪律、注册和 Tick。先装好骨架再让组件开始注册。死亡、回收和销毁都要解除互斥。只有明确允许穿越的动作才使用有界通行租约，结束与打断都要安全恢复。
- 普通攻击前移和不穿人的突进每步调用 `ClampMeleeLungeDelta` 并走物理扫掠。按实际位置计算后续行程。卡住、落差、束缚时不补移，不传送。

## 2. 智能寻路和巡路

- 默认地面怪接入 `Monsters/MonsterAIContract.h`、`UMonsterCharacterMovementComponent`、`UMonsterCombatComponent`、`AMonsterAIController`、`BT_Monster` 与 `PlacedInWorldOrSpawned`。配置眼高、感知、记忆、巡游半径、追击与回家范围。使用原有的 `TickWander`、`MonsterBTNodes.cpp`、`NavigateTo`、`MonsterPursuitNavigation.cpp`、局部绕障、上下文转向和卡住恢复。攻击、受控、死亡都要释放各自路径，结束后刷新知识。禁止在角色 Tick 再开一套追击决策。
- 复用适配体型的 NavAgent，胶囊、SupportedAgents、地图导航与 F6 落点一致。大体型按需使用 `ConfigureWideBodyStairs`。近身遮挡由 `HasMonsterCloseSight` 否决假到达，视线穿友军但不能穿墙，保留目标高差门槛。飞行、爬行、固定怪按其移动能力落实同等感知、通行和回退，说明不适用项。

## 3. 标准攻击距离

- `Monsters/MonsterCombatTuning.h` 给出未缩放基础档。短爪/徒手用 `UnarmedMeleeRange`，单手工具用 `ToolMeleeRange`，长柄用 `LongMeleeRange`。只应用一次 `AttackDistance`。物理位移、弹道、法术范围、AoE 半径和包络都是实际厘米。
- 把 AI 停距下限、起手、接触距离和实际位移分开建模。使用 `ComputeMinCombatStopRange`、`ComputeEnvelopeAwareHitReach`、`ComputeEnvelopeSurfaceGap` 和目标碰撞体。有效停距不小于互斥下限，并在可起手距离内留出刹车余量。按当前动作实际可达性决定起手，在可移动状态下起手后应能覆盖静止目标。突进只计到接触帧可获得的行程。路被挡或束缚时退回原地有效距离或继续寻路，不能停在空挥点。
- 以服务端动作时钟跨帧触发。每击每目标独立去重，单击接触段不可重复扣血。区域伤害、视效、音效取同一实际落点；高差、遮挡、盾反、免疫和受击后状态都在应用控制前处理。群攻不只处理首仇恨。冷却在权威端结算，受控或死亡取消未触发事件。

## 4. 提前量

- 每种攻击分别确定取样时刻、命中帧、锁向、最大偏移和转速。取 `MonsterTargeting::ContactBody`、目标水平速度和实际命中所剩时间。近战与定点攻击用 `MonsterSpellAim::PredictTargetPosition`，冲锋、飞扑用 `InterceptPoint2D` 与本招位移曲线，弹道用 `LaunchAim`。起手前可有限追踪，锁定后不持续转弯吸附。近身瞬发按实际剩余时间收敛到零。
- 保存本次攻击目标弱引用，不能因感知更新换人。要检查预测线、扫掠通道、顶空、地面与落点。完整预测被挡则按全量、半量、直接瞄准回退。无法通行时取消或回到寻路。提前量可用于决定起手、有限转向或预警落点。锁定后保持承诺的方向和区域，伤害只在真实接触几何或已公布的范围内结算。客户端依靠动作序号与服务器时钟还原，晚加入不补播伤害。

## 配套交付

同步处理 F6 怪物生成及旧序列化条目、预加载、打包引用、种族、等级防御、韧性、受击/控制、死亡及奖励。交付中给出四项的实际入口、距离、冷却和未覆盖项。涉及近战时一并说明垫步、各段接触和收步、范围锁定以及已有专属驱动的处理。按用户规则不自动启动游戏或验收。示例可读 `Monsters/GrizzlyBearMonster.cpp`、`Monsters/GrizzlyBearCombat.cpp` 和 `Movement/EntityBodyContact.cpp`，按新物种重新计算参数，不照搬灰熊数值。
