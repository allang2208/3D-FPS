# 全枪械传说后托 V5 统一升级与旧版退场 (`LegendaryStockV5Upgrade_20261222`)

## 目标与覆盖范围
对目录 `Content/ColdSteelData/gunsmith.json` 中所有支持 `legendary_adjustable_tactical_stock`（可调式战术后托）的 **14 把枪械 + 2 套专属传说枪体（共 16 个槽位）** 完成全面审计与统一升级至最新 **V5 Spec-Ops Skeleton Concept B 1.20×（4 级 Non-Nanite LOD）**，并将所有已被替换/残留的旧 V3 资源按同盘规则迁入 `trash/`。

## 4 把新升级武器（本次补齐）
| 武器 | 正式资产 (`/Game/...`) | 适配坐标系与保留接口 |
|---|---|---|
| M870 (`ue_m870`) | `/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_M870` | 原生组件 bind cm；保留 `M870_AdapterSteel` 6° 下倾过渡肩座 + 缓冲杆 + 锁环 + 64 边插口（同时适配 `SK_M870_MW19_Manny` 与 `SK_M870_V7`） |
| Super90 (`ue_super90`) | `/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_Super90` | 原生组件 bind cm；保留 `NativeStockNeck`（`MI_Super90_StockNativePolymer` + `MI_Super90_StockAdapterMetal`）+ 6° 缓冲杆 + 锁环 + 64 边插口（同时适配 `SK_Super90_MW19_Manny` 与 `SK_Super90_V7`） |
| Saiga-12K (`ue_saiga12k`) | `/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_Saiga12K` | `WPN_root` 物理 cm（`0.01` 缩放）；CNC 齐平尾榫块（`MI_Part_cbc48ccb599a`）包覆原厂尾舌 + `Stock_Graphite` 64 边过渡领 |
| SVCh (`ue_svch`) | `/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_SVCH` | `WPN_root` 物理 cm（`0.01` 缩放，精确匹配 `-5.0°` 机匣滚转与 `0.68×` 等比紧凑比例）；保留 `KVInhibitor_stock` 机匣后接口并打通 `SkeletonStockVisual.cpp` 隐藏与校验 |

## 脚本与落盘路径
- Blender 适配与实拍 QA：`Tools/Weapons/LegendaryStockV5Upgrade_20261222/fit_4weapons_v5.py`
- UE 5.8 无头导入与 4 LOD：`Tools/Weapons/LegendaryStockV5Upgrade_20261222/import_4weapons_v5_ue.py`
- 旧 V3 同盘迁入 `trash/`：`Tools/Weapons/LegendaryStockV5Upgrade_20261222/retire_legacy_to_trash.py`
- 16/16 冷启动资产复核：`Tools/Weapons/LegendaryStockV5Upgrade_20261222/verify_all16_v5_ue.py`
- 可编辑源与 FBX：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryStockV5Upgrade_20261222\`
- 评审图集：`F:\FPSGAMEData\ArtReviews\Weapons\LegendaryStockV5Upgrade_20261222\`
- 发布/退场/复核回执：`F:\FPSGAMEData\ArtProduction\LegendaryStockV5Upgrade_20261222\{published.json,retired.json,cold_verify_all16.json}`
- 同盘 `trash/`：
  - F 盘旧 UE `.uasset`（12 项）：`F:\FPSGAMEData\trash\LegendaryStockV5Upgrade_20261222\Content\Weapons\...`
  - D 盘旧制作源（11 项）：`D:\FPS3D\FPSGAME\trash\LegendaryStockV5Upgrade_20261222\SourceAssets\...`

## 验证状态
- `runtime_tested = false`（未启动交互式编辑器/PIE；已通过 Blender 主武器接口实拍、UE 5.8 `-NullRHI` 16/16 冷读回校验与 `FPSGAMEEditor Win64 Development` 完整编译）
