# 赤岭铁矿场（`L_ForestIronMine` R1–R10 / Nanite / 洞口纯黑雾幕与零反光凹凸黑岩）、跨营地工人头发/工装修复与联机性能收尾归档（`IronMineCloseout20261206`）

本批公开 2026-12-05–12-06 完成的「赤岭铁矿场 (`L_ForestIronMine`)」全栈开发（R1–R10：破败/修复双态地标与 238.4 m 矿道、M 键大地图黄色路网/场坪重烘、3 位矿工与货运马车 24 小时作息、铁矿专属采集分流、4 轨道据点升级、30/37 资产 Nanite 化与废弃高炉清理、洞口抗夜间曝光纯黑集中黑雾 + 40×40 立体凹凸零反光黑岩后壁、联机距离剔除与专用服零视觉加固）、离线制作工具链、沉淀 SKILL 规范及退役清理摘要。

> **构建与验证状态**：`FPSGAMEEditor Win64 Development` 终编通过（`BUILD_EXIT=0`、`STALE=0/3`，`UnrealEditor-FPSGAME.dll` `2026-12-06 18:13:50`，`70,166,016 B`，日志 `Saved/BuildEditor/ironmine-closeout-final-20261206.log`）；赤岭铁矿场 `30/37` 符合条件纯不透明无 WPO 静态网格启用 Nanite（`100%` 覆盖：`22` 项本批转换 + `8` 项 R2 既有，`331,094` LOD0 三角面，`SM_IM_AditTunnelRecess` 重塑为 `2,997` 三角面 Nanite；`7/37` WPO 地裙/动态货箱/HISM 可采矿石按规范保留非 Nanite）；清除 5 项废弃 `BlastFurnace_Ruined` 资产释放 `14.35 MiB`；`L_ForestPathVillage.umap` 重烘 `MapRoadPaint`（`4,809 → 5,875` 像素，恢复 M 键矿场与矿道黄色地面）；D3D12 离屏昼夜 4 机位实测洞口黑雾覆盖率 `96.51%`（白天）/ `99.62%`（夜晚自动曝光，`white>180 = 0.0%`），洞内持杖照壁纯黑立体凹凸 `blue_excess = 0.012`、`Specular = 0.0`、`Roughness = 1.0`；无头 `-game /Game/GameMaps/DayNight_Lighting -ExecCmds="Quit"` 零崩溃通过（`GAME_BOOT_EXIT=0`）；遵循后台开发规则未启动交互式 UE/PIE（`runtime_tested=false`，待用户进游戏与联机 PIE 复验）。

---

## 1. 公开交付范围（仅源码、文本配置、Python/HLSL 制作工具与 SKILL/发布文档，零二进制资产）

1. **赤岭铁矿场独立 C++ 运行时模块（12 个源文件）**
   - `Source/FPSGAME/Tasks/IronMineQuestTypes.h`
   - `Source/FPSGAME/WorldGeneration/{IronMineSupplyRoute.h,IronMineQuestSubsystem.h,IronMineQuestSubsystem.cpp,IronMineOperationsSubsystem.h,IronMineOperationsSubsystem.cpp,IronMineWorkerActor.h,IronMineWorkerActor.cpp,IronMineOreWagon.h,IronMineOreWagon.cpp,IronMineAditMistVFX.h,IronMineAditMistVFX.cpp}`
   - **联机与专用服加固**：
     - 权威边界：清剿 7 怪守军、双开门生成（`OverrideLevel = nullptr` 落 `PersistentLevel` 防流送子关卡 NetGUID 错配）、工人/马车生产与轨道升级均严格仅在权威端执行（`NM_Client` 门控）。
     - 带宽与剔除：`AIronMineWorker` 与 `AIronMineOreWagon` 取消全图常驻 `bAlwaysRelevant`，统一改为 **`bAlwaysRelevant = false` + `SetNetCullDistanceSquared(18000²)`**（`180 m` 网络剔除半径，严格大于 `145/155 m` 客户端视觉驻留预热/卸载半径），`EndPlay()` 完整取消异步加载句柄、解绑 `TickPrerequisiteActor` 并释放视觉网格；停泊/静坐期降频复制（`0.5–1 Hz`）并设位移/命中点死区滤波；`NM_DedicatedServer` 零视觉/音频/Groom/黑雾加载。
     - **洞口集中纯黑雾幕与性能预算（`AIronMineAditMistVFX`）**：
       - 改绑抗夜间自动曝光/抗雾纯黑着色器 `/Game/ForestPathStudy/VillageRegion/IronMine/Materials/M_IM_AditBlackMist`（`MaterialExpressionEyeAdaptationInverse` + `use_translucency_vertex_fog = False` + `apply_cloud_fogging = False`，`+0.00 MB` 新增贴图显存）。
       - 实例数由 **`78 → 48`（`-38.5%`）**（`26` 枚 `6×4` 洞口核心网格 + `14` 枚门框内沿涡流 + `8` 枚轨间低溢），单面片最大尺寸 `273 → 192 cm`，综合 GPU 半透明像素过绘约 **`-70%`** 而洞口正面覆盖率升至 `96.51%`（白天）/ `99.62%`（夜晚）。
       - 关闭 `bAffectDynamicIndirectLighting`、`CastShadow`、`bAffectDistanceFieldLighting`、`bVisibleInRayTracing`；新增 **4 档距离/视锥自适应 Tick LOD**（`<22 m` `24 Hz`、`22–50 m` `15 Hz`、视锥外 `4 Hz`、`>50 m` 硬关 `SetVisibility(false)` 零 DrawCall 并降至 `2 Hz`，复显首帧即刻补算朝向）。
