# PKM MW19 R2 正式游戏接入与混合换弹拼接（`ue_pkm_lowpoly`）

- **正式 UE 5.8 包**：`/Game/Weapons/PKM_MW19_R2/`（落盘 `F:/FPSGAMEData/Content/Weapons/PKM_MW19_R2/`，共 `47` 个 `.uasset`：21 条 60 Hz 动作 + 4 套前握把参考姿态 + 22 条 48 kHz PCM `FORCE_INLINE` 机械 Foley）。
- **无损保护**：未修改现有骨架网格 `/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular`（250 骨，含原有材质、LOD、湿材质、挂件与全部旧动画），旧包 `/Game/Weapons/PKMLowpoly20260922/` 完整保留作秒级回滚。
- **接入范围**：
  1. **全部非换弹 MW19 R2 动作**（19 条）：`draw_first`（复用 `MW19FirstEquippedInstances`，从背包装备至装备栏触发提把上翻 + 拉栓）、`draw`、`holster`、`idle`、`ads_in`、`aim_idle`、`fire_ads`、`ads_out`、`fire`、`inspect`、`walk_loop`、`sprint_in/loop/out`、`super_sprint_in/loop/out`、`melee_miss_01`、`melee_hit_01`，另含 `angled/vertical/canted/prism` 4 套 `FGripPoseLayer` 前握把参考姿态。
  2. **真实 UE 提把骨驱动与动态兼容**：直接驱动 `SK_PKM_Manny_Modular` 真实 `PKM_CarryHandle` 骨绕实枢轴 `[+1.906, +33.161, +9.388]` cm 上翻至 `+68°`，右手提把实握重算至 `0.00 cm` 漂移；`PKMCarryHandleDynamics.cpp` 在动画驱动角 `> 3°` 时让出控制权，待机/射击/跑动仍保留惯性微摆。
  3. **混合拼接换弹（`reload` 8.45s / `reload_empty` 7.55s）**：
     - **开始段（`0.00–1.00s`）**：接入 MW19 开场推拉拉机柄（`-13.5 cm` 行程，`idle[0]` 接缝 `0.0069 cm`）；`1.00–1.30s` C2 五次方平滑过渡接入现有换弹主体；
     - **主体段（完整保留现有换弹，源码时钟统一 `+1.000s`）**：开盖 → 提旧弹链（战术）→ 拆旧弹箱（`WeaponMagazineDrop` 同步后移）→ 装新弹箱 → 铺新弹链 → 拍合顶盖，`PKMSoftBeltDynamics` / `PKMOutgoingBeltDynamics` / `SetSections` / `M24BipodBoltStabilizeNode` 均按 PKM 专用偏移同步（M249 零改动）；
     - **结束段（`6.75–8.45s` 战术 / `5.85–7.55s` 空仓）**：合盖后 `0.25s` C2 过渡接入 MW19 结尾推拉拉机柄（`-11.8 cm` 行程，保持 `New_PKM_Box` 与新弹链稳坐枪身），最终零跳变归位 `MW19 idle[0]`（接缝 `0.0099 cm`）。
  4. **音效策略**：保留经认可开火声 `S_PKM_Fire`（及消音库）与现有换弹主体 `ReloadAudio22` 6 节点音效；其余操作与换弹起止推拉拉机柄接入 MW19 原包 48 kHz PCM 机械 Foley（1P/3P 共用 `PKMMW19Assets::AppendHybridReloadCues`，专服跳过音频预载）。
- **工具脚本**：
  - `probe_ue_pkm.py`：无头探针导出 250 骨参考姿态与现有战术/空仓换弹全帧轨迹
  - `extract_audio.py`：从本地 GMA `3258297368` / `2459720887` 提取 22 条 48 kHz PCM WAV 并生成 `Source/FPSGAME/Weapons/PKMMW19Assets.h`
  - `convert_tracks.py`：转换 19 条非换弹 + 2 条混合拼接换弹 + 4 套前握把参考姿态并生成 `Source/FPSGAME/Weapons/PKMMW19Camera.inl`
  - `import_to_ue.py`：UE 5.8 `-NullRHI` 批量写入 `BC_M4Viewmodel` + `finalize_authored_animation` 并逐资产回读校验
- **正式回执**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PKM_MW19_GMod_20261220/Game_R1/ue_import_receipt.json`
