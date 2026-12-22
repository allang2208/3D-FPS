# MW19 GMod 多武器移植、混合换弹、Manny 103 骨换臂与 UE 5.8 D3D12 工程契约

[标准 GMod 工作流](../../ue5-gmod-workflow/SKILL.md) · [武器工作流](../SKILL.md) · [手臂动画工作流](../../ue5-fps-arms-animation/SKILL.md) · [制作目录索引](../../../Docs/Production/README.md)

本规范沉淀自 2026-12-20 至 2026-12-22 五套 MW19 GMod 武器管线（双持手枪 4×4 + 双持左轮 6×6、PKM R2、M249 R2 + 侧匣直连、单持左轮 DW715/RSh-12 混合快装/单发、M870 R5 + `SK_M870_MW19_Manny` 换臂），用于后续现代 GMod 武器动作移植与混合重构。

---

## 1. 核准 103 骨 `M4` Manny 整臂嫁接替代短臂 IK 补丁

当 60 Hz 现代双持、泵动或前握把动作重定向到早期 `68` 骨 V7 短臂（前臂/上臂总长约 `42.28 cm`）出现根治不了的肘部反折、前臂旋前褶皱或大角度握把腕折时，**禁止继续叠 IK / 局部旋转补丁**，直接切换为核准 `M4` 103 骨 Manny 手臂嫁接方案（参考 `Tools/M870_MW19_Game_20261222/build_m870_manny_mesh.py`）：

1. **刚性整臂拼接**：保留目标枪械原 `WPN_*` 几何与全部 `12` 根武器骨（误差 `≤ 0.00001 cm`），整体替换臂部为已核准 `SK_M4` 103 骨 Manny 臂组（`91` 根臂骨误差 `≤ 0.00026 cm`），保留完整 4 级 Non-Nanite LOD（`100%/45%/20%/9%`）。
2. **双角色衣袖/手套即时兼容**：在 `Content/ColdSteelData/modular_outfits.json` 为新网格登记 `rig_profile: "M4"`（同时覆盖 `jason` 与 `kaitlin`，写入前自动留存 `modular_outfits.before_*.json` 回退副本），复用既有 26/26 套衣袖与手套零穿模绑定，不新增衣袖资产。
3. **解析坐标映射与动泵前握把锁固**：
   - 使用精确解析 `R_CONV_T` 绑定映射，避免近似投影引入累进扭转。
   - 在 `FGripPoseLayer`（`Source/FPSGAME/Weapons/GripPoseLayer.{h,cpp}`）启用 Manny 模式：动泵护木前握把以移动子骨 `WPN_bolt` 为空间锚点（随泵动同步移动），前臂旋前按 `PronationShare = {1/3, 2/3}` 分配给 `lowerarm_twist_01/02`，肘褶滚转 `CreaseRoll = 20°`、`upRoll = 0°`，覆盖全部 4 系前握把（垂直、斜握、手阻、共振握把）及普通奔跑/战术冲刺零扭腕。
   - 贴护木前握把底座建模做成贴合护木下缘的**圆弧形衔接件**（无平直导轨悬空块），重导时保留 3 级显式非零屏占比 LOD。

---

## 2. 双持手枪 4×4 / 6×6 混搭与首次装备契约

适用于 `DualAkimboMW19`（M1911 / Pit Viper / 沙鹰 / G18 4×4 随机双持）与 `DualRevolversMW19`（DW715 / RSh-12 6×6 双持）：

1. **逐枪 V9 零扭转握点标定**：保持 V9 固定骨长，按每支手枪实测网格表面独立求解 `optimized_grip*.json`（尤其校验食指近/中/末节无错误拉长扭曲与大拇指虎口自然包覆），4×4 / 6×6 跨枪混搭双持同步做枪体清隙审计。
2. **冲刺→战术冲刺连续压低与画幅控制**：普通奔跑与战术冲刺严禁过占 1P 镜头中心，奔跑与战术冲刺的抬枪/切态采用连续过渡曲线消除跳变；双持频率须与步频一致，避免高频抽动。
3. **首次装备复用步枪实例触发**：每次从背包装备至装备栏触发 `draw_first`（记录在 `MW19FirstEquippedInstances`），绑定原包拉套筒/甩转轮音效；左轮双持未装快装器时采用方案 A 逐发衔接，收下屏幕与装完抬枪复用统一范式模板。
4. **左轮网格与材质槽护栏**：涉及 DW715 / RSh-12 动画或网格重导时，必须核验转轮外壳材质槽与隐藏规则无缺失（防仅剩弹巢内部子弹可见）及 RSh-12 弹仓相对底把无错位。

