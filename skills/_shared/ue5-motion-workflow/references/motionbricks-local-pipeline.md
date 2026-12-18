# 本地 NVIDIA MotionBricks FP16 × Blender 5.1 60fps 动作工作流（实战固化版）

> **适用定位**：与 Colab HY-Motion 1.0 / Kimodo v1.2 并列的**本机毫秒级 3D 动作备选主力路线**（已于 2026-12-16~17 在 290 cm 精英怪「锁链观者 `ChainWatcher`」全 8 态状态机 `Idle / Walk / Chase / Hit / Death / AttackLanternWhip / AttackEyeBeam / AttackGroundSlam` 上完成端到端生产与 UE 5.8 D3D12 实拍验证）。

---

## 1. 适用边界与选型决策

| 维度 | 本地 `motionbricks_local`（本规范） | Colab `kimodo_soma` / `hymotion_1b` |
| --- | --- | --- |
| **硬件与速度** | 本机 RTX 3080 Ti + TensorRT 10.8 FP16（`E:/Tools/motionbricks`），单段生成 **`2.2 ms`（11,839 FPS）**，含 4 变体推理 + 预览仅 **`70–140 ms`**，**免 Colab 排队、免代理/隧道、免 HF 审批** | 依赖 Colab GPU 分配（T4/L4/A100）与网络/Drive 桥接，单批通常 `2–6 min` |
| **最擅长场景** | ① **整套怪物/NPC 状态机一次性统一构建**（共享同一 `IDLE_BASE` 规范起止姿，零切换跳变）；② **强力量感/精确时间轴战斗招式**（甩鞭、砸地 AOE、蓄能施法等需精确锁定命中帧与顿帧的动作）；③ 需要高频率迭代调姿态/步态/出手速度 | ① 纯文字创意探索（无需构思阶段关键帧）；② 复杂生活/礼仪长叙事动作（4–12s）；③ 指定参考视频动捕（FlowHMR） |
| **骨骼与手指边界** | **仅限人形与类人怪双足骨架**（不适用于四足/蜘蛛/多肢/蠕虫怪）；SOMA-77 仅驱动躯干+四肢+腕部，**不含 30 根独立手指精细动画**（握拳/持械手型须在 Blender 精修层叠加固定握姿或保留绑定手轨） | SMPL-H 22 同样面向双足人形；细手指同样在 Blender 精修阶段校准 |
| **商用合规红线** | **模型权重可商用**（NVIDIA Open Model Agreement）；**严禁加载 `E:/Tools/motionbricks/assets/` 下的任何 NVIDIA 评测用 `.bvh`**，所有起始上下文与阶段目标姿态必须由自研解析姿态构造器生成并在 `provenance.json` 留痕 | `kimodo_soma` 可商用；HY-Motion 遵循其模型协议并落盘 `provenance.json` |

---

## 2. 本机运行环境与标准入口

- **外置安装根**：`E:/Tools/motionbricks`（独立 `.venv`、TensorRT FP16 引擎缓存 `.trt-cache`、Warp 内核缓存 `E:/Tools/.warp_cache`）。
- **工程启动器与导出桥**：
  - 启动器：`Tools/MotionPipeline/run_motionbricks.ps1`（自动注入 `MOTIONBRICKS_ROOT` / `UV_CACHE_DIR` / `WARP_CACHE_DIR`，支持 `-App bridge|scene_preview|inbetweener`）。
  - SOMA-77 → FPSGAME 标准 SMPL-H 22 桥接器：`Tools/MotionPipeline/motionbricks_bridge.py`。
- **TensorRT 缓存复用铁律**：任何自研生成脚本在实例化 `MotionBricksSOMAEngine` 前**必须先 `os.chdir(MOTIONBRICKS_ROOT)`**，才能秒级复用 `E:\Tools\motionbricks\.trt-cache`，避免每次重编 ONNX→TensorRT（浪费 1–2 分钟）。
- **数学对齐保证**：MotionBricks `soma_base_skel_minimal_no_root.usd` 采用 Maya 骨轴非单位 Rest Frame，桥接器逐骨剔除全局参考框 `R_std_global[t,j] = R_world[t,j] @ R_ref_world[j]^T` 后提取父相对 SMPL-H 22 局部旋转，保证与 `retarget_polish_blender.py`、`colab_motion_client.py` 100% 互通。

---

## 3. 五步标准生产闭环

