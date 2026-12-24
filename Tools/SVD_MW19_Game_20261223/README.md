# SVD Dragunov (`ue_svd`) COD MW19 正式接入与 D3D12 验收说明（`SVD_MW19_Game_20261223`）

## 1. 交付概览与落盘位置
- **正式 UE 资产隔离目录**（共 **112 个 `.uasset`**，已加入 `Config/DefaultGame.ini` `+DirectoriesToAlwaysCook`）：
  - `/Game/Weapons/SVD_MW19_20261223/Animations/`（**60 条 60 Hz 动作**，`BC_M4Viewmodel` + `LINEAR`）：
    - 基础与射击：`draw_first` / `draw` / `holster` / `idle` / `idle_empty`（空仓挂机 LRBHO）/ `ads_in` / `aim_idle` / `ads_out` / `fire` / `fire_ads` / `fire_last`（末发锁机）/ `dryfire` / `inspect` / `bipod_in` / `bipod_out`
    - 8 条全量换弹（标准 / 快手双匣撞匣 Sleight of Hand × 10 发 / 20 发 `ext_mag` × 战术 / 空仓）：`reload` / `reload_empty` / `reload_fast` / `reload_fast_empty` / `reload_xmag` / `reload_xmag_empty` / `reload_xmag_fast` / `reload_xmag_fast_empty`
    - 6 态移动与战术冲刺：`walk_loop` / `jog_loop` / `jog_out` / `sprint_in` / `sprint_loop` / `sprint_out` / `super_sprint_in` / `super_sprint_loop`（12 周期 6.000 s）/ `super_sprint_out`
    - 原厂枪托与 6 款改装后托双招式（#1 横扫重击 ↔ #2 枪托反手砸击）完整 8 条近战：`melee_miss_01` / `melee_hit_01` / `melee_miss_02` / `melee_hit_02` / `melee_modstock_miss_01` / `melee_modstock_hit_01` / `melee_modstock_miss_02` / `melee_modstock_hit_02`（严格以未修改的 GMod MW19 源模型 `c_snip_svd.mdl` 握姿为基准：`hand_r` 旋转偏差锁定 `3.1°`（原厂）/ `5.9°`（6 款改装托），拇指 CMC `26.8°`/`39.4°`，配合 2D `(Y,Z)` 精确 SDF、#2 招式右肩自然外展复位与连续右肘旋角，`f14` 腕弯折 `22.2°–37.8°`，起止帧与 `idle[0]` `0.00000 cm` 零接缝）
  - `/Game/Weapons/SVD_MW19_20261223/Grips/`（**4 套前握把参考姿态**）：`A_SVD_MW19_grip_angled`（对齐 `ResonanceData.inl` `svd_0` `Origin + Axes * Route8[0]`，与 `FResonanceSupport` 零跳变）/ `vertical` / `canted` / `prism`（对齐 `PrismUniform_20261223` Super90 黄金刃面模板）
  - `/Game/Weapons/SVD_MW19_20261223/Audio/`（**48 条 COD MW19 48 kHz 16-bit 立体声 PCM `FORCE_INLINE` 音效**）：`S_SVD_MW19_Fire_01..04`（4 条响枪）+ `S_SVD_MW19_Suppressed_01..04`（4 条消音）+ 40 条原包机械 Foley / 战术近战音效
- **外置归档与回执（F 盘）**：
  - 源资产、48 条母带 WAV 与 UE 导入回执：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVD_MW19_GMod_20261222/Game_R1/`（含 `ue_import_receipt.json`、`audio_manifest.json`）
  - 批准 R3 离线审片与 Blender 5.1 母本：`F:/FPSGAMEData/ArtReviews/Weapons/SVD_MW19_GMod_20261222/R3/Index.html`
  - UE 5.8 D3D12 实拍验收拼图（68 格）：`F:/FPSGAMEData/ArtReviews/Weapons/SVD_MW19_GMod_20261222/UE58_D3D12_Final/SVD_D3D12_Sheet1_CoreAndReloads.png`、`SVD_D3D12_Sheet2_AttachmentsAndIsolation.png`、`SVD_D3D12_Melee_Audit.png`、`SVD_D3D12_Melee_Miss_Audit.png`、`SVD_D3D12_6Stocks_GraspSeat_Audit.png`（2026-12-24 全 6 款改装后托 1P/腕部 12 格）& `SVD_D3D12_6Stocks_WrapAndSlash_Audit.png`（全 6 款改装后托微距包握 + `#2` 斜斩 12 格）

