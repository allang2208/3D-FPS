# 多阶段扎根首领（RootseerLord V10）与方案 C 衰减 SLERP 写实布娃娃规范

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。正式资产使用 `/Game/...` 包名，脚本从工程根或已登记源根解析相对路径。

---

## 一、方案 C 原生 Chaos 衰减式 SLERP 肌张力写实布娃娃（`MinerRagdollSchemeC_V2`）

解决旧布娃娃倒地「像气球漏气 / 扭曲缩团 / 弹跳鬼畜」且保持**零外置插件、主客机同源、稳态 0.00 ms 冻结开销**：

1. **质量无关加速度 SLERP 肌张力衰减（`MonsterRagdollPhysics.{h,cpp}`）**：
   - `ApplyCorpsePhysicsTuning` / `ApplyJointMuscleDecayOnly` 在交接瞬时抓取骨骼姿态作为 SLERP 目标（`CaptureHandoffDriveTargets`），按骨骼层级赋予刚度：`Core=115 / Proximal=68 / Distal=40`（`>=140 kg` 重型首领自适应 `62 / 42 / 28` 防止前倾团缩），在 `0.48 s`（重型 `0.28 s`）内立方缓出归零，随后转纯重力 + 被动肌腱速度阻尼防抖。
   - UE 5.8 原生 `ClampExact` 解剖限位 + 双向线/角投影（`0.25 / 0.22`）+ 高摩擦低弹跳材质（`Friction=0.85, Restitution=0.02`），严禁把脊柱扩到 `96°` 或允许髋向后超伸。
2. **逐骨动画速度交接与 1 字节受击区域动量**：
   - `BeginPerBoneHandoff` 融合整体刚体动量与 `38%` 限幅逐骨动画相对速度，配合 `ReplicatedDeathHitZone`（爆头/侧翼/下肢）实现自然倒向；跳过无碰撞 `ContainerRoot` 与末梢微抖加速落稳。
   - 实时对照开关：`fps.Monster.RagdollMuscleDecay 0/1`。
3. **专用服 0.00 ms 短路与客机全局预算对齐**：
   - `AMinerZombie::StartDeathRagdoll()` 与 `UMonsterCorpseRagdollComponent::Start()` 在 `NM_DedicatedServer || IsRunningDedicatedServer()` 必须立即短路：仅卸除/隐藏装备、关闭 Capsule/Mesh 碰撞与移动、停用 Mesh/Actor Tick（专服 0 物理模拟开销）。
   - 非权威客机开启本地布娃娃前必须调用 `UHumanoidRagdollBudget::Acquire(this, BodyCount, true)`（预算满则直接平滑冻结），落稳后置 `QueryOnly` + `ECC_Visibility -> Block`，调用 `Budget->Release(this)` 与 `RegisterFrozenMesh(BodyMesh)`，并在 `EndPlay()` 兜底释放预算。

---

## 二、浮空→永久扎根多阶段 LORD 首领工程标准（`RootseerLord V10`）

1. **超大首领尺度与双地图 NavMesh 绑定**：
   - 整体放大 +40% 后的浮空/超大首领须显式设置 `NavAgentProps` 并在构造期关闭 `SetUpdateNavAgentWithOwnersCollisions(false)`，`DevelopmentSpawnComponent::SpawnInFront` 须尊重显式 `NavAgentProps`，确保主神空间（`DayNight_Lighting`）与地牢共用 `RecastNavMesh` 零寻路失效。
   - 新建怪物类必须立即接入 `MonsterPreloadRegistry::GatherMonsterClassAuxiliaryPaths`，严禁让 `GatherAssetPaths` 成为死代码导致首刷主线程同步卡顿。
2. **二阶段 360° 零跳变旋转与腰部零糖纸拧结（V9.2）**：
   - 下半根系（`SM_RootseerLord_AnchoredRoots`）深扎地底（`Z=-38.1 cm`）且世界朝向锁死于 `RootedBaseYaw`。
   - 骨架上 6 条下垂根链内收缩放（`0.44×` 径向 / `0.72×` 长度）藏入同轴正圆腰套内，并**继承 `trunk_mid` 旋转**（跨腰蒙皮缝 0° 相对扭转，彻底消灭 150°–180° LBS 糖纸塌陷）。
   - `trunk_mid` 承载全量 `100%` 连续 `FMath::UnwindDegrees(RootedUpperYawDeg)` 旋转，实现无 `±180°` 跳变的 360° 炮台瞄准。
3. **腰部抱合藤 WPO 同频抖动同步（V10）**：
   - `SM_RootseerLord_AnchoredRoots` 在腰口（`Z=100..188 cm`）增加渐细抱合腰藤，材质 WPO 新增 `WaistJitterVec`（仅对 `Z_rel=44..188 cm` 生效，`Z≤44 cm` 扎地根 100% 锁死地面）。
   - C++ `SyncRootedWaistVibrationLocal` 按与上半身完全一致的频率、相位与 `SmoothedClientUpperYaw` 轴向同步呼吸/扎根震颤/激光后坐/孢子甩动/召唤吟唱，并加向量/标量脏缓存与死态早退；**避免在 `Tick` 与 `UpdateRootedTreePresentationLocal` 重复调用两次**。
4. **二阶段死亡姿态锁定与专服弱点兜底**：
   - `RootseerLordAnimInstance` 进入 `Death` 时**必须保留**二阶段 `-56 cm` 扎根下沉、内收根须与锁定 `RootedUpperYawDeg`（仅清零活体震颤），严禁随 `bProceduralActive=false` 瞬间弹回空中 `+56 cm` 并强扭朝向。
   - `ApplyStatePresentation(Dead)` 须在非权威客机即刻关闭 Capsule/Mesh 碰撞消除 20 s 空气墙；`IsWeakpointHit` 在 `HasAuthority()` 增加解析魔眼坐标兜底（`GetActorLocation() + GetUpperAimForwardVector()*28 + (0,0, bIsRootedTreeForm ? -6 : 50)`），确保专服与离屏听服弱点暴击准确。
5. **技能五畸形多变体爆发与联机卫生**：
   - 拒绝规则单调尖刺：使用 3 款畸形曲折变体（钩爪/宽捕爪/双螺旋牙）+ 20 射线 BVH AO 无影贴地缠绕网（`UV1` 锁定期蔓出→爆发覆盖 260 cm）+ UV1 向上缠绕根笼 + 单 DrawCall 56 尘粒 ISM；贴地法阵压低至 `Z=+2.2 cm` 位于根基下方防切根紫线。
   - 地面技能 Actor 设 `bAlwaysRelevant=false` + `9000 cm` 网络裁剪、初始化缓存 `CachedRootCageMesh`（禁每帧 `LoadObject`）、`3600 cm` 3D 空间衰减 + 晚进音频年龄门控（`InitAge < 0.35s` / `PostErupt < 0.45s`）；召唤眼复制 `bSilentDismiss`、音频停播前判 `IsPlaying()` 并脏缓存 5 项材质标量。
