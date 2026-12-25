# SVD 德拉贡诺夫（`ue_svd`）4K PBR 模型升级 × 3 专属配套件 4-LOD 升级 × 收尾联机/专服加固发布记录（2026-12-25）

本批为 2026-12-25 **SVD 德拉贡诺夫（`ue_svd`）全流程写实军工 4K PBR 建模烘焙、V1→V4 造型与 Manny V9 1P 抓握精修、3 套专属配套件 4-LOD 同步升级、6 项 P0 联机/专服/渲染/LOD/图标收尾加固、同盘可逆归档与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 基于 `origin/main`（`7a099a2c2`）使用独立隔离索引精确发布，不夹带并行会话未提交内容，不提交任何 UE `.uasset`、Blender/FBX 模型、贴图或审片媒体。

## 1. 本批核心交付

1. **主骨骼体原位 4K PBR 精修（`/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock`）**：
   - `1 → 4` 级 Non-Nanite `SkeletalMesh LOD`（绑定官方 `/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD` `[1.0, 0.195, 0.087, 0.038]`，LOD0 `HighPrecisionTangentBasis + FullPrecisionUVs`，顶点数 `96,326 / 28,520 / 15,011 / 7,222`，LOD0 面数 `113,590` tris 含原样保留的 Manny V9 `37,802` + `PSO1Refined_20261223` Ocular R3 `13,280` + 新制 SVD 本体 `62,508`）；
   - 严保 17 项 C++ 契约材质槽、共享 `SK_M4_HK416_Skeleton`、全部 60 条 `SVD_MW19_20261223` 动作与 6 款改装后托/20 项附件 `0.00 mm` 零漂移；完成水平顶线齐平（`65.4 / 65.4 / 65.2 mm`）、共轴 `Z=75.80 mm` 机械瞄具与 4K `П 1..12` 表尺、360° 闭环一体化握把后托（`72/72` 顶 `0.000 mm / 0.0198°` 共享拆分法线）及 Manny V9 1P 零穿模抓握包络。
2. **3 套专属配套件 Non-Nanite 4-LOD 同步升级（`[1.0, 0.30, 0.12, 0.04]`，`0` 简单/`0` 凸包碰撞）**：
   - `SM_SVD_ext_mag`：`18,573 → 2,728 / 1,146 / 492 / 190` tris（`-85.3%`），共享 `M_SVD_Upgraded_Magazines`（`+0 MB` VRAM）；
   - `SM_DropMag_svd`：`13,717 → 2,544 / 1,069 / 458 / 179` tris（`-81.5%`），与主骨骼体原厂匣槽名 1:1 匹配，`+0 MB` VRAM；
   - `SM_SVD_optic_bridge`：`6,472 → 5,440 / 2,285 / 980 / 380` tris（`-15.9%`），`Z_top = +8.600 cm` 严锁。
3. **隔离 4K PBR 材质包与打包图标同步**：
   - `/Game/Weapons/SVDUpgrade_20261225/{Textures,Materials}`（`16` 份 `.uasset` `138.03 MB`：12×4K `TC_BC7`/`TC_NORMALMAP` `never_stream=False` + 4 套原生 `WeaponWetness` SM6 自湿材质 `ps=211 / vs=314`），已登记 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook` 与 `WeaponSurfaceStandard.h`；
   - 同步刷新 `Content/ColdSteelData/Icons/ue_svd.png`（`800×320`）与 `/Game/ColdSteelData/Icons/ue_svd`（`ue_svd.uasset`，`TC_EDITOR_ICON / TEXTUREGROUP_UI / sRGB=True / NoMipmaps`）。
4. **收尾 6 项 P0 联机/专服/渲染/预载加固**：
   - `FPSPlayerBodyEquipment.cpp`：补齐 SVD 原厂 PSO-1 4 槽 `Scope` 隐槽捕获（根治专服 `-NullRHI` 与 3P 首帧装现代瞄具时的双镜重影）；
   - `SVDAttachments.h` & `M4DrumVisual.cpp`：1P 配件组件创建即关 `VisibleInRayTracing / AffectDistanceFieldLighting / AffectDynamicIndirectLighting`；
   - `WeaponSurfaceStandard.h`：登记 `/Game/Weapons/SVDUpgrade_20261225/`；
   - `WeaponOwnershipPreloadSubsystem.cpp`（本地宿主挂载，未随本批孤立外推，见 `Integration/order.json`）：补齐改装 SVD `optic_bridge`/`ext_mag` 预载并对 `WeaponMagazineDrop::AppendPreloadPaths` 增设 `!IsRunningDedicatedServer()` 短路。

## 2. 验证状态

- **独立 D3D12 SM6 冷启回读**：`COLDSTART_AUDIT_OK=True / ERRORS=0`（`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVDUpgrade_20261225/Model_R1/ue5_coldstart_audit.json`）。
- **C++ 编链**：本轮 5 份改动源码与全部 8 份关联 `.obj` 已编译并链接进最新 `UnrealEditor-FPSGAME.dll`（`94,350,336 B` @ `2026-12-25 13:21:56`，`STALE=0/5`）。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、真实多人联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [原位枪械 4K PBR 精修：360° 一体化法线锁、共轴机瞄与 Manny V9 抓握/专服契约](../../../skills/ue5-weapon-workflow/references/svd-4k-pbr-cad-monobloc-and-contact-contracts.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`

## 4. 同盘可逆清退归档（`SVDUpgradeCloseout_20261225`）

- 仅保留最终认可版生产母本（`Model_R1/{SVD_Production_Master,SVD_Companions_Master,SVD_Model_R1_HiLo}.blend`、4 份终版 FBX、40 张 4K 终版贴图、5 份回执）、8 份改前 SHA-256 不可变回滚备份（`F:/FPSGAMEData/ArtProduction/SVDUpgrade_20261225/Backup_BeforeReplace/`）与 10 份精简终版生产脚本（`Tools/Weapons/SVDUpgrade_20261225/`）。
- 其余 44 份历史阶段制品、一次性诊断/概念/QA 脚本、`__pycache__` 与全量审片/检测截图已逐文件验证移动前后 SHA-256 一致后同盘移入 `trash/`（**同盘移入不释放磁盘空间，`space_released_bytes=0`**，`skipped_count=0`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/SVDUpgradeCloseout_20261225/`：`16` 文件（`0.31 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/SVDUpgradeCloseout_20261225/`：`28` 文件（`56.16 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；全量 SHA-256 恢复清单（`trash/` 外）：`F:/FPSGAMEData/ArtProduction/SVDUpgrade_20261225/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Weapons/SVDUpgrade_20261225/`、原位更新的 4 个 SVD 网格与 `Content/ColdSteelData/Icons/ue_svd.{png,uasset}`）及 F 盘可编辑 `.blend` / FBX / 4K 贴图均留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- `Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp` 尚未进入 `origin/main`，其本地 SVD 预载与专服落匣短路改动严格留存本机宿主并完整登记于 [Integration/order.json](Integration/order.json)，防止在 `origin/main` 引入断链符号或夹带并行会话改动。
