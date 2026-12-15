# 步枪空仓拍击/星核替换高帧衔接、CoD 级直连枪震屏震与 3P 手臂手套排查

> 适用范围：M4A1 / HK416 弹匣 6-DOF 抓握配准与空仓闭栓拍击（`M4HK416ReloadFix_20261214` V9/V11）、M16 星陨仪轨 1P 球核掌拍替换（`A_M16_Astral_CoreSwap` V3）、直连主链 CoD 级刚体枪震/无滞后屏震、3P 双手步枪待机手臂防穿躯干与 1P/3P 装备手套消失排查。

---

## 1. 弹匣错位修复铁律：保原抓握姿势、做 `ShellFrame` 6-DOF 空隙配准

1. **严禁随意重捏已认可的手指姿势**
   - 换弹未抓到弹匣或轻度错位时，若重写手指姿态极易导致拇指扭曲翻折。
   - **正确解法**：冻结原版已认可的手指相对姿态（`grip_finger_diff_deg = 0.00°`），在 `ShellFrame` 坐标系下通过纯 6-DOF 平移/微旋将弹匣精确配准进手掌抓握空隙（M4A1 手部适度前移 `+1.3 cm`），允许极小范围合理贴合压紧而不破坏手型。
2. **240 Hz 极速闭栓拍击与零跳变回待机（根治“拍完直接跳回待机”）**
   - **两大跳变根因**：① 拍击后枪身起震过短（`<1 帧`）产生单帧超 `250°/s` 瞬移冲击；② `WPN_root` 尾段回正过早截断余震，且末帧与各握把族 `idle` 存在 `23°–102° / 3–7 cm` 姿势断层。
   - **V9 达标解法**：
     - 保持总时长不变（`2.700 s / 162 f`），将拍击前移至 `f116 (1.9333 s)`、挥拍压缩为 **`3.2 帧 (53.3 ms)`** 鞭拍（峰值 `396.7 cm/s` @60Hz / `478 cm/s` @240Hz，`hit_err = 0.000 cm`）。
     - 拍后给足 **`0.52 s`（弹鼓 `0.36 s`）** 物理阻尼简谐晃动（`26 ms` 平滑起震 + `2.65 Hz` 主摆 + `8.5 Hz` Nyquist 安全金属余振），将 `WPN_root` 基础回正重构为 `f122.5 → f160.0` 统一 C2 曲线，并通过 `converge_tail_to_idle` 使全部 30 条 240 Hz 轨道末帧对各握把族 `idle` 误差 **`<= 0.0004° / <= 0.00001 cm`**。
     - **检查动作衔接权重与评估阶段**：确认运行时换弹/特殊动作在拍击与回正尾段保持 `ActionAlpha = 1.0` 且视图混合于 `TG_PostUpdateWork` 之后，防止上层状态机提前切回 `Idle` 把拍击视觉直接截断。

---

## 2. CoD 级直连主链枪震与屏震（消除旧链同向抵消与死链）

1. **为什么旧 `AddAdditiveOffset` + 过阻尼 `GunKick` 会“完全看不出抖动”**
   - 若相机使用 `AddAdditiveOffset` 叠加抖动，而 `FirstPersonCamera` 存在 `Exp(-18 * Dt)` 缓动且视模与相机反馈同向叠加，二者会抵消 `40–70%` 枪震；同时旧 `GunKick` 弹簧过阻尼输出不足 `0.05°`，实机近乎静止。
2. **直连双主链架构（`M4HK416BoltSlapPresentation.h` & `M16AstralCoreSwapPresentation.h`）**
   - 纯客户端零 RPC / 专服零开销，直接挂接精确动作源时钟（如 `f116 = 1.9333 s` 或 CoreSwap 掌拍落点）：
     - **直连 `FirstPersonCamera`（`FPSGAMECharacterCamera.cpp`）**：写入 `CameraFeedback` + `TargetLocation`（激活期旁路 `Exp(-18*Dt)` 缓动实现零滞后 2 帧起峰）+ `TargetHorizontalFOV`（瞬间收紧 FOV 强化力量感）+ `11–12 Hz` 多周阻尼余震与弹性回摆。
     - **直连 `AKMViewmodel` 刚体 `GripPivot`（`FPSGAMECharacterViewmodel.cpp`）**：在相机空间以刚体施加平移/俯仰/偏航/滚转（双手随枪刚体同动、零脱手穿模），配合 `-65 ms` 音频峰值提前量（Pre-Roll）实现视听同帧冲击，首尾 C2 `0.000` 平滑归零。
     - **停用竞争旧链**：同一事件在 `WeaponActionCameraComponent.cpp` / `FPSGAMECharacterActionPose.cpp` 必须跳过旧 `BoltSlap` 脉冲，避免两套系统相互抵消或叠炸。

---

## 3. 1P 球核/模块替换动作标准（CoreSwap V3 掌心正中强拍）

1. **掌心正中锚定 + BVHTree 全程 0 穿模门禁**
   - 拔出与插入独立可拆卸能量核（含外围旋转环）时，先求取 `hand_l` 掌心正中局部坐标锚点（如 `(7.4, -5.6, -0.3) cm`），锁定拔出—换新—掌拍入槽全程球核与掌心往返误差 **`<= 0.002 mm`**，并以 `BVHTree` 抽检 24 个关键帧确保手指/掌面与枪身、球核三角重叠 **`= 0`**。
2. **力量感节奏设计**
   - 拒绝等速机械平移：拔出配腕部小幅顿挫抖动，换新后蓄势拉远（windup），再以 **`100 ms` 爆发 `236 cm/s`** 强力掌拍压入槽位，落槽瞬间同步触发上节直连 CoD 刚体枪震 + 零滞后镜头/FOV 冲击 + `-65 ms` 金属落锁重低音。

---

## 4. HK416 左臂扭曲根治、3P 持枪待机防穿躯干与手套消失排查

1. **HK416 传说枪身左臂坍塌双根因排查顺序**
   - **根因 A（网格 RefPose）**：检查枪身骨骼网格裸臂槽是否误沿用 `BareSkinV9Rollout` 之前坍塌的 `M4_BareArmsV6` 网格；用 UE 5.8 `GeometryScript` 在同骨架（`101/101` 骨骼一致）上仅手术替换裸臂槽为活体 `BareSkinV9` 并重建 4 级 LOD。
   - **根因 B（GripProfile `DA_*` 残留前臂扭转）**：检查 `AnimationProfiles20261001/ue_{hk416,m4a1}/DA_*` 中非换弹动作（`idle/aim/fire/sprint/inspect/quick_melee`）是否残留 `75°–167°` 过期 `lowerarm_twist_01/02_l` 增量，统一重烘并冷启回读确认全动作漂移 `<= 0.035°`。
2. **3P 双手步枪待机手臂穿模进入躯干与手套消失排查**
   - 3P 双手持枪待机（`FPSBodyRifleArmSolver.inl` / `FPSPlayerBodyMotionApply.cpp`）若肘极过收或肩锁骨回拉不足，前臂/上臂会切入胸侧护甲；调整肩/肘外展清隙后须同时回归男女体型（Jason + Kaitlin）× 裸装/全甲双组合，且核验 3P 换弹（普通/空仓）接缝无倒退。
   - 装备枪械时手部/手套突然消失，优先全量核查 `modular_outfits.json` 中装备件与武器覆写表（`CoversSlot`、1P/3P 手套槽位互斥、LOD1 丢失手套材质或蒙皮槽错配）及 `FPSPlayerBodyEquipment` 的手套可见性切换条件，避免单改一件漏掉全套 13 款手套组合。
