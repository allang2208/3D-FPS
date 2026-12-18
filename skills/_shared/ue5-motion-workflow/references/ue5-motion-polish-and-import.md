# Blender 5.1 60fps 精修与 UE 5.8 流畅度接入参考

## 1. Blender 5.1 自动化精修参数矩阵（`run_blender_polish.ps1`）

| 动作类型 | 推荐参数组合 | 说明 |
|---|---|---|
| **NPC 待机 / 呼吸 / 对话手势** | `-Fps 60 -RootMode in_place -SmoothWindow 9 -FootLock -SecondaryMotion -Loop` | 锁定双脚防漂移，柔和去抖，脊柱/头颈带自然微惯性，首尾无缝循环 |
| **行走 / 奔跑循环** | `-Fps 60 -RootMode in_place -SmoothWindow 5 -FootLock -Loop -LoopBlendFrames 10` | 保持步频利落不发糊，强锁支撑脚消除滑步 |
| **攻击突进 / 闪避 / 转身（根运动）** | `-Fps 60 -RootMode root_motion -SmoothWindow 5 -FootLock -SecondaryMotion` | 将平面位移写入 `root` 骨骼，导入 UE5 时设置 `enable_root_motion: true` |
| **受击 / 倒地死亡** | `-Fps 60 -RootMode pelvis -SmoothWindow 3 -SecondaryMotion` | 保留完整 3D 骨盆下坠与倒地冲击，极小滤波窗口保留爆发力 |

### 骨架映射校准
- 脚本默认自动识别 FPSGAME UE5 人形骨架命名（`pelvis` / `spine_01..05` / `neck_01` / `head` / `clavicle_l/r` / `upperarm_l/r` / `lowerarm_l/r` / `hand_l/r` / `thigh_l/r` / `calf_l/r` / `foot_l/r` / `ball_l/r`）及 Mixamo/SMPL 别名。
- 若个别角色骨架命名特殊或面朝方向偏差：
  - 使用 `-YawOffsetDeg 90` / `180` / `-90` 修正面朝方向；
  - 传入 `-BoneMap path/to/bone_map.json` 显式覆盖局部映射；
  - 导出同时追加 `-OutputBlend ...` 可在 Blender 核对约束与姿态。

## 2. UE 5.8 后台导入规范（`run_ue_import.ps1`）

导入清单 `import_spec.json` 示例：
```json
{
  "animations": [
    {
      "source_fbx": "D:/FPS3D/FPSGAME/SourceAssets/ChapelNunMotion/R1/Masters/A_ChapelNun_Greet.fbx",
      "destination_path": "/Game/NPCs/ChapelNun/Animations",
      "asset_name": "A_ChapelNun_Greet",
      "skeleton": "/Game/NPCs/ChapelNun/SKEL_ChapelNun",
      "preview_mesh": "/Game/NPCs/ChapelNun/SK_ChapelNun",
      "fps": 60,
      "loop": false,
      "enable_root_motion": false,
      "force_root_lock": true,
      "metadata": {
        "Source": "HY-Motion-1.0 + Blender 60fps Polish"
      }
    }
  ]
}
```
- 包装脚本自动持有互斥锁 `Local\CodexUeMcp-Port-8000` 并等待 UBT/`cl.exe`/`link.exe`/同工程 `UnrealEditor-Cmd.exe` 退出，避免文件锁冲突。
- 内部自动关闭 `Interchange.FeatureFlags.Import.FBX 0` 确保 UE 5.8 `FbxFactory` 稳定按 `custom_sample_rate=60` 采样。

## 3. UE 5.8 运行时流畅度检查清单（AnimBP / Control Rig）

