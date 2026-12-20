# 矿脉 2K PBR Nanite 升级、金属锭统一图标、十字镐/伐木斧模块化改版、铲子退役与白崖矿洞金属脉池发布说明（`OreToolsCloseout20261220`）

本批遵循 `WORKFLOW.md §4.1 & §8`，仅公开本轮工作范围内的源码、配置、制作/导入/校验脚本、文档与 SKILL 沉淀；所有 UE `.uasset` 二进制、高模 `.blend/.fbx` 与商业贴图/图标均按 `Docs/AssetSetup.md` 保留在本机 F 盘与后续 NAS 备份中，不随公开仓库分发。

## 1. 本批核心交付

1. **5 矿脉 2K PBR Nanite 升级（20 款网格）**：
   - 基于 Direct3D-S2 1536 原模（A 脊状主脉 / B 卧层条带 / C 耸立裂脉 / D 断层角砾）制作 `Iron / Copper / Silver / Platinum / Gold` × 4 变体共 20 款单槽 2K PBR Nanite 矿脉（`/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_*`），统一 1.25× 体量、`-45 cm` 外扩地下岩根、3–4 凸包 UCX 与 4 级回退 LOD `[1.0, 0.42, 0.20, 0.07]`；主材质 `M_HillsIronVeinMV` / `M_HillsPreciousOreMV` 双开 `used_with_nanite=True` 与 `used_with_instanced_static_meshes=True`。
   - 制作脚本：`Tools/Production/{IronVeinHarvest,PreciousVeinHarvest,PlatinumVeinHarvest}/`。
2. **白崖矿洞金属矿脉刷新池**：
   - `MineCavernOreCluster.{h,cpp}` 与 `MineCavernDungeonGenerator.cpp` 在保留蓝晶房 `magic_crystal_ore` 魔晶脉的同时，于 `R10`（4 处：铁 55% / 铜 43% / 银 2%）、`R11`（5 处：铁 45% / 铜 50% / 银 5%）与 `R12`（6 处：铁 38% / 铜 54% / 银 8%）15 处干地壁龛恢复金属矿脉，**严格仅刷铁/铜/极低概率银矿（全趟期望银矿 ~0.8 处 ≈ 5.4%），严格 0% 铂金与金矿**；9 点物理接地防浮空、分区加载预载与联机种子同步。
3. **金属锭统一 2:1 俯视角背包图标**：
   - `Tools/Smelting/{render_unified_ingot_icons_v2.py,publish_unified_ingot_icons.py,compose_ingot_icons_qa.py}` 统一 `iron / copper / silver / platinum / gold / magic_crystal` 金属锭为 `768×384` AgX 俯拍 PNG，并在 `ProductionHarvestAssets::IsIconSubject` 排除金属锭避免运行时 3D SceneCapture 产生双套图标。
4. **十字镐 & 伐木斧统一改版、两段式木芯掉落与全 3 槽模块化建模**：
   - 采矿/伐木伤害与自卫伤害共用 `Stats.Damage.Total()`；删除 `head` 改造槽（统一 `grip/shaft/fitting` 3 槽×3 项）；强化 `+0..+5`（石→铁→铜→银→铂金→金，`MI_ToolHead_{Pick,Axe}_*`）按武器 +15 的 50% 成本（`135 石 / 43,686 魂`）。
   - 矿镐低级采高级矿脉按 $0.5^{\max(0,\text{OreTier}-\text{Lv})}$ 减半（石头与魔晶矿全镐 100%）；伐木斧大树触发服务端权威两段式木芯掉落（总掉率 `0%→18%` × 随强化抬权的五阶木芯池），幸运挂饰对木材与已产出木芯各独立 `15%` 追加 `+1`。
   - 矿镐（`/Game/Items/ProductionTools/PickaxeMods20261220/`，59 份 `.uasset`）与伐木斧（`/Game/Items/ProductionTools/AxeMods20261220/`，15 份 `.uasset`，`+0.00 MB` 贴图复用）均完成全 3 槽模块化建模与 `lucky_charm` 8 节点 240Hz WPO 挂饰物理（1P/3P/联机/掉落物/铁匠台全联动，专服零开销）。
5. **彻底移除铲子玩法（`tool_shovel` / `soil`）与收尾联机/性能加固**：
   - 完整移除铲子配置、挖土/回填逻辑与联机 `SoilRefill` 分支（保留爆炸弹坑地形变形与旧档/客机无损退役迁移）。
   - 修复专用服 `-NullRHI` 下 3P 模块化矿镐/伐木斧双模重影、旧档强化台暂存 `tool_shovel` 导致客机被踢、联机/读档工具 `+5` 上限钳位与旧 `head` 槽剥离、持有工具预载与 1P 模块化部件关 RT/DF/Decals。

## 2. 退役与清理归档

- 本次收尾可逆归档摘要见 [cleanup-summary.json](cleanup-summary.json)：共同盘归档 **311 份文件（841.72 MiB**，F 盘 289 份 `838.68 MiB` + D 盘 22 份 `3.04 MiB`，`sha256_mismatches=0`，清理 68 个空目录），完整逐文件 SHA-256 清单位于本机 `F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/Closeout20261220/cleanup-manifest.json`。
- 铲子专项退役归档（F 盘 27 份专用资产与 5 份 JSON 备份 + D 盘 3 份专用源码）位于同盘 `trash/ShovelRemoval20261220/`，清单在 `F:/FPSGAMEData/trash/ShovelRemoval20261220/manifest.json`。

## 3. SKILL 沉淀与验证状态

- 已沉淀至：`skills/ue5-world-interaction/references/ore-vein-rock-variants.md`（及 `_shared`）、`skills/ue5-weapon-workflow/references/harvesting-tools.md`（及 `_shared`）、`skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`。
- 本机编链：`FPSGAMEEditor Win64 Development` 编译通过（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-20 22:19:26`，`89,225,728 B`，`STALE=0/12`）；`verify_pickaxe_configs.py` 与 `verify_axe_configs.py` 均 `rc=0`；`runtime_tested=false`（未启 UE/PIE，由用户实机体验）；本机二进制资产与源工程待 NAS 备份。
