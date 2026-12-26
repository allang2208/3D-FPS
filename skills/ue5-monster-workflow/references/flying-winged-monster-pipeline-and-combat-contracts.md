# 飞行/有翼精英怪全链路规范：Blender 厘米导出、60 fps 落地击倒、UE 5.8 LOD/碰撞、提前量攻距数学与联机原子时钟（CrimsonAntlerMoth 沉淀）

**第一条（FPSGAME）　文件位置与引用路径。** 新建或维护飞行/有翼怪物前，先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)。游戏内引用正式 `/Game/Monsters/<Name>/...` 包名，制作脚本从工程根或已配置的制作源根（如 `FPSGAME_MOTH_SRC` → `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/<Name>/`）解析相对路径。交付时在同一功能条目更新实际位置、正式引用与恢复线索。

---

## 1. Blender 米制母本 → UE 5.8 纯厘米 FBX 导出（根治 `1/100` 动画缩骨）

- **问题根因**：Blender 常规米制骨架直接用 `apply_scale_options='FBX_SCALE_ALL'` 导出到 UE 5.8 时，Skeleton RefPose 根骨会被写入 `100×` 缩放，而动画轨道仍将根骨缩放覆写为 `(1,1,1)`，导致一播动画怪物瞬间缩成 1/100。
- **标准做法**（参考 `Tools/Monsters/CrimsonAntlerMoth/step0_export_ue5_cm_fbx_blender.py`）：
  1. **绝不改动米制母本 `.blend`**；在内存副本中将网格顶点坐标、骨骼 `head/tail` 与全部 Action 的 `*.location` F-Curve 统一乘 `100.0`，并将 `*.scale` F-Curve 锁死 `(1,1,1)`。
  2. 导出参数固定 `apply_unit_scale=True, global_scale=1.0, apply_scale_options='FBX_SCALE_NONE'`，`60 fps` 烘焙。
  3. 验收红线：UE 5.8 导入后 `RefPose` 根骨 `Scale=(1,1,1)`、全部 `AnimSequence` 设 `enable_root_motion=False / force_root_lock=False / 60 fps`，静态与播放态包围盒尺寸严格一致。

## 2. 有翼/悬停怪 60 fps 落地击倒与无缝多状态动作架构

- **自然击倒（V3 五段式）**：禁线性硬下落+僵直平展双翼；采用「受创后仰 → 失速侧倾螺旋坠落 → 胸腹贴地（`MinZ ≈ 1 mm`）→ 双翼次级延迟折落泄力 → 倒地微抽搐」5 段节奏，末帧无缝衔接 `DownedLoop` 循环与 `KnockdownRecover` 起身。
- **战斗动作闭环门禁**：全部普攻/技能起止帧严格回归共享 `NEUTRAL` 悬停姿，保证任意动作切换零跳变；蒙皮拉伸检查 `>2.0× = 0`、子帧插值误差 `≤ 0.80°`、接地态零穿地。

## 3. UE 5.8 无头骨骼网格 3-LOD 持久化与 `CTF_UseSimpleAsComplex` 受击碰撞

- **3-LOD 持久化暗坑（`ScreenSize=0.000` 锁死 LOD0）**：
  - 仅调 `SkeletalMeshEditorSubsystem.regenerate_lod(sk, 3, False, False)` 不绑定策略资产，冷重载后 `ScreenSize` 全为 `0.000`，运行时永远卡在 10 万+ 顶 LOD0。
  - **必做闭环**：无头创建并保存 `USkeletalMeshLODSettings`（如 `DA_Moth_LOD`，配 `1.00 / 0.35 / 0.14` 屏占比与对应减面比），绑定 `sk.set_editor_property("lod_settings", policy)` 后执行 `regenerate_lod(sk, 3, True, False)` 保存；C++ 运行时禁调用 `PostEditChange()` 覆写 LOD；无头审计在 UE 5.5+ 改用 `GetLODNum() / GetLODInfo(i) / GetLODSettings()` 验证冷重载屏占比非零。
- **骨骼贴合受击碰撞（防实弹穿身与弱点失效）**：
  - 新导入非人形/有翼骨骼网格可能产生 `0` 体 `UPhysicsAsset`，导致复杂 `ECC_Visibility` 实弹射线穿身或无法返回 `head/thorax` 弱点骨名。
  - 须按骨骼批量构建 `CTF_UseSimpleAsComplex` QueryOnly 受击体（头/胸/腹/触角/翅段全覆盖，薄翼最小板厚 `≥ 11 cm` 防高速射线穿透），并在无头 C++ 审计中以真实复杂 `ECC_Visibility` 射线断言 `head`（弱点）与翼骨均可稳定命中。
