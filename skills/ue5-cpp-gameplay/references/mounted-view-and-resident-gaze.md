# 骑乘视点与交谈注视

调节骑乘颠簸时，先拆出角色根节点继承的动画马鞍位移和视点额外的步态平移、旋转。在马网格局部坐标处理步态部分，再把补偿应用到渲染视点，可保留地形升降、跳跃和骑手接触。脚镫、武器和角色控制朝向沿用原姿态。转身、上下马等阶段切换时重建视点基准。

步行贴近坐骑的镜头防穿模：马匹保留原中心主胶囊维持栏门、坡面与导航净空，前后躯使用 `ECC_WorldDynamic` 辅助胶囊（只阻挡 `ECC_Pawn` 与 `ECC_Camera`，关闭导航影响与重叠事件，避免干扰 `ECC_Pawn` 对象型战斗检索和 `ECC_Visibility` 交互射线）；头颈相机胶囊附着在 `neck_02`/`head` 骨骼时须按 `RefSkeleton` 骨骼绝对缩放归一化半径与半高，防止导入缩放导致巨型碰撞体。本地第一人称防穿模在 `UpdateCamera` 采用先 Restore 再 Clamp 的方式连同绑定手模一起位移，离开障碍时平滑回弹，初始穿透时做带背墙保护的推离；相机被压回自身躯干附近时共用 23/28 cm 迟滞隐藏本人躯干，防止后退反穿自己胸膛。召唤与牵马停步距离按马匹真实纵长采用方向感知椭圆（正前大于侧方），入场淡入期同步截停并在到达侧偏停靠位后自动待命。

共享场景中按交谈者独立展示朝向时，让直接商店入口、普通对话与关店离场操作使用相同的本地目标生命周期。游戏线程采样摄像机，动画线程用值快照在原待机上叠加有限的颈、头和眼部修正；分体头部先跟随身体姿态。没有独立眼骨时使用头颈解决朝向。骨索引按骨架与 LOD 缓存，非交谈角色跳过注视求解。

## 凹凸地形与台阶防东倒西歪（R48 通用模式）

- **四足贴地平面拆分俯仰与侧倾**：在胶囊内取 `±32 cm` 宽基线 5 点加权拟合平面，分别计算俯仰（`≤3°` 死区、`3°–14°` 缓升、`≥14°` 满贴合）与侧倾（`≤8°` 零倾角交由四肢 IK 吸收、`8°–24°` 三次缓升、`≥24°` 保留 `12°` 抗重力直立偏置），再用帧率无关指数平滑过滤倾角（`7.5–13.5 /s`）与世界高度（`8–18 /s`，限滞 `±28 cm`），并按实际偏移量驱动单蹄 `TwoBoneIK` 贴合；骑手 `ViewSeatCorrection` 需剥离地面拟合偏置与倾角，避免镜头重复晃动。
- **双足玩家网格阶梯平滑与足部防抖**：在 `UFPSCharacterMovementComponent` 中按增量方式将既有 `StairVisualOffset` 镜像到本机玩家 `GetMesh()`（非骑乘/非蹲伏），保持身体与镜头同速平滑上阶；`FPSBodyGrounding` 在跨阶梯沿（`SpanZ >= 8 cm`）扶正法线、增加脚踝 `5°` 微凸死区与 `±16°` 侧倾上限、摆动脚淡出倾角，并按支撑权重与 `2 cm` 死区过滤 `PelvisZ`。

## 骨骼蒙皮坐骑装备与 CPD 显隐（R52b 模式）

- 马具等可动部位挂件优先制作为共享坐骑主骨架的蒙皮 `USkeletalMesh`（`SetLeaderPoseComponent` 实时跟随肩、胯、耳、马镫骨骼），全部材质槽开启 `MATUSAGE_SKELETAL_MESH` 与 `CPD[0]` 溶解淡出同步，避免刚性插槽穿模或脱节。
- 坐骑底模自带旧马鞍/马镫/胸领时，直接在底模材质接入 `CPD[1]`（`HideOriginalTack`）零新增贴图遮蔽重影，装卸装备同步写 `SetCustomPrimitiveDataFloat(1, ...)`。

