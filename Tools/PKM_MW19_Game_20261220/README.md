# PKM MW19 R2 正式游戏接入与混合换弹拼接（`ue_pkm_lowpoly`）

- **正式 UE 5.8 包**：`/Game/Weapons/PKM_MW19_R2/`（落盘 `F:/FPSGAMEData/Content/Weapons/PKM_MW19_R2/`，共 `57` 个 `.uasset`：23 条 60 Hz 动作 + 4 套前握把参考姿态 + 22 条 48 kHz PCM `FORCE_INLINE` 机械 Foley + 8 条 48 kHz 立体声 PCM `FORCE_INLINE` MW19 开火/消音开火音）。
- **无损保护**：未修改现有骨架网格 `/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular`（250 骨，含原有材质、LOD、湿材质、挂件与全部旧动画），旧包 `/Game/Weapons/PKMLowpoly20260922/` 完整保留作秒级回滚。
- **接入范围**：
  1. **全部非换弹 MW19 R2 动作**（19 条）：`draw_first`（复用 `MW19FirstEquippedInstances`，从背包装备至装备栏触发提把上翻 + 拉栓）、`draw`、`holster`、`idle`、`ads_in`、`aim_idle`、`fire_ads`、`ads_out`、`fire`、`inspect`、`walk_loop`、`sprint_in/loop/out`、`super_sprint_in/loop/out`、`melee_miss_01`、`melee_hit_01`，另含 `angled/vertical/canted/prism` 4 套 `FGripPoseLayer` 前握把参考姿态。
  2. **真实 UE 提把骨驱动与动态兼容**：直接驱动 `SK_PKM_Manny_Modular` 真实 `PKM_CarryHandle` 骨绕实枢轴 `[+1.906, +33.161, +9.388]` cm 上翻至 `+68°`，右手提把实握重算至 `0.00 cm` 漂移；`PKMCarryHandleDynamics.cpp` 在动画驱动角 `> 3°` 时让出控制权，待机/射击/跑动仍保留惯性微摆。
  3. **混合拼接换弹（`reload` 8.45s / `reload_empty` 7.55s）**：
     - **开始段（`0.00–1.00s`）**：接入 MW19 开场推拉拉机柄（`-13.5 cm` 行程，`idle[0]` 接缝 `0.0069 cm`）；`1.00–1.30s` C2 五次方平滑过渡接入现有换弹主体；
     - **主体段（完整保留现有换弹，源码时钟统一 `+1.000s`）**：开盖 → 提旧弹链（战术）→ 拆旧弹箱（`WeaponMagazineDrop` 同步后移）→ 装新弹箱 → 铺新弹链 → 拍合顶盖，`PKMSoftBeltDynamics` / `PKMOutgoingBeltDynamics` / `SetSections` / `M24BipodBoltStabilizeNode` 均按 PKM 专用偏移同步（M249 零改动）；
     - **结束段（`6.75–8.45s` 战术 / `5.85–7.55s` 空仓）**：合盖后 `0.25s` C2 过渡接入 MW19 结尾推拉拉机柄（`-11.8 cm` 行程，保持 `New_PKM_Box` 与新弹链稳坐枪身），最终零跳变归位 `MW19 idle[0]`（接缝 `0.0099 cm`）。
  4. **音效策略**：2026-12-23 起正式切换为 MW19 原包 4+4 多变体开火/消音开火音库（`S_PKM_MW19_Fire_01..04` / `S_PKM_MW19_Suppressed_01..04`，旧 `/Game/Weapons/PKMLowpoly20260922/Audio/S_PKM_Fire.uasset` 原位保留作秒级回滚），换弹主体保留 `ReloadAudio22` 6 节点音效，其余操作与换弹起止推拉拉机柄接入 MW19 原包 48 kHz PCM 机械 Foley（1P/3P 共用 `PKMMW19Assets::AppendHybridReloadCues`，专服跳过音频预载）。
