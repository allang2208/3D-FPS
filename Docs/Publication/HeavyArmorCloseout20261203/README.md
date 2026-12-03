# HeavyArmorCloseout20261203 收尾发布说明（2026-12-03）

## 1. 发布范围（仅源码、配置数据、HLSL/Python 制作工具与技能文档，零二进制资产）

- **骑士重板甲（`KnightPlateSet20261201`）与苍穹秘典重铠（`ArcaneTemplarSet20261202`）全套制作链、护手 v25.0 与数值标准**：
  - 10 件装备正式数值接入 `Content/ColdSteelData/items.json` 与 `source-combat-items.json`（强化仅成长物理防御/魔法防御 `quadratic`，附加属性定型固定不再随强化变动），全 26 骨架（男女世界体 + 1P 全武器/双持骨架）映射接入 `modular_outfits.json`，男女封闭头盔装配接入 `player_body.json`。
  - **v25.0 双套板甲护手甲片根治**：采用法向过滤 kNN + 中面 KDTree 表面锁定蒙皮、Rodrigues 平行输运背向校准、`thumb_01` 双片铰接（`18%` 叠压）及 `100% lowerarm_twist_01` 刚性腕环 + 内翻密封领，彻底消除 1P 空手 `M4 Idle[0]` `128.4°` 扭转悬空（`AT thumb_01_l p50 1.33 → 0.27 cm`，`KP thumb_01_l p50 1.352 → 0.248 cm`，`inverted_steel=0`）。
  - **苍穹秘典重铠下摆 Chaos Cloth 方案 A**：`Source/FPSGAME/Characters/FPSMageRobeAuthoring.cpp` 扩展 JSON 驱动 `spheres` 与 `cloth_profile`（含原生 Backstop 止回与方向校验），配套男女碰撞体配方 `SourceAssets/ArcaneTemplarSet20261202/at_robe_collision_{jason,kaitlin}.json`。
  - 沉淀 23 份完整无头制作/LOD/标准目录图标渲染脚本（`Tools/KnightPlateSet/` 11 份、`Tools/ArcaneTemplarSet/` 12 份）及两套设计简报（`SourceAssets/KnightHeavyArmorDesign20261201/design-brief.md`、`SourceAssets/ArcanePlateRobeDesign20261202/design-brief.md`）。
- **重甲封闭式头盔第一视角遮罩 + 高倍镜实时挖空柔焦过渡（`HelmetVisor20261203`）**：
  - 统一程序化着色器与发布脚本（`Tools/HelmetVisor/helmet_visor_sdf.hlsl`、`save_helmet_visor_assets.py`、`publish_helmet_visor.py`），同步覆盖锁子甲闭面盔（`ue_steel_armet`）、骑士重板甲头盔（`ue_knight_plate_helmet`）与苍穹秘典重盔（`ue_arcane_templar_helmet`）男女 `first_person_overlay` 与 `hide_head_mesh`（含 NPC `UnknownHumanoidPresentation.cpp` 同步隐藏头部与毛发）。
  - `FPSHelmetVisorWidget.h/.cpp` 接入 `ComputeLiveScopeRelief` 实时投影目镜椭圆与 S 曲线边缘光学柔焦过渡（默认 `fps.Helmet.ScopeFade=0` 保留头盔外框 + `fps.Helmet.ScopeCutout=1` 镜片无挡清晰）、普通 ADS 柔和淡化、家具休息去位移与 `GetWorld()` 空指针守卫；`FPSPlayerBodyComponent.h` / `FPSPlayerHeadEquipment.cpp` / `FPSPlayerBodyAppearance.cpp` 补齐 `hide_head_mesh` 隐藏与捏脸/工作台/隐 HUD 自动退出守卫。
- **重甲移动金属拟音系统（`HeavyArmorFoley20261201`）**：
  - `FPSFootstepAudioComponent.h/.cpp` 接入 `StreamableManager` 异步加载、五槽加权重甲权重曲线（走/跑/蹲/跳/闪避/落地与涉水阻尼）、专用服零音频守卫、本地 1P 2D 独立并发（避免附近重甲队友抢占本地拟音）与远端 3P `> 2350 cm` 平方距离提前剔除；`Config/DefaultGame.ini` 注册 `+DirectoriesToAlwaysCook=(Path="/Game/Audio/HeavyArmorFoley20261201")`。
  - 保留 CC0 选材、合成脚本与溯源/导入清单（`SourceAssets/HeavyArmorFoley20261201/{scout_armor_cc0.py,compose_armor_foley.py,provenance.json,import_spec.json,master_spec.json,master_manifest.json}`）。
- **套装效果、全链路负面状态减时与联机安全修复**：
  - 骑士重板甲 5 件套（暴击抵抗 `+25%`、负面状态持续时间 `-25%`）与苍穹秘典重铠 5 件套（暴击抵抗 `+15%`、全动作体力消耗 `-15%`）接入 `ColdSteelStatusModel.h/.cpp`、`ColdSteelFormulaBonuses.cpp`、`CombatItemFormula.cpp`（含 `setName` 同步）与 `ColdSteelItemTooltipSummary.cpp`。
  - `UCombatStatusFormula::DebuffDurationMultiplier` 贯通 `CombatStatusFormula.h/.cpp`、`AncientBreakingSealComponent.cpp`、`HandBrainFearComponent.h/.cpp`、`PoisonMaggotProjectile.h/.cpp`、`ColdSteelEnchantmentCombat.h/.cpp`、`MeleeGuardComponent.cpp` 及 HUD 时长显示 `StatusEffectsComponent.cpp`。
  - `ColdSteelProfileLoading.cpp` 与 `ColdSteelProfileRuntime.cpp`（新增 `RefreshHeavyArmorPresentation` 覆盖本地存档、联机客机影子与共享箱子）同步目录 PNG 图标、清空旧 `ue_equipment_icon_mesh` 并刷新套装文案；`ColdSteelWeaponIcons.cpp` 提升暗钢影棚光照。
