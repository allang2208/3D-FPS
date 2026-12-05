# 副手盾牌、统一近战格挡与主手避让开发规范

**第一条（FPSGAME）　文件落盘与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)，再读写制作源、正式包、回执与恢复位置；游戏内资产使用 `/Game/...` 包名，制作脚本从工程根或已登记源根解析相对路径。

本参考沉淀自 `WoodenBuckler` 副手木盾全套系统（模型/1P+3P 动画/盾牌猛击与冲撞各 7 专精节点/4 阶段池化特效/`UMeleeGuardComponent` 通用格挡与弹反），适用于后续盾牌扩展、单双持近战格挡及副手快速近战避让。

---

## 1. 统一多武器格挡与弹反合同（`UMeleeGuardComponent`）

- 统一承接 `TwoHandedSword` / `Warhammer` / `KukriSingle` / `KukriDual` / `KukriShield` / `Shield` 六类宿主，严禁在单把武器上复制独立的伤害截断或弹反计时器。
- **权威判定边界**：
  - 显式不可格挡伤害黑名单（直伤、毒素/脓液、生存扣血、法术/AOE 弹道）直接穿透。
  - 前向 `110°` 半角格挡扇区（防背刺格挡）、弹反前向扇区 + 远程客机有界 RTT 补偿（`≤ 0.12 s`）。
  - 格挡耐力按单持/双持/副手盾倍率计算；耐力不足破防时按已付耐力比例折算当次减伤，由 `UPlayerGuardBreakComponent::Apply` 单点驱动破防硬直与播音（防二次触发）。
- **四路音效分流**：刀剑普通格挡（`S_MeleeBlock_01/02`）、刀剑弹反（`S_SwordParry`）、木盾普通格挡（`S_RuneSword_Parry`）、木盾完美弹反（`UShieldAudioSubsystem::ParryTrigger` 3 变体轮换），均遵守本地 2D + `MulticastGuardImpactFX` 远端 3D。

---

## 2. 副手盾牌 1P 主手避让与 3P 姿态/步态同步

- **主手避让信封（零跳变）**：副手刀斧/盾牌在 `Guard / Bash / Slam / Charge` 期间通过 `OffhandQuickClearance` 与 `OffhandQuickTransition` 统一向主手（枪/弯刀/法杖/魔法书/空手）提供平滑避让位姿；动作中途打断保留最后一帧位移并平滑回弹，杜绝 1 帧瞬移弹回。
- **冲撞 V4 线性加速节奏**：`0.00–0.20 s` 护胸准备段 + 线性逐步加速（距离随技能等级成长，`RushDurationScale = sqrt(Dist / 600)` 防高阶瞬移感）+ 撞击/撞墙/领主急停锁至满伸展峰值帧（`RamPeakSeconds`）防停帧后滑步。
- **3P 姿态与奔跑步态（`FPSBodyShieldPose.inl`）**：
  - `Carry` 贴肋自然下垂，`Guard` 压低胸口视线清通并配分脚下沉架势，`Bash`/`Slam` 避免穿胸与收尾甩背，`Charge` 蓄力蹲身分脚 + 冲锋段以实位移速度映射原生 `Walk.Fwd → Jog.Fwd` 并在 `FPSBodyGrounding` 解除原地锁脚防拖腿，急停即止零原地踏步。
  - `FPSPlayerBodyNetwork` 对 `ShieldPose` 变化立即发边沿同步（`25 Hz` 活跃采样），并对客户端上报的 `ShieldPose` 与进度值做边界清洗。

---

## 3. 池化盾牌冲击特效（`UShieldImpactFXSubsystem`）

- 全部采用世界级有界对象池（`FanArc`、`Dome`、`ChargeWake`、地面尘土 ISM、碎石块 ISM），**零运行期 `SpawnActor`、零额外 PSO、专用服三重跳过（`NM_DedicatedServer`/`IsRunningDedicatedServer()`/`IsDedicatedServerInstance()`）**、无活跃实例时零 Tick 开销。
- 冲撞特效按真实物理阶段拆分（准备段脚尘 → 起冲后脚蹬尘与开孔流线罩 → 加速段速度联动流线与按实位移交替脚尘 → 刹停前滑尘），1P 中心保持 100% 透视无遮挡，严禁起步刷悬浮白环或提前凭空刷假尘。

