---
name: ue5-lighting-workflow
description: FPSGAME UE 5.8 场景与角色光源标准工作流。定义无刺眼自然距离衰减参数（k=6.5–8.0 紧缩半径与 GPU 填充优化）、昼夜/雨天曝光与柔和后处理闭环、IES/伪体积光锥/活火规范、联机与专用服安全边界及 D3D12 无头实拍验收门禁。新建、调整或排查村庄、据点、建筑室内、地牢、路灯、篝火或玩家手持光源时使用。
---

# FPSGAME 光源标准与优化工作流（UE 5.8）

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

> 配套代码索引、资产路径与全部 CVar 表见 [lighting-code-map-and-cvars.md](references/lighting-code-map-and-cvars.md)；通用性能底线遵循 [FPSGAME 性能开发约束](../../_shared/ue5-performance-packaging/references/fpsgame-performance-development.md)。

---

## 1. 核心光源哲学（为什么这样配）

1. **抗自动曝光过曝（`InverseExposureBlend` 必须设值）**
   - 在 UDS 昼夜自动曝光（夜间自动增益约 `3–4×`）下，局部灯若留 `InverseExposureBlend = 0.0` 会被放大成刺眼白块。
   - **标准**：夜间实用灯统一设为 **`0.72–0.80`**；晴朗正午室外/室内同步平滑收敛至 **`0.38–0.56`**，保证夜间温润不炸白、白天不抢阳光。
   - 伪体积光锥材质（`M_VillageFakeVolumetricCone`）必须乘 **`EyeAdaptationInverse`**，禁止用固定 Emissive 硬扛夜间自动曝光。
2. **自然距离衰减：无奇点陡衰减 + 紧缩 GPU 半径**
   - **禁止对贴近几何体的实用灯盲开 `bUseInverseSquaredFalloff = true`**：UE 5.8 `CapsuleLightIntegrate.ush` 硬编码 `DistBiasSqr = 1 cm²`，`SourceRadius` 无法柔化近距 `1/d²` 奇点——会导致 `0.78 m` 木灯杆、`0.40 m` 壁炉石边与 `0.45 m` 墙面出现 `18×–32×` 过曝白死。
   - **禁止低指数配超大半径（如旧 `k = 2.4–4.0, R = 14.5–33 m`）**：`pow(saturate(1 - d²/R²), k)` 在 `d = 0` 斜率为 0，低 `k` + 大 `R` 会造成大范围平顶亮斑、邻灯重叠发白，且大量浪费 GPU LightGrid 体素与像素着色。
   - **FPSGAME 标准公式**：使用 **`bUseInverseSquaredFalloff = false`（`ELightUnits::Unitless`）+ 高指数 `k = 6.5–8.0` + 紧贴 `<1%` 暗尾的 `AttenuationRadius`**。既能形成清晰的「灯下明亮光池 → 中远距平滑淡入暗部」纵深，又完全消除近距奇点白死，并将 GPU 像素填充面积降低 **`36%–70%`**、LightGrid 3D 体素重叠降低 **`49%–84%`**。

---

## 2. 全场景光源标准参数表