### 步骤 1 · 锚定统一 `IDLE_BASE` 与解析阶段姿态（零评测 BVH）
1. 在 SOMA 世界系（**`+X = 左，-X = 右，+Y = 上，+Z = 前`**）围绕角色体格定义唯一规范起止锚点 `IDLE_BASE`（含驼背/直立脊柱倾角、持械手位、自然双足站距与脚尖外八角）。
2. 将目标动作拆解为 **3–6 个生物力学阶段**，为每个阶段指定 `tokens` 帧预算、躯干 `hips/chest/head_ypr`、上下臂方向与极向量 `pole`、大小腿姿态与脚尖偏航：
   - **移动循环（Walk vs Chase 强区分）**：严禁只把 Walk 加速当 Chase；Walk 采用沉稳步幅 + 低抬膝 + 小倾角，Chase 显式拉大 4 相步幅、抬高摆动膝、前倾躯干并加大摆臂幅度。
   - **战斗攻击（4 变体探索）**：如举手砸地 `pre_coil → raise_apex → impact_slam → crater_hold → recover` 或甩灯横扫 `coil → snap_whip → follow_through → recover`，一次生成 `v01..v04` 4 种编舞供用户挑型。
   - **仰倒死亡（防沉地）**：倒地末段姿态启用全身体节点 FK 贴地校准（`ground_all_body=True`，`Y ≥ 0.10 m`），保证骨盆/肩背/头颅落在真实地平面上而非穿入地下。
3. 落盘至 `F:/FPSGAMEData/ArtProduction/SourceAssets/<目录>/<批次>/Candidates/`，同步生成 `provenance.json`（显式记录 `commercial_clean: true`、`eval_bvh_used: []`）与多变体骨架预览表 `PREVIEW_*_sheet.png` + 动态 GIF 供用户选型。

### 步骤 2 · Blender 5.1 60fps 精修、精确时间轴重映射与解剖防扭
用户拍板候选（或直接构建整套状态机）后，在母版 `.blend` 上执行无头 Blender 5.1 精修：
1. **玩法时间轴锁死（`TIME_KNOTS` 分段非线性重映射）**：
   - 将 MotionBricks 30fps 输出经 SLERP 重采样到 **60fps**，并用分段 `TIME_KNOTS` 把关键玩法节点精确对齐到 C++ 常量（例如：举手蓄力 `0.00–0.75s` → 顶点停顿预警 `0.75–0.88s` → `0.18s` 爆发下砸精确命中 `t = 1.067s / f64` → `0.42s` 砸地顿帧滞留 → `0.82s` 重力起势回归 `Idle[0]`）。
   - 出手速度不足时直接压缩发力窗 `TIME_KNOTS` 并加强前摇蓄势/后摇缓冲，无需重训模型。
2. **双足评估贴地与解析 2-Bone Leg IK（终结悬空脚）**：
   - 全动作（含单腿跨步、深蹲砸地、激光站桩、甩鞭收势）对支撑相双脚执行基于 `FLOOR_Z = 0.000` 的解析 2-Bone 腿部 IK 与骨盆高度补偿，硬门禁：**支撑脚离地误差 `≤ 0.5 cm`**（`ChainWatcher` 实测攻击右脚 `≤ 0.32 cm`、砸地深蹲双足 `≤ 0.02 cm`）。
   - 配合 UE 侧 `GetMesh()->SetRelativeLocation(0, 0, -(CapHalfH + 2.2cm))`（补偿 UE `MIN_FLOOR_DIST`）+ `FMonsterSurfaceGroundingNode` 地形斜坡双足 IK，彻底杜绝站立/移动/攻击浮空。
3. **A-Pose 臂铰链与手腕防扭曲（施法/激光/持械）**：
   - 遇到前伸/蓄能/激光动作（如 `AttackEyeBeam`）出现手部扭曲时，在目标骨架真实 A-Pose 局部坐标系重建 1-DOF 肘铰链并钳位腕部摆动/轴扭，避免 SMPL-H T-Pose 差值导致前臂翻面。
4. **首尾统一锚点与无缝循环**：
   - 全部攻击/受击首尾 `C2` 柔和汇入 `Idle[0]`；循环态（`Idle/Walk/Chase`）先去线性位移趋势再做 `cyclic` 平滑与 `10–12` 帧首尾融合。

### 步骤 3 · 480 Hz 过阻尼重物次级物理烘焙（灯笼/锁链/重武器挂件）
针对带悬挂铁链、提灯、重锤流苏等次级摆动骨的角色，绝不依赖僵硬静态绑定或轻飘飘低阻尼弹簧：
1. **8 子步（480 Hz）Verlet / 二阶过阻尼求解**：
   - 铸铁/重物标定参数（`ChainWatcher` V3.4 验证基线）：**真过阻尼阻尼比 `Zeta = 1.04–1.18`**、低固有频率 `Omega = 1.45–2.10`（重量感厚重、惯性滞后真实、回摆零气球弹跳）。
   - 加入**躯干胶囊体防穿模斥力（`torso_radius`）**与**地面防穿地边距（`floor_margin`）**；砸地瞬间可叠加水平放射散开（`splay_dir_xy`），让链挂件自然贴石散开而非垂直戳进地面。