---

## 4. 脚架部署态稳定拉栓与免收架换弹（`WeaponBipodDeploymentComponent`）

- M24/PKM/LMG201 在脚架部署态下通过独立稳定节点（`M24BipodBoltStabilizeNode.h`）保持左手支撑与枪体基准稳定，允许不取消脚架部署直接拉栓与换弹；换弹结束后校验收尾姿态交接避免 1 帧跳变。
- 音频挂载、联机多播与性能优化细节见 [近战与副手盾牌战斗音频规范](../../ue5-audio-workflow/references/melee-shield-combat-audio.md)。

---

## 5. 手枪盾 V2 垂直盾墙架枪、复仇飞盾与盾冲高低差续冲（2026-12-04/05）

- **主手手枪 + 副手盾 V2/V2.1（`OffhandShieldPistolBrace.h`、`FPSBodyShieldPose.inl`、`FPSBodyGunAim.cpp`）**：
  - 单手持枪待机改为自然舒展构图，**取消开枪避让**改为原位后坐微抖；ADS 时盾牌竖直转至正面盾墙并将左臂 2-Bone IK 解析贴合盾顶缘（`[58°..122°]` 防穿盾护栏），同步驱动 3P Mode 9/0 姿态。
- **复仇飞盾（`shieldThrow`，`AvengerShieldProjectile.*`、`OffhandShieldThrow.cpp`、`ColdSteelShieldThrowAuthority.cpp`）**：
  - **零碰撞防卡死归手**：归手阶段强制关闭 Actor/Mesh 全部物理与重叠碰撞、`ETeleportType::TeleportPhysics` 无扫掠直飞、覆写 `FellOutOfWorld()` 防 `KillZ` 销毁、护栏 `(0,0,0)` 回退、单段 `1.25 s` / 总飞行 `9.0 s` 兜底及 `>80 m / >4.0 s` 加速瞬移归手；骑乘释放仅拦截上下马过渡，射线排除 `MountOf` 并对归手叠加 `0.85×` 坐骑移速。
  - **左手互斥与滑铲牛仔换弹**：脱手期放行右手主武器与**滑铲牛仔换弹**（本地 `FPSGAMECharacterReload.cpp` + 联机权威 `ColdSteelPistolAuthority.cpp`），严格拦截全部普通换弹/弹轮/自动换弹及左手动作/技能/格挡。
  - **「多重弹射」反原地贴脚弹射门禁**：孤敌硬表面折返强制三维最小弹距 `≥2.2 m`、地面点水平离脚 `≥2.0 m`、移除垂直/陡角脚底射线、保持胸高起探（防逐跳贴地滚坠），并按 `135°` 转向与 `≥2.2 m` 点位错开交替折返；24 方向射线复用的 `TArray<FHitResult>` 须提到循环外零重复堆分配；弹射/折返判定优先锁定未命中新敌；长按快捷键红线轨迹预览始终保持简洁默认形态（首段直飞/壁弹折返与不重复连弹，不绘制核心 B 备选重复杂线）。
- **盾牌冲撞高低差与火龙卷平面释放（`SkillElevationLinger20261204`）**：
  - 盾冲独立走 `ApplyShieldChargeStep`（`≤45 cm StepUp`、`≤55 cm` 贴地下阶、`>55 cm` 切 `MOVE_Falling` 空中续冲、空中停发脚尘、`撼地终结` 暂存落地双端同步）；火龙卷以玩家脚底水平面推进并遇障原地延续燃尽终爆（每 `0.4 s` 灼烧阻挡冰墙），预览改用平面双面自发光走廊 `M_FireTornadoAimCorridor`。