动画资源本身精修到 60fps 后，在引擎侧配合以下 4 项可将流畅度直接拉升到 3A 级：
1. **Inertialization（惯性混合）**：在 AnimGraph 根部放置 `Inertialization` 节点，状态机过渡切换为 `Inertialization`，消除任意状态打断时的硬切抽搐。
2. **Additive 呼吸 + Look-At 叠加**：村镇 NPC 在基础待机上叠加一层极轻幅呼吸与玩家注视（`Look At` / Control Rig 颈部+头部软限位），对话打开时自然抬头。
3. **Foot Placement / Slope Warping**：山地村庄斜坡与楼梯地形启用 Control Rig 脚部贴地，避免悬空或穿地。
4. **Root Motion + Motion Warping**：突进攻击与转身优先采用 `enable_root_motion=true` 并绑定目标朝向/距离扭曲，杜绝脚步与位移脱节。

## 4. 非标准缩放骨架、手腕防扭与分段连招衔接（2026-12-01 突变体 V3 实战沉淀）

- **FBX 导出缩放选项须与原骨架一致**：带非标准根骨缩放的怪物骨架（如 `SK_Mutant3_Claw` 的 `100×` 根缩放）导出时必须传入 `--fbx-scale-options FBX_SCALE_UNITS`（沿用原骨架作者脚本的 `apply_scale_options`）；不可盲用默认 `FBX_SCALE_NONE`，否则 UE5 导入后骨骼尺寸会错位 100 倍。
- **手腕轴向扭曲清理（Swing-Twist 分解 + 参考手轨还原）**：HY-Motion / SMPL-H 重定向到缺少前臂 Twist 骨的骨架时，极易在 `Hand` 骨产生 `110°–176°` 轴向拧转或侧视图反折。精修须对 `Hand` 做骨轴 Swing-Twist 分解，将超出解剖限值（`>22°`）的轴向扭转分摊回 `ForeArm` 旋前/旋后；若原动作的爪型/手型已被认可（如 `ReferenceRake`），优先直接还原原手骨轨迹并在衔接边界做平滑过渡。
- **分段连招锚定真实在用资产与落地前腿部动力学**：替换多段动作中的部分段落（如蓄力→腾空→落地）时，必须先核对 `Content/` 中**当前实际在用版本**（切勿误读旧日期 `.blend`）；衔接首尾帧须对齐至 `0.00°` 连续。腾空末段严禁出现单膝 `1°` 僵直木桩、对侧膝 `>145°` 折夹、脚尖下戳或落地前提前悬空跪姿定格，应做骨盆单调下坠 + 微屈伸腿迎地，落地首段 `0.15–0.20s` 用 2-Bone IK 死锁双脚完成 `15–20 cm` 弹性下压缓冲，再衔接起身。
- **UE 5.8 无头导入跨宿主互斥**：`Tools/MotionPipeline/run_ue_import.ps1` 须等待命令行匹配任意 `FPSGAME\.uproject` 的 `UnrealEditor-Cmd.exe`（包括 F 盘独立制作宿主），防止并发访问共享 DDC 或资产引起 Windows Error Code 32。

## 5. Meshy / 自动绑定人形 NPC 的 72 骨重构、零串染权重与前臂分级扭转（2026-12-04 酒馆实战沉淀）

