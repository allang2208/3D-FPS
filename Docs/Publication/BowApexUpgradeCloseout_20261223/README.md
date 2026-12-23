# 三弓 Apex Bocek R6 动作升级、V11d 快速近战与 1× 原厂动态机械环瞄收尾发布记录（2026-12-23）

本批为 2026-12-22 至 2026-12-23 三弓（边境复合弓 `bow_frontier_compound`、猎手长弓 `bow_dark`、高地长弓 `bow_woodsteel`）Apex Legends Bocek R6 第一人称动作升级、原创 `V11d` 斜下挥砍快速近战、全改造参数联动、出厂 1× 机械环瞄与全景联机/专服收尾加固的正式发布记录，严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆清退归档、SKILL 沉淀与干净隔离工作树增量推送，不包含其他并行会话的未发布改动，也不向公开 Git 仓库提交任何 UE 二进制 `.uasset`、Blender/FBX 模型、音频或审片媒体。

## 1. 本批核心交付

1. **边境复合弓 Apex Bocek R6 实机接入与首轮手感调优（`/Game/Weapons/FrontierBow_Apex_20261222/`）**：
   - 基于只读本地 GMA `2813902415` `c_apex_compound_bow.mdl` 完成 R6 直接骨骼重定向与 93 骨 4-LOD Non-Nanite `M4` Manny 共享视模 `SK_FrontierBow_Apex_Manny` 构建（同时登记至 `modular_outfits.json` 的 `jason` / `kaitlin` `rig_profile: "M4"`，零偏移复用全套衣袖与手套）。
   - 剔除无箭袋对应的检视箭袋段定稿 `11.00 s` 检视；`EquipFirst` 剔除拉栓侧拉段及拉栓音保留拍弓 $C^2$ 衔接搭箭定稿 `1.53 s`；全轨视模后移 `-8.5 cm` + `pelvis..spine_05` 跟踪双肩中点与 $C^2$ `KeepSupportShoulderBelowView()` 根治 `SK_M4_FittedSleevesV1` 厚长袖黑块切镜与阶跃闪动；全包 27 条 60 Hz 动画 + 8 条 48 kHz `FORCE_INLINE` 音效。
2. **原创弓快速近战斜下挥砍 `V11d` 与 1:1 原速单时钟**：
   - 新增 `author_quick_melee_slash.py`：锁肩（`≤8.14 cm`）+ 贴身收肘支点（`83.4°`）→ 纯 1-DOF 肘轴爆甩（`150.2°`、`0.000°` 离轴、弓梢 `3,866 cm/s` 划出左下屏幕）→ 9 帧 `100%` 离屏预对齐 → 零晃动回正至 `LoadedIdle[0]`（`0.6167 s`、首尾偏差 `0.000 cm`）。
   - `FPSQuickCombatComponent` 接入 `bBowAuthoredTiming` 1:1 时钟与 `45 ms` 接触卡肉并去重双镜头；`S_FrontierApex_Melee` 裁齐静音对齐过准星破风峰。
3. **拉弓进度 PCHIP 校准与全改造项联动**：
   - 裁去 GMod 拉弓动画末尾 `20%` 静止拖尾并单调 PCHIP 重定标骨骼与 30 Hz 相机轨（`t=1.00` 接缝 `≤0.0031 cm`），同步更新 `bows.json` `draw_curve`（`bow_presentation_revision: 39`，对 `ColdSteelBowAuthority` 保持 `+0.049` 安全余量）。
   - `BowFlexMeshComponent` / `BowPartComponent` / `FPSPlayerBodyBow` 接入 `DrawAnchorCM` 驱动全部复合弓体偏心轮吃满 `39.5 cm` 完整行程；`BowActions.cpp` 解除拉弓音频 `1.0×` 锁死按改造速度限幅 `[0.82×, 1.45×]` 联动并在连射 `BeginDrawEntry()` 接入 `Mods.Nock`。
4. **跨弓复用至猎手长弓 / 高地长弓与出厂 1× 动态机械环瞄（`/Game/Weapons/BowApexRetarget_20261223/`、`/Game/Weapons/BowFactorySights_20261223/`）**：
   - 将全套 27 条动作跨弓重定向至猎手长弓与高地长弓（三弓合计 `81/81` 条 60 Hz 动画）；针对 `M4_BareArmsV7` 闭拳骨架改为沿用零误差原生 `grasp_native.json` + $C^2$ 1-DOF 肘外展 + `lowerarm_twist_02=0.48 / twist_01=0.94`（去 `172°` 钳位）+ 猎手长弓 `-7 cm` 低握避让木箭台，全三弓 `AdsHold` 腕角降至 `11.3°–13.9°`、`Draw` 腕角降至 `29.6°–33.5°`、`hand_stretch` 从 `4.33×` 降至 `1.80–1.94×`。
   - 制作三把弓出厂默认 1× 开放机械环瞄（`SM_Frontier_ApexIronSight`、`SM_DarkBow_HunterIronSight`、`SM_WoodSteel_HighlandIronSight`，均 Non-Nanite 3 级 LOD `[1.0, 0.25, 0.08]`、零碰撞、2K PBR + `BVHTree` 多弓架共形适配），`BowPresentation.cpp` 采用常量相机空间平移 `TargetAnchor - AdsHoldSightBaseCM()` 完整保留 9 条 ADS 原生动态与 0 散布中心落点（D3D12 `0.00 px` 中心精度），并补齐 `bow-gunsmith.json` / `ColdSteelBows.cpp` / `ColdSteelWeaponIconCatalogCommandlet.cpp` 与 6/6 `TC_EDITOR_ICON` 背包/改造图标。
