# FPSGAME 光源系统代码地图、资产与 CVar 索引

## 1. 核心 C++ 入口（相对 `D:/FPS3D/FPSGAME/`）

| 模块 | 文件路径 | 职责 |
|---|---|---|
| 全局室内/外围柔光标准 & 活火摇曳 | `Source/FPSGAME/WorldGeneration/VillageInteriorLighting.h/.cpp` | `fps.Hills.NaturalLightFalloff` 主控、室内默认常数、`Configure()`、`ApplyAppearance()`、外围据点全量校准、`UVillageHearthFlickerComponent` |
| 全图远景光、HISM 伪光锥、昼夜后处理、静态灯接管 | `Source/FPSGAME/WorldGeneration/VillageDistantGlow.h/.cpp` | `L_AbandonedVillage` 静态店灯动态衰减升级、晴午室内外重对齐、外围户外钟控休眠与雨湿反光、Tier-1 承接灯、连续昼夜 Filmic 后处理 |
| 村庄路灯 | `Source/FPSGAME/WorldGeneration/VillageRoadLamp.h/.cpp` | 3250K 路灯 `k=8.0 / R=18 m`、`IES_LanternCage`、18 m 动态阴影预算、雨湿反光、专用服零开销 |
| 店铺壁灯与链吊灯 | `Source/FPSGAME/WorldGeneration/SmithYardLamp.h/.cpp` | 外墙壁灯 `k=7.5 / R=10.5 m`、`IES_SconceWash`、室内 `AlwaysLit` 吊灯、专用服零开销 |
| 通用青铜火把基类 | `Source/FPSGAME/Building/BronzeTorch.h/.cpp` | 权威时钟错峰点亮/休眠、`ConfigureShopInterior()`、`ConfigureSoftSceneLight()` |
| 特殊炉火与礼拜堂 | `Source/FPSGAME/WorldGeneration/HillsTavernInterior.cpp` · `HillsBlacksmith.cpp` · `TemperateHillsChapel.cpp` · `Building/ColdSteelCampfire.cpp` | 酒馆壁炉/桌灯、铁匠锻炉、礼拜堂主殿壁炬、玩家自建篝火（均纳入 `k=7.0–8.0` 自然衰减与 `MaxDrawDistance`） |
| 外围据点联机/流式接入 | `Source/FPSGAME/WorldGeneration/ForestVillage.cpp` · `TemperateVillagePlans.cpp` · `LumberMillQuestSubsystem.cpp` · `QuarryQuestSubsystem.cpp` · `WitchHutOutpostSubsystem.cpp` · `MageRescueQuestSubsystem.cpp` | 伐木场/采石场/矿洞/女巫小屋/153 m 步道在 Host 与 `NM_Client` 上的状态切换、流式加载校准与 `NotifyOutpostLightingChanged()` |
| 玩家手持光源（1P/3P/MP） | `Source/FPSGAME/Weapons/Staff/StaffIlluminationProfile.h/.cpp` · `StaffIllumination.cpp` · `Characters/FPSPlayerBodyWeaponAssembly.cpp` · `FPSPlayerBodyMotionApply.cpp` · `Weapons/WoodenTorchComponent.cpp` | 法杖 G 键与手持木火把自然衰减、晴午露天收敛、按 World 隔离天气缓存、远端队友 3P 法杖禁阴影防阴影风暴 |
| 大气与室内白天曝光 | `Source/FPSGAME/FPSUDSHillsAtmosphere.cpp` · `Building/BuildingDaylight.cpp` | UDS 昼夜曝光基线与 180 m 体积雾、室内 `+0.42..+0.98 EV` 白天重平衡与平滑进出门过渡 |

## 2. 正式 UE 光照资产（`/Game/...`）

- IES 配光文件：
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage`
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone`
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash`
- 远景与伪体积光锥材质/网格：
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/SM_VillageLightCone`
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone`（含 `EyeAdaptationInverse`）
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageDistantBeacon`
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageWarmWindow`
  - `/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick`

## 3. 全部运行时 CVar 开关

| CVar | 默认值 | 作用 |
|---|---|---|
| `fps.Hills.NaturalLightFalloff` | `1` | 开启近亮远暗自然距离衰减 + 紧缩 GPU 半径；`0` 即时切回旧版平缓衰减 |
| `fps.Hills.UnifyOutpostLighting` | `1` | 伐木场/采石场/矿洞/女巫小屋/步道统一柔光校准 |
| `fps.Hills.DaytimeInteriorDimming` | `1` | 晴午商铺室内/敞开柱廊/承接灯与户外火光曝光自适应 |
| `fps.Hills.NightFilmicRolloff` | `1` | 夜间 AgX 风格高光滚降与双边局部曝光 |
| `fps.Hills.DayFilmicRolloff` | `1` | 白天强日照高光滚降与屋檐暗部提亮 |
| `fps.Hills.UseIESProfiles` | `1` | 零阴影 IES 配光贴图 |
| `fps.Hills.FakeVolumetricCones` | `1` | 单批次 HISM 伪体积暖雾光锥 |
| `fps.Hills.StaggeredDuskIgnition` | `1` | 户外灯黄昏错峰点亮与黎明渐熄 |
| `fps.Hills.RainWetSpecular` | `1` | 雨天路灯/壁灯高光随地表湿滑度抬升 |
| `fps.Hills.LivingFireFlicker` | `1` | 壁炉/锻炉/篝火/火把与奥术光有机微摇曳 |
| `fps.Hills.RoadLampShadowDistCm` | `1800` | 路灯动态 VSM 阴影最大相机距离（cm，+400 cm 滞后） |
| `fps.Hills.VolumetricFogDistanceCm` | `18000` | UDS 体积雾最大 Froxel 距离（180 m） |
| `fps.Hills.NightExposureBias` | `-0.32` | UDS 夜间曝光偏移 |
| `fps.InteriorVision.DaylightRebalance` | `1` | `ABuildingDaylight` 白天深室内 `+0.42..+0.98 EV` 重平衡 |
| `fps.PlayerLight.DayOutdoorSoften` | `1` | 玩家手持火把/法杖 G 键在晴朗露天白天柔和收敛 |

## 4. 可复用 UE 5.8 D3D12 视觉验收脚本

- 距离衰减前后对比：`Tools/WorldGeneration/ForestVillage/capture_natural_falloff_qa_20261130.py` + `make_natural_falloff_sheet_20261130.py`
- 外围据点与路灯 12 视角昼夜验收：`Tools/WorldGeneration/ForestVillage/capture_outpost_lighting_qa_20261129.py`
- 村庄白天全链路 6 视角验收：`Tools/WorldGeneration/ForestVillage/capture_daytime_full_qa_20261129.py`
- 村庄雨夜柔光 6 视角验收：`Tools/WorldGeneration/ForestVillage/capture_soft_night_qa_20261129.py`