## 马厩卡阻防原地踏步与低耗判定（R54 模式）

- **2D 脊柱线段走廊替代每帧物理扫描**：马体呈纵长形（臀 `-85 cm` 到胸口 `+105 cm`），用 2D 点到线段距离检查前向走廊（`+80..+205 cm`、半宽 `112 cm`）与候选漫步直线净空，零 PhysX 开销；在移动/转向中以错峰 `0.25 s`（4 Hz）检查阻挡与实际位移，陈列马前向 `ClearBody` 缓存为 `0.20 s`（5 Hz）。
- **短暂尝试即停步冷却**：陈列马遇阻最多尝试 1 次（静止挡路马重选避让点、移动挡路马静候 `0.65 s`），失败即 `StopMovementImmediately()` 并进 `6.0–9.5 s` 冷静期；跟随马被真实马阻挡约 `1.25 s` 即停步且禁用反复倒步抖动（召唤近距直接就地停稳，普通跟随以 `0.65 s` 低频观察前路腾空或主人位移超 `2.6 m` 再恢复）。
- **真实位移速度门控步态**：非骑乘 AI（含联机客机通过复制的 `Leader`）按 `min(VelocitySpeed, SmoothedActualDisplacementSpeed)` 驱动步行动画，物理顶住无位移时立即切回静立待机，杜绝原地踏步。

## 战马扬蹄甩落与跨栏跳跃去滑行（R53/R54 模式）

- **纯矢状面四肢解剖约束（零离面扭转）**：重制战马扬蹄（`A_Warhorse_Rear`）与跨栏跳跃（`A_Warhorse_HurdleJump`）时，四肢屈伸严格限制在矢状面（离面扭转 `0.0°`），消除前腕反向折弯与飞节外拧；跃顶前后蹄同步高折（`73–77 cm`）并在腾空期将 `ClearBody` 胶囊下沿上提 `+24 cm` 防擦栏急停。
- **生命归零甩落一气呵成与背墙保护**：战马归零经 `0.18 s` 急刹滑移进入扬蹄，骑手叠加后仰拉缰 IK，脱鞍 `0.16 s` 内对齐抛飞朝向并直接切入 `UPlayerKnockdownComponent` 腾空仰落段（`0.18→0.56 s`）与 `0.58 s` 砸地帧（消除空中直立端枪与落地二次假摔）；脱离期间忽略前后躯辅助胶囊并执行 `94 cm` 背墙退让扫掠（`PushClearOfBackWall`），Simulated Proxy 同步切 `MOVE_Falling`。
- **跳跃落地动静分流根除站姿溜冰**：复制 `bMovingLanding`——移动态触地仅播 `0.16 s` 动态屈肢缓冲（`f30→f37`）即 `0.18 s` 混回 `Canter/Walk`（消除 `3.48 m` 站姿滑行），仅原地跳走完整收势回待机；起跳首帧保持 `ViewSeatCorrection` 连续插值避免 1P 视点瞬断。

## 战马起步/步行步态解耦、上下马防扭转与 1P 骑马 ADS 稳像（R55–R60 模式）

