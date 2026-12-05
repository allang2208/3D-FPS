# 白崖深窟地牢（R8–R12 / VDB 矿道 / M1–M8 过渡房）、12 项随机事件全池、冷钢对话框统一大修、2× SDF 战争迷雾地图与联机/Nanite 性能优化收尾归档（`QuarryCavernEventsCloseout20261205`）

本批公开 2026-12-01 至 2026-12-05 完成的「白崖深窟 (`L_QuarryCavern_Subject`)」程序化矿洞地牢、4 通用 + 8 矿洞专属共 12 项地牢随机事件全池、冷钢公共对话框统一外壳、白崖深窟 2× SDF 可移动区域剪影战争迷雾地图、联机同步与全量 Nanite/碰撞性能优化的独立源码、数据配置、可复用离线制作/优化/验收脚本、4 项正式沉淀 SKILL 参考与退役清理摘要。

> **构建与验证状态**：最新 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-05 20:15:32`，`STALE=0`）；`ColdSteelDungeonFogCheck` `1268/1268` 全绿、`-NetworkLifecycle` `64/64` 全绿；1,000 种子 8 事件全池洗牌袋自检全绿（`univ=29.89% / excl=70.11% / 8 项均衡 684–713 / univ_dup=0 / excl_dup=0`）；资产审计 `audit_universal_events_assets.json` `issues=[]`、白崖矿洞 `off_ge_5k=0`（非 Nanite 面数 `-98.35%`）；真 Nanite 流式 32 帧 D3D12 四视角实拍 `0` 错、`0` MapCheck 警告、`>240<=0.0005%`、`>250=0.0000%`；交互式双人 PIE 为 `runtime_tested=false`，待用户进 PIE 复验。

---

## 1. 公开交付范围

1. **白崖深窟程序化地牢与全路线种子求解器（R8–R12 + VDB 矿道 T01–T10 + M1–M8 过渡小房）**
   - `Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.{h,cpp}`、`Content/ColdSteelData/mine_cavern_catalog.json`、`Config/DefaultGame.ini`：
     - 完整串联入口营地 `R8`、三岔分流岩厅 `R9`、矿工一区 `R10`、矿工二区龙门绞车大厅 `R11`、深核巨窟领主殿 `R12` 与 10 条 OpenVDB 弯曲矿道 `T01–T10`、8 形态过渡小房 `M1–M8`，零重复路线求解、房间内腔毒雾包围盒导出、全房间地图空间图与随机事件锚点分发。
2. **地牢随机事件全池（4 通用 + 8 矿洞专属 = 12 项完整收官）**
   - `Source/FPSGAME/Dungeons/DungeonAttributeCheck.{h,cpp}`、`DungeonEventPoolRouter.{h,cpp}`、`DungeonRandomEventNode.{h,cpp}`、`Source/FPSGAME/UI/ColdSteelDungeonEventDialogue.{h,cpp}`：
     - 软边界六维属性检定（`[20%, 80%]` 线性、软上下限 `[5%, 95%]`）与 30% 通用 / 70% 区域专属无重复洗牌袋路由器（1,000 种子自检）。
     - 4 项通用事件：`supplyPile`（冒险者遗物）、`mysteryChest`（神秘宝箱，含铰链开盖动画与伏击）、`goddessStatue`（古老女神像三系 10 分钟赐福）、`demonStatue`（恶魔雕像血契交易）。
     - 8 项矿洞专属事件（5 金 + 3 绯红）：`abandonedOreCart`、`foremanLedger`（含 3 层前沿侦察）、`exposedCrystalVein`、`dynamiteMagazine`（实景延时爆破）、`toxicGasVent`（失败满房绿雾 `NS_DungeonEvent_ToxicRoomGas` 与 0.5 s 权威 OBB+LOS 叠毒）、`minersRationCache`（零新包 3D 体积活火）、`canaryCage`（金丝雀双眼精修 + 3 层侦察 + `critChanceFlat` 贯通）、`mineSpiritShrine`（随身背包/装备槽火把真实支付，严禁扣家中仓库 `Place==4`，缺货项置灰防误点，献火把实景点燃铁火盆 3D 体积活火）。
   - `Content/ColdSteelData/status_effects.json`、`Source/FPSGAME/Combat/ColdSteelFormulaBonuses.cpp`、`Source/FPSGAME/UI/{ColdSteelStatusModel.h,StatusEffectsComponent.cpp,StatusEffectIconPainter.cpp,ColdSteelHUDNavigation.cpp}`：
     - 新增 `ApplyDungeonTimedBuff` 限时状态通道、`critChanceFlat` 暴击率公式贯通、11 项事件状态卡 `M:SS` 倒计时与矢量图标。
3. **冷钢公共对话框表现层统一大修**
   - `Source/FPSGAME/UI/ColdSteelNpcDialogueTheme.{h,cpp}`、`ColdSteelNpcDialogueSpeech.cpp`：
     - 共享 `WrapDialogueShell` / `ComputeShellMetrics`（`62% / 820–1080 × 360–580 px`、`Gold`/`Crimson` 双主题、全链路 `ClipToBounds`、`GoldScrollBoxStyle` 去白条底影、正文行距 `1.38`）、`SColdSteelAdaptiveGrid`、`MakeRichChoiceButton`（四档成功率整卡分色 + `bEnabled` 缺货禁选）。
4. **白崖深窟 2× SDF 战争迷雾地图、迷雾 5 项修复与前沿 BFS 侦察**
   - `Source/FPSGAME/UI/ColdSteelDungeonMap.{h,cpp}`、`ColdSteelDungeonFogCheckCommandlet.cpp`、`ColdSteelWorldMapData.{h,cpp}`、`SColdSteelWorldMap.cpp`、`ColdSteelMapMarkers.cpp`、`ColdSteelHUDWidget.cpp`、`ColdSteelGameMenuWidget.{h,cpp}`、`Source/FPSGAME/Multiplayer/ColdSteelMapMarkerSharing.cpp`：
     - 根治 `IsPatchClear` 贴墙/贴怪致盲并外提 `APawn` 收集消除逐格全场景遍历；35 cm 物理可行走泛洪 + 2× Chamfer SDF 输出 `17.5 cm/px` 抗锯齿剪影；前沿 BFS `RevealNodesByDepth` 与全队合作侦察 RPC。
5. **联机同步加固与控制器/交互接入**
   - `Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp`、`ColdSteelPlayerProfileSync.cpp`、`Source/FPSGAME/FPSGAMEPlayerController.{h,cpp}`、`Source/FPSGAME/FPSGAMEGameMenu.cpp`、`Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp`、`Source/FPSGAME/UI/ResidentHighlightSubsystem.cpp`：
     - 服务端锁定 `Adopted.FormulaBuffs = Prev.FormulaBuffs`；客机部分合并补齐 `Mana` / `FormulaBuffs` 与即时 `SyncDungeonBattleTiles()`；远端客机事件结算统一递增 `CampfireInventoryRevision` 原子推镜像；消耗已装备火把立即刷新角色模型；全队广播 `ClientRevealDungeonMapNodes`；动态伏击横幅按事件名呈现。
6. **可复用离线工具链、沉淀 SKILL 与退役清理摘要**
   - `Tools/WorldGeneration/QuarryCavern/`（含 `UniversalEvents/` 48 份精修/导入/批量 Nanite 与凸包优化/覆盖材质审计/真 Nanite 验收脚本及 R8–R12/VDB/Transition 建模与导入脚本）。
   - 新增 4 项 SKILL 参考并登记于对应 `SKILL.md`：
     - `skills/ue5-performance-packaging/references/nanite-rollout-collision-and-commandlet-qa.md`
     - `skills/ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md`
     - `skills/ue5-ui-umg-slate/references/dialogue-overhaul-and-mine-warfog-map.md`
     - `skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md`
   - `cleanup-summary.json`：记录本次同盘归档至 `trash/QuarryCavernEventsCloseout20261205/`（D 盘 `38` 文件 / `1.76 MB` + F 盘 `1,736` 文件 / `2,748.83 MB` = 共 **`1,774` 份 / `2,750.59 MB`**，移除 `183` 空目录，逐文件 SHA-256 读回校验 **`0` 错**）。

---

## 2. 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 F 盘（`F:/FPSGAMEData/Content/Dungeons/UniversalEvents/` 13/13 不透明道具全量 Nanite + 4 凸包 + 单面材质、`F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/QuarryCavern/` 126 个 Nanite 静态网格含全部 92 个重面岩壳/地形、`F:/FPSGAMEData/Content/GameMaps/Design/L_QuarryCavern_Subject.umap`）。
- 全部可编辑制作源（Meshy 原始 GLB、Blender 精修 FBX、2K PBR 贴图、Quixel/Fab 源包与 R8–R12/VDB/Transition 制作源）完整保留于本机 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/`；7 份核心量化审计 JSON 回执与逐文件退役 SHA-256 清单保留于本机 `F:/FPSGAMEData/ArtProduction/StorageLayout/QuarryCavernEventsCloseout20261205/`；NAS 备份待归档。