- **零 UV 误差水密焊接与拓扑分区重建权重**：Meshy 等自动绑定人形网格常出现多壳缝裂（顶点数虚高 2×）、手臂/锁骨权重串染胸裙及 `50–90×` 边拉伸尖刺。修复前先做 UV/法向保护的流形焊接，按拓扑连通域严格隔离双臂、双靴与躯干/裙摆，再做反距离加权拉普拉斯平滑 + 连续 $C^0$ Top-4 单纯形投影，硬门禁验收：`arm_in_torso = 0`、`body_in_arm = 0`、`clav_cross = 0`、`max_inf <= 4`、`zero_w = 0`，动作全帧 `p99.9` 边拉伸 `<= 2.2×`。
- **零破坏兼容旧骨名 + 6 根独立扭转子骨**：保留既有 `UAnimInstance` / IK 依赖的全部原骨名（如 66 原骨名），增补 6 根独立扭转子骨（`upperarm_twist_01_l/r`、`lowerarm_twist_01/02_l/r`，共 72 骨），对齐脊柱中线、臂轴与全 30 指骨局部轴向。
- **前臂旋前/旋后分级与腕部防折弯硬钳位**：消除手腕「糖纸绞拧」与乐器/道具穿模的核心是统一上臂/前臂/手腕规范 T-Pose 零偏置基，将前臂轴向扭转按 `lowerarm 0–15% → lowerarm_twist_02 38–50% → lowerarm_twist_01 78–90% → hand 100%` 平滑分级（腕缝相对扭转 `<= 11°`），上臂 `upperarm_twist_01` 做 `-55%` 反扭护肩，腕关节摆动角硬钳位 `<= 32°`；手持道具类动作（如弹鲁特琴）须在 Blender 多关键帧跑 BVH 碰撞门禁确保 `hand_vs_prop = 0`。参考实现：`Tools/VillageTavernKeeper/RigFix20261204/{rebuild_keeper_rig_weights.py,polish_keeper_motions_v2.py}`、`Tools/WorldGeneration/VillageTavern/Bard20261201/assemble_bard_and_anim.py`。

## 6. 玩家 3P 攀爬重定向、统一战斗起止姿与握拳收指校准（2026-12-05 矿工与工头实战沉淀）

- **破土爬出优先复用玩家 3P GASP 攀爬动作**：当生成式动作（如 HY-Motion）产出的爬行/破土姿态僵硬或手脚撑地发飘时，直接在 UE5 `-nullrhi` 后台以 `export_preview_mesh=False` 导出玩家 3P GASP 攀爬/翻越序列（`1:1 cm`、`FBX_SCALE_ALL`），再在 Blender 重定向到目标怪物骨架（保留撑地双手与重心逐级抬升曲线），可一步到位获得真实借力感。参考实现：`Tools/Monsters/MineZombies/retarget_emerge_from_player_climb.py`。
- **统一战斗起止姿消除切换跳变**：同一角色的多条动作（Idle / Idle_B / Attack / Attack_B / Howl）必须共享同一套规范战斗起止骨盆高度、脊柱倾角与双脚落点，并在首尾缓冲窗内平滑汇合，避免从待机切攻击/激励瞬间发生身高突变或脚底瞬移。
- **雕刻张开手型的握拳与指间收拢校准**：Meshy 生成的手部网格常呈扇形张开；仅绕指节屈曲轴（X/Y）卷曲会导致四指依然横向岔开穿帮。精修握拳（如工头举拳激励）须同时对掌指关节（MCP）与近节指间关节（PIP）施加 Z 轴内收（adduction）并校准拇指包扣方向。参考实现：`Tools/Monsters/ForemanZombie/author_foreman_r6_polish.py`。
- **禁止用 FBX 重新导入的 Rest Pose 做姿态验收**：Blender 重新导入动画 FBX 时会按帧姿态或坐标系转换改写骨架 Rest Pose；核对关节角与手部贴合必须以母版 `.blend` 骨架或 UE 5.8 D3D12 实拍帧为准，不可拿 FBX 重导骨位做数值断言。

## 7. 真 A-Pose 1-DOF 肘铰链零扭转 IK 与高速冲刺零浮空接地（2026-12-06 短锤矿工 V2 & 搬运工 V12 实战沉淀）

