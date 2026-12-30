# CandleHusk（持烛魔偶）制作源、5 烛长柄大烛台、全 9 条双手长柄动画、V3.3 二连刺重构与死亡布娃娃跨盘索引（`V3.3b · 180 cm 长柄五烛台 × 二连刺 V3.3 递进收发/衔接重修 × 专属死亡布娃娃与落地烛台`）

- **所属区域**：树篱迷宫异位面（`HedgeMaze` · 普通级 Lv5 中距魔导/长柄构装体）

## 音效接入 R1

[现役清单及恢复](../../Docs/Publication/HedgeCombatFinal20261230/README.md) · 正式导入直接读取定稿母带。试听路径只记录制作时的选择。

2026-12-29，树篱迷宫普通级持烛魔偶。当前 V16 等级为 8。仅持烛魔偶使用本批声音，提灯畸偶继续使用原来的法球爆裂声。保留动作、伤害、AI 和掉落规则。

| 选样 | 接入声部 |
|---|---|
| B 幽蓝烛息 | 待机循环、警觉 |
| A 锻铁巡卫 | 步行 4 条、追击 4 条、受击 2 条 |
| D 锈蚀刑具 | 横扫、二连刺、冲刺五连刺、轻重命中、法球蓄力发射、飞行循环、炸裂 |
| C 破钟余响 | 死亡、独立烛台碰撞 |

- [定稿清单与来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Audio/AudioR1_20261229/provenance.json) · [22 条母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Audio/AudioR1_20261229/FinalMasters/) · [导入清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Audio/AudioR1_20261229/import_spec.json)。从候选原位选取 48 kHz、24 bit 单声道，保留起音、循环接缝与音量。仅 Idle 与 OrbFlight 循环。
- 正式路径 `/Game/Monsters/CandleHusk/Audio/R1/SW_CH_*`，实盘 [F 盘 Content](F:/FPSGAMEData/Content/Monsters/CandleHusk/Audio/R1/)。[导入回执](F:/FPSGAMEData/ArtProduction/CandleHusk/AudioR1_20261229/import_receipt.json) · [功能代码](../../Source/FPSGAME/Monsters/CandleHuskAudio.cpp) · [命中与落地](../../Source/FPSGAME/Monsters/CandleHuskMonster.cpp) · [共用弹体](../../Source/FPSGAME/Monsters/LanternHuskArcaneOrb.cpp)。
- 动作声从当前攻击序号及服务器起始时间还原的动画进度切入。走跑读取本地动画循环相位，步行右脚/左脚为 1、39 帧，追击四次踏地为 23、46、69、92 帧（60 fps，零基）。近战接触按实际扣血分段，警觉、受击与法球炸裂由服务器发送短时表现事件。死亡跟随死亡动画，烛台在各端第一次物理碰撞时发声，历史尸体不补播。
- 恢复时优先保留现有已保存包和母带。需从候选重建时，用 [选样脚本](../../Tools/Monsters/CandleHusk/select_audio_r1.py) 的 `--data-root F:/FPSGAMEData` 重建同名母带和清单。仅当本批正式包尚不存在时，才通过 `Tools/Build/Invoke-UEPython.ps1` 提交 [导入脚本](../../Tools/Monsters/CandleHusk/import_audio_r1.py)，使用 `-nullrhi`。不自动覆盖或删除已有包。NAS 待备份，未进行实机与联机试听。

## 音效候选 R1

2026-12-29，按当前持烛魔偶动作制作。仅交付内部试听，未定稿、未导入、未改玩法，NAS 待备份。Colab 工作站未连接，本批采用项目现有音源和有授权记录的 CC0 金属拟音。

- 打开试听页（历史） · A 到 D 快听（历史）。A 锻铁巡卫、B 幽蓝烛息、C 破钟余响、D 锈蚀刑具。快听每组 8 秒。每组完整试听条 22.2 秒，包含少量庭院早期反射。
- 88 条独立候选（历史） · [制作来源、切片与授权记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Audio/Audition_R1_20261229/provenance.json) · [音量与时长](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Audio/Audition_R1_20261229/manifest.json)。每组 22 条单声道 PCM WAV，48 kHz / 24 bit。巡逻和追击各 4 个变体，受击 2 个变体。
- [合成脚本](../../Tools/Monsters/CandleHusk/compose_candlehusk_r1.py) 和 [试听页模板](../../Tools/Monsters/CandleHusk/candlehusk_audition.html) 为 R1 恢复入口。从工程根运行 `python -B Tools/Monsters/CandleHusk/compose_candlehusk_r1.py --data-root F:/FPSGAMEData` 会重建本批同名候选和试听页，保留来源清单中的所有依赖。
- 横扫破风对准 0.38 秒，二连刺为 0.38、0.81 秒，五连刺为 0.42、0.68、0.95、1.22、1.48 秒。命中层单独交付，试听仅在第五刺叠加。法球 0.78 秒发射，示例飞行 0.64 秒。烛台示例落地为死亡后 0.92 秒。实际接入时用真实命中、碰撞及移动状态，保留动作时钟。

