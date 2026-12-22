# DW715 / RSh-12 单持 V2 流体 COD 混合单发装填 + 物理弹壳掉落 · Game R3 (`DW715_BasiliskFull_20261221/GameR3`)

## 1. 交付内容与正式 UE 资产
- **正式 UE 5.8 包（`D:/FPS3D/FPSGAME/Content` → `F:/FPSGAMEData/Content`）**：
  - **21 条 60 Hz 单持流体单发换弹动画（全 `StartLive ∈ [0..5] × Count ∈ [1..6-StartLive]` 组合，`SK_DW715_Manny` 骨架，`BC_M4Viewmodel` 压缩）**：
    - `/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_single_cod_{StartLive}_{Count}`
    - 基于用户认可的 V2 流体单发方案（连续泪滴轨、`-21.5 cm` 屏外弹袋兜取、手腕背屈延迟+内旋、18 ms 逐指交错波、两拍导口轻推+拇指蓄力卡入、人类节奏变化、V5 高力度下甩归位），适配抬高单持待机机位 `(-2.2, 4.6, -1.8)`；保留 `DW715_Index_Seat/Press/Cocked` 曲线；全部 21 条起止与 `A_DW715_idle` 接缝实测 `0.0 cm`。
    - **物理退壳无缝交接**：
      - **空仓（`StartLive=0`，`2.53s..5.97s`）**：垂直抬枪倒壳（`ej_dir_Z = -0.99`），全部 6 枚空弹壳在 `0.68..0.80 s` 沿弹膛轴直滑出 `+3.6 cm`，于 `t = 0.80 s`（`SingleCODCaseRelease(true)`）无缝交接给 `URevolverCaseSubsystem` 生成真实物理下落弹壳并同步隐去骨骼壳（`0.86 s` 全隐，零重影）。
      - **余弹战术装填（`StartLive=1..5`，`2.38s..5.12s`）**：枪口上仰 `-54°` 战术重力倾倒（`ej_dir_Z = -0.67`），仅已击发空壳（`ch >= StartLive`）在 `t = 0.68 s`（`SingleCODCaseRelease(false)`）直滑出 `+3.4 cm` 向左下滚落避开 1P 镜头，保留实弹（`ch < StartLive`）纹丝不动留在弹仓内。
  - **10 条 48 kHz / 24-bit Stereo 独立源时钟机械音效**（空仓开合复用 `S_DW715_SpeedCOD_{Raise,Open,Eject,Close}`；弹壳落地 11 材质物理音效由 `URevolverCaseSubsystem` 独立承载，零音频冲突）：
    - `/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SingleCOD_{RaisePartial,OpenPartial,EjectPartial,BulletIn_01..04,Ratchet_01..02,CloseEnd}`
- **完整保留项（零破坏）**：
  - 既有 21 条旧单发换弹（`PalmClearance20260915` / `LeftRecovery20260914/Animations/A_DW715_single_*`）及旧 `Single*` C++ 辅助函数原位保留，供双持（`PistolDualWieldCombat`）、线审及瞬时回滚使用。
  - Game R2 V5 快装换弹（`A_DW715_speed_cod`）、双持左轮（`DualAkimboMW19`）与全 5 套 RSh-12 握把配置（`DA_RSH12_*`）零破坏。

