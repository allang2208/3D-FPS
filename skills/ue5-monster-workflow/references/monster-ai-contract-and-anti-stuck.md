# 怪物默认防卡死 AI 契约与多状态机安全规范（`IMonsterAIContract`，`2026-12-13`）

> 适用范围：所有新旧地牢与野外怪物/精英/首领的寻路防卡死、状态机转换、技能冷却与联机动画/性能安全。源码真源：[IMonsterAIContract](../../../Source/FPSGAME/Monsters/MonsterAIContract.h)、[AMonsterAIController](../../../Source/FPSGAME/Monsters/MonsterAIController.cpp)、[MonsterPursuitNavigation](../../../Source/FPSGAME/Monsters/MonsterPursuitNavigation.cpp)、[MonsterContextSteering](../../../Source/FPSGAME/Monsters/MonsterContextSteering.cpp)、[MonsterTargetReplacement](../../../Source/FPSGAME/Monsters/MonsterTargetReplacement.cpp)、[CombatStatusFormula](../../../Source/FPSGAME/Combat/CombatStatusFormula.cpp)。

## 1. 新怪物零硬编码默认接入基座

1. **必须实现 `IMonsterAIContract`**：任何新增怪物/精英/Boss 实现该纯 C++ 接口并接入 `UMonsterCombatComponent`，即可零修改自动继承四层防卡死寻路、友军透明索敌、冰冻/石化/破韧/弹反打断与脱战回血，禁止在 `MonsterAIController` / `MonsterBTNodes` / `MonsterCombatComponent` / `MonsterParryReaction` 叠加新的硬编码 `Cast<ANewBoss>` 分发链。
2. **控制器与必备组件兜底**：
   - `AMonsterAIController` 构造与 `OnPossess` 自动兜底加载 `/Game/Monsters/AI/BT_Monster`，无需每类怪手写重复加载；
   - 地面/大型怪物须挂载 `UMonsterCharacterMovementComponent` 与 `UFPSStatusReplicationComponent`，并在 NavMesh 查询回退至 `GetDefaultNavDataInstance`；宽体怪（胶囊半径 > 38 cm，如撑梁怪/工头/宝箱蛇）须显式绑定 `HandBrain (62×204)` NavProfile，避免在默认狭窄网格被判无路可走。

## 2. 四层防卡死寻路与 Context Steering 铁律

1. **禁通道混用与拐角误停**：
   - `MonsterContextSteering` 全量射线/探测须使用物理阻挡通道（排除触发器/水体），悬崖探测起点按洞顶低矮余量钳位防止穿顶，ORCA 避让排除尸体与敌方并附加贴身硬危险，局部绕行点必须投影回 NavMesh；3D 飞行怪须具备后撤与下潜逃逸分支防止顶死洞顶。
   - 追击收敛距离必须扣除胶囊半径与合理高差阈值（`≤220 cm`），拐角处结合 Detour 走廊剩余距离跟踪防止中途误判 `AlreadyAtGoal` 停步；切目标时立即清空 `DirectSteer` / `Bypass` / `SteerMemory` / `LedgeOverride`。
2. **不缩死大型 Boss 射程与零周期闪回**：
   - `MonsterBTNodes` 的同高差停步修正禁止把大型 Boss 或默认分支的攻击半径错误压成 40 cm；追击过渡避免周期性瞬闪回 `Idle` 打断跑动动画。

## 3. 多状态机/多技能防卡死与判定边界

1. **起手即提交冷却 & 打断清未发射投射物**：所有蓄力/高危技能必须在**进入起手态时**即提交冷却（严禁仅在收招提交，否则被眩晕/冰冻/弹反打断即形成 0 CD 无限复读）；被打断或死亡时必须同步销毁已挂载未发射的投射物/警报环/晶锥。
2. **打断路由统一 & 反应锁防穿透**：
   - `CombatStatusFormula::InterruptOwnerActions` 统一转发至 `UMonsterCombatComponent::InterruptOwnerAttack`，保证全部 Boss/精英受冰冻/石化/破韧时立即收敛当前技能、释放 `bReactionLocked` 并在二阶段/破土/冲锋切换时防状态抢占；
   - 远程/AoE/冲锋/冲击波伤害统一校验视线（`LineOfSight` 防穿墙）、高差窗口、友军豁免与玩家闪避无敌帧。

## 4. 联机防冻帧与 60 Hz 热路径优化

1. **严禁客机停在 `SetPlayRate(0)`**：冰冻/石化等短控结束或经 `OnRep` 恢复时，务必还原动画播放倍率并避免短控打断链内重复 `ForceNetUpdate()` 造成带宽尖刺。
2. **60 Hz 决策热路径零堆分配**：高频调用的 `SelectReadyAttack` / `HasMeleeSight` 须加 80 ms 结果缓存、采用固定栈容器零堆分配，并在组件侧缓存 `CachedStatus` 指针替代每帧 `FindComponentByClass`。