## 模型与动作

- **核心构造与迭代记录（2026-12-15）**：
  - **V2.2 升级 · 180 cm 长柄 5 烛哥特大烛台与真实握拳通道匹配（`SM_CandleHusk_Candelabra`）**：
    - 在 V1 5 烛冠顶基础上全面延长重构为长柄武器形态：`25,751` 顶 / `26,084` 面，总长 **`179.4 cm`**（`Z ∈ [-78.5..+100.9] cm`，冠宽 `47.1 cm`）：尾部 6 翼哥特配重锤刺（`-78.5..-65.0 cm`）+ **35 cm 后段左手双手握持螺旋牛皮区**（`-65.2..-30.2 cm`，理想左手后握锚点 `Z=-45.0 cm` 写入 `candle_sockets.json`）+ 下段螺旋凹槽锻铁杆与铆钉箍环 + **右手主握螺旋牛皮区**（`-9.2..+9.5 cm`，直径 `2.46 cm` 匹配真实握拳内径）+ 8 肋哥特灯笼护手球 + **42.5 cm 延长上段螺旋凹槽长杆**（配 2 道铆钉加固箍）+ 战戟横刺护手与八瓣花萼柱头 + 5 烛滴蜡哥特冠顶。
    - **真实动画握拳孔道精准匹配（零双重卷曲）**：实测全 8 条共享动画均自带 `68°/74°/52°` 四指与 `43°/42°` 拇指握拳动画；在保持 `Mesh_Body` 骨骼与顶点数 100% 原始无畸变前提下，直接从真实 `A_LanternHusk_Idle f15` 握拳内环求解最优握柄中心与轴向（微倾 `+7°` 枪杆前领角，零穿腕、零插地：`Idle` 尾端离地 `+95.7 cm`、`Walk` `+48.2 cm`、`Chase` 前端 `+47.7 cm`），四指指腹、拇指与掌心严丝合缝紧扣螺旋皮柄；5 烛扇面与前视及水平戳刺垂直展开。
    - 独立静态武器 `/Game/Monsters/CandleHusk/Props/SM_CandleHusk_Candelabra`：Non-Nanite 3 级 LOD（`[49,494 / 24,747 / 10,889]` tris）、胶囊碰撞与 5 处刷新 `candle_wick_1..5` 挂点。
    - 骨架网格 `/Game/Monsters/CandleHusk/SK_CandleHusk`（3-LOD `[147,882 / 91,320 / 34,019]` verts，Plan A 布料 `LanternHusk_SkirtDrapeV3_1`：`detached_dynamic_fallback=0 / max_abs_bary=0.9934 / over_2=0 / invalid=0 / max_offset_cm=1.2299`）与 `CorpseFollow/SK_CandleHusk_CorpseFollow`（3-LOD `[147,882 / 54,689 / 31,834]` verts）均已同步刷新 5 处 `weapon_r` 新烛芯挂点。
  - **V1 历史基座（已由 V2.2 原位升级覆盖）**：原短柄版（`92.7 cm`）仍保留 `CandleHusk_Candelabra_Editable.blend` / `CandleHusk_Master_V1.blend` 与 V1 审片板可追溯。
  - **2K/1K 流送 PBR 与 Substrate SM6 材质**：`T_CandleHusk_CandelabraIron_{BC,N,ORM}`（2048，锻黑哥特铁 + 铜绿古韵棱磨与锤击肌理）、`T_CandleHusk_TallowWax_{BC,N,ORM}`（2048，古旧蜂蜡 + 顶端暖蜜次表面光带与微烟熏皿缘）、`T_CandleHusk_GripLeather_{BC,N,ORM}`（1024，深褐交叠牛皮）；新建 SM6 零报错材质 `M_CandleHusk_CandelabraPBR`（含 `EyeAdaptationInverse` 限幅 `[0.35, 2.0]` 的蜡顶次表面暖光）与 `M_CandleHusk_WickEmber`，4 套实例 `MI_CandleHusk_{CandelabraIron,GripLeather,TallowWax,WickEmber}`。
  - **独立武器资产与骨骼角色集成**：
    - 独立静态武器 `/Game/Monsters/CandleHusk/Props/SM_CandleHusk_Candelabra`：Non-Nanite 3 级 LOD（`[40,226 / 20,113 / 8,849]` tris）、简单胶囊碰撞与 5 处 `StaticMeshSocket`（`candle_wick_1..5`）。
    - 完整怪物骨架网格 `/Game/Monsters/CandleHusk/SK_CandleHusk` 与 `CorpseFollow/SK_CandleHusk_CorpseFollow`：100% 沿用 `LanternHusk_Master_V3.blend` V3.7b 底座（水密流形躯干 + SKILL §1.1 上臀内收 + 5 舌不规则残破兜布 + 哥特铁笼断手魔晶头模 + 缝合苍绿前臂与黑铁腕箍），卸除左斧与右修剪钩，右手 `weapon_r` 100% 绑定 `1.06×` 英雄尺度 5 烛大烛台（待机实测 `up=(-0.009,-0.15,0.989)` 距垂直仅 `8.6°`、5 烛正面展开无遮挡、零掌指穿模），左手保留空手苍绿缝合爪；零复制共享 `/Game/Monsters/LanternHusk/SK_LanternHusk_Skeleton`、`PA_LanternHusk` 与全 8 条 60fps 动画。
    - 两阶段 Plan A 零穿模 Chaos Cloth（`LanternHusk_SkirtDrapeV3_0`，`13` 胶囊 + `Backstop=9 cm / AnimDrive=0.12 / Subdiv=4`：`verts=7696 mappings=7696 pinned=480 detached_dynamic_fallback=0 max_abs_bary=0.9934 over_2=0 invalid=0 max_offset_cm=1.2299`）；3 级 Non-Nanite LOD（活体 `[141084, 87526, 30452]` / `CorpseFollow` `[141084, 52368, 30391]`）；C++ `SetCandleHuskWickSockets` 基于 `RefSkeleton` 精确写入 `weapon_r` 网格级 `candle_wick_1..5` 挂点。
  - **合规 5 烛活火与暖金烛光（`ue5-lighting-workflow §3.6`）**：严禁自制火焰着色器，克隆自项目认可火焰源 `/Game/Props/RomanColumn20260915/NS_TorchFlame`（复用 `MI_TorchSoft_Flame01/02`、剥离 `NE_Ashes` / `NE_Heat`、`bLocalSpace=True`、精准锁定 `~3.9×7.6 cm` 外焰与 `~2.4×4.8 cm` 金色内芯与 `±7°` 柔和摇曳）至 `/Game/Monsters/CandleHusk/VFX/NS_CandleHusk_CandleFlame`；运行时客户端专属挂载 5 处 `candle_wick_1..5`（`SetUsingAbsoluteRotation(true)` 保证奔跑/挥击时火苗自然竖直朝上）、26–32 m 滞回休眠、死亡立即熄灭；配单盏合规无影暖金点光 `CandelabraGlowLight`（`Unitless`、`bUseInverseSquaredFalloff=false`、`k=7.5`、`R=260 cm`、`I=1.35`、`InvExp=0.76`、`Specular=0.20`、`MaxDraw=3200 / Fade=600`、`13.3 Hz` 微曳），Dedicated Server 零开销。
  - **V3.2 升级 · 全 8 条动作自然度重修、159° 全幅横扫、冲刺速度 +50% + 全段击退与移速对齐提灯畸偶（2026-12-15）**：
    - **Blender 5.1 V3.2 全 8 条 60fps 专项精修（`step6b_polish_candlehusk_full_suite.py`）**：
      - 全部 8 条共享 `/Game/Monsters/LanternHusk/SK_LanternHusk_Skeleton`、`enable_root_motion=false`、`force_root_lock=true`，并修复 `Spine1/2/3` 侧倾 roll 与头部死盯正前 `0°`（`q_hunch_only`）：
        1. `A_CandleHusk_Idle`（`ch_idle_v01`，Loop `3.40s`）：收窄旧 72 cm 宽马步（`idle_narrow_hip_deg=7.5°`）、恢复 `0.75×` 有机呼吸摆动，作为全 8 条统一收放锚点（`torsoClr=16.3 cm / L_IK=0.0 mm / gnd<=0.03 cm`）；
        2. `A_CandleHusk_Walk`（由瘸步偏扭 `ch_walk_v03` 切回对称 **`ch_walk_v01 [10:48]`**，Loop `1.25s`，原速 `134 cm/s` 精准匹配 `PatrolWalkSpeed=135`）：对称沉步重踏巡逻（`torsoClr=16.5 cm / L_IK=0.0 mm / gnd<=0.12 cm`）；
        3. `A_CandleHusk_Chase`（`ch_chase_v02 [29:70]`，Loop `1.55s`）：低姿压杆、肘部下收直视追击（`torsoClr=15.2 cm / L_IK=0.0 mm / gnd<=0.17 cm`）；
        4. `A_CandleHusk_PolearmSweep`（`ch_sweep_v01`，`1.50s`）：**胸廓旋转坐标系 + 垂直净空公式保障**，彻底释放被 V3.0 压成 `68°` 的挥幅至 **`159°`（`-94° → +65°`）** 全幅宽弧横扫且零贴腹穿模（`torsoClr=19.3 cm / L_IK=0.0 mm / gnd<=0.36 cm`）；
        5. `A_CandleHusk_ArcaneOrb`（`ch_orb_cast_v01`，`1.65s`）：全三节脊柱去除原 `68°` 侧倾 roll，改为纯正后仰蓄能 → 猛力前甩头发射冷蓝能量球（`torsoClr=17.8 cm / wickZ=171.1 cm`）；
        6. `A_CandleHusk_ChargeThrust_C3` / `C4`（`[12:76]`，`2.25s`）与 `A_CandleHusk_BurstDoubleThrust`（`B4 [11:62]`，`2.25s`）：裁除起手转向杂帧、按真实冲刺速度轴（`4.5–5.0 m/s`）直向对齐、压低肘部极向量彻底消除「鸡翅肘」并加入匹配 C++ 5 段判定的 **5 拍递进前刺脉冲**，`pelX ∈ [-4.5,+4.5] cm` 零漂移原地冲刺（`L_IK=0.0 mm`，`gnd<=0.30 cm`）。
      - 正式回执：`F:/FPSGAMEData/ArtProduction/CandleHusk/ColabMotion_20261215/motion_import_v32_receipt.json`（含同期重导的 `A_LanternHusk_AttackLeftAxe` 手腕解缠修复版）；被替换的 `ch_walk_v03.{npz,bvh}` 已归档至 `trash/CandleHusk_ColabMotion_20261215_FullSuite/05_polearm_walk/Candidates/`。
    - **C++ 速度、击退与矿工标准判定升级（`CandleHuskMonster.{h,cpp}`）**：
      - **基础移速显式对齐提灯畸偶**：`PatrolWalkSpeed = 135 cm/s`、`ChaseMoveSpeed = 340 cm/s`；
      - **双手冲刺速度 +50% 与全 5 段强击退**：`ChargeThrustSpeedCM = 510 cm/s`（`340 × 1.5`）、触发距 `300..980 cm`、`CloseChargeBrakeCM = 74 cm`；5 段物理判定与 V3.2 动画 5 拍脉冲毫秒级对齐（`0.42 / 0.68 / 0.95 / 1.22 / 1.48 s`），**前 4 段每跳施加 `KB=270 / Lift=110` 推飞击退 + 第 5 段终结 `KB=560 / Lift=165` 重击退**（弹反即刻打断）；
      - `B4` 二连刺同步强化击退（第一刺 `210/80`、第二刺终结 `460/140`），`PolearmSweep` 横扫半弧扩至 `±78°`（`KB=340 / Lift=110`）；保持矿工 `LongMeleeRange` 标准距离（`285 / 275 / 245 / 315 cm`）、表面扣减、双射线视线与冰墙/防线拦截。
  - **V3.3 升级 · 专属 60fps 双手长柄死亡动画 + 矿工标准方案 C V2 写实布娃娃 + 180 cm 烛台物理脱落（2026-12-15）**：
    - **Blender 5.1 专属 `A_CandleHusk_Death` & 空手 `SK_CandleHusk_CorpseFollow`（`step7_author_candlehusk_death_and_corpse.py`）**：制作 60fps 专属双手持杆死亡倒地动画（`115f / 1.90s`，起帧严格锚定现役 `Idle` 对角握杆姿、`2H_L_IK_med=0.0 mm`、交接时刻 `@0.717s` 烛台离地 `19.8 cm` / 躯干净空 `10.1 cm`、5 帧贴地误差 `<=0.86 cm`）；重导空手版 `SK_CandleHusk_CorpseFollow`（卸除随体烛台几何，`72,251` 顶，写入 `weapon_r` 精确 `candelabra_drop_anchor` 挂点）并为 `SM_CandleHusk_Candelabra` 烘焙平落不滚动的 `NDOP10_X` 简单碰撞，死亡交接瞬间物理释放 180 cm 大烛台自由落地并 `2.6s` 后休眠。
    - **矿工标准 V4 `PA_LanternHusk`（18 体/17 关节）与方案 C V2 衰减式 SLERP 肌张力布娃娃**：在 `ALanternHuskMonster` / `ACandleHuskMonster` / `UHumanoidRagdollBudget` 全面实装矿工同源方案 C V2 写实布娃娃（`Core 115 / Proximal 68 / Distal 40 → 0` `0.48s` 立方缓出、`ClampExact`、双向投影 `0.25/0.22`、`DeadWeightPhysicalMaterial`、1 字节 `ReplicatedDeathHitZone`〔含 `lantern*->Head`〕、防空坠/靠墙提前交接、落稳 `0.00 ms` 冻结、专用服零开销、CVar `fps.Monster.RagdollMuscleDecay 0/1` A/B 切换）；客户端预加载 `DroppedCandelabraAsset` + 落点防穿地抬升 + `WakeAllRigidBodies` 已随 `UnrealEditor-FPSGAME.dll` 编链生效，`MineMonsterDeathAudit -HuskOnly -AllowCommandletRendering` **`4/4 PASS`（`DEATH_AUDIT_EXIT=0`）**，实测落地 180 cm 烛台全程可见贴地（`[DROP_PROP] vis=1 reg=1 sim=0 boundsMinZ=1.9 cm`），CandleHusk 脊柱弯折由旧版 `128.0°→124.5°` 收敛至 `52.0°`、落稳 `4.45s→3.20s`（爆头 `2.85s`）、`stretch=0.05cm`、`freezeJump=0.00cm`、`postFreezeTick=0`。
  - **V3.3b 升级 · `A_CandleHusk_BurstDoubleThrust` 二连刺递进发力与首尾无痕衔接彻底重构（2026-12-15）**：
    - **根因排查**：原 Colab 源 `ch_burst_lunge_v04.npz` 实为 `4.15 m` 助跑飞扑（`maxTorsoTilt=110.0° @ f34`），导致旧 `step6b` 的 `to_euler("XYZ")` 在第二刺爆发帧（`f33..39`）发生 `-245°` 万向锁翻转；且旧 `trim=(11,62)` 砍掉起势前 11 帧（起手 8 帧强扯进下蹲）、长杆幅度被锁死 `<10 cm` 导致中段看不出回撤再刺，末尾仅留 14 帧将烛台从 `6.5°` 硬甩回 `46° Idle[0]`。
    - **Blender 5.1 单趟左翼长枪生物力学重构 + 上臂/肘关节解剖精修（`step6c_rebuild_burst_double_thrust.py`）**：严格匹配 `SK_CandleHusk` 右前/左后双手皮柄拓扑与 `Idle[0]` 左侧低/右侧高对角架势（零交叉绕腹），采用**完整肘部铰链平面对齐双骨臂 IK + `±34°` 上臂 `+X` 轴向扭转限幅 + 胸廓局部下垂肘极向量 + 独立锁骨微跟动**（根治旧版 `-99.5°` 左上臂麻花扭转、`-62.2°` 肘部侧折、`-77.3°` 肘扭及袖口鼓包），结合 `+X` 真实前臂扭转分载与解析双骨腿部 IK + 评估网格脚底校准，与 C++ `ACandleHuskMonster::StepActiveAttack` 毫秒级对齐（`136f / 2.25s @ 60fps`）：
      - `0.00..0.34s`：自精确 `A_CandleHusk_Idle[0]`（`46°`）顺滑压杆入**第一刺左翼蓄势（`Chamber #1`，`+24°` 胸扭）**；
      - `0.38..0.68s`：**第一刺爆发箭步前戳**（`Hit1 +45.1 cm` 行程，对齐 C++ Lunge `0.38..0.60s` / Hit1 `0.52..0.68s` / 峰值 `0.58s`）；
      - `0.68..1.14s`：**中段 `-52.7 cm` 深度回撤再蓄势（`Deep Re-Chamber #2`，`+32°` 深扭）**，清晰传达二段重刺前摇（对齐 C++ Re-Aim `0.82..1.20s` / Reset `1.15s`）；
      - `1.16..1.54s`：**第二刺终结重戳**（`Hit2 +62.4 cm` 行程、较第一刺再深 `+9.8 cm`，对齐 C++ Lunge `1.16..1.42s` / Hit2 `1.30..1.48s` / 峰值 `1.38s`）；
      - `1.54..2.25s`：重击惯性回坐 + 完整 `0.55s` 两拍步法顺滑抬杆无缝回归精确 `Idle[0]`（首尾像素级重合）。
      - 量化全过：`max_upperarm_twist_x = 34.0°`（原 `99.5°`）、`max_elbow_sidebend = 13.3°`（原 `62.2°`）、`max_elbow_twist = 18.2°`（原 `77.3°`）、`left_elbow = 77.2°..129.0°`（原下探 `61.7°`）、`L_IK_max = 0.0 mm`、`min_torso_clr = 12.3 cm`、`planted_max_err = 0.08 cm`、`both_airborne = 0`；无损单动作重导 UE 5.8（`step8d_reimport_double_thrust_v33_ue5.py`，保留 `SK_CandleHusk` 与布料零改动），UE 5.8 D3D12 连续 60Hz 布料 + 5 烛实光 8 格目检肩袖顺滑、零穿模零尖刺（`MaxBounds=(46.5, 52.6, 99.5) cm`）。旧版母带完整备份至 `Masters/_Before_V33DoubleThrust/A_CandleHusk_BurstDoubleThrust.fbx`。
  - **V3.4 升级 · 全 8 条战斗/移动动画普遍脚部浮空逐条根治（解析双骨腿部 IK + 逐脚网格鞋底校准，2026-12-16）**：
    - **根因审计（实机 `CapHalfH=96 + FloorDist=+2.15 + MeshRelZ=-97.0 = +1.15 cm` 关系下的 UE 5.8 逐脚跟/脚掌实测）**：旧 `step6b` 仅将整网 `min(L, R)` 对齐 `FLOOR_Z`，导致 `Idle` 左脚全程浮空 `+4.0..+10.5 cm`（跟）/`+1.4..+8.5 cm`（掌）、`ArcaneOrb` 左脚浮空 `+2.0..+7.6 cm`、`PolearmSweep`/`Walk` 右脚跟从未落平（`+0.2..+12.5 cm`），`Chase`（`19/47 = 40%` 帧双跟浮空 `+7.2 cm`）、`ChargeThrust_C3`（`27/69 = 39%` 帧双跟浮空 `+7.2 cm`）、`ChargeThrust_C4`（`40/69 = 58%` 帧双跟浮空 `+8.2 cm`）存在大量腾空帧与踮脚悬空。
    - **全套无损下盘重解（`step6d_ground_all_candlehusk_suite.py` + 同步 `step6c` + 批量 UE 5.8 重导 `step8e_reimport_all8_groundfix_ue5.py`）**：100% 保留全部 8 条动画的上半身动作、`159°` 横扫弧度、5 拍冲刺脉冲、双手皮柄与上臂精修成果，将全部下盘替换为髋同步解析双骨腿部 IK + 逐脚评估网格最低顶点校准（`FLOOR_Z = -1.81 cm`）：
      - 站立类 `Idle` / `ArcaneOrb`：双脚全程平贴零滑步（实机跟/掌 `[-1.0..-0.7] cm`，`planted_max_err = 0.01 cm`）；
      - 移动/冲刺类 `Walk`（`58%` 站立双支撑）/ `Chase`（`54%` 零腾空追击步）/ `ChargeThrust_C3` & `C4`（`53%` 零腾空 6 步长枪冲刺 + 两拍急停回正）：左右完全对称，全 492 采样帧 **`bothHeelAir_gt1cm = 0`**、`minHeel ∈ [-1.3..-0.6] cm`、`planted_max_err <= 0.06 cm`；
      - 战斗类 `PolearmSweep` & `BurstDoubleThrust`：无缝对齐新双脚平贴 `Idle[0]`，两拍稳健步法零双脚腾空（`0/46` & `0/69`）；
      - 全部旧版母带完整备份至 `Masters/_Before_FootGroundFix_20261216/`；UE 5.8 D3D12 低机位 8 条贴地阴影实拍板（`Sheet_CandleHusk_All8_GroundContact_UE5_D3D12.png`，实机 `Z = +1.15 cm` + 60Hz 布料 `MaxBounds=(51.1, 37.5, 99.3) cm` + 5 烛活火）逐格目检脚底与投影无缝严贴。
  - **V3.5 升级 · 二连击与横扫急速出手、大幅前刺打击感强化 + 原生 Idle[0] 锚点修复 + 怪物数值总表同步（2026-12-16）**：
    - **`A_CandleHusk_BurstDoubleThrust` V3.5（`106f / 1.75s @ 60fps`，`step6c_rebuild_burst_double_thrust.py`）**：压缩总长 `2.25s → 1.75s`，双段甩刺改用 C1 连续非线性爆发曲线（`0.11s` 爆发甩刺 + 顿挫定帧 + 深度前箭步），显著放大前刺行程（`Hit1 +62.1 cm`、`Re-Chamber -67.6 cm`、`Hit2 +79.0 cm` / 前探 `154.7 cm`、二段较一段再深 `+11.4 cm`），并根治旧 FBX 复导起止 A-Pose 锚点误差（改为 `step6d` 导出的 `.blend` 原生 `idle0_native_anchor.json`，首尾像素级匹配 `Idle[0]`）；量化全过：`max_elbow_sidebend = 10.8°`、`max_upperarm_twist_x = 34.0°`、`L_IK_max = 0.0 mm`、`torsoClr = 12.9 cm`、`planted_max_err = 0.16 cm`、`UE5 bothHeelAir = 0/53`。
    - **`A_CandleHusk_PolearmSweep` V3.5（`70f / 1.15s @ 60fps`，`step6b` + `step6d --only` + `step6e`）**：压缩总长 `1.50s → 1.15s`，将 **`163°`（`-96° → +67°`）** 宽弧横扫收紧至 **`0.12s` 爆发甩劈（`0.29..0.41s`）+ `0.20s` 重击减速停顿**，叠加前踏压重（`pelY -10.9 cm`、`torsoClr = 19.3 cm`、`L_IK = 0.0 mm`、`planted_max_err = 0.03 cm`、`UE5 bothHeelAir = 0/35`）。
    - **C++ 同步（`CandleHuskMonster.{h,cpp}`）**：二连刺同步命中窗口（`0.30..0.43s` / 重置 `0.60s` / `0.72..0.89s`）、增强突进脉冲（`315 / 405 cm/s`）、有效射程加长（`+8 / +22 cm`）与击退（`260/95` & `520/160`），`GetDurationFor` 同步 `1.75f`；横扫同步窗口（`0.30..0.46s`）、新增前踏脉冲（`195 cm/s`）与击退（`400/130`），`GetDurationFor` 同步 `1.15f`。
    - **UE 5.8 重导与 D3D12 实拍**：全部 8 条 UE5 逐脚实测 `bothHeelAir_gt1cm = 0/465`；D3D12 60Hz 布料 `MaxBounds = (52.7, 34.6, 99.9) cm`（DoubleThrust V3.5）与 `(52.7, 38.3, 99.3) cm`（All 8 Clips），零浮空零尖刺；旧版母带备份至 `Masters/_Before_V35FastImpact_20261216/`。
    - **数值审计总表同步（`sync_candlehusk_excel_audit.py`）**：基于最新上传版同步更新 `F:/FPSGAMEData/ArtProduction/StorageLayout/HillsWildernessAudit20261213/矿洞怪物数值审计表_20261213.xlsx`（旧表备份 `*_before_candlehusk.xlsx`）：`08 树篱迷宫怪物全量总表` 新增第 8 行「持烛魔偶 `ACandleHuskMonster`」（总计 `10` 怪 `5N/2E/3L`，刷新汇总公式/生态谱系及提灯畸偶 V3.8 备注）；`07 全游戏怪物同档属性总览` 新增第 13 行「持烛魔偶」（总计 `47` 怪），全表 `0` `#REF!`。
  - **C++ 基础属性与全系统注册**：`ACandleHuskMonster : public ALanternHuskMonster`（`DisplayName="持烛魔偶"`、`Lv5 Normal`、`HP 290 / Def 30 / Mdef 38 / PhysAtk 21 / MagicAtk 23 / BaseExp 250`），已完整注册至 `MonsterCoreStats.cpp`、`MonsterToughnessProfiles.cpp`、`monster-toughness.json`（`candle_husk`）、`MonsterTraits.cpp`、`MonsterPreloadRegistry.cpp`、`DevelopmentSpawnComponent.cpp`（F6「持烛魔偶」净空 `54 cm`）及 `Config/DefaultGame.ini`（`/Game/Monsters/CandleHusk` AlwaysCook）。

