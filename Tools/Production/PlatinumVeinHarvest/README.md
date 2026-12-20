# 铂金矿脉接入与五档金属锭体系改版 · PlatinumVeinHarvest_20261220

本批将定型 V2 冷钢冰蓝铂金矿脉（4 款 1536 高模）正式接入 `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_Platinum`，同步补齐掉落物材质 `/Game/Items/Smelting/Ore/MI_platinum_ore` 与 `320×320` 透明背包图标 `Icons/platinum_ore.png`，并按用户定档统一调整全局五档金属锭加成、稀有度、高炉 `2:1` 冶炼、魔晶剑独立六档与仓库自动冶炼。

| 槽位 | 造型 | 尺寸（cm，1.25× 匹配全系矿岩） | 地下外扩岩根 | 分段 UCX 凸包 | 材质实例（复用共享母材 `M_HillsPreciousOreMV`） |
|---|---|---|---|---|---|
| `00A` | `A_RidgeLode` 脊状铂金脉 | `354.7 × 164.7 × 263.1`（露高 `218.1`） | `-45.0 cm`（+7% 外扩） | 3 凸包 | `MI_OreHost_Platinum_A_RidgeLode` |
| `01A` | `B_BandedSlab` 卧层铂金带 | `310.1 × 155.7 × 219.3`（露高 `174.3`） | `-45.0 cm`（+7% 外扩） | 4 凸包 | `MI_OreHost_Platinum_B_BandedSlab` |
| `02A` | `C_SpireVein` 耸立铂金柱 | `93.8 × 122.1 × 215.6`（露高 `170.6`） | `-45.0 cm`（+7% 外扩） | 4 凸包 | `MI_OreHost_Platinum_C_SpireVein` |
| `03A` | `D_ShearBlock` 断层铂金簇 | `265.2 × 348.6 × 282.9`（露高 `238.0`） | `-45.0 cm`（+7% 外扩） | 3 凸包 | `MI_OreHost_Platinum_D_ShearBlock` |

## 新版五档金属锭 + 魔晶特例与 `2:1` 冶炼口径

- **通用五档金属选材（[forging-recipes.json](F:/FPSGAMEData/Content/ColdSteelData/forging-recipes.json)，锻造/枪械装配/木工/裁缝共用）**：
  - T1 `ironIngot`（`common`）：`+2%` · `2 iron_ore → 1 ironIngot (8s)`
  - T2 `copperIngot`（`uncommon` 优质）：`+4%` · `2 copper_ore → 1 copperIngot (10s)`
  - T3 `silverIngot`（`rare` 稀有）：`+6%` · `2 silver_ore → 1 silverIngot (14s)`
  - T4 `platinumIngot`（`epic` 史诗 / `620`）：`+8%` · `2 platinum_ore → 1 platinumIngot (14s)`
  - T5 `goldIngot`（`mythic` 神话）：`+10%` · `2 gold_ore → 1 goldIngot (20s)`
- **魔晶特例**：`magicCrystalIngot`（`epic` / `560`），`2 magic_crystal_ore → 1 magicCrystalIngot (12s)`；[ForgingSystem.cpp](../../../Source/FPSGAME/Building/ForgingSystem.cpp) 独立维持魔晶双手剑 `8–18` 块（`0%→+10%`）六档步进。
- **旧钢锭退场与兼容**：移出 `forging-recipes.json` 选材目录与 `smelting-recipes.json` 的 `refine_steel`；[crafting-recipes.json](F:/FPSGAMEData/Content/ColdSteelData/crafting-recipes.json) 中 `craft_stable_barding` 马铠改为消耗 `copperIngot ×2`；`items.json` 保留 `steelIngot` 与 `mithrilOre` 定义确保旧档零报错。
- **联动代码同步**：
  - [ProductionOreRocks.cpp](../../../Source/FPSGAME/Production/ProductionOreRocks.cpp)、[ProductionHarvestAssets.cpp](../../../Source/FPSGAME/Production/ProductionHarvestAssets.cpp)、[ProductionTreeHealth.cpp](../../../Source/FPSGAME/Production/ProductionTreeHealth.cpp)、[DevelopmentEnvironmentObject.cpp](../../../Source/FPSGAME/Development/DevelopmentEnvironmentObject.cpp)：注册 `platinum_ore` 网格、掉落材质 `MI_platinum_ore`、基础硬度 `105` 与 F6 开发面板「铂金矿脉」生成项。
  - [BlacksmithApprenticeship.cpp](../../../Source/FPSGAME/Tasks/BlacksmithApprenticeship.cpp)：教学按高炉 `smelt_iron` 的 `InputCount` 动态发放 `6` 份铁矿，避免 `2:1` 改版导致教学卡死。
  - [ColdSteelWarehouseModel.cpp](../../../Source/FPSGAME/UI/ColdSteelWarehouseModel.cpp) 与 [VillageOutpostUpgrades.h](../../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h)：据点仓库自动冶炼统一改为 `2:1` 免燃料，并纳入 `platinum_ore → platinumIngot`。

## 制作源、回执与回退

- **重导源（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/PlatinumVeinHarvest_20261220/`
- **隔离宿主与发布回执（F 盘）**：`F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PlatinumVeinHarvest_20261220/`（`imported.json`、`planned.json`、`published.json`、`host-scratch.json`、`FPSGAMEEditor-Win64.log`）
- **改前 SHA-256 备份（F 盘 `trash/`）**：
  - JSON 配置表改前原件：`F:/FPSGAMEData/trash/OreVeinUpgrade20261204/IngotTiers20261220_Before/`（含 `before_sha256.json`）
  - 资产元数据改前原件：`F:/FPSGAMEData/trash/OreVeinUpgrade20261204/PlatinumVeinHarvest_20261220/`