- **技能文档沉淀（SKILL）**：
  - 新增 `skills/ue5-fps-arms-animation/references/plate-gauntlet-articulation-and-skinning.md`（板甲护手甲片衔接、表面锁定蒙皮与腕口防漏标准）与 `skills/ue5-clothing-workflow/references/heavy-armor-cloth-visor-and-icons.md`（重甲下摆 Chaos Cloth、封闭头盔遮罩 + 高倍镜实时挖空、标准目录图标双端迁移与联机边界），并在 `skills/ue5-fps-arms-animation/SKILL.md`、`skills/_shared/ue5-fps-arms-animation/references/glove-clothing-surface-production.md`、`skills/ue5-clothing-workflow/SKILL.md`、`skills/_shared/ue5-clothing-workflow/SKILL.md` 建立直达索引。
  - 在 `.gitignore` 为本批 `SourceAssets/{KnightPlateSet20261201,ArcaneTemplarSet20261202,HeavyArmorFoley20261201,KnightHeavyArmorDesign20261201,ArcanePlateRobeDesign20261202}` 添加精确文本配方白名单与二进制隔离规则。

## 2. 清理归档与内容依赖（不入公开 Git）

- **已归档退役/冗余文件**：**1,268 个文件（`1,528.51 MB`）** 已同盘迁移至 `trash/`，逐文件 SHA-256 读回校验零误差（`sha256_mismatches=0`）；完整逐文件恢复清单保存在隔离目录外 `F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/cleanup-manifest.json`，仓库摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `F:/FPSGAMEData/trash/HeavyArmorCloseout20261203/`：`ArtReviews/{ArcaneTemplarSet20261202,KnightPlateSet20261201,HelmetVisor20261203}` 全部渲染审查图与对比图（1,126 文件，`1,451.24 MB`）。
  - `D:/FPS3D/FPSGAME/trash/HeavyArmorCloseout20261203/`：`SourceAssets/*/Review`、一次性审查/预演脚本 12 份、退役 V1/V2 概念图 6 份、一次性日志 68 份与 `v22_chaos_sim_jason.json`（142 文件，`77.27 MB`）。
- **本地二进制资产依赖（不入公开仓库）**：
  - 骑士重板甲正式 `.uasset`（含 v25.0 全 26 骨架护手、3 LOD 网格与 PBR 材质贴图）：`F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/KnightPlateSet20261201/`。
  - 苍穹秘典重铠正式 `.uasset`（含 v25.0 全 26 骨架护手、Chaos Cloth 方案 A 法袍、3 LOD 网格与 PBR 材质贴图）：`F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/`。
  - 封闭头盔程序化遮罩主材质与 3 款材质实例 `.uasset`（4 份）：`F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/HelmetVisor20261203/`（`/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/`）。
  - 重甲金属拟音 17 条 48kHz `USoundWave` + `ATT_ArmorFoley_3D` + `CON_ArmorFoley` `.uasset`：`F:/FPSGAMEData/Content/Audio/HeavyArmorFoley20261201/`。
  - 10 枚标准目录图标 PNG：`Content/ColdSteelData/Icons/{KnightPlateSet20261201,ArcaneTemplarSet20261202}/*.png`，以及 `SourceAssets/` 下可编辑 `.blend` / `.json.gz` / PBR 原图 / 音频母带与 `Before/` 回滚快照。
- **与并行未推送会话的隔离**：
  - 本次发布基于 `origin/main` 独立临时工作树精确重放本会话文件与代码块，未夹带本地工作区中其他并行未推送会话的代码或数据改动（如 `AKMRedRidge`、`PistolShield`、`StableHorseGear`、`TavernDrinksMultiUse`、`VillageWarehouseUpgrades`、`TransitLoadingSubsystem`、`NunWorldIntro` 等均保留在本地工作区，互不干扰）。

## 3. 构建与测试状态

- **本地工作区编译验证**：`FPSGAMEEditor Win64 Development` 编链零错（`UnrealEditor-FPSGAME.dll`，`2026-12-03 20:48:56`，`64,702,976 B`，`BUILD_EXIT=0`，`STALE_COUNT=0`，日志 `Saved/BuildEditor/heavy-armor-mp-safety-fix-20261203.log`）。
- **无头资产与实拍验证**：UE 5.8 D3D12 双套护手 v25.0（`0 error(s)`）、头盔遮罩与高倍镜过渡实拍、10 枚标准图标导出验证均已通过。
- **运行验收**：`runtime_tested=false`（遵循后台开发规则未启动交互式 UE 编辑器/PIE；待用户在单机与双人联机 PIE 实机复验 1P 空手护手衔接、高倍镜遮罩过渡、联机客机/共享箱图标同步及重甲拟音表现）。