## 文件位置

- **D 盘制作脚本**：`D:/FPS3D/FPSGAME/Tools/Monsters/CandleHusk/`
  - `step1_synth_candelabra_pbr.py`（2K/1K 锻铁/蜂蜡/握柄皮 PBR 贴图合成）
  - `step2_build_candelabra_and_candlehusk_blender.py`（V1 短柄历史版）
  - `step2_build_candelabra_v2_polearm_blender.py`（V2.2 180 cm 长柄五烛台、真实动画握拳孔道精准匹配、4 份 FBX 导出与 6 视角 Cycles 审片）
  - `step3_import_candlehusk_ue5.py`（UE 5.8 贴图/材质/独立烛台/`SK_CandleHusk` 两阶段布料+3LOD+5 挂点/`CorpseFollow` 导入）
  - `step3b_author_candle_flame_ue5.py`（从 `NS_TorchFlame` 复刻校准蜡烛尺度火焰 `NS_CandleHusk_CandleFlame`）
  - `step4_qa_candlehusk_v2_d3d12.py`（V2.2 长柄版 UE 5.8 D3D12 6 视角实光 + 右手握持微距 + 活火 + 真 60Hz 布料验收；原 `step4_qa_candlehusk_d3d12.py` 保留）
  - `step5_run_colab_charge_thrust.py` / `step5b_run_colab_polearm_suite.py`（Colab HY-Motion 1.0-Lite 冲刺戳刺与 5 组长柄动作候选生成）
  - `step6b_polish_candlehusk_full_suite.py`（V3.2 Blender 5.1 全 8 条 60fps 精修与 40 格 Cycles 审片；旧 `step6_polish_candlehusk_thrust_anims.py` 保留）
  - `step6c_rebuild_burst_double_thrust.py` / `step8d_reimport_double_thrust_v33_ue5.py`（V3.3b `A_CandleHusk_BurstDoubleThrust` 左翼长枪递进二连刺重构、上臂/肘部铰链精修、Blender 12 格+GIF 验收与 UE 5.8 无损重导 + D3D12 8 格验收）
  - `step6d_ground_all_candlehusk_suite.py` / `step6e_qa_polearm_sweep.py` / `step8e_reimport_all8_groundfix_ue5.py` / `sync_candlehusk_excel_audit.py`（V3.4–V3.5 全 8 条解析腿部 IK 贴地、原生 Idle[0] 锚点、横扫急速甩劈 QA、UE5 无损重导与怪物数值表同步）
  - `step7_author_candlehusk_death_and_corpse.py` / `step7b_import_death_and_rebuild_pa_ue5.py` / `step8c_stitch_husk_death_ragdoll_qa.py`（V3.3 专属 60fps 死亡动画、空手 `CorpseFollow`、18 体/17 关节 `PA_LanternHusk` 导入与 D3D12 4 场景拼图）
  - `step8b_qa_candlehusk_full8_d3d12.py`（V3.0 UE 5.8 D3D12 全 8 条专属动画 + 2H 微距 + 60Hz 布料 + 5 烛活火 8 格实光质检）