| 光源类别 | 强度 (`Unitless`) | 衰减 `k` | 半径 `R (cm)` | `Source / Soft` | `InvExp` | `Specular`（干/雨） | `MaxDraw / Fade (cm)` | IES / 阴影 / 特殊项 |
|---|---|---|---|---|---|---|---|---|
| 村庄路灯 (`AVillageRoadLamp`) | `2.65` | `8.0` | `1800` | `28 / 50` | `0.76` | `0.12 / 0.26` | `7400 / 1600` | `IES_LanternCage` · 3250K · 仅近景 `≤18m` 动态阴影 |
| 商铺室内吊灯（动/静态 `L_AbandonedVillage`） | `4.35`（静态封顶 `4.8`） | `6.5` | `1050` | `22 / 40` | `0.78`（午 `0.56`） | `0.20` | `2600 / 550` | `IES_PendantCone` · `NoShadow` · 午 `0.72×` |
| 敞开柱廊工坊（铁匠/木工/马厩/锯木棚） | `3.7–4.0` | `6.5` | `1050–1100` | `22 / 40` | `0.78`（午 `0.52`） | `0.20` | `3200 / 650` | `IES_PendantCone` · `NoShadow` · 午 `0.62×` |
| 室内冷天光 Bounce | 封顶 `3.2` | `5.5` | `1150` | `≥90` | `0.80`（午 `0.65`） | `0.20` | `2600 / 550` | 跳过 IES · 反向昼夜：夜 `0.58×` / 午 `1.00×` |
| 店铺外墙壁灯 (`AVillageShopChainLamp`) | `2.85` | `7.5` | `1050` | `22 / 40` | `0.76` | `0.20 / 0.32` | `3800 / 850` | `IES_SconceWash` · `NoShadow` · 日间休眠 |
| 外围据点灯柱（大门/院内/林间步道） | `2.55–2.90` | `8.0` | `1700–1950` | `28 / 50` | `0.76` | `0.12 / 0.26` | `6800–7600 / 1500` | `IES_LanternCage` · 3250K · 错峰点亮+日熄 |
| 室内壁炉 / 锻炉 / 餐桌灯 | 炉 `2.60–3.65` · 桌 `2.96–3.15` | `7.0–8.0` | 炉 `460–780` · 桌 `740–780` | `14–20 / 24–36` | `0.76–0.78` | `0.20–0.28` | `2400–2500 / 500` | 炉火 `NoIES` + `13.3 Hz` 摇曳（`<28m` 门控） |
| 户外篝火 / 火盆 / 玩家自建篝火 | `3.45–3.65` | `8.0` | `880–980` | `18–20 / 32–36` | `0.76`（午 `0.52`） | `0.22` | `4200–4400 / 850` | `NoIES` · `Volumetric=0` · `13.3 Hz` 摇曳 |
| 奥术/翡翠魔法点光（如女巫坩埚/牢笼） | `3.20–3.50` | `8.0` | `940–1080` | `22–26 / 40–48` | `0.76`（午 `0.52`） | `0.20` | `4400–5000 / 900` | `NoIES` · 仅亮度微脉动，**禁止暖色偏色** |
| 礼拜堂主殿常亮壁炬 | `3.80` | `7.5` | `920` | `20 / 36` | `0.75` | `0.20` | `3200 / 650` | `NoShadow` · 独立于昼夜时钟 |
| 玩家手持法杖 G 键 (`UStaffIlluminationProfile`) | `4.85` | `7.0` | `1250` | `14 / 26` | `0.80`（露天午 `0.45`） | `0.24` | `4400 / 950` | 仅**本地玩家**投射阴影，远端队友关闭阴影 |
| 玩家手持木火把 (`UWoodenTorchComponent`) | `2.80` | `7.5` | `1200` | `15 / 26` | `0.72`（露天午 `0.38`） | `0.14` | `4400 / 950` | `NoShadow` · 风敏摇曳 + 露天晴午收敛 |
| 远景 Tier-1 商铺承接灯 (`23–138 m`) | `3.0–4.2` | `5.5` | `520–920` | `75 / 110` | `0.78`（午 `0.45`） | `0.05` | `13800 / 2600` | 关阴影/关雾/关半透明/关反射，近 `<23m` 严禁开启 |

> 通用硬约束：室内灯、外围据点灯、篝火、远景灯一律 `SetCastShadows(false)`、`SetCastVolumetricShadow(false)`、`SetVolumetricScatteringIntensity(0.f)`；全图雾感由 UDS 180 m 体积雾与单 Draw Call `VolumetricConeISM`（HISM）统一承担。

---

## 3. 昼夜、天气与后处理闭环

1. **UDS 大气与自动曝光基线**（`FPSUDSHillsAtmosphere.cpp`）：
   - 覆盖全部丘陵/村庄正式图及 `DayNight_Lighting` 测试图：`Sun=5.6`、`Sky=0.85`、`ExposureBias Day=-0.12 / DawnDusk=-0.18 / Cloudy=-0.05 / Night=-0.32`、`VolumetricFogDistance=18000 cm`（180 m，提升近景雾精度并降 Froxel 成本）。