## 2. C++ 核心接入摘要（DW715 & RSh-12 同步生效，共 16 文件）
- **统一时钟源与路径**：`DanWesson715WeaponAssets.h` 新增 `SingleCOD{Open,Eject,CaseRelease,LoopBegin,RoundDuration,RoundStart,LoopEnd,VisibleTime,SeatTime,RatchetTime,CloseBegin,CycleBegin,CloseLock,Duration}`、`SingleCODSounds[10]` 与路径辅助函数；客户端、专服权威、1P/3P、音频、镜头与退壳全走同一单一事实源。
- **物理退壳交接与防打脸钳位**：`RevolverCaseSubsystem.{h,cpp}` 更新单发释放时刻为 `0.80 s`（空仓）/ `0.68 s`（余弹），并对 `ReleaseSingle()` 退壳轴施加 `Axis.Z <= -0.35` 与 `-24 cm/s` 重力偏置，确保仰视/俯视视角下弹壳均向左下方滚落并触发 11 材质落地声与 3P 同步。
- **同步 1P 镜头扯动与防双抖**：`WeaponActionCameraComponent.{h,cpp}`、`FPSGAMECharacterCamera.cpp`（`ClothCameraContacts` 内联扩容至 `12`）、`FPSGAMECharacterReloadCamera.cpp` 新增 `EM4CameraAction::RSH12SingleCOD` 与 `ReloadRevolverSingleCOD()`（开仓/退壳/逐发入弹脉冲 + 12.5 Hz 金属余震 + V5 下甩归位高力度扯动）；`RevolverReloadKinetic.h` 排除 `A_DW715_single_cod_*` 防双抖。
- **RSh-12 五发弹仓、五孔快装器与全 5 款前握把专项校准**：
  - [RevolverBasiliskFit.h](../../../Source/FPSGAME/Weapons/RevolverBasiliskFit.h) 针对 `SK_RSH12_Manny`（底膛 6 点钟发火、`Ch0..4` 实测角度 `+85.0°/+156.65°/-130.49°/-59.51°/+13.35°`、真膛轴 `BoreAxisRSH = (-0.08715352, 0, 0.99619484)` 与 `100×` 骨架根缩放）完成 5 项专项修复：
    1. **`SpeedCOD` 五孔快装器精确就位**：固化实测 `OldSeatInCyl(-0.30030, -0.00001, 3.43450)` 与 `NewSeatInCyl(-0.44358, -0.00001, 5.07026)`（摆脱各握把配置 `idle` 对 `WPN_Loader` 停放位的依赖），实测 5 孔就位误差 `0.0001 mm`，全部 5 枚 12.7×55 mm 实弹随五孔装填器刚性入膛（背包余弹不足 5 发时自动仅显示剩余实弹，空孔可见）。
    2. **`SingleCOD` 真膛轴五发棘轮与正装填门**：绕 `BoreAxisRSH` 连续旋转（消除 `5°` 歪轴摆动），由 `Ch0`（6 点钟）自动判向旋至 `-40.5°` 左上大敞口装填门并逐发 `-72°` 棘轮递增（实测 `0` 穿模，3D BVH 三角碰撞 `0/0`），彻底修正此前 `180°` 反侧对齐问题。
    3. **`SingleCOD` 零扭腕同轴搬运与防弹口刮擦**：修正 `100×` 坐标顺序（先乘 `OldCylWorld/NewCylWorld` 再 `Rigid()`），改用无轴向滚转的 `FindBetweenNormals(OldBoreW, NewBoreW)` 仅做 `3.3°..6.8°` 膛轴倾角对齐（零 180° 扭腕），叠加 `0.30×` 轴向净空适配 62.2 mm 12.7×55 mm 长弹，并保持 `RefCh` 跨发连续无换发跳变。
    4. **1.3× 重型 12.7×55 mm 退壳滑出**：`SpeedCOD` 与 `SingleCOD` 均将退壳与退壳杆投影到 `BoreAxisRSH` 并放大 `1.30×`（空仓 `4.66 cm` / 余弹 `4.40 cm`），清晰退清 RSh-12 深弹仓后交接 `URevolverCaseSubsystem` 掉落重型 12.7 mm 物理弹壳与 11 材质落地声。
    5. **枪匠五发基础时长同步**：[GunsmithSystem.cpp](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) 同步将 `ue_rsh12` 基础单发换弹更新为五发实长 `4.4333 s`（余弹 4 发）/ `5.2667 s`（空仓 5 发），替代旧 `6.80 s / 7.70 s`；全 5 套握把（`DA_RSH12_{base,vertical,canted,angled,prism}`）平滑松手/回握兼容。
  - **RSh-12 实模审片视频与 12 宫格审核图**：`F:/FPSGAMEData/ArtReviews/Weapons/DW715_BasiliskFull_20261221/R1/{RSH12_5Round_Reloads_Review.mp4,RSH12_5Round_Reloads_Audit.png}`（含 5 发快装、空仓 5 发单装、余弹 2 实 3 空单装 3 章 + 48 kHz 同步音效）。