2. **Cook 配置与制作目录索引**
   - `Config/DefaultGame.ini`：追加 `+DirectoriesToAlwaysCook=(Path="/Game/ForestPathStudy/VillageRegion/IronMine")`。
   - `Docs/Production/README.md`：登记赤岭铁矿场条目（R1–R10、`IronMineClosure20261206`、`IronMineR10_AditBlackMistRock_20261206` 与本收尾归档条目）。
3. **可复用离线制作与修复工具链（19 个文本脚本 / HLSL，零一次性 QA 截图脚本）**
   - `Tools/OutpostUpgrades/build_ironmine_outpost_art.py`
   - `Tools/WorldGeneration/ForestVillage/{acquire_quixel_iron_mine_r1.py,run_meshy_iron_mine_r1.py,postprocess_meshy_iron_mine_r1.py,build_iron_mine_precision_kits.py,install_iron_mine_materials_r1.py,prepare_iron_mine_terrain_r2.py,build_iron_mine_pit_and_ground_r2.py,pack_iron_mine_ground_atlas_r2.py,iron_mine_ground_displaced.ush,install_iron_mine_r2.py,prepare_iron_mine_usage_r4.py,iron_mine_camp_dressing_r4.py,build_iron_mine_adit_recess_r8.py,author_iron_mine_pickaxe_r8.py,repair_all_workwear_clothing_20261206.py,bake_all_camps_clothing_fixes_20261206.py,apply_iron_mine_closure_20261206.py,fix_iron_mine_adit_mist_and_rock_r10.py}`
   - 其中 `build_iron_mine_adit_recess_r8.py` + `fix_iron_mine_adit_mist_and_rock_r10.py` 将矿洞后壁重塑为 `40×40` 立体碎岩（`X ∈ [0.45..0.73] m` 零地形穿插、Nanite `2,997` 三角面）并配 `M_IM_Adit_AbyssBlack`（Opaque `MSM_DEFAULT_LIT`、`Specular=0.0`、`Metallic=0.0`、`Roughness=1.0`、BC5 `UnpackNormalMap` + UDN 双尺度三向法线、`used_with_nanite=True`）。
4. **沉淀 SKILL 规范（4 个工程领域技能）**
   - `skills/ue5-fluid-vfx-workflow/{SKILL.md,references/portal-black-mist-exposure-and-budget.md}`：洞口纯黑雾幕抗夜间曝光泛白（`EyeAdaptationInverse` + 关雾）、分层网格集中低过绘与 4 档 Tick LOD 规范。
   - `skills/ue5-landscape-authoring/{SKILL.md,references/outpost-adit-rock-nanite-and-worldmap-bake.md}`：洞口纯黑立体凹凸零反光岩壁（`Specular=0` + BC5 `UnpackNormalMap` UDN 三向法线）、M 键 `MapRoadPaint` 重烘与 UE 5.8 无头脚本陷阱规范。
   - `skills/ue5-multiplayer-netcode/references/outpost-streaming-wagon-and-door-sync.md`：追加赤岭铁矿场 `180 m` 网络剔除、`NM_DedicatedServer` 零黑雾与专属矿种权威分流规范。
   - `skills/ue5-character-face-groom-workflow/SKILL.md`：补记运动中 NPC HairStrands 防漂移红线（`SkinCacheUsage` 先于 `SetSkeletalMeshAsset`、`bOverrideSettings=False`）。