- **A-Pose 无独立前臂 Twist 骨的零扭转解算**：Mixamo/A-Pose 骨架（如 `SK_MinerZombie_Base`）若沿用 T-Pose 肘轴假设或无约束极向量 IK，在斜挥/横抡动作（如 `A_HammerMiner_Attack_B`）中极易触发 `+177°` 上臂极向量共线翻面与 `55°+` 腕部折弯。必须基于骨架真实 A-Pose 基准肘铰链轴解算 1-DOF 解析 IK，并施加全帧硬门禁：`RightArm` 扭转 `≤ 48°`（帧间跳变 `≤ 13°/帧`）、`RightForeArm` 扭转 `≤ 38°`、`RightHand` 折弯 `≤ 20°` / 扭转 `≤ 10°`、支撑脚滑移 `0.0 cm`，交付前用 8 帧近景肘腕特写复核。参考实现：`Tools/Monsters/MineZombies/author_hammer_miner_anims.py`。
- **高速冲刺步频与 C++ 根运动 1:1 对齐及零浮空门禁**：冲刺循环动画（如 `A_SupportBeamBrute_UnarmedCharge` V12 方案 A-V3）必须在制作期按目标移速严格定步频（`0.50 s/cycle = 4.00 strides/s ↔ 840 cm/s`），保证运行时 `TickCharge` 与 `OnRep_ChargeState` 均按 `1.0×` 播放且支撑帧离地误差 `MAX_AIR ≤ 0.6 cm`（`0/61` 浮空帧），禁止事后在 C++ 局部叠加临时 `1.35×` 缩放引发主客机步频漂移。参考实现：`Tools/Monsters/SupportBeamBrute/author_unarmed_charge_ab_compare.py`。
- **原地步行重定向严禁「先周期平滑、后去线性趋势」（2026-12-09 血泪根因）**：将带前向位移的 HY-Motion / 动捕步行转为 `in_place` 循环时，必须**先对骨盆 XY 做最小二乘线性去趋势（`np.polyfit`）剥离匀速前进斜坡，再做 `cyclic=True` 高斯平滑与首尾接缝融合**。反之若在非周期斜坡上先做周期平滑，首尾帧会被拉平回零导致趋势斜率误判为 `0`，在成品 FBX 中残留 ~98 cm 锯齿并在循环末以 `>40 cm/frame` 向后弹射（实机表现为反复倒退）。验收门禁：UE5 读回骨盆前向摆幅 `< 10 cm`、单帧步进 `< 2.5 cm`，且与 `AnimationWalkSpeed` 1:1 匹配。参考修复：`Tools/Monsters/BlueCrystalResearcher/retarget_researcher_colab_anims.py`。
- **多肢节肢怪（蜘蛛类）禁用直杆腿，按真 3-DOF 关节与支撑期平贴地面制作**：HY-Motion 仅适配双足人形；8 肢蜘蛛怪（如 `SK_BlueCrystalOreSpider`）须在每条腿构建完整基节/股节/胫跖关节并按权重同步绑定，采用四足交替（metachronal/tetrapod）步态，确保全部足端/掌面在支撑相平贴地面零侧翻、零翻转。参考实现：`Tools/Monsters/BlueCrystalOreSpider/fix_ore_spider_limbs_v12.py`。

## 8. MetaHuman（`SK_Jason_Base`）Colab 动作重定向零反折肘与真实拳击握拳铁律（2026-12-11 侵蚀魔法师实战沉淀）