- **工具脚本**：
  - `probe_ue_pkm.py`：无头探针导出 250 骨参考姿态与现有战术/空仓换弹全帧轨迹
  - `extract_audio.py`：从本地 GMA `3258297368` / `2459720887` 提取 22 条 48 kHz PCM WAV 并生成 `Source/FPSGAME/Weapons/PKMMW19Assets.h`
  - `convert_tracks.py`：转换 19 条非换弹 + 2 条混合拼接换弹 + 4 套前握把参考姿态并生成 `Source/FPSGAME/Weapons/PKMMW19Camera.inl`
  - `import_to_ue.py`：UE 5.8 `-NullRHI` 批量写入 `BC_M4Viewmodel` + `finalize_authored_animation` 并逐资产回读校验
  - `audit_pkm_left_upperarm.py` / `fix_pkm_left_upperarm.py` / `import_pkm_left_arm_fix_ue.py` / `qa_pkm_left_arm_d3d12.py`：2026-12-22 Game R1b 左手上臂入镜专项精修、无损回灌与 D3D12 实拍验收工具链
  - `extract_fire_audio.py` / `import_fire_audio_ue.py`：2026-12-23 PKM MW19 开火与消音开火 4+4 音库解拆声道、母带化与 UE 5.8 无头导入工具链
- **正式回执**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/Game_R1/ue_import_receipt.json`
- **Game R1b 左手上臂入镜专项修复（2026-12-22，已按用户要求完整回退至 Game R1）**：
  - 用户 PIE 实测换弹左臂观感不满意，已执行 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/Game_R1/Before_LeftArmFix/restore_before.ps1` 将全部 8 份 `.uasset`（`draw_first`、`draw`、`holster`、`inspect`、`reload`、`reload_empty`、`melee_hit_01`、`melee_miss_01`）100% 比特级恢复至 Game R1（SHA-256 校验 `ok=8 bad=0`）。
  - 备份与脚本留档：`Before_LeftArmFix/`、`ue_left_arm_fix_receipt.json`、`UE58_D3D12_QA_PKM_LeftUpperarm_BeforeAfter.png`。
- **方案 B 运行时 1P 腕心刚体避让与全服装/挂件衔接（2026-12-22，已接入 C++ 并完成 D3D12 实拍验收）**：
  - **零动画资产改动**：全部 23 条 `/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_*` 保持 Game R1 原样不动，零 2-Bone IK 肘部重算，`hand_l` / 15 指骨 / 肘角 / 枪身 / 弹箱 / 弹链 100% 原样保留。
  - **PKM 专用控制点表**：`Source/FPSGAME/Weapons/PKMArmOpeningControls.inl`（由 `write_pkm_opening_controls.py` 基于 `SK_PKM_Manny_Modular` 真实网格生成，62 裸臂肩口边界点 + 25 模组重甲/锁子甲袖口近端包络点 = 87 点，`clavicle_l` / `upperarm_twist_01_l` / `upperarm_twist_02_l` 三骨权重残差 `0.000000`；注：`SK_PKM_Manny_Modular` 与 `SK_M870_V7` 绑定朝向差 `172°`，故独立建表）。
  - **运行时核心逻辑**：`Source/FPSGAME/Weapons/FPSOutfitArmClearance.{h,cpp}`（`UFPSCastingMeshComponent::FinalizeBoneTransform()` 内、服装跟随前执行，仅本机 1P `bOnlyOwnerSee`，零专服/3P/联机影响）：
    - C1 底边+左边拐角联合退让（`depth = (eb·el)/√(eb²+el²)`）+ 单调安全分段二分搜索（`[0°, 24°]`，杜绝越过极小值导致的过冲跳变）；
    - 自适应实时视口宽高比（兼容 16:9 / 21:9 超宽屏）、腰射 / ADS / 脚架架枪 / 靠墙拉回 / 动作相机；
    - 裸臂与全部 13 套模组长袖上衣（`Equipment->EquippedOutfit(7)` 自动切换 62/87 点控制集，并跳过通用 `bChainmail` 左侧循环避免双重旋转）；
    - 与共振/倾斜前握把（`bR2Solved` 让权 + 离开/归位无跳变）、施法/喝药/推门/副手（`bLeftOverridden` 暂停并重置状态）安全衔接；
    - 相机空间非对称时域平滑（入场即时护边防闪现，退场/切动作/打断换弹 `14 Hz` `Slerp` 柔顺回位，硬切最大步进 `≤ 2.68°/帧`）。
  - **量化指标与验收**：全 23 条动作实测——裸臂 `idle/aim_idle/fire/walk/jog/sprint/draw_first/holster/inspect` 均 `0.00°` 零误触，`draw`/`reload`/`reload_empty` 空心肩口入镜 `17→0` / `104→0` / `100→0`（峰值 `16.2°`）；长袖/重甲模式 `draw_first`/`draw`/`melee`/`reload`/`reload_empty` 全部近端肩口清零（峰值 `18.7°`），脚架架枪换弹同步清零。已编链入 `UnrealEditor-FPSGAME.dll`（`2026-12-22 23:31:50`，PDB 实查含 `PKMOpeningRetreat`/`PKMArmOpening`，实机 `AFPSGAMECharacter` 冒烟零报错），12 格 D3D12 SM6 对比图（含裸臂 + 锁子甲 + 骑士板甲 + 脚架）：`F:/FPSGAMEData/ArtReviews/Weapons/PKM_MW19_GMod_20261220/Game_R1_QA/UE58_D3D12_QA_PKM_OptionB_ArmClearance_BeforeAfter.png`（工具：`qa_pkm_option_b_d3d12.py`）。
