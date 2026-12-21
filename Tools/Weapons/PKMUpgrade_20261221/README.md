# PKM 写实 4K PBR 细节升级与正式接入（Game R3）

## 阶段状态
- **当前阶段**：**Game R3 正式游戏接入完成**（UE 5.8 D3D12 SM6 实拍与冷启全检通过，**零 C++ 修改**，无需重编 `FPSGAMEEditor`）。
- **核心保真与物理继承**：
  1. **250 骨参考姿态零漂移**（`max_bone_ref_pos_err_cm = 0.000000 cm`），完整原样继承 Hands29 Manny V9 裸手、双 21 节软弹链（`PKMSoftBeltDynamics`）、25 节出弹空链环与拉舌（`PKMOutgoingBeltDynamics`）、抛壳/退链窗合页防尘盖（`PKMExitCoverDynamics`）、提把摆动与 MW19 实握（`PKMCarryHandleDynamics`）、换弹新旧弹箱/弹链切换（`SetSections`）。
  2. **19 材质槽 100% 同名对齐**：保留全部原厂模块化隐藏槽（`__FactoryStock`、`__FactoryMuzzle`、`__FactoryRearGrip`、`__OldBox`/`__NewBox`、`__OldBelt`/`__NewBelt`），实测更换 `tactical_suppressor` / `core_stock` / `balanced_reargrip` 零悬浮零残留。
  3. **LOD 与性能升级**：`SK_PKM_Manny_Modular` 由 `1-LOD` 升级为 **4 级骨骼 LOD**；`SM_PKM_Bipod_{Base,LegA,LegB}` 全 3 级 LOD，脚底接触误差 **`0.003 cm`**，保留 `UPKMBipodComponent` 收折阻尼与地形 IK。
  4. **雨湿材质与 Cook 闭环**：新增 8 对 Dry/Wet SM6 材质并全量注册至 `DA_PKM_WetMaterials`（17/17 武器槽 100% 覆盖，`MI_Manny_01/02` 保持 `MI_BareSkinV9`），已在 `Config/DefaultGame.ini` 添加 `+DirectoriesToAlwaysCook=(Path="/Game/Weapons/PKMUpgrade_20261221")`，同步刷新 `Content/ColdSteelData/Icons/ue_pkm_lowpoly.png` 官方背包/改枪台图标。

## 正式产物位置
- **UE 正式隔离资源包（F 盘 `Content`）**：`/Game/Weapons/PKMUpgrade_20261221/`（`28` 个 `.uasset` / `130.19 MB`：`12` 张 4K×3 + 2K×1 PBR 贴图 + `16` 个 Dry/Wet 材质）
- **原位更新 UE 资产（已完整备份）**：
  - `/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular`（4-LOD，250 骨，19 槽）
  - `/Game/Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_{Base,LegA,LegB}`（3-LOD）
  - `/Game/Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials`（117 组配对）
  - `Content/ColdSteelData/Icons/ue_pkm_lowpoly.png`（新 D3D12 实拍图标）
- **旧资产无损备份与一键回滚（未删未移 trash）**：
  - 备份目录：`F:\FPSGAMEData\ArtProduction\PKMUpgrade_20261221\Backup_BeforeReplace\`（7 份原始资产 + `backup_manifest.json` SHA-256 校验清单）
  - 一键回滚：`F:\FPSGAMEData\ArtProduction\PKMUpgrade_20261221\Backup_BeforeReplace\restore_legacy_pkm.ps1`
- **可编辑源工程与贴图（F 盘）**：
  - 概念母本：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Concept_R2\PKM_Concept_R2.blend`（初版留存 `Concept_R1/`）
  - 4K PBR 游戏母本与导出 FBX：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2\`（`PKM_GameMaster_R2.blend`、`SK_PKM_Manny_Modular_Upgraded_R2.blend`、`Textures/` 12 张源 PNG、`Exports/` FBX）
- **审片与实机验证图版（F 盘）**：
  - Game R3 D3D12 验收：`F:\FPSGAMEData\ArtReviews\Weapons\PKMUpgrade_20261221\Game_R3\PKM_Game_R3_{Before_vs_After,D3D12_Attachments}.png`
  - Concept R2 评审：`F:\FPSGAMEData\ArtReviews\Weapons\PKMUpgrade_20261221\Concept_R2\PKM_0{1..4}_*.png`
- **自动化脚本与校验回执（D 盘）**：
  - 脚本：`D:\FPS3D\FPSGAME\Tools\Weapons\PKMUpgrade_20261221\{Model_R2,Game_R3}\`
  - 冷启核验回执：`D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Game_R3_Verify\ue_cold_verify.json`