---

## 2. 冗余与退役清理摘要（详见同目录 [`cleanup-summary.json`](cleanup-summary.json)）

- **F 盘归档**（`F:/FPSGAMEData/trash/IronMineCloseout20261206/`）：共 **`435` 文件 / `509.31 MiB`**，逐文件 SHA-256 读回校验一致，包含 10 个已完成的一性 QA 实拍评审目录（`IronMineR1/R2/R7/R8/R9/R10`、`IronMineMovingHairFix`、`AllCampsWorkerHair`、`AllCampsClothingQA`、`IronMineClosure`）、6 份迭代过程日志与 7 份废弃 `BlastFurnace_Ruined` Meshy 废案源。
- **D 盘归档**（`D:/FPS3D/FPSGAME/trash/IronMineCloseout20261206/`）：共 **`18` 文件 / `586.76 KiB`**，逐文件 SHA-256 校验一致，包含已由 R2 替代的 R1 安装/地形脚本、一次性 GPU 刷盘/审计/QA 截图脚本（12 个 `.py`）及 6 个 `.pyc` 缓存。
- **完整外部恢复清单**：保存于垃圾目录之外 `F:/FPSGAMEData/ArtProduction/IronMine/Closeout20261206/trash_archive_manifest.json`；所有改前 `Before/` 回滚包、JSON 发布回执与 R10 像素统计 JSON 均保留于 `F:/FPSGAMEData/ArtProduction/IronMine/`。

---

## 3. 本机内容依赖与并行未推送会话隔离说明

- **本机二进制内容依赖（按 `Docs/AssetSetup.md` 不入公开 Git 源码仓）**：
  - 正式 UE 资产位于 `F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/IronMine/`（`137` `.uasset` + `L_ForestIronMine.umap`）及已重烘道路的 `L_ForestPathVillage.umap`；
  - 活跃可编辑制作源保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/{IronMine-R1,IronMine-R2}/` 与 `F:/FPSGAMEData/ArtProduction/SourceAssets/UI/IronMineOutpost20261205/`；
  - 回滚 `Before/` 包与 JSON 回执保留于 `F:/FPSGAMEData/ArtProduction/IronMine/{R1-20261205,R2-20261205,Closure20261206,R10_AditBlackMistRock_20261206,Closeout20261206}/`；NAS 待备份。
- **与并行未推送会话隔离**：本次发布通过基于 `origin/main` 的隔离暂存索引精确重放本会话独立交付文件与纯赤岭铁矿场增量，严格保留本地工作区中与其他并行未推送会话交织的共享文件（`TemperateHillsWorld.{h,cpp}`、`VillageOutpostUpgrades.h`、`VillageOutpostPersistence.cpp`、`WagonTransferMotion.h`、`FPSWorkerHeadAppearance.{h,cpp}`、`ForestVillageRegion.{h,cpp}`、`ForestOutpostEntry.cpp`、`ForestOreHarvest.cpp`、`ProductionHarvestSubsystem.{h,cpp}`、`ProductionHarvestAssets.cpp`、`ColdSteelWorldMapData.{h,cpp}`、`SColdSteelWorldMap.{h,cpp}`、`ColdSteelVillageTree.cpp`、`ColdSteelWarehouseModel.cpp`、`ChapelDialogueComponent.{h,cpp}`、`ColdSteelNpcDialogue*`、`ColdSteelPlayerProfile*` 与 `SOutpostUpgradePanel.cpp` 等均完整留在本地工作区，不夹带未验收并行改动）。
- **已暂停项**：用户明确要求暂停的 Colab 铁矿工人 Role 1/Role 2 专属动作抽取维持暂停，未生成或合入任何未审批动画资产。
