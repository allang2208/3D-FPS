# 魔法商店、女巫小屋据点与三精灵/研究员角色全链路收口归档（`MagicShopWitchHutCloseout20261130`）

本批公开 2026-11-28 至 2026-11-30 完成的丘陵村庄魔法用品商店（残破/修复双态 + 2F 环绕阳台与 R10 诺曼底精修/16 款符文书脊/247 空组件清理）、山顶女巫小屋与林间研究站（R5/R6 扩建/泥路 PCG/橙火/0 悬空 0 重叠修复）、精灵大法师（阳台防卫 5 火法平衡与联机平滑/240 m 网络剔除/DS 零预载）、精灵学徒与女巫小屋研究员（Meshy 7.1 头模 + 常驻 `BLEND_OPAQUE` + 瞬态溶解 + 8K 皮肤法线瘦身 `-66.4%`）的自包含源码、离线制作/重导/审计脚本、正式沉淀 SKILL 与退役清理摘要。

> **验收与构建状态**：魔法商店 R10 精修、女巫小屋 R6 家具 0 悬空/0 重叠（45 件 `max_air_gap_cm = 0.0`，`forbidden_cartoon_or_white_hits = 0`）、学徒与魔法师全 Mip0 独拍 D3D12 8 视角均已完成无头视觉核验；最终 6 项深度联机/专用服/寻路 C++ 补洞已通过 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-11-30 22:01:13`，`63,027,712 B`，`24/24` 成功，`BUILD_EXIT=0`，9/9 改动源 `STALE=False`，日志 `Saved/BuildEditor/magicshop-witchhut-mp-polish-20261130.log`）。按用户约束未启动交互式 UE / 未执行实机 PIE 验收（`runtime_tested = false`）。

---

## 1. 公开交付范围

1. **精灵大法师、精灵学徒与研究员独立 NPC / 联机 / 专用服模块**
   - `Source/FPSGAME/NPC/ElfRescueFade.h`、`VillageElfMage.{h,cpp}`、`VillageElfMageDefense.cpp`、`VillageElfMageAnimInstance.{h,cpp}`、`VillageElfApprentice.{h,cpp}`、`WitchHutResearcher.{h,cpp}`、`WitchHutResearcherAnimInstance.{h,cpp}`、`VillageResidentDetail.cpp`：
     - 常驻 `BLEND_OPAQUE` + 1.85 s 营救淡出瞬态切换共享主材质 `M_ElfRescueDissolve`，卸载回调清理 MID。
     - 魔法师 2F 12.16 m L 型环绕阳台自主走位防卫（5 种火法平衡冷却/共享重法间隔/玩家同款抬手施法动作）、`240 m` 网络剔除半径、`OnRep_ReplicatedMovement` 平滑插值、4 项施法音效与焰甲火花多播 RPC（含 JIP `LoadObject` 兜底）、常驻 2 Hz / 战斗 12 Hz 动态降频及 `NM_DedicatedServer` 零视觉/音频预载。
     - 魔法师与学徒 `bCaptive` 升级 `ReplicatedUsing=OnRep_Captive` + `ForceNetUpdate()`；研究员 `NM_DedicatedServer` 首帧置 `bAppearanceApplied = true` 零重复重入。
     - `UVillageResidentDetail` 支持魔法师防卫保态与 ListenServer 远端玩家 36 m 细节预热。
2. **火球 / 火龙卷联机与专用服加固 + 双座运木车与自动门**
   - `Source/FPSGAME/Skills/FPSFireballProjectile.cpp`：客机 `StepDelta.SizeSquared() > 1e-4f` 帧间防抖守卫、发射/爆炸权威端 `ForceNetUpdate()` 与全路径专用服特效/热源守卫。
   - `Source/FPSGAME/Skills/FPSFireTornado.cpp`：同时兼容 `IsRunningDedicatedServer()` 与 `IsDedicatedServerHost()`（覆盖独立 DS 与 PIE DS 零视觉资产权威结算）。
   - `Source/FPSGAME/WorldGeneration/LumberMillTimberWagon.{h,cpp}`：新增研究员副驾座锚点与草药货箱复制状态。
   - `Source/FPSGAME/Building/ColdSteelDoor.{h,cpp}`（精确摘块合入 `SetDoorOpenAuto`）：供大法师 2F 阳台双开门权威开关使用。
   - `Source/FPSGAME/Tasks/MageRescueQuestTypes.h`、`Source/FPSGAME/WorldGeneration/WitchHutSupplyFootpath.h`：营救任务状态与 153 m 弯折泥路常量头。
3. **打包 Cook 配置与生产索引**
   - `Config/DefaultGame.ini`（精确摘入 3 条目录）：`/Game/WorldGeneration/TemperateHills/VillageMagicShop`、`/Game/Monsters/WitchRebuilt`、`/Game/Monsters/WitchRebuilt/Audio`。
   - `Docs/Production/README.md`（精确合入本批 3 条登记）：`MagicShopWitchHutPlanA_20261130`、`WitchHutOutpost20261129`、`HillsVillageMagicShop`。
4. **可复用离线制作 / 重导 / 瘦身 / 审计脚本**
   - `Tools/WorldGeneration/VillageMagicShop/` 全套 `.py` / `.ps1` 制作与验收脚本（含学徒/魔法师/研究员造型、贴图瘦身、UE 重导、女巫小屋 R5/R6 扩建与 0 悬空修复、魔法商店 R10 符文书脊与僵尸组件清理）。
5. **沉淀 SKILL 与清理摘要**
   - `skills/ue5-multiplayer-netcode/references/caster-npc-balcony-and-ds-zero-vfx.md`（及 `SKILL.md` 条目 24）
   - `skills/ue5-pcg-building/references/ue5-python-prop-grounding-and-cleanup.md`（及 `SKILL.md` 入口）
   - `skills/ue5-performance-packaging/references/npc-opaque-dissolve-and-texture-slimming.md`（及 `SKILL.md` 入口）
   - `skills/ue5-debug-validation/references/ue58-headless-commandlet-mip0-qa.md`（及 `SKILL.md` 入口）
   - `cleanup-summary.json`：归档 `458` 份一次性探针、运行日志、预检/冗余单帧截图与字节码缓存（`332.74 MB`，SHA-256 校验 `0` 错）至 `trash/MagicShopWitchHutCloseout-20261130/`。

---

## 2. 二进制与恢复边界

- 本次公开推送仅含纯源码、配置、制作配方、文档与 SKILL（零 `.uasset`/`.umap`/`.fbx`/`.blend`/`.png` 未核准二进制）。
- 正式 UE 资产位于本机 `F:/FPSGAMEData/Content/WorldGeneration/TemperateHills/VillageMagicShop/` 与双地图 `L_AbandonedVillage.umap`、`L_ForestPathVillage.umap`；可编辑制作源位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/`；改前 SHA-256 备份与发布回执位于 `F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/PlanA_20261130/`。
- 依赖未合入并行模块的共享宿主挂接点（`MageRescueQuestSubsystem`、`WitchHutOutpostSubsystem`、`ResidentConversation`、`TemperateHillsWorld` 等）详见 [Integration/shared-host-hooks.md](Integration/shared-host-hooks.md)，确保 `origin/main` 零缺失头文件、零断链。
