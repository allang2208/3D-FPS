# SVCh (MW19 FN SCAR 17 R6 -> V9) 离线审片配方 · R3

- **目标武器**: `SK_SVCH_RealFoldingSights` + `SM_SVCH_Magazine10` + `SM_SVCH_Magazine20`（另含 `SM_TacticalStock_SVCH` & `SM_SniperSkeleton_SVCH` 改装后托近战抓握适配）
- **动画与音效源**:
  - 主源：Workshop GMA `2528829149` (`mg_scharlie` / `models/viper/mw/weapons/v_scharlie.mdl`, v49) + Base GMA `2459720887`
  - 弹匣手型参考源：`FPSGAME/SourceAssets/SVCHReplacement20261018/LeftBolt20261019/SVCH_LeftBolt_ReloadGrip_Editable.blend`（工程现有 UE5 SVCh 审批左手握匣手型）
  - 高位冲刺参考源：`FPSGAME/Work/SVD_MW19_GMod_20261222/Animation/Poses/super_sprint_{in,loop,out}.npz`（已通过验收的 SVD `+77.6°` 枪口上扬高位冲刺，严格 1:1 步频）
- **制作脚本 (D 盘)**: `FPSGAME/Tools/SVCH_MW19_GMod_20261223/`
- **工作缓存 (D 盘)**: `FPSGAME/Work/SVCH_MW19_GMod_20261223/`
- **审片输出 (F 盘)**: `F:/FPSGAMEData/ArtReviews/Weapons/SVCH_MW19_GMod_20261223/R3/`（历史归档：`R1/`、`R2/`）
- **隔离边界**: 本阶段为离线审片，**未修改**任何 `/Game/Weapons/SVCH/`、`/Game/Weapons/SVD*` 或 C++ 代码。

## 关键指标（R3）
- **动作规模**: 5 组 / **38 段** 60Hz（5,290 帧），1.00× 真实 UE 尺度，最大四肢/手指骨长拉伸 `0.0062%`，全部待机/冲刺/ADS 状态衔接误差 `0.00000 cm`
- **R3 重点修复（3/3 闭环）**:
  1. **高位战术冲刺 1:1 真实步频**：修复 R2 误将 SVD 6.000s（12 步）循环压缩至 1.133s（5.3× 抽动）的问题；恢复 SVD 1:1 真实 `6.000s` 循环（`2.000 Hz`，单帧最大位移 `1.295 cm`）与 `0.333s` 进出过渡，`preview_duration = 3.0s` 流畅呈现 6 步原速跑动。
  2. **战术换弹左臂右侧伸入修复 + 0.30s 下探柔化**：在 `svch_contacts.py` 加装左侧解剖肘部护栏（全 8 段换弹左肘均锁在 `X ≤ -9.9 cm` 左侧），并将 `reload` / `reload_xmag` 二段直腕握匣窗口延至 `0.82s` 弹匣竖正后平滑介入（保留原 SCAR-17 `0.50–0.82s` 干净左下 L 握切入），同时柔化 `0.14–0.46s` 探袋手型与下探路径。
  3. **完整补齐 4 段近战命中目标顿帧定格**：接入 `v_scharlie.mdl` 原生 `melee_hit_01` / `melee_hit_02`（击中后终点定格 `0.30–0.33s` 再回收），覆盖原厂折叠托（`melee_hit` / `melee2_hit`）与改装后托（`melee_modstock_hit` / `melee2_modstock_hit`），配 Base GMA 重型枪械金属钝击音效（`0.21s` 命中瞬间），直接对接工程 `NotifyMW19MeleeContact`。
- **同步音频**: 38 条 48kHz / 24-bit 立体声 WAV（93 条事件 100% 零缺失），第一章含 COD SCAR-17 7.62 枪声 vs 工程现用 `S_SVCH_Fire_01` A/B 对比。