## 2. 核心 C++ 接入点与未来技能钩子
- 资产与单源时序：`Source/FPSGAME/Weapons/SVDMW19Assets.h`、`Source/FPSGAME/Weapons/SVDMW19Camera.inl`（18 角色 60 Hz 相机轨，含 `MeleeMiss2` / `MeleeHit2`）
- 角色与动画状态机：`FPSGAMECharacter.h`（`UsesMW19SVDMotion()` / `HasSVDModularStock()` / `UsesSVDFastReload()` + 双近战连击交替 `MW19SVDMeleeComboNext` / `2.5s` 自动复位至第 1 招）、`FPSGunplayAnimInstance.cpp`、`M4TacticalSprintComponent.cpp`（`SuperLoopPhi0=1.6486f`）、`FPSGAMECharacter{Initialization,AssetsAudio,ActionPose,ReloadInput,Reload,WeaponState,Camera,Profile}.cpp`
- 共振斜握把与落匣/双匣道具：`ResonanceData.inl`（仅更新 `svd_0` `NativeIdle/Aim`）、`ResonanceWindows.inl`（Route 8 含 41 条窗口覆盖全部 `A_SVD_MW19_*` 离手/回手窗口，原 `A_SVD_*` 保留、SVCh Route 13 零改动）、`WeaponMagazineDrop.cpp`、`M4DrumVisual.cpp`（快手双匣 `f26..f48` 左手新匣道具）
- 音频与联机/专服隔离：`LongGunAudio.{h,cpp}`、`LongGunReloadAudio.cpp`、`FPSPlayerBodyGunEffects.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`、`ColdSteelIconResources.cpp`、`Content/ColdSteelData/items.json`（专服跳过音频预载，3P 远端经 `FittedGunReports` 复制 COD 枪声）
- **快手换弹技能预留 CVar**：`fps.Weapon.SVDFastReload`（默认 `0` = 标准换弹；置 `1` 立即切换至快手双匣撞匣换弹 `reload_fast*` / `reload_xmag_fast*`，后续技能系统直接挂接 `UsesSVDFastReload()` 即可）。

## 3. SVCh (`ue_svch`) 严格隔离边界
- `SVCHWeaponAssets.h`、`/Game/Weapons/SVCH/`、`/Game/Weapons/SVDDragunov20260922/`、`ResonanceData.inl` `svch_0`（Route 13）及 `ResonanceWindows.inl` Route 13、`items.json` 中 `ue_svch` 配置**全部零改动**。

## 4. 验收记录
- **资产无头导入（`-NullRHI`）**：`SVD_UE_IMPORT_OK clips=40 grips=4 sounds=48`（`92` 个 `.uasset`，`0 error(s)`，48/48 音效均 `FORCE_INLINE + PCM`）。
- **双近战 GMod 原源复核与右腕修复**：以未修改的 `c_snip_svd.mdl` (`motion.get_clip`) 右手握姿为唯一基准重构全部 8 条近战轨（彻底移除早期 R3 误旋转 55° 的 `melee.npz` 右手数据）：
  - 原厂托（`melee_{miss,hit}_{01,02}`）：`dRot_vs_GMod = 3.1°`、`thumb_cmc = 26.8°`（贴近原源 `26.3°`），`f14` 右腕弯折 `32.7°`（#1）/ `22.2°`（#2，由 `40.9°` 降至 `22.2°`），全 4 指包入镂空木托、`rear_min` 无 PSO-1 穿模；
  - 6 款改装后托（`melee_modstock_{miss,hit}_{01,02}`）：`dRot_vs_GMod = 5.9°`、`thumb_cmc = 39.4°`、`rear_min = +3.427 cm`（PSO-1 眼罩安全净空），`f14` 右腕弯折 `37.8°`（#1）/ `29.1°`（#2，由 `45.9°` 降至 `29.1°`），全 6 款后托（Core/QR/Skel/VKT/SniperSkel/LegendaryTac）均满足 `<1 mm` 贴合包握；
  - 回收段 `f50` 限幅 `≤40.0°`，全 8 条起止帧与 `idle[0]` 精确 `0.00000 cm` 零接缝。
