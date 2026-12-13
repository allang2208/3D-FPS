# 金色悬浮魔晶中枢、冷钢能源总控台 V4、V2 立方体「金色高能魔晶块」与主线第一章双任务收尾发布（`TownEnergyAndCh1Closeout20261213`）

本批公开原 Codex 会话 `01a26897`（2026-12-12）与本段续作（2026-12-13）完成的金色悬浮魔晶与城镇能源系统全链路交付、V2 立方体「金色高能魔晶块」、主线第一章双任务闭环、全景联机/性能/Nanite 收尾 6 项 P0 修复、3 处领域 SKILL 沉淀与 191 份 / 188.81 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，仅包含本段工作范围，完全隔离并行会话未发布改动）：

1. **金色悬浮魔晶中枢与冷钢能源总控台 V4（`TownEnergy`）**
   - **倒伏物理、接地铁链与 3.20 s 升空恢复动画（`TownEnergyMotion.{h,cpp}`）**：损毁后魔晶以 `Yaw +10° / Tilt 90.5° / Roll 30°` 倒伏于石台，4×29 链节接入石台/地面高度约束与晶体包络防穿插并在沉降完成后自动停 Tick；修复后播放三阶段 3.20 s 唤醒震颤 → 五次缓动升空复正动画（联机与晚进同步，专用服零开销）；新开林道村庄默认魔晶初始生命 `0` 倒伏（老档与审计模式不受影响）。
   - **冷钢 V4 一体总控台与数值平衡（`STownEnergyRoster*`、`ColdSteelNpcDialogueEnergy.cpp`、`TownEnergy.*`、`VillageDefenseState.*`）**：复用 `MakeCardChrome` / `PurchaseStyle` / `ApplyGoldScroll`，重构流式防区横幅与自适应 3/2 列设施网格，集成原地升级/修复确认弹窗、两段式微雕能耗条、缺电释能建议与实景俯视直达应用；魔晶升级所需高密度魔晶锭减半（`10+4(L-1)+(L-1)^2`）、基础与升级生命翻倍（`3600+900(L-1)`，旧档 `Version 2→3` 无损等比放大）；对话主页对齐冷钢标准 `Npc` 壳体并删去选项 2「升级能源系统」；「可分配余量」换装冷钢绿色卡片，「城防用能配额」按事件进度条色阶（`0% 红→33% 黄→66% 蓝→100% 绿`）随可用占比动态配色。
   - **Nanite 与联机底层加固**：`SM_TE_Plinth` / `SM_TE_Harness` / `SM_TE_Veins` 开启真 Nanite（显式切线 + 单调回退，6 不透明材质全部 `used_with_nanite=True`）；`SM_TE_Crystal`（半透）、`SM_TE_Link`（3 LOD 动态 ISM）、`SM_TE_Dust`（464 面微粒代理）按规则保持 Non-Nanite；修复 `bEnergyCore` 初始复制竞态、非致命受击下沉回弹、晚进停电 `Site.bPlaced` 补扫及篝火误熄。
2. **V2 立方体「金色高能魔晶块（`golden_high_energy_crystal_block`，`2×2`）」**
   - Blender 5.1 精切正方体金琥珀晶核 + 锤纹锻铁护角棱箍 + 旧青铜八角导能环与六角铆钉（`21.24×21.24×22.00 cm`、`Z=0` 贴地），修复高金属材质 `DIFFUSE` 烘焙变黑并收紧 2K UV 密度，全项通过道具色阶门禁（`P50=0.142 / P95=0.277 / P98(V)=0.698 / ΔR=0.271`）；无头导入 `/Game/Items/Smelting/Ore/SM_GoldenEnergyCrystalBlock`（Non-Nanite 3 LOD `12,066 / 5,428 / 2,412` 三角、1 凸包、4×2K 流送贴图、0 着色器报错）并接入 `items.json`、512² 图标与 3D 掉落拾取。
3. **主线第一章「重建村庄」双任务闭环与 4 步村庄建设面板教程**
   - **任务一「修复能源魔晶」**：修女初见派发后，在东门外生成跪地负伤的**工坊工匠·劳伦斯**与 **1×提灯矿工 + 3×十字镐矿工**；清光 4 怪后解锁 `[E]` 长按急救，救起后自动强制对话并显示「**修女让我来协助你**」，托付 `1×金色高能魔晶块`（满包脚边安全掉落）；回教堂向修女交差扣除魔晶块、唤醒金色悬浮魔晶、**自动打开村庄建设面板**并将原首卡替换为自动解锁的「**修复水晶**」（`TownEnergyCrystal.jpg`），同步启动 **4 步村庄建设指引**（支持点击与 `Space/Enter/Esc`）；同步封闭魔晶总控台绕过修女直接首修路径。
   - **任务二「重建铁匠铺和木工工坊」**：与修女对话免费领取 `1×伐木斧（tool_axe）` 引导出村砍树收集 **20 块木材**；铁匠铺与木工工坊均需消耗 **10 块木材**（UI 实时提示 + 服务端原子扣减）；铁匠更名为**铁匠·福克斯**、木匠更名为**木匠·劳伦斯**；双工坊修复后引导拜访两位工匠了解店铺情况、出售物品与铸造台/木工工作台用途，均对话后圆满结束第一章；`UTemperateHillsSave` 升级 v2 兼容旧档持久化。