- **躯干大扭转动作严禁对肘极向量做世界空间 X/Z 硬钳位**：挥拳蓄力时躯干扭转可达 60°–90°，若仍用固定世界空间 `max(X, ...)` / `min(Z, ...)` 强推肘部，会把肘点推到腕骨另一侧，导致 `du × dl` 瞬间反号 180°、`upperarm_l` 轴扭飙至 `±170°` 并把肩袖拧成麻花。必须直接沿用源动作肘极向量 `c_le_rel` + 纯 1-DOF 肘单轴铰链（`q_between(q_rot(q_du, dl0), dl) * q_du`），硬断言全帧肘铰链轴 `min_elbow_hinge_z > 0`（无反折、无跳变）。
- **上臂右乘本地分解与 V9 前臂扭转分配**：`upperarm_twist_01_l`（近肩 `1/3`）与 `upperarm_twist_02_l`（近肘 `2/3`）须从**右乘本地增量** `dq_local = inv(base_ua) * cur_ua` 提取绕自身 `+X` 轴的真实轴扭，并分别施加 `-66%` / `-33%` 反扭（切忌左乘 `cur * inv(base)`）；前臂严格遵循 V9 拓扑——`lowerarm_twist_01_l` 在近腕端分配 `+100%`、`lowerarm_twist_02_l` 在近肘端分配 `+50%`（严禁倒置）；烘焙前检查网格 `post_process_anim_blueprint`（`SK_Jason_Base` 已挂原生 `ABP_Body_PostProcess` 时不再二次驱动 `lowerarm_correctiveRoot`）。
- **MetaHuman 手指局部 `-Z` 掌内屈曲与拳击握拳校准**：`SK_Jason_Base` 的全部四指掌内屈曲轴为局部 **`-Z`**（误用 `+Y` 会导致散指外翻）。构建紧实拳击握拳须以 `A_Jason_SwordGrip` 原生验证屈曲为基准，叠加四指 `-Z` 深度收指 + 微幅 `adduct_y` 侧向并拢 + `ring/pinky_metacarpal` 掌骨 `-Z` 收杯（`-7° / -11.5°`），并将 `thumb_01..03` 横扣在食指与中指中节外侧（不缩进掌内、零穿模）。参考实现：`Tools/Monsters/ScorchedFireMage/retarget_pavel_colab_punches_ue5.py`。
- **HY-Motion 1.0 持械狂暴挥击手腕朝向与收尾脚重心精修（2026-12-13）**：原始 HY-Motion 冲锋挥击常在无武器先验下输出 `-140°..-172°` 反向腕滚转（导致挂接十字镐/战斧倒扣贴近胸腹）及收尾段后脚腾空重心漂浮；精修脚本须在重定向后执行：① 腕关节局部滚转/外展钳位，确保镐刃/武器尖端全程朝外沿挥砍切线；② 收尾 `0.45 s` 强制双足接地承重过渡（脚底 `Z=0.0 cm` 支撑锁脚 + 骨盆重心平稳落回两足中垂线）并 `C2` 融合回 `Idle` 第 0 帧。参考实现：`Tools/Monsters/CrystalCorruptedMiner/polish_frenzied_charge_v02.py`。

## 9. Blender 5.1 FBX 首帧绑定姿陷阱、解剖铰链双骨臂 IK、评估网格逐脚接地与长柄重击曲线（2026-12-16 提灯/持烛魔偶实战沉淀）