- **全等级步态解耦与起步过渡（R55/R60）**：禁止用硬编码绝对速度阈值从 `Walk` 切 `Canter`（升级/马具加速步行会直接顶掉步行动画或在松 `Shift` 后卡死疾驰）。骑乘态**仅由复制 `bRiddenCanter`（按 `Shift`）或 `IsRetreating()` 进入奔跑**，退出阈值按 `ExpectedWalkSpeed()*1.24` 动态缩放，中途松 `Shift` 立即取消 `A_Warhorse_RunStart`；起跑走 `Idle/Walk → RunStart (0.80 s) → Canter @ ph=0.65`（跳跃落地直入 `0.42`），减速 `Canter/RunStart → Walk` 用 `0.30 s` 融合。步行速度随敏捷柔和缩放（`158–236 cm/s`），将 `马蹄 +12%` 与全敏捷倍率留给 `Shift` 疾驰。
- **四足步行生物力学与世界空间蹄底角约束（R60）**：`A_Warhorse_Walk` 步幅与代码步频 1:1 绑定（`1.62 m / 0.90 s = 180 cm/s` 零滑步），并在世界空间直控四蹄底平面角 `sole_pitch` 与趾尖滚转轴（`0°` 下肢离面扭转）：落蹄轻触 `+2.7°/+3.5°`（禁 `+17°..+21°` 仰趾脚跟拍地）→ 满支撑 `0.0°` 贴平（`MinZ ≥ +0.2 cm`）→ 趾尖滚转翻蹄 `-29°..-33.5°`（零插地）→ 摆动柔垂离地 `5–10 cm`、前腕 `-56.8°..-8.6°` 柔曲且提前折腕、后飞节峰值收敛至 `+71.7°` 防鹅步。
- **男女上下马过鞍零扭转与马鞍/脚蹬双档自适应（R57/R58）**：
  - `AStableRidingHorse::Stirrup` 与 `UHorseRiderComponent::RiderRoot` 按既有复制位 `EquippedTackMask & (1<<1)` 自适应切换骑兵马鞍蹬位（`+11.5 cm` 座高）与无鞍默认蹬位（`+9.0 cm` 座高）；`TackVisuals` 创建时同时关闭 `bAffectDistanceFieldLighting` 与 `bReceivesDecals`。
  - 过鞍挥腿段以骨盆参考帧做平行输运零扭转膝极向量与二段式高弧过鞍（`cantle_clr ≈ 20 cm`），配合 `pel_roll = -sgn * 22°` 正确侧倾符号，把髋轴扭转从 `146°` 压至 `≤36°`；坐姿侧后 `±155°` 瞄准均匀分摊至 `spine_01..04`（`76%/52%/28%/10%`），保持 `spine_05 + 双臂 + 枪械` `0°` 瞄准保真；`FFixedHorseTransferNode` 仅对 `clavicle_l/r + 臂 + ik_hand_root` 淡出 `ArmWeight`。
- **第一人称骑马弓/枪 ADS 零延迟稳像与视弹同源（2026-12-13）**：
  - 1P 下禁止仅在 `CalcCamera` 叠加 `SaddleViewCorrection`（会导致 1P 视模/瞄具/射线读取未稳像的 `FirstPersonCamera` 而视弹脱节）。必须在 `UpdateCamera` 的 `Exp(-18*Dt)` 之外先 `RestoreFirstPersonCameraOffset` 再零延迟直写 `ApplyFirstPersonCameraOffset` 到 `FirstPersonCamera`（并取消 1P `CalcCamera` 重复叠加），且在 `ApplyState` 补齐 `Ride->AddTickPrerequisiteActor(Horse)` 与 `Pawn->AddTickPrerequisiteComponent(Ride)` 消除同帧/跨帧滞后。
  - 1P 弓（`Bow->AimAlpha()`）或枪 ADS 下锁死基准鞍座 `RestSeatLocal` 100% 抵消 `Idle/Walk/RunStart/Canter` 起伏、`EyeBob`、`SeatedViewOffset` 与 `RideMotionRotation`（保留受惊扬蹄告警），本机偏移 `≤18 cm` 远小于服务端 `150 cm` 校验容差，单机与联机客机着弹点 0 偏差。
- **骑马输入失焦防卡键**：`MoveForward` / `MoveRight` 中的 Win32 `GetAsyncKeyState` 物理键防卡保护必须在 `Ride->Active()` 分支之前执行，且 `UHorseRiderComponent::UpdateInput()` 在 `!Allowed`（失焦/开菜单/显示鼠标）时同步清零 `Axes` 与 `bCanter`。