- **联机权威、3P 同步、枪匠面板与预载**：
  - `ColdSteelPistolAuthority.cpp`、`FPSGAMECharacterReload.cpp`、`FPSGAMECharacterReloadInput.cpp`、`FPSGAMECharacterActionPose.cpp` 严格对齐客户端与服务器逐发装填/退壳/中断续关仓时钟（含换弹速度倍率缩放与专服 `NM_DedicatedServer` 零音频/零物理壳安全门禁）。
  - `FPSBodySinglePistolSource.h` 同步 3P 单持逐发循环相位；`GunsmithSystem.cpp` 更新 DW715 基础换弹时长；`WeaponOwnershipPreloadSubsystem.cpp` 与 `FPSGAMECharacterInitialization.cpp` 预载全部 21 动画与 10 音效。

## 3. 核验结果、制作源与恢复入口
- **编译**：`FPSGAMEEditor Win64 Development` 编译通过（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `90,213,376 B`，`2026-12-21 20:46:55`，6 项新符号全数编链核验通过），回执见 `Work/DW715_BasiliskFull_20261221/GameR3/build_receipt.json`。
- **无头 UE 5.8 实库核验**：`Work/DW715_BasiliskFull_20261221/GameR3/verify_ue.json`（`ok=true`，`errors=[]`：21/21 动画 + 10/10 音效 + 21/21 遗留单发 + 5/5 RSh-12 握把配置全部加载通过；全部 21 条时长与 `SingleCODDuration` 误差 `<= 0.0067 s`；起止接缝 `0.0 cm`；甩仓位移与 `speed_cod` 完全一致 `[3.188, 0.0, -1.483] cm` 左甩；`0_6 @ 0.80 s` 6 壳滑出 `3.6 cm` 且 `0.86 s` 全隐、`3_3 @ 0.68 s` 仅 3 空壳滑出 `3.4 cm` 且 3 实弹纹丝不动 `0.0 cm`、`0.74 s` 仅空壳隐去）。
- **退壳交接离线目检帧**：`Work/DW715_BasiliskFull_20261221/GameR3/AuditFrames/{01_empty_eject_080,02_empty_post_eject_085,03_partial_dump_068,04_partial_post_dump_073}.png`。
- **脚本与资产源**：
  - 制作/导出/舞台/导入/发布/核验脚本：`Tools/DW715_BasiliskFull_20261221/GameR3/{author_game_r3.py,export_fbx_game_r3.py,prepare_stage.py,install_stage.py,publish.py,verify_ue.py}`
  - 源 FBX（21 份）与 48 kHz WAV（10 份）：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_BasiliskFull_20261221/GameR3/{FBX/Animations,Audio}`
  - 发布回执（31 个新包 SHA-256，零覆盖现役旧包）：`F:/FPSGAMEData/ArtProduction/DW715_BasiliskFull_20261221/GameR3/published.json`
  - 离线获批审片视频与拼图：`F:/FPSGAMEData/ArtReviews/Weapons/DW715_BasiliskFull_20261221/R1/{DW715_CODSingle_V2_Review.mp4,DW715_CODSingle_V2_Audit.png}`
- **测试状态**：`runtime_tested=false`（按工程规则未启动交互式 UE 编辑器或实机/联机 PIE，交由用户实机体验；NAS 备份待登记）。