- **F 盘可编辑制作源**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/`
  - **V2.2 现役长柄主源**：`CandleHusk_Candelabra_V2_Polearm_Editable.blend` · `CandleHusk_Master_V2_Polearm.blend` · `SM_CandleHusk_Candelabra.fbx` · `SK_CandleHusk_ClothBuildSource.fbx` · `SK_CandleHusk.fbx` · `SK_CandleHusk_CorpseFollow.fbx` · `candle_sockets.json`
  - **V3.0 现役全 8 条动作源与 60fps 母带**：`ColabMotion_20261215/{02..08_*/Candidates/<selected>.npz, Masters/A_CandleHusk_{Idle,Walk,Chase,PolearmSweep,ArcaneOrb,ChargeThrust_C3,ChargeThrust_C4,BurstDoubleThrust}.fbx, Masters/polish_full8_report.json}`（未选草稿共 54 份已按 SHA-256 归档 `D:/FPS3D/FPSGAME/trash/CandleHusk_ColabMotion_20261215*/`）
  - V1 历史源：`CandleHusk_Candelabra_Editable.blend` · `CandleHusk_Master_V1.blend` · `Textures/`（9 张 PNG）
- **F 盘生产回执**：
  - V3.4 全 8 条贴地修复：`F:/FPSGAMEData/ArtProduction/CandleHusk/ColabMotion_20261215/{grounding_fix_all7_audit.json,ue5_grounding_fix_all8_receipt.json}` · 备份 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/Masters/_Before_FootGroundFix_20261216/`
  - V3.3b 二连刺重构：`F:/FPSGAMEData/ArtProduction/CandleHusk/ColabMotion_20261215/{burst_double_thrust_v33_audit.json,ue5_double_thrust_v33_receipt.json}` · 备份 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/Masters/_Before_V33DoubleThrust/A_CandleHusk_BurstDoubleThrust.fbx`
  - V3.3 死亡与方案 C V2 布娃娃：`F:/FPSGAMEData/ArtProduction/CandleHusk/DeathRagdoll_20261215/ue5_death_ragdoll_import_receipt.json` · 审片板 `F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/Sheet_CandleHusk_Death_BlenderQA.png` & `F:/FPSGAMEData/ArtReviews/CandleHusk/DeathRagdoll_20261215/Sheet_Husk_DeathRagdoll_SchemeCV2_UE5_D3D12.png`
  - V3.2 全 8 条动画导入与退役清单：`F:/FPSGAMEData/ArtProduction/CandleHusk/ColabMotion_20261215/{import_spec_v32_with_lantern_axe.json,motion_import_v32_receipt.json,import_spec_full8.json,motion_import_full8_receipt.json,retired_candidates_manifest.json,retired_fullsuite_manifest.json}`
  - V2.2 长柄网格：`F:/FPSGAMEData/ArtProduction/CandleHusk/V2_PolearmGrip/ue5_import_receipt.json`
  - V1 历史：`F:/FPSGAMEData/ArtProduction/CandleHusk/V1_CandelabraWeapon/ue5_import_receipt.json`
- **F 盘审片板**：
  - V3.5 急速二连刺与横扫现役：`F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/`（`Sheet_CandleHusk_PolearmSweep_V35_BlenderQA.png`、`PREVIEW_CandleHusk_PolearmSweep_V35.gif`、`Sheet_CandleHusk_BurstDoubleThrust_V33_BlenderQA.png`、`PREVIEW_CandleHusk_BurstDoubleThrust_V33.gif`、`Sheet_CandleHusk_BurstDoubleThrust_V33_UE5_D3D12.png`、`Sheet_CandleHusk_All8_GroundContact_UE5_D3D12.png`）
  - V3.4 全 8 条低机位贴地阴影现役：`F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/Sheet_CandleHusk_All8_GroundContact_UE5_D3D12.png`
  - V3.3b 二连刺现役：`F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/`（`Sheet_CandleHusk_BurstDoubleThrust_V33_BlenderQA.png`、`PREVIEW_CandleHusk_BurstDoubleThrust_V33.gif`、`Sheet_CandleHusk_BurstDoubleThrust_V33_UE5_D3D12.png`）
  - V3.2 全 8 条现役：`F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/`（`Sheet_CandleHusk_Full8Suite_BlenderQA.png`、`Sheet_CandleHusk_Full8Suite_UE5_D3D12.png`）
  - V2.2 长柄现役：`F:/FPSGAMEData/ArtReviews/CandleHusk/V2_PolearmGrip/`（`Sheet_CandleHusk_V2_PolearmGrip_BlenderQA.png`、`Sheet_CandleHusk_V2_Polearm_UE5_D3D12.png`）
  - V1 历史：`F:/FPSGAMEData/ArtReviews/CandleHusk/V1_CandelabraWeapon/`（`Sheet_CandleHusk_Candelabra_BlenderQA.png`、`Sheet_CandleHusk_V1_UE5_D3D12.png`）
- **UE 5.8 正式资产**：`/Game/Monsters/CandleHusk/`（`Props/SM_CandleHusk_Candelabra`、`SK_CandleHusk`、`CorpseFollow/SK_CandleHusk_CorpseFollow`、`Animations/A_CandleHusk_{Idle,Walk,Chase,PolearmSweep,ArcaneOrb,ChargeThrust_C3,ChargeThrust_C4,BurstDoubleThrust}`（8 条）、`VFX/NS_CandleHusk_CandleFlame`、`Materials/*`（6 包）、`Textures/*`（9 张））