---

## 3. 机枪混合换弹（PKM）、原生接口侧匣（M249）与开火切态稳定

1. **混合换弹时间轴联动（PKM）**：当保留项目既有换弹主体（开盖/换箱/挂链）仅在首尾拼接 MW19 推拉拉机柄段（如 `+1.0 s` 偏移）时，**必须同步偏移全部下游消费者时钟**：`PKMSoftBeltDynamics`、`PKMOutgoingBeltDynamics`、`PKMCarryHandleDynamics`、`WeaponMagazineDrop`、`WeaponReloadStages` 及 `LongGunReloadAudio`，严禁漏改任一子系统导致弹链脱节或过早抛箱。检视结束回握须按各前握把姿态对齐收尾帧，消除跳变。
2. **直连原厂侧插接口（M249）**：拆除多余侧插转接块（`SM_M249_SidePort`），直接在原生 STANAG 弹匣井实测对齐 30/45 发侧匣（`SM_m249_side_mag_{30,45}`），重导保留 3–4 级 LOD 且母材质显式写 `used_with_static_lighting=True`。
3. **待机 vs 步行轨道校验与开火 ADS 稳定**：
   - GMod 导入机枪动作后，必须核对慢呼吸 `idle` 与 `blend_move`（`jog_loop`）未互相颠倒。
   - 机枪连续开火过程中切换腰射/ADS 须保证状态机过渡与 `Recoil/Framing` 通道连续无闪动跳变；机枪 ADS 模式下关闭随机散步（按项目 ADS 精准射击基线执行）。

---

## 4. 单持左轮 COD 混合换弹与 6 发→5 发同轴输运（DW715 / RSh-12）

1. **保留既有手枪质感 + 嫁接 COD 力感**：采用“保留核准手模与开巢基础 + 嫁接 COD 抖动/快装推入/疾速下甩归位 + 同步镜头扯动”策略；待机机位统一抬高至 `(-2.2, 4.6, -1.8)` 匹配 COD 视觉构图，并同步修齐 `draw_first` / `inspect` 转轮左甩方向与空仓检视分支。
2. **单源时钟覆盖全部视觉与权威通道**：`SpeedCOD` 与 `SingleCOD`（21 组余弹×装填分支）全部由统一源时钟驱动 1P 动画、3P 动作、权威补弹、镜头扯动（`WeaponActionCameraComponent`）、原包机械音与 `RevolverCaseSubsystem` 真实退壳掉落。
3. **6 发→5 发左轮同轴输运（`FRevolverBasiliskFit`）**：将 DW715（6 发）动作与快装器复用至 RSh-12（5 发）时，沿实测孔轴 `BoreAxisRSH` 同轴输运装填位，严禁产生左手 `180°` 翻腕或镜头歪斜（须对齐 DW715 镜头基线）。

---

## 5. 快速装填器 R5 同轴锁与 UE 5.8 D3D12 / 视锥暗坑

1. **快装器双件同轴锁（M870 R5）**：快速装填器外壳（`WPN_SOCKET_Magazine`）与推杆（`WPN_Shell`）须严格锁定同轴（`max_XZ_err ≤ 0.002 cm`），带出镜弧线拿取与 COD 干脆推入节奏（避免凭空出现、脱节悬空或无理由抽屏）；逐发散弹装填须核对红色弹壳进入弹槽全路径零穿出机匣。
2. **1P 骨挂子件防视锥剔除**：所有 1P 挂接道具/快装器（如 `SK_Super90_LoaderProps`）必须显式设 `bUseAttachParentBound = true`，并将新增 MW19 武器动作判定（如 `UsesMW19M870Motion()`）加入 `FPSGAMECharacterInitialization.cpp` 的 `AKMViewmodel->SetBoundsScale(5.f)`，根治画面近边裁剪消失。
3. **UE 5.8 Python `unreal.Rotator` 位置参数陷阱**：UE 5.8 Python API 中 `unreal.Rotator(a, b, c)` 的位置参数顺序为 **`(roll, pitch, yaw)`** 而非 `(pitch, yaw, roll)`。所有离线灯光与相机脚本一律写命名参数 `unreal.Rotator(pitch=..., yaw=..., roll=...)`，避免灯光朝向错乱导致手部大面积死黑。