2. **连续昼夜柔和后处理**（`VillageDistantGlow.cpp`，`Priority = 10` < `ABuildingDaylight = 100`）：
   - 随 `PureNight` 平滑插值：白天 `FilmSlope=0.86 / Toe=0.54 / Shoulder=0.30 / Bloom=0.28 / Threshold=1.65 / Bilateral Highlight=0.72, Shadow=0.82`；夜间 `0.88 / 0.56 / 0.28 / 0.26 / 1.45 / 0.60, 0.92`，配轻微冷影暖高光色调分离。
3. **室内外过渡与白天重平衡**（`BuildingDaylight.cpp`，`Priority = 100`）：
   - 已有实用灯的建筑室内，白天曝光补偿收口为 **`+0.42..+0.98 EV`**（双边高光 `0.65`、暗部 `0.72`、门口羽化 `≥125 cm`），避免室内明亮时窗外泛白。
4. **时钟驱动与错峰点亮**：
   - 唯一权威时钟为 `AFPSWeatherManager::NormalizedDayTime`。户外路灯/壁灯/据点灯柱白天自动休眠（同步关闭灯芯 `StaffLightAmount = 0` 与火苗广告牌），黄昏 `16:30–17:21` 按世界坐标确定性哈希错峰点亮、黎明前柔和熄灭。
5. **IES 与色彩保真规则**：
   - UE5 IES 贴图将天底（VAngle=0°）映射到组件 `+X`，应用后必须 `SetWorldRotation(FRotator(-90.f, Yaw, 0.f))` 且 `bUseIESBrightness = false`。
   - 跳过 IES：带子组件、`SourceLength > 1`、火膛/壁炉/锻炉/Bounce/远景承接灯。
   - 活火摇曳（`UVillageHearthFlickerComponent`，`13.3 Hz`，距离 `< 28 m` 门控）：仅当 `BaseColor.R >= BaseColor.G` 时做暖橙色相微移；冷绿/冷蓝奥术光仅做亮度微脉动，禁止染橙。
6. **火焰资产复用硬约束（用户确定，2026-12-03）**：
   - **无用户特别说明时，严格禁止二次开发火焰（禁止新建/改造体积火焰网格、自定义火焰着色器或重做火焰 Niagara 资产）**；所有篝火、壁炉、炖锅炉灶、铁匠锻炉与火把必须直接复用项目已认可的既有火焰资产：
     - **柴火篝火 / 室内壁炉 / 悬吊炖锅火膛**：统一复用 `/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire.NS_CampfireTorchFire`（室内火膛运行时 `SetEmitterEnable("Smoke", false)` + `SetEmitterEnable("SparseNativeSmoke", false)`，并接入 `UFluidPresentationSubsystem::SetVillageHearthLit` 实现视锥/24.5 m 距离自动剔除与火星分级），禁止再用 `SM_HearthFlameVolume` 单独放大替代炉火（会产生浓白烟雾与死白火焰）；
     - **墙面火把 / 铜火把**：复用 `/Game/Props/RomanColumn20260915/NS_TorchFlame.NS_TorchFlame`（或商铺曝光校准版 `/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffTorchFire`）。

---

## 4. 联机、专用服与性能硬约束

新增或修改任何光源前，逐条核对以下红线：

- [ ] **专用服零开销（`GetNetMode() == NM_DedicatedServer`）**：
  - 纯视觉灯具（路灯、壁灯、远景光锥、`VillageDistantGlow`、`UVillageHearthFlickerComponent`、`ABuildingDaylight`）在专用服禁用 Tick、隐藏 Light、跳过 IES 贴图加载、跳过 `CreateDynamicMaterialInstance` 与 Niagara FX 激活。
  - 含碰撞的复合建筑（如女巫小屋/伐木场/采石场）在专用服仍必须同步 `StaticMesh` 碰撞，但只对客户端开启灯光与粒子。