- **Blender 5.1 动画 FBX 首帧绑定姿陷阱（严禁重导 FBX 读 `matrix_basis`）**：Blender 5.1 `export_scene.fbx` 导出纯骨架动画时，会把**第 1 帧姿态**写为 FBX 内部 Bind Pose；若后续精修脚本通过重新导入 `A_*_Idle.fbx` 读取第 0 帧 `matrix_basis` 作为起止锚点，将全部读回单位阵（A-Pose），导致动作首尾接缝在 UE5 中发生猛烈弹回与脱手。正确做法：在主精修脚本操作**母版 `.blend` 原生骨空间**时，同步把第 0 帧规范骨矩阵导出为 JSON（如 `idle0_native_anchor.json`），所有后续二次精修（如单独强化连击/统一修脚）直接加载该原生锚点 JSON。参考实现：`Tools/Monsters/CandleHusk/{step6b_polish_candlehusk_full_suite.py,step6c_rebuild_burst_double_thrust.py}`。
- **解剖铰链对齐双骨臂 IK + `±34°` `+X` 肱骨扭转硬钳位 + 胸局部下垂极向量**：无独立上臂扭转骨的长袍人形骨架在大范围单手挥斧或双手长柄横扫/突刺中，自由极向量 IK 极易引起 `99.5°` 上臂内旋把宽袖拧成鼓包，以及 `62°` 肘部侧向内翻/外翻错位。精修须在胸部局部坐标系构建下垂外展极向量、沿真实解剖铰链面求解 2-Bone Arm IK，并对上臂绕骨轴 `+X` 施加 `±34°` 硬钳位（实测将轴扭由 `99.5° → 34°`、肘侧偏由 `62.2° → 10.8°`，彻底消除袖口拧皱与斧刃反扣）。参考实现：`Tools/Monsters/LanternHusk/step7d_rebuild_left_axe_coordinated.py`、`Tools/Monsters/CandleHusk/step6c_rebuild_burst_double_thrust.py`。
- **通用解析双骨腿 IK + 评估网格逐脚底面校准（终结悬空脚）**：传统单点 `minZ` 整体平移骨盆在非对称单脚支撑/跨步动作中会留下另一只支撑脚 `3–8 cm` 悬空，或与 UE5 胶囊体底面（`CapHalfH + FloorDist + MeshRelZ`）不齐。须改用**评估后变形网格（`evaluated_depsgraph`）逐帧测量左右脚底真实顶点低点**，结合 UE5 精确等效地平面（如 `FLOOR_Z = -1.81 cm`）对所有支撑相脚掌施加解析双骨腿 IK 锁地与骨盆高度补偿，验收门禁达到 `bothHeelAir_gt1cm = 0 / 全帧`。参考实现：`Tools/Monsters/CandleHusk/step6d_ground_all_candlehusk_suite.py`。
- **重武器非线性鞭打曲线（C1 Whip）+ 顿帧与 UE 5.8 SingleNodeInstance D3D12 抽帧铁律**：长柄二连突刺与横扫严禁线性匀速插值（否则缺乏爆发力）；出击相采用 $C^1$ 连续加速曲线 `smoothstep(1 - (1 - x)^2.2)` 压缩发力窗、极值点插入短顿帧（hit-stop hold）再顺滑回撤，可显著增强打击重量感。另在 UE 5.8 无头 D3D12 序列审片脚本中，对 `SingleNodeInstance` 抽帧必须按 `play_animation → stop → set_play_rate(0.0) → set_position(t, False)` 顺序执行，并在首格（Panel 1）前补足至少 5 帧 `capture_scene()` 预热，杜绝首帧残留上一动画末帧或黑屏。

## 10. Colab `hymotion_lite` 巨型提灯追击动作定向精修标准（2026-12-18 提灯/无眼观者 V4.4 实战沉淀）

当 Colab `hymotion_lite` 生成大型怪追击（Chase）循环动作出现**斜向蟹步偏航、双手对称空摆不像提重物、或 SMPL-H 重定向导致裸足 `-85°` 异常内翻歪脚**时，必须按以下四项硬门禁做 Blender 5.1 定向精修（参考脚本：`Tools/Monsters/ChainWatcher/step20_polish_c4_chase_v2_blender.py`）：

- **零偏航朝向归零（Dead-Straight Heading）**：对骨盆、上胸与头/眼球朝向逐帧消除均值偏航漂移，硬门禁锁定骨盆 `≤ ±0.5°`、上胸与头 `0.0°` 正对正前方（`+Y`），杜绝实机追人斜身横跑。
- **非对称持物臂与空手猎手摆臂分离**：持重物臂（如 170 kg 6 链灯笼右臂）施加重力下沉偏置与小幅承重惯性摆动，空手左臂收紧贴肋做前倾猛扑猎手摆臂，消除“空手慢跑感”。
- **矢状面腿步态与裸足防内翻钳位**：将双腿回拉至干净矢状面迈步轨，并将裸足脚踝滚转钳位在自然 `±5.0°`（彻底根治 SMPL-H 重定向常见的 `-85.8°` 歪脚崴踝），叠加评估网格精确贴地（`≤ 0.2 cm`）与 480Hz 过阻尼 170 kg 挂件链物理。
- **UE 5.8 原地循环导入口径**：循环追击序列严格 `enable_root_motion = False`、`force_root_lock = True`、`60 fps`，并核验本体与同骨架变体（如 `SK_ChainWatcher` 与 `SK_EyelessWatcher`）零额外资产共用。
