# VKT-68S 战术伸缩枪托（`tactical_telescopic`）全 14 枪 4K PBR 正式接入（Game R3）

## 阶段状态
- **当前阶段**：**Game R3 正式接入完成**（`M_VKT68S_Stock` 单套 4K PBR 材质 + Dry/Wet 雨湿全覆盖 + 全 14 个实时枪托 4-LOD 原位升级 + 双规格 4 份枪匠图标更新 + 冷启核验 `passed=true` + UE 5.8 D3D12 SM6 全 17 组实拍 `failures=0`；旧资产 27 份完整 SHA-256 备份，待实机确认后再清退）。
- **轻量 C++ 顺手修补**：[`Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp`](../../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp) 为 `ue_m249 + stock=tactical_telescopic` 补齐背包图标斜光挡位（避免正面强棚拍灯过曝新 PBR 材质），已增量编链 `FPSGAMEEditor Win64 Development`。

## 全 14 个实时枪托升级清单
- 统一搭载 `VKT-68S` Model R2 几何体（G2 圆拱托腮 + 连续三次贝塞尔弧线 + `1.55~2.50 mm` 5~6 段圆角 + 双侧正向工业切角丝印），全 14 枪 100% 升级为 **4 级 Non-Nanite LOD**（`[1.0, 0.28, 0.11, 0.04]`，`78,272 → 35,222 → 15,654 → 6,260 tris`），13/14 精确拓扑枪械刚体贴合误差 `<= 0.0001 mm`（A762 减面旧源刚体误差 `0° / 90°` 精确锁定），保留所有武器原生机匣转接板/散弹枪颈接口及原材质：
  1. `M4`：`/Game/Weapons/TacticalTelescopicStock20260914/M4/SM_TacticalTelescopicStock`（1 槽，覆盖原厂/霜脉/能量）
  2. `AKM`：`/Game/Weapons/TacticalTelescopicStock20260914/AKM/SM_TacticalTelescopicStock`（2 槽，保留 AKM 尾板，覆盖原厂/黑隼）
  3. `AKM_RedRidge`：`/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_TacticalTelescopicStock`（1 槽，赤脊无板版）
  4. `QBZ191`：`/Game/Weapons/TacticalTelescopicStock20260914/QBZ191/SM_TacticalTelescopicStock`（2 槽，保留 191 转接座）
  5. `M16A2`：`/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_tactical_telescopic`（2 槽，保留 M16 钢座）
  6. `HK416`：`/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_telescopic`（2 槽，保留 HK416 钢座 + `+5°` 倾角，覆盖原厂/寂静猎手/液压重锤）
  7. `A762`：`/Game/Weapons/A762/Accessories05/Meshes/SM_A762_tactical_telescopic`（3 槽，保留双接口）
  8. `PKM`：`/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_tactical_telescopic`（3 槽，保留 PKM 机匣座+尾板）
  9. `SVD`：`/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/Meshes/SM_SVD_tactical_telescopic`（3 槽，保留 SVD 钢转接架）
  10. `M249`：`/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_tactical_telescopic`（3 槽，保留 M249 转接座 + `-5°` 倾角）
  11. `LMG201`：`/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_tactical_telescopic`（3 槽，保留双接口）
  12. `Super90`：`/Game/Weapons/Super90/CommonStocks20261013/Meshes/SM_Super90_tactical_telescopic`（3 槽，保留散弹枪握把颈 + `+6°` 落差倾角）
  13. `M870`：`/Game/Weapons/M870/CommonFurniture20261016/Meshes/SM_M870_tactical_telescopic`（3 槽，保留双钢转接颈 + `+6°` 落差倾角）
  14. `Saiga12K`：`/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_tactical_telescopic`（3 槽，保留双接口）

## 正式 UE 包、湿润与图标
- **新建隔离材质/贴图包**（已加入 `DefaultGame.ini` AlwaysCook，仅 5 文件 / `33.81 MB` 全 14 枪复用）：
  - `/Game/Weapons/TelescopicStockVKT68S_20261221/Textures/T_VKT68S_{BaseColor,NormalDX,ORM}_4K`
  - `/Game/Weapons/TelescopicStockVKT68S_20261221/Materials/M_VKT68S_Stock` 与 `M_VKT68S_Stock_Wet`（内嵌 `WeaponWetness` 标量，已全量开启并冷启断言 `MATUSAGE_SKELETAL_MESH + STATIC_LIGHTING + INSTANCED_STATIC_MESHES`）
- **5 份雨天湿润映射表同步登记**：`DA_HK416_WetMaterials`、`DA_LMG201_AttachmentWetMaterials`、`DA_M16_AttachmentWetMaterials`、`DA_PKM_WetMaterials`、`DA_SVD_AttachmentWetMaterials`。
- **4 份枪匠图标更新**：`Content/ColdSteelData/AttachmentIcons20260913/{stock_tactical_telescopic,ue_svd_stock_tactical_telescopic}.{png,uasset}` 及 `FramedFirearms/` 下对应 1254 金属框版本。

## 文件位置与无损回滚（D/F 双盘规则）
- **旧版无损备份与一键回滚（F 盘，27 文件 SHA-256）**：`F:\FPSGAMEData\ArtProduction\TelescopicStockUpgrade_20261221\Backup_BeforeReplace\restore_legacy_telescopic.ps1`
- **导入回执与可编辑源（F 盘）**：`F:\FPSGAMEData\ArtProduction\TelescopicStockUpgrade_20261221\Game_R3\ue_import_receipt.json` · `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\{Model_R2,Game_R3}\`
- **D3D12 实拍验收图版（F 盘）**：`F:\FPSGAMEData\ArtReviews\Weapons\TelescopicStockUpgrade_20261221\Game_R3\VKT68S_Game_R3_0{1,2}_*.png`
- **生产/核验脚本与冷启报告（D 盘）**：`D:\FPS3D\FPSGAME\Tools\Weapons\TelescopicStockUpgrade_20261221\Game_R3\` · `D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3\cold_verify_report.json`
