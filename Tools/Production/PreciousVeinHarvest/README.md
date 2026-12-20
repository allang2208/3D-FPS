# 铜 / 银 / 金矿脉接入 · PreciousVeinHarvest_20261220

本批将基于 `IronVein_20261220` 四款 1536 多视图水密原模重制的 **铜矿（V3 降饱和古铜+克制灰青铜绿）、银矿（高光泽冷白原生银+深冷板岩）、金矿（22K–24K 写实自然金+深炭褐玄武岩与暖白石英边）** 统一接入正式随机槽位 `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_{Copper,Silver,Gold}`，沿用 `ProductionOreRocks::Shape` 随机池抽取与全部既有采集、再生、联机协议，不触及普通石块与铁矿脉。

| 槽位 | 造型 | 尺寸（cm，1.25× 匹配新石块与铁矿） | 地下外扩岩根 | 分段 UCX 凸包 | 材质实例（共享 HISM 母材 `M_HillsPreciousOreMV`） |
|---|---|---|---|---|---|
| `00A` | `A_RidgeLode` 脊状主脉 | `354.7 × 164.7 × 263.1`（露高 `218.1`） | `-45.0 cm`（+7% 外扩） | 3 凸包 | `MI_OreHost_{Copper,Silver,Gold}_A_RidgeLode` |
| `01A` | `B_BandedSlab` 卧层条带 | `310.1 × 155.7 × 219.3`（露高 `174.3`） | `-45.0 cm`（+7% 外扩） | 4 凸包 | `MI_OreHost_{Copper,Silver,Gold}_B_BandedSlab` |
| `02A` | `C_SpireVein` 耸立裂脉 | `93.8 × 122.1 × 215.6`（露高 `170.6`） | `-45.0 cm`（+7% 外扩） | 4 凸包 | `MI_OreHost_{Copper,Silver,Gold}_C_SpireVein` |
| `03A` | `D_ShearBlock` 断层角砾 | `265.2 × 348.6 × 282.9`（露高 `238.0`） | `-45.0 cm`（+7% 外扩） | 3 凸包 | `MI_OreHost_{Copper,Silver,Gold}_D_ShearBlock` |

## 资产与代码协同

- **2K 单槽 HISM PBR + 最新 Nanite / 4 级 LOD 标准**：全部 12 款网格共享 1 套轻量 HISM 母材 `M_HillsPreciousOreMV`（`BC / ORM / N` 3 采样器，SM6 零报错），各自绑定独立 2K 贴图 `T_Hills{Copper,Silver,Gold}VeinMV_<Key>_{BC,N,ORM}`；按 `DefenseHarvestCloseout_20261220` 最新花岗岩标准开启 **Nanite**（`explicit_tangents=True`、`generate_fallback=ENABLED`）并保留四档 LOD（`100% / 25% / 6.7% / 1.8%`）及分段 UCX。
- **C++ 尺码与净空同步**：
  - [ProductionOreRocks.cpp](../../../Source/FPSGAME/Production/ProductionOreRocks.cpp)：将 `GraniteImportScale`（`1.25×`）扩展至全部 5 类带岩根矿岩（`stone / iron_ore / copper_ore / silver_ore / gold_ore`），统一野外及 F6 开发面板刷出的矿脉体量与防浮空埋深。
  - [ForestOreHarvest.cpp](../../../Source/FPSGAME/WorldGeneration/ForestOreHarvest.cpp)：将 `RadiusLimit` 1.25× 缩放按 `bRooted` 放行至全部带岩根矿种。

## 制作源、回执与回退

- **预览母版与审图（F 盘）**：
  - 铜矿 V3：`F:/FPSGAMEData/ArtProduction/SourceAssets/Environment/CopperVein_20261220/` · `F:/FPSGAMEData/ArtReviews/Direct3D/CopperVein_20261220/`
  - 银矿：`F:/FPSGAMEData/ArtProduction/SourceAssets/Environment/SilverVein_20261220/` · `F:/FPSGAMEData/ArtReviews/Direct3D/SilverVein_20261220/`
  - 金矿：`F:/FPSGAMEData/ArtProduction/SourceAssets/Environment/GoldVein_20261220/` · `F:/FPSGAMEData/ArtReviews/Direct3D/GoldVein_20261220/`
  - 铂金（仅离线预览）：`F:/FPSGAMEData/ArtProduction/SourceAssets/Environment/PlatinumVein_20261220/` · `F:/FPSGAMEData/ArtReviews/Direct3D/PlatinumVein_20261220/`
- **重导源（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/PreciousVeinHarvest_20261220/`（`PreciousVein_Harvest.blend`、`UVBlends/`、`FBX/`、`Textures/`、`variants.json`）
- **隔离宿主与发布回执（F 盘）**：`F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PreciousVeinHarvest_20261220/`（`Host/PreciousStage.uproject`、`imported.json`、`planned.json`、`published.json`、`host-scratch.json`）
- **可逆备份（F 盘）**：旧版 12 个 `SM_LS_Rock_0{0..3}A_{Copper,Silver,Gold}.uasset` 及 `manifest.json` / `import_receipt.json` 原件及 SHA-256 保存在 `F:/FPSGAMEData/trash/OreVeinUpgrade20261204/PreciousVeinHarvest_20261220/`。恢复时先保护后续变动，按 `published.json` 的 `archive / path / prior_sha256` 还原并同步回退 C++；确认无引用后再隔离新增的 `M_HillsPreciousOreMV`、`MI_OreHost_{Copper,Silver,Gold}_*` 与 `T_Hills{Copper,Silver,Gold}VeinMV_*`。