- **2026-12-24 匹配空挥近战接入（`svd_melee_miss.py`，命中定格零改动）**：
  - 针对 `c_snip_svd.mdl` 原包仅提供命中定格导致原 `melee_miss_*` 与 `melee_hit_*` 同轨的问题，新增 `svd_melee_miss.py` 复用同源 MW19 重步枪完整全屏空挥轨，仅更新 4 条空挥 `.uasset`（`A_SVD_MW19_melee_{miss_01,miss_02,modstock_miss_01,modstock_miss_02}`，`79 keys @ 60 Hz / 1.300s`，回读 `max_rot <= 0.0269° / max_pos = 0.00000 cm`）及 `SVDMW19Camera.inl` 角色 `11 (MeleeMiss)` / `17 (MeleeMiss2)`；全部 4 条 `melee_*hit*` 资产（`2026/12/23` 原时间戳）与相机角色 `12/18` 零改动；
  - `f0..f14` 全 101 根 UE 骨骼与命中定格 `0.000000 cm / 0.000000°` 逐位一致（`ContactTime=0.241s` 热切换零闪回/零跳变），`f15..f78` 执行完整右→左横扫（`#1`，`f20..f26` 扫出视野下沿 `ndcY_top <= -1.82` 零小臂挡镜）与左→右斜斩（`#2`，对齐手背零扭转平面使前臂总扭转降至 `20°–28°`），起止帧与 `idle[0]` `0.00000 cm` 零接缝；
  - `FPSGAMEEditor Win64 Development` 增量编链 **`BUILD_EXIT=0`**（`UnrealEditor-FPSGAME.dll` `2026-12-24 12:01:15`），UE 5.8 D3D12 12 格复拍终验 `SVD_D3D12_Melee_Miss_Audit.png`（`0 error(s)`）全通。
- **2026-12-24 全 6 款改装后托逐款精准右手抓握位置精调（`solve_svd_6stock_melee_seats.py`，零改手势）**：
  - 直读 UE 5.8 全部 6 款在役改装后托 LOD0 实时几何（`SM_SVD_skeleton`〔20261218〕/`SM_SVD_core_stock`/`SM_SVD_qr_performance`/`SM_SVD_tactical_telescopic`/`SM_TacticalStock_SVD`/`SM_SniperSkeleton_SVD`），严格锁定原厂已确认手势与全部 19 根指骨 `0.00°` 不变，使用 Blender 5.1 3D `BVHTree` 精算每款后托独立纯位移落位，产出 6 套 × 4 条共 24 条近战资产（`melee_{modstock,skel,core,qr,tele,sniperskel}_{miss,hit}_{01,02}`，原厂 4 条零改动）；
  - 全部 24 条采用 C2 五次进出过渡曲线与自然右肩随动，均满足 `seam=(0.0000,0.0000)`、`f0..f14` 空挥↔命中全 101 骨 `dp14=0.00000 cm`、PSO-1 净空 `>= +0.315 cm`、`#1` 挥穿 `ndcY_top <= -1.71` 零挡镜、`#2` 前臂单段扭转 `<= 9.7°`；
  - C++ 通过 `SVDMW19Assets::MeleeStockSlotIndex` + `AFPSGAMECharacter::ResolveSVDMeleeStockClip` 按实际 `StockAttachment` 网格名路由（同步补齐 `ResonanceWindows.inl` Route 8 共 20 条窗口与 `AllClipNames()` 预载）；`FPSGAMEEditor` 编链 **`BUILD_EXIT=0`**（`UnrealEditor-FPSGAME.dll` `2026-12-24 12:48:28`），D3D12 24 格复拍终验零错全通。
- **C++ 编译**：`FPSGAMEEditor Win64 Development` 编译链接 **`BUILD_EXIT=0`**。
- **UE 5.8 D3D12 离屏实拍与编译 C++ 冒烟**：`qa_svd_d3d12.py`（`-AllowCommandletRendering -d3d12 -RenderOffscreen`）`0 error(s)`，`COMPILED_CPP_SMOKE_OK`，32 格 D3D12 实拍全通（含双近战 8 格原厂/狙击骨架/传说后托腕部与握持特写、`HRX-8M`/`PRX-7H` 特写、20 发弹匣、秘法圣殿护手及 SVCh 隔离复核）。

## 5. 一键回滚方案
- 旧版完整资产 `/Game/Weapons/SVDDragunov20260922/`（全套旧动作与 `S_SVD_Fire`）未删除、原位保留。
- 如需回滚 SVD 至旧版：将 `AFPSGAMECharacter::UsesMW19SVDMotion()` 返回 `false`，将 `items.json` `ue_svd.fire_sound` 恢复为 `/Game/Weapons/SVDDragunov20260922/Audio/S_SVD_Fire.S_SVD_Fire`，按需还原 `RifleHipFraming.cpp` / `LongGunAudio.cpp` 中 `ue_svd` 分支并重编 `FPSGAMEEditor` 即可。
