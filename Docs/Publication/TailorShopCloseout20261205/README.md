# 丘陵村庄服装裁缝铺（`08_TailorShop` R1–R3 / Nanite）、女店员「韩素妍 (`AVillageTailorClerk` R1–R4.2)」与双向服装商店收尾归档（`TailorShopCloseout20261205`）

本批公开 2026-12-05 完成的「服装裁缝铺 (`Village_08_TailorShop`)」双态扩建翻新与 25/31 资产 Nanite 化、女店员「韩素妍 (`AVillageTailorClerk`)」高定材质/自然动作衔接/移动裙腿零穿模三层防线、服装店双向买卖与回收系统修复、联机/GPU 性能深度审计加固、可复用离线制作工具链、沉淀 SKILL 规范及退役清理摘要。

> **构建与验证状态**：`FPSGAMEEditor Win64 Development` 终编通过（`BUILD_EXIT=0`，`STALE=0/4`，`UnrealEditor-FPSGAME.dll` `2026-12-05 23:31:20`，`69,073,920 B`）；服装店 25/31 纯不透明无 WPO 网格转 Nanite（`262,717` LOD0 三角面，28 个关联基础材质同步保存 `used_with_nanite=True`，`6/31` 玻璃与 2F 平面实镜严格保留非 Nanite 3-LOD）；`Run-BakeryUE.ps1 -EnableD3D12` 12 视角 `r.Nanite=1` 实拍零灰格/零材质丢失、`>250 = 0.000%`；女店员 10 视角 R4.2 D3D12 实拍全部 `>240 = 0.000%`；遵循后台开发规则未启动交互式 UE/PIE（`runtime_tested=false`，待用户进游戏与联机 PIE 复验）。

---

## 1. 公开交付范围（仅源码、文本配置、Python/PS 制作工具与 SKILL/发布文档，零二进制资产）

1. **服装裁缝铺双态建筑、店内工作台、2F 实时试衣镜与联机/GPU 加固**
   - `Source/FPSGAME/WorldGeneration/{HillsTailorWorkshop.h,HillsTailorWorkshop.cpp,HillsVillageShopSite.h,HillsVillageShopSite.cpp,TavernMirrorReflection.cpp,TemperateHillsWorld.h,TemperateHillsWorld.cpp,TemperateHillsTerrain.cpp,TemperateHillsStreamingPrivate.h,TemperateHillsStreaming.cpp,HillsTavernSite.cpp,TemperateVillagePlans.cpp,ForestVillage.cpp,VillageHouseDoors.cpp,VillageShopTorches.h,VillageShopTorches.cpp,VillageWallRootDressing.cpp,VillageDistantGlow.cpp}`、`Source/FPSGAME/UI/{ColdSteelVillageTree.cpp,ColdSteelWorldMapData.cpp}`、`Config/DefaultGame.ini`：
     - 完整接入 `v14` `bVillageTailorShopRepaired` 联机复制、存读档、村庄重置、流式绑定、双开玻璃门、5 扇交互窗、外墙提灯、墙根基座、远景暖窗、大地图地标与修女建设树卡片。
     - `UTavernMirrorReflectionComponent` 新增 `VillageTailorShop.LiveMirror` 全身试衣镜（`224×448` RGBA16f、`≤3 m` 距离+LOS 门控、12 Hz、离镜 25 s 释放、`NM_DedicatedServer` 零分配）。
     - **联机与性能审计修复**：`OnRep_VillageTailorShop()` 在客机早退前刷新已复制的 `AHillsTailorWorkshop::ApplyVillageState()`，`AHillsTailorWorkshop::OnRep_Owner()` 重调 `BindVillage()`，消除跨通道复制竞态；`HillsVillageShopSite::Apply()` 对静态投影件锁定 VSM `Rigid` 缓存、关闭服装店非实心陈设件冗余 RT/DF、关闭 2 盏漫反射补光灯冗余 GI/反射。
2. **服装店女店员「韩素妍 (`AVillageTailorClerk`)」与自然动作/方案 A 裙摆防穿模**
   - `Source/FPSGAME/NPC/{VillageTailorClerk.h,VillageTailorClerk.cpp,TailorClerkAnimInstance.h,TailorClerkAnimInstance.cpp,ChapelDialogueComponent.cpp,ResidentConversation.cpp}`、`Source/FPSGAME/Characters/FPSMageRobeAuthoring.cpp`、`Source/FPSGAME/UI/{ColdSteelNpcDialogueCatalog.cpp,ColdSteelWorldInteraction.cpp,ResidentHighlightSubsystem.cpp}`：
     - R4/R4.1 零僵硬衔接：2 步/3 步 Two-Bone IK 真踩步转身（覆盖对话与巡店原地转向）、先转至 `≤22°` 再迈步消除蟹行、C2 零冲击 S 曲线加减速（`0.46 s`）、交替中立通过相起步、单次/间隔礼仪触发、上身转向预动与 `420 cm` 环境顾客视线。
     - R4.2 移动裙腿零穿模三层防线：方案 A 碰撞体与 Chaos Cloth、LOD0 锁定（`SetForcedLOD(1)`）、`TG_LastDemotable` `FTailorClerkHemTickFunction` 同帧驱动 `FFPSRobeHemEnvelope` 写入 `M_TC_DarkTights` MID（`NM_DedicatedServer` 零分配）。
     - **联机与 GPU 审计修复**：补齐 `VillageResident.NoRayTracing` 标签彻底根除 245k 顶动态 RT BLAS 泄漏；收紧室内布料启停半径至 `1150 / 1350 cm`（严格低于 `UVillageResidentDetail` `1400 cm` URO 阈值，零冲突接力）；`UpdateClothHysteresis` 改用 `VillagePresentationView::Distance` 兼容多端；客机 `RoamLeg` 偏差 `>240 cm` 直接吸附并重置布料防穿柜滑行。
