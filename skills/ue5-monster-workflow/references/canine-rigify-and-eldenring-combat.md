# 四足犬科 Rigify 模板、法环式战斗与 `AWolfMonster` 子类避坑规范

> **第一条（FPSGAME）　文件位置与引用路径。** 先从[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)定位对应入口；本模板以森林狼 `AForestWolfMonster`（`/Game/Monsters/ForestWolf/**`，跨盘源索引 `SourceAssets/ForestWolf/README.md`，工具链 `Tools/Monsters/ForestWolf/`）为四足犬科标准母版。

---

## 1. Blender 5.1 Rigify `animals.wolf` 骨架与建模红线

1. **禁止弧形弯折关节**：四肢肘/膝/腕/跗关节必须保持严格解剖平面折弯与硬骨杆分段权重；禁止在关节囊大范围使用平滑/拉普拉斯权重扩散，否则步态与小跑会出现橡胶折腿和肩臀凹陷。
2. **口腔与材质槽洁净**：
   - Meshy 原模闭嘴或黏连口腔必须重建独立可开合下颌、牙床与舌体（`OralTeeth` 独立材质槽），并在飞扑/撕咬高峰帧张颌增强 1P 压迫感。
   - **禁止尾部遗留无材质白色 FurCards 面片**：收敛为 2 槽纯净材质（`Body` + `OralTeeth`），3 级 Non-Nanite 显式 LOD（如 `25,784 / 13,983 / 7,199` UE verts），骨骼模型绝不启用 Nanite。
3. **非匀速发力与脚底锁定**：
   - 待机、眩晕、受击硬直期间着地足必须零漂移锁定，严禁整身均匀滑动。
   - 奔跑、攻击与死亡动画严禁线性均匀插值：必须构造「蓄力预压 → 爆发加速 → 惯性缓冲」节奏曲线；奔跑循环严禁引入侧向净漂移导致 AI 边跑边拐步校准。
4. **死亡交接（Scheme X → `M14SoftBodyDeath`）**：
   - 弃用僵硬刚体平倒，采用非匀速有重力塌落感的死亡起手动画（`A_ForestWolf_Death`）平滑交接项目连续软体尸体（`M14SoftBodyDeath` XPBD 笼体），兼顾头部坠地重量感与零僵硬抽搐。

---

## 2. 第一人称可读攻距、艾尔登法环三招近战与穿身飞扑

1. **第一人称近战可读攻距（+25% 标准）**：
   - 避免怪物紧贴镜头穿模出招导致玩家看不清起手动作：常规犬科近战触发/停步距离提升至可读区间（森林狼 `255 / 280 cm`，并配合 `UEntityContactSubsystem` 包络感知攻距与客户端 `HeadCamShield`）。
2. **艾尔登法环风格三招近战组合**：
   - 以 `ER_DoubleSnapBite`（二连咬击）、`ER_RearSlamStrike`（后撤前扑重砸）、`ER_DashCarveBite`（疾奔横切撕咬）取代呆板原地啃咬，原有旧近战动画保留在包内作兼容/回滚资产不删除。
3. **穿身弧线飞扑（`AttackPounce`）**：
   - 起跳时向 `UEntityContactSubsystem` 申请 `FPawnPassthroughLease`，仅豁免目标 Pawn 体积、严禁关闭 `ECC_WorldStatic/WorldDynamic` 硬表面碰撞（防穿墙穿柱）。
   - 抛物线越过并落在目标身后，避免旧版贴脸撞停导致空中急刹断弧；起跳前叠加硬表面射线校验确保不会扑入障碍物内部。
4. **AI 防卡死寻路**：
   - 全量接入 `IMonsterAIContract` + `MonsterBTNodes` 防卡死/零发呆寻路，禁止奔跑状态机与朝向插值打架引发「跑一步停顿拐一下」。

---

## 3. `AWolfMonster` 派生子类 6 项高发排雷清单

新建继承 `AWolfMonster` 的犬科/四足子类时，收尾前逐条必检：

1. **`MonsterCoreStats.cpp` 派生类匹配次序**：`Cast<AForestWolfMonster>` 等子类判定**必须排在父类 `Cast<AWolfMonster>` 之前**，否则会被旧狼兜底分支静默吞掉导致三围（HP/ATK/DEF）全错。
2. **`AWolfMonster::Mouth()` 骨架名与专服兜底**：Rigify 骨架头部骨骼名为 `head`（旧狼为 `Wolf_-Head`），须按顺序兼容两套骨名；且在 `NM_DedicatedServer || GetNumComponentSpaceTransforms() == 0` 时必须走 Actor 局部解析吻部坐标兜底，严禁空骨骼返回脚底原点。
3. **主客机时钟对齐与 `NetworkStateStarted > 0` 守卫**：凡比较 `ServerClock - NetworkStateStarted` 同步扑咬/变招进度的逻辑，双端统一取 `GameState->GetServerWorldTimeSeconds()`，并强守卫 `NetworkStateStarted > 0.0` 防晚加入/同包乱序算出超大年龄跳过招式。
4. **近战变体枚举必须用 `ReplicatedUsing`**：如 `ActiveMeleeVariant` 必须绑定 `OnRep_ActiveMeleeVariant` 并在父类 `OnRep_State()` 先到达时幂等切回正确法环招式 Clip，防止客机永远只播第一招。
5. **`OnAttackLanded` 五重守卫**：命中回调必须完整守卫目标免疫态、骑乘状态、击倒态、`RecordKnockback()`（通知统一兜底击退器跳过重复叠加）以及怪打怪/友军目标边界，飞扑落点叠加硬地板射线防悬空穿地。
6. **URO 与专服纯视觉预载拆离**：开启 `bEnableUpdateRateOptimizations = true`；在 `MonsterPreloadRegistry` 中将纯视觉网格/动画/贴图收拢到 `bIncludeVisuals`（`NM_DedicatedServer` 跳过），避免专服空载显存。
