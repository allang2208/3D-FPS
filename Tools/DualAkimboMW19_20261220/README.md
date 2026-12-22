# DualAkimboMW19_20261220 — 四把非左轮手枪 COD MW2019 双持动作接入

## 范围与边界
- **接入枪械（4 把非左轮 / 非 RSH 手枪，任意 `4 × 4 = 16` 混搭双持）**：
  - `ue_m1911`（M1911 / Nightjar N9）
  - `ue_pit_viper2011`（Pit Viper 2011 — 完整保留一体补偿器/铜管/前准随枪管驱动与所有改枪挂件）
  - `ue_desert_eagle`（Desert Eagle .50 — 固定枪管 + 7.46 cm 长套筒行程 + 独立厚握把/高扳机手指标定）
  - `ue_g18`（G18 — 1200+ RPM 5 帧高速套筒 + 原厂/33 发加长/50 发弹鼓 3 组换弹与检视防穿模变体）
- **明确不动项**：左轮（`ue_dan_wesson715` / `ue_rsh12`）、单手/单左双手持、法杖/弯刀/火把副手混持、现有 `/Game/Weapons/PistolFamily/R3/` 资产（完整保留作秒级回滚）。

## 正式落盘与恢复
- **工具脚本**：`Tools/DualAkimboMW19_20261220/`（`optimize_grips.py`, `retarget_all.py`, `audit_mixed_pairs.py`, `calibrate_recoil.py`, `prep_audio.py`, `export_fbx.py`, `stage.ps1`, `import_ue.py`, `publish.py`, `verify_ue.py`）
- **正式 UE 资产**：`/Game/Weapons/DualAkimboMW19_20261220/`（`F:/FPSGAMEData/Content/Weapons/DualAkimboMW19_20261220/`，共 372 个 `.uasset`：8 个纯净开放姿态 V9 双持骨架网格 + 8 个骨架 + 336 条 60Hz 动作序列（含 48 条双持战术冲刺与 16 条首次装备双枪交叉拉栓 `equip_first[_empty]`） + 20 条 48kHz 单声道机械/布料 Foley（含 4 条首次拉栓音效））
- **生产溯源与备份**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualAkimboMW19_20261220/`；`modular_outfits.json` 改动前备份位于 `Work/DualAkimboMW19_20261220/BeforeOutfits/`
- **审片图**：`F:/FPSGAMEData/ArtReviews/Weapons/DualAkimboMW19_20261220/{MixedPairs_1P_Audit.jpg, FourPistols_InnerPalm_Closeup.jpg, FourPistols_GripTrigger_Closeup.jpg, DrawFirst_1P_Audit.jpg}`
- **秒级回滚**：将 `DualAkimboMW19Assets::Supports()` 返回 `false` 并编译 `FPSGAMEEditor`，即可 100% 回退到原 `/Game/Weapons/PistolFamily/R3/` 与 `G18/X13_R2_20261218/` 资产。
