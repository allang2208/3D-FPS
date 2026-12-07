# HeavyTacticalCloseout20261207 收尾发布说明（2026-12-07）

## 1. 发布范围（仅源码、玩法 JSON、可复现 Python/HLSL 制作与导入脚本、技能与发布文档，零二进制资产）

- **全新独立五级「暗影重装战术套装（`heavy_tactical` / `TS01-H`）」五件套全链路（V1–V6.5）**：
  - **1P 三角洲透明防爆玻璃面罩**：`Tools/HelmetVisor/helmet_visor_blast_glass.hlsl`（纯数学 0 贴图 UI 材质，中央约 84% 视野通透，支持 `UFPSHelmetVisorWidget` 高倍镜 ADS 实时目镜挖空，仅本机 1P 渲染，专用服/远端跳过）。
  - **可复现全量建模、贴图、骨骼烘焙、图标与 UE 5.8 无头导入脚本（`Tools/HeavyTacticalSet20261207/`，10 份核心脚本，零二进制）**：
    - 头盔：`helmet_h1_textures.py`、`helmet_h1_author.py`、`helmet_h1_skeletal_bake.py`（常驻放下透明聚碳酸酯防爆面罩可见五官 + 方案 A 12 通道 `MFC_*` 自适应下巴带 0 穿模）。
    - 重甲防弹衣与 24 把枪械 1P 衣袖：`shadow_graphite_body_textures.py`、`heavy_vest_author.py`（Meshy 100k 四边 4K PBR 减面至 41,715 面、全正向 UE5 左手系法线、闭缝护颈、校准暗影石墨反照率消白斑、左臂 OLED 屏）。
    - V6.2 瘦身作战靴 & V6.3 精干塞靴裤：`boots_h1_author.py`、`trousers_h1_author.py`（Lowa Zephyr/Monowrap 瘦身轮廓削平 2.1–3.9 cm 跟腱后凸且零 Z-fighting；全部 9 款靴类统一收束入靴、小腿微收 5.5% + 单道 `+0.16 cm` 微坠折、嵌入式 Crye AirFlex 硬壳护膝；`separate_sewn_sheets` 0 丢面 + 显式保顶点 LOD1/LOD2 + `BBOX_GATE <= 0.60 cm`）。
    - 图标、UE 导入与配置发布：`render_shadow_icons.py`、`import_heavy_tactical_ue.py`（36 张贴图 `NeverStream=False + TMGS_SHARPEN2`、5 个掉落物紧缩 3 级 LOD + 1-Box 简单碰撞）、`publish_heavy_tactical_data.py`。
  - **战斗数值与套装接入（V6.4，保留 `tailoring-recipes.json` 与原土黄 `modern_tactical` 不变）**：
    - 物防 `+0/+5/+10`：`115 / 177 / 275`（五件套 `+15%` 后 `132 / 203 / 316`），魔防：`11 / 30 / 51`（低于苍穹秘典 `18 / 50 / 89`）；移速 `-12%`、施法速度 `-14%`、蓝耗 `+10%`（乘算 `+10.2%`）；五件套加成 `def +15% / critRes +16% / firearmRecoilPercent -10% / firearmStabilityPercent +12% / debuffDuration -15%`。
    - C++ 源码：`ColdSteelFormulaBonuses.cpp`、`CombatItemFormula.cpp`、`ColdSteelItemTooltipSummary.cpp`、`ColdSteelCharacterSheetRefresh.cpp`、`ColdSteelWeaponIcons.cpp`。
- **全 4 条 3P 腰带防穿模重适配与分衣路由（`BeltOutfitFit20261206`）**：
  - `FPSModularOutfitComponent.cpp` 新增 `shirt_fit_meshes` / `pants_fit_meshes` 优先级路由与变体级 `quiver_motion` 覆写；可复现脚本位于 `Tools/BeltOutfitFit20261206/{refit_all_belts.py,import_fitted_belts_ue.py,publish_belt_fits.py}`。
- **现代战术套土黄头盔 V2 自适应下巴带与色彩校准（`ModernTacticalSet20261113`）**：
  - 可复现脚本位于 `Tools/ModernTacticalSet/V2Helmet/`（6 份核心脚本）与 `Tools/ModernTacticalSet/CoyotePolish/`（3 份核心脚本）。
- **全量 62 件穿戴装备占格 & F6 装备大类统一**：
  - 按 `equipSlot` 1:1 统一 `type` 与占格（`helmet 2×2 头部装备`、`armor 3×3 上身装备`、`pants 2×3 下身装备`、`gloves 2×2 手部装备`、`boots 2×3 鞋靴装备`、`belt 3×2 腰带装备`、`backpack 背包装备`），配套 `ColdSteelDevelopmentTools.cpp`、`ColdSteelInventoryRules.cpp`、`ColdSteelProfileLoading.cpp` 旧档占格与类型迁移。