- **MW19 PKM 4+4 开火/消音开火音库替换（2026-12-23，已导入并接入 1P/3P/NPC/炮塔）**：
  - **源包问题排雷**：GMA `3258297368`（ARC9 COD2019 PKM）`weap_pkilo_fire_plr_01.wav` 为 GMod `^` 距离分声道（L=低频胸腔冲击、R=中高频机匣脆响），`weap_pkilo_sup_plr_01.wav` 的 R 声道近乎静音（`-30 dB`, `pk=0.032`）；通过 `extract_fire_audio.py` 解拆并头对齐居中叠加 `weap_pkilo_prefire_plr_01.ogg` 与 MW Base `2459720887` 对应室外/消音大气层（`weap_ar/ar2/lmg_fire_plr_atmo_ext1_01..04.ogg`、`weap_ar2_sup_fire_plr_atmo_ext1_01..04.ogg`、`wex_lmgsup_urb_int_close_rear_plr_01..04.ogg`），母带输出 8 条 48 kHz / 16-bit 立体声 PCM WAV。
  - **声学与导入指标**：普通开火 4 变体 `0.700s`（`pk=0.920`、均方根 `-15.40 dBFS`、左右声道差 `0.019–0.230 dB`、`0` 削波）；消音开火 4 变体 `0.460s`（`pk=0.560`、均方根 `-21.04 dBFS`、左右声道差 `0.003–0.043 dB`、`0` 削波、普通与消音差 `5.64 dB`）；全部 8 条 `SoundWave` 已无头导入 `/Game/Weapons/PKM_MW19_R2/Audio/`（`FORCE_INLINE` + `PCM`）并通过冷启加载核验（回执：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/Game_R1/ue_fire_audio_receipt.json`，母带源归档：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/Game_R1/FireAudio_MW19/`）；旧 `/Game/Weapons/PKMLowpoly20260922/Audio/S_PKM_Fire.uasset` 原位保留。
  - **C++/数据接线**：`PKMMW19Assets.h`、`PKMLowpolyWeaponAssets.h`、`LongGunAudio.cpp`（PKM 独立 4+4 音库 `Voices=7, Release=0.025s`, `Gain=1.35f`, `Pitch=0.992..1.008`，LMG201/M249 零改动）、`FPSGAMECharacterAssetsAudio.cpp`、`FPSGAMECharacterInitialization.cpp`（专服保护）、`items.json`（`ue_pkm_lowpoly.fire_sound`）、`FPSPreloadAssetRegistry.gen.h`。
