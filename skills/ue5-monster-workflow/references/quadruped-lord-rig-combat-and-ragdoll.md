# 四足领主刚性骨杆、空壳封洞、障碍校验与侧倾防撑地布娃娃规范（`AshenHornbearer` 沉淀，`2026-12-22`）

> 适用范围：四足/鹿马型中大型怪物与领主首领的 Blender 蒙皮拓扑重建、侧倾倒地 Chaos 布娃娃、近战/绕背/冲刺攻距闭环及全怪物障碍防穿伤排查。源码与管线真源：[AshenHornbearerLord.cpp](../../../Source/FPSGAME/Monsters/AshenHornbearerLord.cpp)、[AshenHornbearerAttacks.cpp](../../../Source/FPSGAME/Monsters/AshenHornbearerAttacks.cpp)、[MonsterRagdollPhysics.cpp](../../../Source/FPSGAME/Monsters/MonsterRagdollPhysics.cpp)、[MonsterTargeting.cpp](../../../Source/FPSGAME/Monsters/MonsterTargeting.cpp)、[step1_rebuild_ashen_hornbearer_blender.py](../../../Tools/Monsters/AshenHornbearer/step1_rebuild_ashen_hornbearer_blender.py)。

## 1. 四足刚性骨杆蒙皮与 Meshy 空壳封洞门禁

1. **禁止对四足长骨做全局高斯/拉普拉斯权重扩散**：四足动物的前臂/掌骨/胫骨/跖骨中段与蹄壳必须保持 **`1.000` 单骨刚性蒙皮**，仅在真实解剖骨节处保留 `±2.0–6.2 cm` 的窄 Hermite 过渡带（对齐 `SK_StableWarhorse`）；否则运动时整根骨杆会出现橡胶弧形弯折。
2. **高亏格空壳封洞与外法线硬门禁**：修复 Meshy 镂空躯体时，先剥离内部非流形薄片，再执行无边数上限 `holes_fill(sides=0)` + 扇形封口回退，并在外皮内侧 `2.8–3.8 cm` 构建同材质/贴近外层 UV 与权重的防透水密内芯；**严禁**对高亏格含毛发/织物躯壳无条件调用 `recalc_face_normals`（易整片外皮内翻），改为仅将新增封口面按原邻接面缠绕方向对齐，并强制校验 `open_edges == 0` 且 `torso_outward_pct >= 88%`。
3. **垂坠礼幡/丝带重感物理**：头角或高位细长饰带（如红丝带 Verlet 链）必须施加渐进重力与高阻尼（如 `-2800 → -3700 cm/s²`、`drag_rate ≈ 9.8`）、低频缓摆并硬限单步位移与下垂锥面顶帽（常规 `dir.z ≤ 0.06` / 冲刺 `≤ 0.16`），防止高速转向或跑动时在头顶轻飘抽搐；热路径骨骼索引须在初始化阶段预缓存，严禁每帧 `FString::Printf` 拼骨名查表。

## 2. 真侧倾倒地死亡与 Chaos 防“鹿角三脚架”布娃娃

1. **真侧倾倒立摆死亡动画**：四足大型怪死亡严禁原地折叠四腿下蹲，应以评估态网格贴地为准做单侧大跨度倒立摆翻倒（下侧双腿等长圆弧外滑不折断，上侧双腿悬空随倒后错峰坠地，头颈带重力惯性滞后砸地）。
2. **Chaos 布娃娃避坑（UE 5.8）**：
   - 宽大突伸刚体（如巨型鹿角 `antler_l/r`、胸前刚性挂牌）进入死亡布娃娃时，必须通过 `FBodyInstance::SetShapeCollisionEnabled(..., ECollisionEnabled::QueryOnly)` 卸除物理碰撞（保留射线命中，且不得对子刚体误调导致失效的旧整体开关），避免鹿角充当硬三脚架把尸体支离地面；
   - 侧滚倾倒扭矩轴须按右手定则取 **`RollAxis = Up × ImpulseDir`**（符号反了会把尸体反推扶正）；
   - 尸体冻结休眠门禁须同时校验 `FindSupport` 与 **`FindGround(pelvis)`** 防止悬空早冻。

## 3. 近战/绕背/冲刺攻距闭环与全怪物卡障隔墙伤害铁律

1. **绕背招式转向预算与正前普攻朝向门禁必须对称**：
   - 凡支持侧后绕背优先触发的招式（如 `Dot < 0.25` 优先触发的 `SpinHindKick`），其起手旋转窗口必须具备足够角速度预算完成完整 `180°` 对齐（如 `0.42s × 440°/s ≈ 184°`），并在攻击窗内保持可击碎玩家冰墙（`IceWallCombat::ApplyMelee`）；
   - 仅正前方生效的普通近战在近身非贴脸区（如 `Dist > 115 cm`）必须加朝向门禁（`Dot >= 0.40`）并配匀速清晰转身（如 `FaceMonsterCombatTarget` `340°/s`），否则目标绕到背后时会连续触发必空挥；
   - 冲刺触发急刹重击的距离（`ChargeTriggerImpactRange`）须按重击前摇时长收紧（如前摇 `0.34s` 时设 `205 cm` 搭配 `315 cm` 命中半径），确保高速移速目标在前摇结束前不会跑出挑飞圈。
2. **卡障冲刺与范围索敌零穿墙铁律**：
   - `MonsterTargeting::GatherAreaOpponents` 必须严格校验水平/球面半径，严禁无视距离全图拉取玩家进入候选集；
   - 冲刺/飞扑/抓取/范围技能必须同时具备：① 通道/走廊胶囊预扫与 `HasUnobstructedCombatSight` 视线遮挡校验；② 撞击不可通行障碍（`BlocksMovement`）时立即归零冲刺速度并完整清理火带/特效/状态锁，杜绝模型被墙卡死却在远端凭空出伤。
   - 对城防/NPC/玩家统一使用 `VillageDefenseCombat::Aim` 与 `ContactBody` 计算真实贴体距离，避免中心距与体积半径混用造成贴脸发呆或远程空挥。