- **收尾全链路联机/专服/渲染性能加固（V6.5）**：
  - 客机入服旧占格扩格/旋格防重叠拒入与全装备大类同步（`ColdSteelProfileItems.cpp`、`ColdSteelPlayerProfileAdmission.cpp`、`ColdSteelProfileRuntime.cpp`、`ColdSteelProfileLoading.cpp`）。
  - 角色面板五件套激活误报修复（`ColdSteelCharacterSheetRefresh.cpp`）。
  - 1P 隐藏 3P 模块化服装/头装/头模/箭袋箭矢同步 `bVisibleInRayTracing` 与 `ForcedLOD=LOD2` + 禁 `DF/GI/Decal`（1P 消除 ~727k 面动态 HWRT BLAS 重建并降阴影面数约 5×：`FPSModularOutfitComponent.cpp`、`FPSPlayerHeadEquipment.cpp`、`FPSPlayerBodyAppearance.cpp`、`FPSPlayerBodyComponent.cpp`、`FPSQuiverMotion.cpp`）。
  - 地面掉落物 `AColdSteelPickup` 禁用 `RT/DF/GI/Decal` + `8000 cm` 剔除，专用服跳过 `BuildLootGlow` 与 `FaceLootBeam`（`ColdSteelPickup.cpp`、`ColdSteelPickupGlow.cpp`）。
- **技能沉淀（SKILL）**：
  - `skills/ue5-clothing-workflow/references/tactical-heavy-armor-boots-visor-and-belts.md` 与 `skills/ue5-clothing-workflow/SKILL.md`
  - `skills/ue5-multiplayer-netcode/SKILL.md`（规则 35：装备占格/大类统一与旧档客机入服防重叠拒入）
  - `skills/ue5-performance-packaging/references/fpsgame-performance-development.md`（第 16 条：3P 服装/头装 1P 隐藏阴影 LOD2 与 HWRT 同步、贴图流式化与掉落物专服隔离）

## 2. 清理归档、Nanite/LOD 决策与本地二进制内容依赖（不入公开 Git）

- **已归档冗余/一次性/检测截图/自动备份文件**：本批共 **194 个文件（`6,102.58 MB` / `5.96 GiB`）** 同盘原子迁入 `trash/HeavyTacticalCloseout20261207/`，逐文件 SHA-256 零误差（`sha256_mismatches=0`）；完整恢复清单位于隔离目录外 `F:/FPSGAMEData/ArtProduction/HeavyTacticalSet20261207/closeout_cleanup_manifest_20261207.json`，摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)（另加 V6.5 审计阶段已归档至 `trash/HeavyTacticalCloseoutAudit20261207_{OrphanIcons,Work}/` 的 5 个无引用旧图标 `.uasset` 及临时审计脚本）：
  - `D:/FPS3D/FPSGAME/trash/HeavyTacticalCloseout20261207/`：34 文件（`239.13 MB`），含 6 份 `.blend1` 自动备份（`233.44 MB`）、4 份本地 Cycles 审图（`2.01 MB`）、4 份重复概念图（`2.75 MB`）、8 份一次性 QA/拼接/归档脚本（`0.07 MB`）、3 份 `__pycache__/*.pyc`（`0.09 MB`）及 9 份中间编链日志（`0.76 MB`）。
  - `F:/FPSGAMEData/trash/HeavyTacticalCloseout20261207/`：160 文件（`5,863.45 MB`），含 16 份 QA 验收拼图（`30.48 MB`）及 144 份 `BeltOutfitFit20261206/Geometry/` 中间 LOD JSON 导出（`5,832.97 MB`，可由 `refit_all_belts.py` 复现）。
- **本地二进制资产依赖（不入公开仓库）**：
  - `/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207/`（68 个 3-LOD 穿戴骨骼网 + 5 个紧缩 3-LOD + 1-Box 简单碰撞 Non-Nanite 掉落物 + 流式化 2K/4K 贴图 `NeverStream=False` 常驻显存 `0.0 MB`）
  - `/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/{M_HelmetVisor_BlastGlass,MI_HelmetVisor_HeavyTactical}`
  - `/Game/Characters/ModularOutfit20260924/BeltOutfitFit20261206/`（48 个 3-LOD 腰带骨骼网）
  - `/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/HelmetV2_20261206/`
  - `Content/ColdSteelData/Icons/HeavyTacticalSet20261207/*.png`（5 枚 320×320 图标）
  - `SourceAssets/HeavyTacticalSet20261207/` 与 `F:/FPSGAMEData/ArtProduction/SourceAssets/HeavyTacticalSet20261207/MeshySource/`（本地可编辑 `.blend` / Meshy 原始 GLB / PBR 原图）

## 3. 构建与校验状态

- **UE 5.8 无头资产复验**：`POST_AUDIT_EXIT=0`（`SM=23 / SK=218 全部 3 LODs 0 null_mats / TEX=291 / MAT=139 / ORPHAN=0`，5/5 重装掉落物 `simple=1` + 紧缩 LOD2，重装贴图常驻显存 `0.0 MB`）。
- **编链核验（本机完整宿主）**：`FPSGAMEEditor Win64 Development` 编链零错（`BUILD_EXIT=0`、`STALE=0/12`，产物 `Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-07 17:49:23`，`70,921,728 B`）。
- **运行验收**：`runtime_tested=false`（全程未启动交互式 UE Editor / PIE，交由用户实机体验）。