- [ ] **多人 3P 手持灯防阴影风暴**：
  - 仅本地玩家（`IsLocallyControlled()`）的 1P/3P 手持法杖开启 `SetCastShadows(true)`；**远端队友的 3P `WorldStaffLight` 一律 `SetCastShadows(false)`**，避免多人聚堆产生 `N × 6` 面动态 VSM 立方体阴影爆炸。
- [ ] **Multi-PIE / 多 World 静态缓存安全**：
  - 禁止在文件作用域用单一 `static TWeakObjectPtr<UWorld>` 缓存 `AFPSWeatherManager` 等每世界单例（Multi-PIE 下服务端与客户端会互相覆盖失效）；必须改用 `TMap<TWeakObjectPtr<UWorld>, ...>` 按 World 隔离并清理失效项。
- [ ] **联机状态复制与流式加载同步**：
  - 任何影响据点或商铺灯光显隐的复制变量（`OnRep_Village*`、`OnRep_LumberMillQuest`、`OnRep_QuarryQuest`、`OnRep_WitchHutOccupied`、`OnRep_MageRescueQuest`）都必须：
    1. 在 Host 与 `NM_Client` 两端触发局部状态应用 + `UVillageInteriorLighting::ApplyOutpostCompoundLighting`；
    2. 在 `ComputeShopStateMask()` 中占用独立位并调用 `NotifyOutpostLightingChanged()` 触发 `VillageDistantGlow->RequestAnchorRefresh()`。
  - 距离流式子关卡（如 `L_ForestQuarry` 350 m）卸载时重置 `bAppliedCompoundState = false`，重入时立即重新校准。
- [ ] **每类新特性配实时可逆 CVar**：默认开启（`1`），可随时置 `0` 现场对比或紧急回退，且尽量支持运行时不重启热切换。
- [ ] **GPU/CPU 渲染预算**：不新增常规点光阴影与单灯体积雾；所有局部灯必须设合理 `MaxDrawDistance`（绝不留 `0` 无限绘制）；远景/光锥用 HISM 批次（`SetCullDistances(12000, 16000)`）替代逐灯组件。

---

## 5. 标准实施与 UE 5.8 D3D12 视觉自检流程

1. **先做数学校验**：改动 `I / k / R` 前，先按 `I * pow(max(0, 1 - (d/R)²), k)` 检查近距表面（`0.45–1.0 m` 防刺眼）、工作区（`1.8–2.5 m` 清晰可读）与远端衰减（`6–8 m` 明显渐暗、`<1%` 暗尾贴合 `R`）。
2. **仅编译编辑器目标**：按工程规则仅编译 `FPSGAMEEditor Win64 Development`（严格持有 `Local\CodexUeMcp-Port-8000` 互斥锁），确认 `BUILD_EXIT=0`、`STALE=False` 且新 CVar 符号落入 `UnrealEditor-FPSGAME.dll`。
3. **无头 UE 5.8 D3D12 A/B 实拍验收（不改图、不启交互编辑器）**：
   - 使用 `-RenderOffscreen -AllowCommandletRendering -windowed -ResX=1280 -ResY=720`，开启 `r.Nanite 1`、`r.TextureStreaming 0`、`r.Streaming.FullyLoadUsedTextures 1`、`RTF_RGBA8_SRGB`、`SCS_FINAL_COLOR_LDR`、`always_persist_rendering_state = True`。
   - 夜景相机匹配 PIE 自动曝光增益（户外 `EV +1.45..+1.61`，室内 `EV +0.85`），正午相机用 `EV 0.0`。
   - **验收门槛**：
     - 刺眼像素占比（`Luma > 240`）`≤ 0.10%`，死白截断（`Luma > 250`）`= 0.00%`；
     - 室内/街景具备清晰近亮远暗梯度（室内地面亮/暗比显著大于旧版平亮，且无近距灯杆/墙面过曝）；
     - 审查拼图落盘 `F:/FPSGAMEData/ArtReviews/<功能>/<批次>/` 并用 `read_file` 人工目检每张实拍图后再交付；
     - 交付报告明确写明 `runtime_tested = false` 并登记至 [Docs/Production/README.md](../../../Docs/Production/README.md)。