5. **收尾全景联机、专服与材质 P0 加固**：
   - 修复 `M_Frontier_IronSight_Body` 的 UE 5.8 Python `VertexColor("RGB")` 静默断线为 `""` 并在 4 份边境铁瞄材质开启 `used_with_static_lighting=True`（同步 `Tools/FrontierBow_Apex_Game_20261222/import_iron_sight_ue.py`）。
   - `FPSBodyBowMotion.h` / `FPSPlayerBodyBow.cpp`：补齐 Apex `LetDown` 3P 原生 `Bow.Sparrow.Draw` 反向相位映射与 `* LetDownPhase` 远端外推倍率；`CaptureBow()` 裁剪 9 条纯 1P `Ads*` 剪辑；3P 精细副件设 `LDMaxDrawDistance=5000 cm` 并随 `FirstPersonShadowOptEnabled()` 跳过本地隐藏阴影通道。
   - `ColdSteelQuickCombatAuthority.cpp` / `BowWeaponComponent.cpp`：客机快近被拒时立即 `Bow->CancelAction(true)` 止停动作与本地音效；`BowEquipment.cpp` / `BowActions.cpp` / `BowRelease.cpp` 补齐 `IsRunningDedicatedServer()` 守卫且专服跳过 9 条 1P `Ads*` 动画与音频加载。

## 2. 验证状态与测试边界

- **已验证（本机离线编译与无头校验）**：
  - `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`、`STALE_COUNT=0`（`Binaries/Win64/UnrealEditor-FPSGAME.dll` 时间戳 `2026-12-23 18:58:36`，日志 `Saved/BuildEditor/bow-closeout-audit-20261223.log`）。
  - UE 5.8 `-NullRHI` 独立进程冷启回读：`COLD_VERIFY_EXIT=0`（`0 error`，`81/81` 动画、`8/8` `FORCE_INLINE` 音效、`4/4` Non-Nanite 3–4 LOD 网格且屏占比非零、`6/6` 2K PBR 贴图、`6/6` `TC_EDITOR_ICON` 图标、`4/4` 铁瞄材质 `used_with_static_lighting=True` + `M_Frontier_IronSight_Body` BaseColor 连接 `MaterialExpressionVertexColor`）。
- **未验证范围**：`runtime_tested=false`（本次收尾未启动交互式 UE Editor、PIE、实机多人会话或打包游戏 EXE；实机联机体验交由用户验收）。

## 3. SKILL 知识沉淀

- 新增 [三弓 Apex Bocek R6 重定向、93 骨 Manny 抓握精修、1× 动态原厂环瞄与联机专服契约](../../../skills/ue5-weapon-workflow/references/bow-apex-bocek-retarget-and-factory-sights.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`、`skills/ue5-gmod-workflow/SKILL.md`、`skills/ue5-fps-arms-animation/SKILL.md`（均保留正文第一条规则并登记新契约入口）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补充 1P `Ads*` 专服/复制裁剪、3P `LetDown` 反向相位、快近被拒止停与 3P 弓副件隐藏阴影优化门禁）

## 4. 同盘可逆清退归档（`BowApexUpgradeCloseout_20261223`）

- 仅移入本轮产生的 Stage-1 离线审片脚本与 `R1` 母版、一次性诊断/GIF 脚本、审片 PNG/GIF/MP4/HTML、一次性日志、`.blend1` 与 `__pycache__`；**全部终稿 `.blend`/FBX 母本（`Game_R1/`、`BowApexRetarget_20261223/`、`BowFactorySights_20261223/`）、活跃重建 `.npz` 输入、改前无损恢复备份（`Before/`、`*.before_*.json`）与导入回执均原位保留**。
- **同盘移入 `trash/` 不释放磁盘空间（`space_released_bytes=0`）**（注：早先收尾审计阶段另行永久删除的 `327` 份废弃中间诊断帧已单独释放 `150.95 MiB`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/BowApexUpgradeCloseout_20261223/`：`145` 文件（`120.56 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/BowApexUpgradeCloseout_20261223/`：`27` 文件（`203.71 MiB`）
  - **合计**：`172` 文件（`324.27 MiB`），`skipped_count=0`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/BowApexUpgradeCloseout_20261223/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式包（`/Game/Weapons/FrontierBow_Apex_20261222/`、`/Game/Weapons/BowApexRetarget_20261223/`、`/Game/Weapons/BowFactorySights_20261223/`）及 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/` 终稿可编辑母本仅留存本机 F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于干净隔离工作树（`origin/main` 基线 `fb609de76`）精确提交本轮 100% 纯净自有源码、4 套精简工具链（25 文件）、5 处 SKILL、精确外科补丁后的共享源码/配置（`FPSQuickCombatComponent.{h,cpp}`、`ColdSteelBows.cpp`、`ColdSteelWeaponIconCatalogCommandlet.cpp`、`DefaultGame.ini`、`bows.json`、`bow-gunsmith.json`、`modular_outfits.json`、`Docs/Production/README.md`）与本发布包；对尚未推送至 `origin/main` 的并行会话拆档或符号依赖，按 `WORKFLOW.md §7 / §8` 不覆盖 `origin/main`，清单登记于 [Integration/order.json](Integration/order.json)。
