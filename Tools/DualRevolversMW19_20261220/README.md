# 双持左轮（DW715 + RSh-12）MW2019 正式接入与复现说明

- **正式 UE 资产目录**：`/Game/Weapons/DualRevolversMW19_20261220/`（共 `174` 个 `.uasset`：`152` 条 60Hz `UAnimSequence` + `22` 条 48kHz 单声道 MW19 `.357` 机械 Foley `USoundWave`）。
- **复用实机纯净 V9 裸手骨架与模型（零破坏原版材质与手套换装）**：
  - 共享骨架：`/Game/Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton`
  - DW715 网格：`/Game/Weapons/PistolDualWield20260914/DW715/{r,l}/SK_Dual_DW715_{r,l}`（保留 `M_DW715_Hero_Grip`、`MI_BareSkinV9` 及 `modular_outfits.json`）
  - RSh-12 网格：`/Game/Weapons/RSH12/Native71520261003/{r,l}/SK_Dual_RSH12_{r,l}`（保留 `M_RSH12_FactoryGrip`、`MI_BareSkinV9` 及 `modular_outfits.json`）
- **覆盖动作清单（DW715 `41×2=82` 条 / RSh-12 `35×2=70` 条）**：
  - `idle`、`fire`（含双击锤 + `60°`/`72°` 转轮索引 + `DualRevolversMW19Recoil.inl` 标定）、`equip`（牛仔交叉双拔）、`equip_first`（双持同步开巢检查与甩合，接入 `MW19FirstEquippedInstances`）、`holster`（滚轮收枪）、`inspect`（立体双持检视）、`yield`（礼让低持）、6 态奔跑与高位战术冲刺（`sprint_in/sprint/sprint_out/super_sprint_in/super_sprint/super_sprint_out`）、`speed_0`（快装器 219f）、完整方案 A 逐发换弹矩阵（DW715 `single_{0..5}_{1..6}` 共 21×2=42 条；RSh-12 `single_{0..4}_{1..5}` 共 15×2=30 条）、以及 `quickcombat*` 6 变体（严格锁定 `49f @ 60Hz = 0.8000s` 契约）。
- **音效策略**：保留两把枪经认可的开火原声（`S_DW715_Fire_Recorded`、`S_RSH12_Fire`）、项目 `S_DW715_SingleSeat` 单发压入声与弹壳物理掉落声；所有拔枪、首装开巢甩合、快装/逐发机械操作、检视与收枪采用新导入的 22 条 48kHz 单声道 MW19 `.357` 机械 Foley。
- **客户端 & 专服单源真值时钟**：`DualAkimboMW19Assets.h` 统一定义 `RevolverReloadSourceLength`、`RevolverEjectSource`、`RevolverReleaseSource`、`RevolverSpeedSeatSource`、`RevolverSingleSeatSource`、`RevolverReloadStages`，被 `PistolDualWieldCombat.cpp` 与 `ColdSteelPistolAuthority.cpp` 共同调用；保留旧版 `/Game/Weapons/PistolDualWield20260914/` 资产作秒级回滚。

## 复现流程
1. `python Tools/DualRevolversMW19_20261220/optimize_rsh12_grip.py`
2. `python Tools/DualRevolversMW19_20261220/retarget_revolvers.py`
3. `python Tools/DualRevolversMW19_20261220/prep_audio.py`
4. `python Tools/DualRevolversMW19_20261220/calibrate_recoil.py`
5. `blender --background --factory-startup --python Tools/DualRevolversMW19_20261220/export_fbx.py`
6. `powershell -ExecutionPolicy Bypass -File Tools/DualRevolversMW19_20261220/stage.ps1 -ScriptName import_ue.py`
7. `python Tools/DualRevolversMW19_20261220/publish.py`
8. `powershell -ExecutionPolicy Bypass -File Tools/DualRevolversMW19_20261220/stage.ps1 -ScriptName verify_ue.py`