2. **UE C++ 运行时与烘焙物理零冲突交接**：
   - 在原生 `UAnimInstance` 中，移动/待机态叠加轻量过阻尼运行时加速/转向摆动（`ChainPhysicsAlpha = 1`），切入已烘焙 480 Hz 物理的 `Attack / Hit / Stagger` 时平滑压低 `ChainPhysicsAlpha → 0`，防止双重摆动打架或僵硬跳变。

### 步骤 4 · Cycles OptiX 实模审片（先看实模再入 UE）
在进入 UE 5.8 之前，必须在母版 `.blend` 上批量渲染：
- **12 格关键帧实模接触表**（`Sheet_*_60fps_MeshQA.png`）与 **1:1 实时循环实模 GIF**（`PREVIEW_*_Mesh.gif`），重点核查：脚底接地、手腕/肘部无扭曲、次级挂件重量感与不穿躯干/不穿地、Walk 与 Chase 轮廓区分度。
- 全套重构或替换旧动画前，先对旧动画包执行 **SHA-256 不可变备份 + 一键回退脚本**（如 `step8_backup_colab_anims.py`）。

### 步骤 5 · UE 5.8 无头入库、布娃娃/布料安全门禁与 D3D12 实拍
1. **后台无头入库**：经 `UnrealEditor-Cmd.exe -NullRHI` 关闭 `Interchange.FeatureFlags.Import.FBX 0` 按 `60 fps` 采样导入（保留原骨架 `FBX_SCALE_UNITS` 缩放一致，绝不冲掉 `cloth_assets` 与 `PhysicsAsset`）。
2. **死亡布娃娃 × Chaos Cloth 防浮空铁律（血泪沉淀）**：
   - 带 `100×` Blender 根骨缩放的骨骼网格若挂载了 Chaos Cloth（如裆部/裙摆布料），死亡切换 Scheme C V2 布娃娃前**严禁仅调用 `SuspendClothingSimulation()`**（残留的活体仿真缓存会在死亡/冻结时保持 `ClothBlendWeight=1.0` 造成巨型布料悬空或穿地爆裂）。
   - 必须在死亡入口、布娃娃冻结与 `UpdateClothSimulation(Dead)` 三处执行彻底销毁：`ClothBlendWeight = 0` → `Suspend` → `bDisableClothSimulation = true` → `SetAllowClothActors(false)` → `ReleaseAllClothingResources()` → `RecreateClothingActors()`，令布料无损回退至纯 GPU 蒙皮随尸体贴地；同时死亡入口立即隐藏所有攻击预警圈与激光/特效组件。
3. **无头审计 + 索引登记**：运行无头 60Hz 布娃娃贴地审计（确认 `cloth_off=1 / cloth_sim_entries=0 / freeze_pop_cm=0.00`）与必要 D3D12 实拍，并在 `Docs/Production/README.md` 与 `SourceAssets/<功能>/README.md` 登记完整源路径、回执与回退脚本。

---

## 4. 工程参考实现清单（`ChainWatcher` 完整样板）

- **单招 4 变体生成 + 60fps 精修**：
  - 甩灯攻击：`Tools/Monsters/ChainWatcher/step6_generate_lantern_whip_motionbricks.py` + `step7_polish_lantern_whip_blender.py`
  - 眼球激光：`Tools/Monsters/ChainWatcher/step11_generate_eye_beam_motionbricks.py` + `step12_polish_eye_beam_blender.py`
  - 举手砸地 AOE：`Tools/Monsters/ChainWatcher/step13_generate_ground_slam_motionbricks.py` + `step14_polish_ground_slam_blender.py`
- **全状态机一键重构 + 旧版 SHA-256 备份**：
  - `Tools/Monsters/ChainWatcher/step8_backup_colab_anims.py`
  - `Tools/Monsters/ChainWatcher/step9_generate_full_state_machine_motionbricks.py`
  - `Tools/Monsters/ChainWatcher/step10_polish_full_state_machine_blender.py`
- **UE 5.8 全态入库与无头审计**：
  - `Tools/Monsters/ChainWatcher/step5_import_chain_watcher_anims_ue5.py`