3. **服装店双向买卖与回收系统审计修复**
   - `Source/FPSGAME/UI/{ColdSteelShopModel.h,ColdSteelShopModel.cpp,ColdSteelShopWidget.h,ColdSteelShopWidget.cpp,ColdSteelShopHUD.cpp}`、`Content/ColdSteelData/items.json`：
     - 完整支持 `tailor.buy`（24 项布料/成衣/腰带）与 `tailor.sell`（全表 63/63 布料/服饰/腰带 50% 灵魂回收，单机/联机统一走服务端权威 `ExecuteNetworkTrade`）；修复成衣单件限购 `SellsSingleItem` 客户端与数量框校验、拆分每店独立 `CannotSellPrompt` 消除酒馆食物串话、补全 4 条腰带防刷钱目录售价（`480/420/300/420`）。
4. **可复用离线制作/装配/Nanite/验收工具链、沉淀 SKILL 与退役清理摘要**
   - `Tools/WorldGeneration/VillageTailorShop/`（20 份现役可复用制作/导入/装配/Nanite/D3D12 实拍脚本，核验零 API Key/Token 硬编码）。
   - 新增/更新 6 处 SKILL 规范：
     - `skills/ue5-pcg-building/references/village-shop-couture-and-display-garments.md`（登记于 `skills/ue5-pcg-building/SKILL.md`）
     - `skills/ue5-clothing-workflow/references/moving-npc-skirt-cloth-and-hem-envelope.md`（登记于 `skills/ue5-clothing-workflow/SKILL.md`）
     - `skills/ue5-motion-workflow/references/shopkeeper-organic-idle-walk-and-ik-pivot.md`（登记于 `skills/ue5-motion-workflow/SKILL.md`）
     - `skills/ue5-multiplayer-netcode/SKILL.md`（新增第 29 条：村庄商铺工作台与巡店 NPC 客机防竞态铁律）
     - `skills/ue5-performance-packaging/SKILL.md`（登记商铺 VSM/RT/Nanite 与长裙店员 `NoRayTracing`/URO 边界）
     - `skills/ue5-ui-umg-slate/references/resident-dialogue-and-shop-previews.md`（补充混卖单件校验、跨店拒收文案隔离与回收价防刷钱门禁）
   - [cleanup-summary.json](./cleanup-summary.json)：记录本次同盘归档至 `trash/TailorShopCloseout20261205/` 共 **`2,826` 个文件（`3,879.62 MB`）**（D 盘 `20` 文件 `2.62 MB` + F 盘 `2,806` 文件 `3,877.00 MB`，安全解除 `1,403` 个临时宿主目录联结，逐文件 SHA-256 校验 `0` 误差，现役 `200` 份正式 `.uasset` 完好零动）。

---

## 2. 本机资产、恢复边界与并行隔离（不入公开 Git）

- 正式 UE 二进制资产遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 F 盘：`/Game/WorldGeneration/TemperateHills/VillageTailorShop/`（`200` 份 `.uasset`，含 `25/31` Nanite 建筑/家具/1:1 NPC 展衣、`SK_VillageTailorClerk` 4-LOD 与 4 套 60fps 动作、48 张 2K 店员贴图与 56 张建筑贴图）及 `L_AbandonedVillage.umap`（2F 楼梯口箱子已移除，`preserved_ruin_instances=99`）。
- 可编辑制作源保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/`（`Fab/`、`Textures/`、`Exchange/`、`Clerk/{Assembly,Concept,MeshyHead,Motion/R2/RefFBX,Motion/R4,Textures}`）；回滚 `Before/` 包、发布/Nanite 回执与逐文件退役清单保留于 `F:/FPSGAMEData/ArtProduction/HillsVillageTailorShop/{R3_CoutureAtelier,ClerkR4,Level/20261205-230834-343,PerfOpt20261205_Nanite,Closeout20261205}/`；NAS 待备份。
- **与并行未推送会话隔离**：本次发布通过基于 `origin/main` 的独立临时工作树精确重放本会话改动，严格隔离本地工作区中其他并行未推送会话（`MagicShop`/`WitchHut`/`IronMine`/`SteelChainmail`/`SupportBeamBrute`/`DemolisherMiner`，以及与并行会话交织的 `items.json` 腰带行、`ColdSteelShopHUD.cpp`、`ColdSteelNpcDialogueCatalog.cpp`、`VillageHouseDoors.cpp`、`VillageWallRootDressing.cpp` 与 `VillageDistantGlow.cpp` 均留在本机工作区），推送验证完成后清理临时工作树。
