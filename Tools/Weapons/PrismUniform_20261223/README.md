# PRX-7H PRISM 阻手器全枪械统一握姿复用工具链（2026-12-23）

以用户验收通过的 **Super90（`ue_super90`）`PRX-7H` PRISM 握姿**（紧包覆拇指 + 掌虎口贴合 `MIL-STD-1913` 夹具 + 四指紧握刃面 + 零穿护木/零翘拇指）为单一黄金模板，向全工程其余全部 **`15` 把**可装 `prism_handstop` 枪械（合计 `16` 把 / `21` 枪身配置）完成逐刃面坐标系映射与零偏移推广。

## 覆盖分组（全量 `16` 枪 / `21` 配置）
- **GOLD 模板（1）**：`ue_super90`（`Super90`，`A_Super90_MW22_grip_prism`）
- **Group A — 运行时 `FGripPoseLayer` 参考姿态（9 枪 / 9 `.uasset`）**：`M4A1`、`HK416`、`QBZ191`、`AKM`、`A762`、`PKM`、`M249`、`LMG201`、`M870`（`WPN_bolt` 活动泵筒锚点）
- **Group B — 运行时 `FASH12SupportArm`（1 枪 × 3 枪身）**：`ASH12_OT`、`ASH12_EX`、`ASH12_RL`（同步更新 `Source/FPSGAME/Weapons/ASH12SupportContacts.inl` `Held/Open` 6 组触点 + 3 条 `A_ASH12_*_ref_prism`）
- **Group C — 逐动作离线烘焙族（2 枪 / 4 枪身 / `138` 条 `.uasset`）**：`M16_OT`（36）、`M16_AO`（34）、`M16_DV`（36）、`Saiga12K`（32）
- **Group D — `UWeaponGripProfile` 数据资产（3 枪 + `AKM_BF` = `4` `.uasset` / `61` 条片段）**：`SVD`（12）、`SVCH`（12）、`RSH12`（24）、`AKM_BF`（13）

## 脚本与目录
- 共享解算器与探针：`prism_solver_lib.py` / `probe_all_16_prism.py`
- 批量升级与回读核验：`upgrade_groups_ab_prism_ue.py` / `upgrade_group_c_prism_ue.py` / `upgrade_group_d_prism_ue.py`
- UE 5.8 D3D12 离屏实拍与拼图：`qa_all16_prism_d3d12.py` / `qa_group_d_d3d12.py` / `compose_all16_sheets.py`
- 正式回执与改前可逆备份：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PrismUniform_20261223/`（含 `Backup_PreUpgrade/` 与 `prism_uniform_20261223_receipt.json`）
- 正式 D3D12 审片拼图：`F:/FPSGAMEData/ArtReviews/Weapons/PrismUniform_20261223/`（3 张 4K 拼图覆盖全 21 配置左右双视角）
