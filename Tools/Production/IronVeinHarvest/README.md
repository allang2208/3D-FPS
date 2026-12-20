# 丘陵铁矿脉接入 · IronVeinHarvest_20261220

本批将 Direct3D-V3 1.1 R3（`1536` 多视图）生成的四款铁矿脉模型接入正式随机槽位 `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_Iron`，沿用随机池子抽取（`ProductionOreRocks::Shape`）及赤岭铁矿场（`ForestOreHarvest` `M01–M04`）、野外与开发刷点的既有玩法/存档/再生/联机协议，不触及普通石块及铜/银/金矿脉。

| 槽位 | 造型 | 尺寸（cm，1.25× 匹配新石块） | 地下外扩岩根 | 分段 UCX 凸包 | 材质实例（共享母材 `M_HillsIronVeinMV`） |
|---|---|---|---|---|---|
| `00A` | `A_RidgeLode` 脊状主脉 | `354.7 × 164.7 × 263.1`（露高 `218.1`） | `-45.0 cm`（+7% 外扩） | 3 凸包 | `MI_OreHost_Iron_A_RidgeLode` |
| `01A` | `B_BandedSlab` 卧层条带 | `310.1 × 155.7 × 219.3`（露高 `174.3`） | `-45.0 cm`（+7% 外扩） | 4 凸包 | `MI_OreHost_Iron_B_BandedSlab` |
| `02A` | `C_SpireVein` 耸立裂脉 | `93.8 × 122.1 × 215.6`（露高 `170.6`） | `-45.0 cm`（+7% 外扩） | 4 凸包 | `MI_OreHost_Iron_C_SpireVein` |
| `03A` | `D_ShearBlock` 断层角砾 | `265.2 × 348.6 × 282.9`（露高 `238.0`） | `-45.0 cm`（+7% 外扩） | 3 凸包 | `MI_OreHost_Iron_D_ShearBlock` |

## 资产与代码协同

- **2K 单材质槽 PBR（支持 HISM 实例化）**：`M_HillsIronVeinMV` 绑定每款独立的 `T_HillsIronVeinMV_<Key>_{BC,N,ORM}`（`R=AO, G=Roughness, B=Metallic`），单槽完整表达粗粝暗炭铁岩、真金属度磁铁矿与深赤铁锈缝。四档非 Nanite LOD 为 `100% / 25% / 6.7% / 1.8%`。
- **C++ 尺码与防浮空同步**：
  - [ProductionOreRocks.cpp](../../../Source/FPSGAME/Production/ProductionOreRocks.cpp)：将 `GraniteImportScale`（`1.25×`）扩展至 `iron_ore`，确保运行时归一化摆放与白崖新石块保持同等体量。
  - [ForestOreHarvest.cpp](../../../Source/FPSGAME/WorldGeneration/ForestOreHarvest.cpp)：赤岭矿坑 `ExtraPitSinkCm` 配合 `-45 cm` 外扩岩根调优为 `16% (20–32 cm)`（主矿柱）/ `14% (14–24 cm)`（伴生块），叠加 `FitToSurface` 8–11 cm 最低点下沉，彻底防斜坡浮空且不埋没低矮卧层矿带；同步扩大铁矿物理净空与挥镐站立环半径上限。

## 制作源、回执与回退

- **重导源（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/IronVeinHarvest_20261220/`（含 `IronVein_Harvest.blend`、`*_UV.blend`、`FBX/`、`Textures/`、`variants.json`）
- **隔离宿主与发布回执（F 盘）**：`F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/IronVeinHarvest_20261220/`（`Host/IronStage.uproject`、`imported.json`、`published.json`）
- **可逆备份（F 盘）**：旧版 `SM_LS_Rock_0{0..3}A_Iron.uasset`、`import_receipt.json`、`manifest.json` 原件及 SHA-256 保存在 `F:/FPSGAMEData/trash/OreVeinUpgrade20261204/IronVeinHarvest_20261220/`。恢复时先保护后续变动，按 `published.json` 的 `archive / path / prior_sha256` 还原并同步回退 C++；确认无引用后再隔离新增的 `M_HillsIronVeinMV`、`MI_OreHost_Iron_*` 与 `T_HillsIronVeinMV_*`。

## 重建命令

```powershell
$bl     = 'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'
$ue     = 'E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$tools  = 'D:\FPS3D\FPSGAME\Tools\Production\IronVeinHarvest'
$models = 'F:\FPSGAMEData\ArtProduction\SourceAssets\Environment\IronVein_20261220'
$src    = 'F:\FPSGAMEData\ArtProduction\SourceAssets\Production\OreVeinUpgrade20261204\IronVeinHarvest_20261220'
$batch  = 'F:\FPSGAMEData\ArtProduction\OreVeinUpgrade20261204\IronVeinHarvest_20261220'
foreach ($k in 'A_RidgeLode','B_BandedSlab','C_SpireVein','D_ShearBlock') {
    & $bl --background --factory-startup --disable-autoexec "$models\$k\${k}_1536.blend" --python-exit-code 1 -P "$tools\bake.py" -- $src $k
}
& $bl --background --factory-startup --disable-autoexec --python-exit-code 1 -P "$tools\export_iron.py" -- $src
$env:HARVEST_AUTHOR_ROOT = $src
$env:HARVEST_RECEIPT = "$batch\imported.json"
& $ue "$batch\Host\IronStage.uproject" -run=pythonscript "-script=$tools\import_iron.py" -NullRHI -unattended -nop4 -nosound -nosplash -Multiprocess -NoTurnkey -NoAutoSDK -NoZenAutoLaunch -ddc=InstalledNoZenLocalFallback -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache -ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT"
```
