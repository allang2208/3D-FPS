# 山顶狩猎小屋 R4–R6 与升级卡片、《主厨手记》全链路及碗碟 2×1 食物标准工作流收尾发布归档（`HunterLodgeAndCookingManualCloseout20261209`）

本批公开 2026-12-08 至 2026-12-09 完成的三大主题交付与收尾整理：① **山顶狩猎小屋 R4–R6 法医级零共面精修与修女外围据点升级卡片**（`HunterLodgeOutpostR6_20261208`、`HunterLodgeOutpostUpgrade_20261208`）；② **3D 实体《主厨手记》全链路、2×2 背包道具、厨师修炼任务《炉火初试：爆炒与慢炖》、城镇全局仓库备料、3K 无损超采清晰度与动态真实属性增益、水晶粉饺食谱入书及收尾联机/性能加固**（`CookingManual20261208`、`ChefApprenticeship20261209`）；③ **碗碟菜肴统一 `2×1` 横向占格与 `704×320` 英雄近景俯拍特写背包图标，以及沉淀 7 阶段食物标准工作流技能 `ue5-food-cooking-workflow`**。

> **构建与验证状态**：最新 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-09 20:43:01`，`74,142,208 B`，`TOTAL_STALE_IN_REPO=0`）；《主厨手记》最终 D3D12 流程审计 `CookingManualFlowAudit` 全量 **`82/82 PASS (failures=0)`**（总目 4 菜 10 页、零自造词条别名、城镇全局仓库与城外纯背包切换、厨师任务第一步含旧档迁移全过）；`SM_CookingManual_Closed` 落盘 Non-Nanite `3 LODs`（`10,628 / 5,101 / 2,339` 三角）+ `1 KBoxElem`（`CTF_USE_SIMPLE_AND_COMPLEX`）；狩猎小屋 R6 全 29 网格三角形级法医审计 **`29/29 CLEAN`**（`open=0, diffZF=0, sameZF=0`），Nanite 收口 `7/7 >=5k Opaque ON` + `22 Non-Nanite 2–3 LOD`，16 视角 D3D12 实拍全过；全碗碟 2×1 占格与 `704×320` 图标均已验证；交互式双人 PIE 为 `runtime_tested=false`，待用户进游戏复验。

---

## 1. 公开交付范围

1. **山顶狩猎小屋 R4–R6 精修与修女外围据点升级卡片（`HunterLodgeOutpostR6_20261208` / `HunterLodgeOutpostUpgrade_20261208`）**
   - 制作与法医审计脚本：`Tools/WorldGeneration/HunterLodge/{audit_hunter_lodge_forensics.py,hunter_lodge_weathering.py,build_hunter_lodge_arch_r1.py,build_hunter_lodge_props_r1.py,install_hunter_lodge_r1.py,capture_hunter_lodge_r6_qa.py,compose_hunter_lodge_r6_sheet.py,audit_hunter_lodge_closeout_ue5.py}`、`Tools/OutpostUpgrades/build_hunterlodge_outpost_art.py`；
   - 场景精修要点：新增 21 组 / 871 实例路缘碎石杂草 HISM（`+0.00 MB VRAM`）、路边有机木栅栏、复用认可斧头/木门/烟囱、360° 实心石砌壁炉与贴屋坡烟道、门洞体积互斥零共面、补给棚平顶分拣工作台（根治凹顶木桶皮革穿模）、14 射线多岛 BVH 顶点色做旧及全 29 网格三角形级法医清零；
   - 修女外围据点升级卡片与经济接入：`Source/FPSGAME/WorldGeneration/{VillageOutpostUpgrades.h,VillageOutpostPersistence.cpp,HunterLodgeOutpostSubsystem.{h,cpp},LumberMillOperationsSubsystem.cpp,TemperateHillsWorld.{h,cpp},TemperateHillsTerrain.cpp,TemperateVillagePlans.cpp}`、`Source/FPSGAME/UI/{SOutpostUpgradePanel.{h,cpp},ColdSteelVillageTree.cpp,ColdSteelWorldMapData.cpp,ColdSteelStatusModel.h,ColdSteelWarehouseModel.cpp}`、`Source/FPSGAME/NPC/ChapelDialogueComponent.cpp`、`Source/FPSGAME/Multiplayer/{ColdSteelPlayerState.h,ColdSteelPlayerProfileAdmission.cpp}`：复用 `OutpostUpgradeRanksExt` 位域 `20..23`（零旧档破坏），补齐修女面板 3×2 对称网格、16:45 马车随车结算与次日 70% 抢运及联机 RPC 通知。

2. **《主厨手记》3D 实体阅读器、2×2 背包道具、厨师修炼任务与水晶粉饺入书（`CookingManual20261208` / `ChefApprenticeship20261209`）**
   - 离线制作、建模与 D3D12 质检脚本：`Tools/CookingManual/{author_cooking_manual_assets.py,author_cooking_manual_meshes.py,render_cooking_manual_icon.py,import_cooking_manual_ue.py,capture_cooking_manual_d3d12_qa.py}`；
   - 核心代码：`Source/FPSGAME/Building/{CookingManualArtwork.h,CookingManualView.h,CookingManualComponent.{h,cpp},CookingSystem.{h,cpp}}`、`Source/FPSGAME/UI/{CookingManualLayout.{h,cpp},ColdSteelCookingBookWidget.{h,cpp},ColdSteelCookingBookPreview.{h,cpp},CookingManualFlowAuditCommandlet.{h,cpp},ColdSteelCookingWidget.{h,cpp},ColdSteelCookingController.cpp,ColdSteelInventoryTypes.h,ColdSteelInventoryRules.cpp,ColdSteelItemTooltipData.cpp,ColdSteelInventoryPopup.cpp,ColdSteelProfileItems.cpp,ColdSteelProfileRuntime.cpp,ColdSteelWorldInteraction.cpp,ColdSteelNpcDialogue.{h,cpp},ColdSteelNpcDialogueCatalog.cpp,ColdSteelNpcDialogueActions.cpp,ColdSteelNpcDialogueQuests.cpp,ColdSteelSkillTreeDetail.cpp,DevelopmentPanelTools.cpp,StatusEffectsComponent.cpp}`、`Source/FPSGAME/Tasks/{ChefApprenticeship.{h,cpp},ChefLessonText.h}`、`Source/FPSGAME/Skills/{ColdSteelSkillTree.{h,cpp}}`、`Source/FPSGAME/NPC/{ChapelDialogueComponent.{h,cpp},ChapelDialogueSmithTraining.cpp,VillageTavernChef.{h,cpp}}`、`Source/FPSGAME/Multiplayer/{ColdSteelCookingNetwork.cpp,ColdSteelInventoryRequests.cpp,ColdSteelPlayerProfileSync.cpp}`、`Source/FPSGAME/FPSGAMEPlayerController.h`、`Content/ColdSteelData/{items.json,cooking-recipes.json}`、`Config/DefaultGame.ini`；
   - 关键升级与加固：
     - 纸面/页口材质显式开 `MATUSAGE_SKELETAL_MESH` 根治马赛克、`Binding MaxZ=2.996 cm` 消四角穿模、`bArtWarmed` 单次预热消首帧左页黑块；
     - `PageRT 3072×2304` + `SDPIScaler(1.5f)` + `Target 2220×1650` + 19 张 `TC_EditorIcon/TMGS_SHARPEN3` 无损水彩/羊皮纸（含 1024² 水晶粉饺与 512² 面粉袋）+ 哑光 `Specular=0.02` + 全高放大去底栏；
     - 新手教程同款纯 Slate 金色悬停框（目录卡/首页/末页书签）、城镇范围全局仓库备料（出城退回纯背包，联机与专用服 100% 同源）、零自造词条动态真实 `StatKey` 属性展示；
     - 厨师修炼任务《炉火初试：爆炒与慢炖》完整闭环与旧档第一步防卡死修复、`ColdSteelCookingNetwork` 客机 `IsGuestInitialized()` 前置门禁、桌面书关闭 RT/DF/Decal 与 `SM_CookingManual_Closed` 3 级 LOD + 1 Box 碰撞。

3. **碗碟菜肴 `2×1` 横向标准与 SKILL 规范沉淀及退役归档**
   - `Tools/CookingWorkbench/render_dish_icons_2x1_topdown.py` + `items.json` / `ColdSteelInventoryRules.cpp` / `ColdSteelCookingWidget.cpp`：全部碗碟菜品统一 `2×1` 默认横向占格、无损旧档迁移与 `704×320` 英雄近景俯拍特写背包图标；
   - 新增专职 7 阶段食物标准工作流技能：`skills/ue5-food-cooking-workflow/SKILL.md`、`skills/_shared/ue5-food-cooking-workflow/{SKILL.md,references/{food-data-and-code-hooks,food-art-icon-and-manual-spec}.md}`，并更新 `AGENTS.md`；
   - 补充沉淀至既有技能：`skills/ue5-item-asset-workflow/SKILL.md`（食物分流入口）、`skills/ue5-ui-umg-slate/SKILL.md` 与 `skills/_shared/ue5-ui-umg-slate/references/physical-book-reader.md`（3K 超采/骨骼材质/零自造词条规范）、`skills/ue5-pcg-building/SKILL.md` 与 `skills/ue5-pcg-building/references/outpost-forensic-zero-zfighting-and-weathering.md`（三角形级法医零共面与 14 射线多岛 BVH 做旧规范）；
   - `cleanup-summary.json` 记录本次同盘归档至 `trash/HunterLodgeAndCookingManualCloseout20261209/` 的全量 387 个一次性截图、废稿与中间日志（`1,091.11 MB`，`sha256_mismatches=0`，移除空目录 `16` 个）。

---

## 2. 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 5.8 二进制包（`.uasset` / `.umap`）、手写体字体（SIL OFL 1.1 `LXGWWenKai`）与运行时大图/图标遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 `F:/FPSGAMEData/Content/`（含 `/Game/Building/CookingManual20261208/`、`/Game/ForestPathStudy/VillageRegion/HunterLodge/`、`Content/UI/CookingManual/Fonts/`、`Content/ColdSteelUI/OutpostUpgrades/HunterLodgeCamp.jpg`、`hunterlodge_*.png`、`Content/ColdSteelData/Icons/{cooking_manual,dish_*}.png`）。
- 全量 Blender 主源、FBX、PBR 烘焙源贴图与定版图标原件完整保留于 `F:/FPSGAMEData/ArtProduction/{HunterLodge,SourceAssets/WorldGeneration/HunterLodge,SourceAssets/UI/CookingManual20261208,SourceAssets/UI/HunterLodgeOutpost20261208,CookingManual20261208,SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Icons}/`。
- 10 份核心量化审计/导入回执与逐文件 SHA-256 清理清单保留于本机 `F:/FPSGAMEData/ArtProduction/StorageLayout/HunterLodgeAndCookingManualCloseout20261209/`；退役的一次性 QA 截图、过程稿与编译日志均按同盘隔离于 `D:/FPS3D/FPSGAME/trash/HunterLodgeAndCookingManualCloseout20261209/` 与 `F:/FPSGAMEData/trash/HunterLodgeAndCookingManualCloseout20261209/`；NAS 版本待备份。
