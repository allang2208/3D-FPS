# TavernCloseout20261204 收尾发布说明（2026-12-04）

## 1. 发布范围（仅源码、文本配置、Python 制作工具与技能文档，零二进制资产）

- **吟游诗人 Meshy 7.1 一体化重做与零穿模 60fps 弹琴循环（`BardFaceMeshy20261203` + `TavernVisualPolish20261203`）**：
  - `Source/FPSGAME/NPC/VillageTavernBard.cpp` 接入统一 Meshy 骨架网格 `/Game/WorldGeneration/VillageTavern/BardMeshy/SK_TavernBard_Meshy`（`1.11×` 缩放、默认 `LOD1`、零 MetaHuman/Groom 负担、服务器时钟同步 60fps 弹琴循环）。
  - `Tools/WorldGeneration/VillageTavern/Bard20261201/` 保留 6 份无头制作/导入脚本（`assemble_bard_and_anim.py`、`assemble_bard_meshy.py`、`generate_bard_head_meshy.py`、`import_bard_meshy_ue.py`、`prepare_bard_meshy_head.py`、`run_bard_meshy_ue5_host.py`，核验零 API Key 残留）；重构 `align_hand_frame` 实现前臂旋前/旋后四级平摊与腕关节 `≤32°` 硬钳位，9 帧 BVH 核验 `hand_vs_lute = 0`。
- **酒馆厨房大锅劈柴火膛重做与复用项目已认可火焰（`TavernVisualPolish20261203`）**：
  - `Source/FPSGAME/WorldGeneration/HillsTavernInterior.cpp` 移除纯白体积火盒，改用既有柴火粒子 `/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire` 并接入 `UFluidPresentationSubsystem::SetVillageHearthLit` 24.5 m 剔除与专用服零加载；保留 4 份纯劈柴建模/贴图/导入脚本 `Tools/WorldGeneration/VillageTavern/KitchenHearth/{author,import_hearth,make_hearth_textures,run_hearth_ue5_host}.py`。
- **酒馆墙镜纯 3P 反射隔离（`TavernVisualPolish20261203`）**：
  - `TavernMirrorReflection.h/.cpp`、`FPSPlayerBodyComponent.h/.cpp`、`FPSPlayerBodyAppearance.cpp`、`FPSOutfitRobeCloth.cpp` 与 `TacticalDeviceComponent.h/.cpp` 完整隐藏本地 1P 手臂/武器/下身及未挂载 1P 激光束，照镜期间临时保真 3P `LOD0`/毛发/布料，消除 1P/3P 重叠。
- **酒馆老板娘 72 骨零串染重构与 5 条 60fps 动作（`TavernKeeperRigFix20261204`）**：
  - 保留 4 份无头重绑/精修/导入脚本 `Tools/VillageTavernKeeper/RigFix20261204/{rebuild_keeper_rig_weights,polish_keeper_motions_v2,ue5_import_keeper_rigfix,run_keeper_rigfix_ue5_host}.py`（零 UV 误差焊接、保留 66 原骨名 + 新增 6 根独立扭转骨、拓扑分区重建零串染权重、5 条 60fps 动作腕缝相对扭转 `≤10.7°`）。
- **酒馆老板娘双向商店与饮食限定收购（`TavernShopBuySell20261204`）**：
  - `ColdSteelShopModel.h/.cpp`、`ColdSteelShopWidget.h/.cpp`、`ColdSteelShopGrid.cpp`、`ColdSteelNpcDialogueCatalog.cpp`、`ResidentMerchantWire.cpp` 与 `Content/ColdSteelData/items.json`：解耦 `HasResidentMenu()` 与 `IsPurchaseOnly()`；酒馆菜单新增 `mineral_water`（30）与 `soda_can`（25）共 10 项；补齐 8 种烤制食物目录售价（14～40）；新增 `tavern.sell` 单机/联机服务端权威通路与目录级白名单 `IsTavernSellableFoodOrDrink`，全表 314 项精确放行 16 种食物与饮品，强拦截全部 11 种药水/合剂/灵药与过期变质食物。