- **Nanite 与贴图显存基线**：
  - 蒙皮双面动画骨骼怪属 **D 类禁开 Nanite**，固定 `Non-Nanite + 3-LOD + URO + LDMaxDrawDistance=12000 cm` + 关 HWRT/DF/Decal；角色 BaseColor 贴图 `MaxTextureSize=2048`（`NeverStream=False`，4K 原始 PNG 留存 F 盘生产源），可直降 75% BaseColor 显存；配套 Niagara 特效零阴影灯、复用常驻噪波贴图做到 `+0.0 MB` 新增显存、`9500 cm` 距剔除。

## 4. 攻距数学不变量、`MonsterSpellAim` 提前量与体积互斥协同

- **扑袭/冲撞零空挥不变量**：所有位移型攻击必须满足 `MaxTriggerRange - ClampedLungeDistance <= HitRange`（如 `Dive`：`430 - 168 = 262 ≤ 315 cm`），突进位移经 `UEntityContactSubsystem::ClampMeleeLungeDelta()` 截断防穿身，命中判定走 `ComputeEnvelopeAwareHitReach()` 抵消多珠包络厚距。
- **连段防自断（`MeleeSweep` 范式）**：二连近战首拍击退速度须压低至不把玩家推离第二拍（如首拍 `120 cm/s` 轻挫 + 二拍 `36 cm` 有界跟步进 `305 cm` 扫击），严禁首拍强击飞导致二拍必空挥。
- **持久区域技能动态落点与提前量躲避窗**：滞留危害区（如眠雾 `WingGust`）中心按预测目标距离动态钳位落点（`240..720 cm`），而非写死近身偏移；全招接入 `MonsterSpellAim`（`PredictTargetPosition / InterceptPoint2D`，墙体扫停+免疫跳帧），并在出伤/发射前 `0.18–0.21 s` 锁定朝向留出公平横移躲避窗。
- **停步距与镜头护盾**：`StopRange` 须严格落在最近普攻触发距内（如 `AntlerRamTrigger - 35 = 178 cm`），受 `ComputeMinCombatStopRange` 保底（`106 cm`），视线被柱体遮挡时自动收缩至 `106 cm` 绕障；在 `EntityBodyContact.cpp` 同步注册多珠胸翼包络与客户端独占 `HeadCamShield`/`TorsoCamShield`；全招起手即扣 CD，配合普攻全局间隔与技能共冷。

## 5. 联机原子状态时钟、专服骨骼更新与异常击杀防雷

1. **原子结构体 `State + Serial + StartServerTime`**：严禁把 `State` 与 `StateSerial` 拆成两个独立 `UPROPERTY(Replicated)`，必须合并为单结构体并携带 `StartServerTime`（经 `CurrentSyncedServerTime()` 换算 `InitialAge`）：晚进遇已死尸体（`InitialAge ≥ DeathLen`）直接静默定格尾帧并冻结 Tick；晚进错过技能 VFX 窗则抑制过期幽灵特效。
2. **Authority vs Client 骨骼 Tick 分流**：存活期设 `VisibilityBasedAnimTickOption = HasAuthority() ? AlwaysTickPoseAndRefreshBones : OnlyTickPoseWhenRendered`，保证专用服与离屏听房主的击倒/升空头胸碰撞体始终同步，同时客户端保持 `URO` 省算力；专用服仍跳过所有 Niagara、3D 音效（`CombatAudioAttenuation`）、相机防穿盾与程序化转弯压翼/注视；死亡落定后双端统一关闭 Mesh 与 Actor Tick。
3. **冰冻/石化被击杀防浮空锁死**：冻结/石化动画锁帧判定必须带 `!IsMonsterDead()` 守卫，确保受控期间受致命伤时正常完播落地死亡动作并落定休眠。
4. **单次挥击单次破冰墙 & 受控严格同步**：每段攻击以 `bIceWallHitThisSwing` 限单次破障防多帧秒破；`Hit/Stun` 退出严格读取 `Combat->StunSecondsRemaining() / Status->IsStunned()` 避免脱控错拍；`CanMonsterAttack` 缓存控制在 `50 ms` 并随移位或 CD 结束即时失效。