4. **全景收尾 6 项 P0 修复、SKILL 沉淀与 SHA-256 退役清理**
   - 修复 6 项 P0：`AVillageArtisanMerchant::bAmbushQuestLawrence`（`COND_InitialOnly`）根治客机无法识别东门劳伦斯、客机发奖/扣料补齐 `CommitCampfireState` 递增 `CampfireInventoryRevision++` + `bForceOwnerMirror=true` 杜绝 2s 上传覆写、营救对话 `!FlagCrystalBlockGranted` 抗 `OnRep` 竞态与关对话平滑清场、`ServerOpen` 老角色/客机解锁兜底、`Ch1BeaconLight` 加 `Torch` 标签防停电期被误熄、`TownEnergy::Blocked` 豁免与倒伏停 Tick。
   - 沉淀 3 处领域 SKILL：`skills/ue5-multiplayer-netcode/references/tutorial-ds-isolation-and-slide-netcode.md`、`skills/ue5-item-asset-workflow/references/non-weapon-items.md`、`skills/ue5-ui-umg-slate/references/resident-dialogue-and-shop-previews.md`。
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/TownEnergyAndCh1Closeout20261213/`（D 盘 `36` 份 / `1.82 MB`，F 盘 `155` 份 / `186.99 MB`，共 **191 份 / 188.81 MB**，`sha256_mismatches=0`，清理 `59` 个空目录）。

---

## 本机二进制资产与恢复边界（不随公开源码推送）

- 正式 UE 5.8 包保留于 F 盘 `Content`（`DefaultGame.ini` 常驻 Cook 100% 覆盖）：
  - `/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4/*`（6 网格 + 9 材质 + 4 流送贴图，`-NullRHI` 审计 `problems=0`）
  - `/Game/Items/Smelting/Ore/{SM_GoldenEnergyCrystalBlock,M_GoldenEnergyCrystalBlock,MI_GoldenEnergyCrystalBlock,T_GoldenEnergyCrystalBlock_{BC,N,ORM,Emissive}}`（7 包，`-NullRHI` 审计 `problems=0`）
- 背包图标与卡面保留于本机 `Content/ColdSteelData/Icons/golden_high_energy_crystal_block.png` 与 `Content/ColdSteelUI/SiegeWorkshop/TownEnergyCrystal.jpg`（受 `.gitignore` 商业纹理边界保护，可由本机 Blender 母版 1:1 复现）。
- 可编辑母版与回滚包完整保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TownEnergy/20261212-GoldenCrystal-ModelR2/{GoldenCrystal_Master.blend,AmberR4/*}`、`F:/FPSGAMEData/ArtProduction/TownEnergy/{20261212-AmberR4/*,Closeout20261213/{PreChange/*,*.json}}` 与 `F:/FPSGAMEData/ArtProduction/SourceAssets/Items/GoldenHighEnergyCrystalBlock/20261213-V2/*`。
- 逐文件 SHA-256 退役清理清单位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/TownEnergyAndCh1Closeout20261213/cleanup-manifest.json`；本机 `FPSGAMEEditor Win64 Development` 编译结果 `BUILD_EXIT=0`、`STALE=0`（`2026-12-13 17:53:12`，日志 `Saved/BuildEditor/TownEnergy-FullCloseout-20261213.log`），`runtime_tested=false`，NAS 版本待备份。
---

## 与 `origin/main`（`cc5e2f11d`）并行基座边界说明

本提交基于隔离临时工作树直接构建于 `origin/main` 之上，严格隔离本机工作区中其他并行会话尚未入库的基座重构（13 位 NPC 统一对话拆分 `ColdSteelNpcDialogue{Catalog,Frame,Actions}.cpp`、`ColdSteelHUDInteractHint.cpp` / `ColdSteelTutorialBanner.cpp` 拆分、`ChapelDialogueComponent` 仓库/外围据点扩展、`TemperateHillsWorld` 多任务基座与 `NotifyWarehouseUpgradeCommitted` 客机仓库同步基座）：

- **直接入库公开树**：全部 19 份新建核心 C++ 源码（`VillageRebuildQuestTypes.h`、`TownEnergy*.{h,cpp}`、`VillageRebuildQuestSubsystem.{h,cpp}`、`VillageRebuildEncounter.cpp`、`STownEnergyRoster*.{h,cpp}`、`ColdSteelNpcDialogueEnergy.cpp`、`ColdSteelVillageTreeTutorial.cpp`）、8 份纯本轮修改 C++ 源码（`ChapelShrine.{h,cpp}`、`VillageDefenseState.{h,cpp}`、`NewPlayerTutorialSubsystem.cpp`、`ChapelDialogueFirstAid.cpp`、`VillageArtisanMerchant.{h,cpp}`、`VillageArtisanVitalsComponent.{h,cpp}`）、3 份精确合入共享源码（`ColdSteelPickupConsumable.cpp`、`ResidentHighlightSubsystem.cpp`、`ArtisanDefenseComponent.cpp`）、`items.json` 单条 `golden_high_energy_crystal_block` 词条、`Docs/Production/README.md` 单行登记、全部 19 份建模/导入/Nanite 工具脚本、2 份设计文档与 3 份领域 SKILL 沉淀。
- **保留在本机已编译宿主（`Integration/host-integration-manifest.json` 登记精确 SHA-256）**：上述 16 份依赖未入库并行基座的共享壳体接入点已在本机完整宿主编译验证通过（`UnrealEditor-FPSGAME.dll` `2026-12-13 17:53:12`，`BUILD_EXIT=0`，`STALE=0`），待前序并行基座推送 `origin/main` 后零冲突合入。