- **酒馆全链路性能、内存与防卡顿优化（`TavernCloseout20261204`）**：
  - `HillsTavernAudio.h/.cpp`：移除 `BeginPlay` 常驻预载 19 份音频（`68.37 MB` 含 5 首完整 BGM），改为修复前禁 Tick、远距降频 `0.50 s`、`34 m` 异步预热、远离 `45 m` 满 `20 s` 自动释放句柄与 `USoundBase` 引用。
  - `TavernMirrorReflection.h/.cpp`：以 `GetPlayerControllerIterator()` 替代 12 Hz 全图 `TActorIterator<APawn>`，消除每秒 48 次静态镜面 MID 刷脏，远距降频 `0.65 s` 且远离 `45 m` 满 `25 s` 自动释放 `SharedRT` 与 `CaptureComp`。
  - `VillageTavernKeeper.cpp`：`ReleaseAppearance` 清空 `UTavernKeeperAnimInstance` 5 条动作硬引用与 `AnimInstanceClass` 消除离村内存滞留，补齐 `NoDecals / NoDFLighting`。
  - `ColdSteelShopWidget.h` / `ColdSteelShopGrid.cpp`：上限 64 项会话级 `CatalogBrushes` 缓存（消除主线程读盘解码 PNG 卡顿）+ `SetItems` 无变更短路防双表重排。
  - `HillsTavernSite.h/.cpp`：异步灯光监测改为 `O(1)` `GetComponents().Num()` 比对。
- **技能文档沉淀（SKILL）**：
  - `skills/_shared/ue5-lighting-workflow/SKILL.md`（禁止未经明确要求二次开发火焰，统一复用项目已认可火焰）、`skills/ue5-performance-packaging/references/fpsgame-performance-development.md`（室内音频流式释放、墙镜抓拍优化、可卸载 NPC 动画硬引用清理与商店网格缓存）、`skills/ue5-ui-umg-slate/references/resident-dialogue-and-shop-previews.md`（居民双向商店与服务端目录白名单权威）、`skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md`（Meshy 72 骨零串染权重与前臂四级扭转规范）。

## 2. 清理归档与内容依赖（不入公开 Git）

- **已归档冗余/一次性/截图/临时宿主文件**：**280 个文件（`596.62 MB`）** 已同盘迁移至 `trash/TavernCloseout20261204/`，逐文件 SHA-256 读回校验零误差（`sha256_mismatches=0`）；完整逐文件恢复清单保存在隔离目录外 `F:/FPSGAMEData/ArtProduction/TavernCloseout20261204/cleanup-manifest.json`，仓库摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `D:/FPS3D/FPSGAME/trash/TavernCloseout20261204/`：30 文件（`26.55 MB`），含 `Work/{BardFaceMeshy20261203,TavernShopBuySell20261204}` 一次性构建日志与检查脚本、6 份一次性 D3D12 探针/验证脚本、`__pycache__` 及 5 份 `.blend1` 自动备份。
  - `F:/FPSGAMEData/trash/TavernCloseout20261204/`：250 文件（`570.07 MB`），含本轮 5 组 `ArtReviews` 检测截图/对比图（184 文件，`154.19 MB`）及 2 套无联接临时导入宿主（`KitchenHearth20261203/Host`、`RigFix20261204/Host` + 导入日志，`415.88 MB`）。
  - 带目录联接的 `F:/FPSGAMEData/ArtProduction/HillsVillageTavern/BardFaceMeshy20261203/Host` 遵循 `WORKFLOW.md §4.1` 保留未动；全部 `Before/` 回滚包、`publish_receipt.json` 及 `SourceAssets/` 可编辑母版完好保留。
- **本地二进制资产依赖（不入公开仓库）**：
  - 吟游诗人：`/Game/WorldGeneration/VillageTavern/BardMeshy/`（`F:/FPSGAMEData/Content/WorldGeneration/VillageTavern/BardMeshy/`）。
  - 厨房大锅与劈柴：`/Game/WorldGeneration/VillageTavern/KitchenHearth/`（`F:/FPSGAMEData/Content/WorldGeneration/VillageTavern/KitchenHearth/`）。
  - 老板娘 72 骨重构资产：`/Game/Characters/VillageTavernKeeper/`（`F:/FPSGAMEData/Content/Characters/VillageTavernKeeper/`）。
- **与并行未推送会话的隔离**：
  - 本次发布通过基于 `origin/main` 的独立临时工作树精确重放本会话文件与差分，未夹带本地工作区中其他并行会话未推送改动（含依赖未推送 `ColdSteelNpcDialogueTypes.h` 的 `ColdSteelNpcDialogueCatalog.cpp` 与 `MagicShopMenu` 等均留在本机工作区），并在推送核验完成后移除临时工作树。

## 3. 构建与测试状态

- **终版编链核验**：`FPSGAMEEditor Win64 Development` 编链零错（`703/703`，`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-04 12:37:24` `65,337,856 B`，`STALE=0/16`，`DLL_STRINGS=7/7`，`PDB_SYMBOLS=7/7`）。
- **目录规则校验**：`items.json` 全表 314 项过滤校验通过（精确放行 16 种食物/饮品、拦截全部 11 种药水/合剂/灵药与 287 项其他物品，酒馆 10 项菜单售价完全匹配）。
- **运行验收**：`pie_tested=false`（遵循后台开发规则未主动启动交互式 UE/PIE；待用户在单机/联机实机复验酒馆买卖餐酒、饮品回收与性能优化表现）。
