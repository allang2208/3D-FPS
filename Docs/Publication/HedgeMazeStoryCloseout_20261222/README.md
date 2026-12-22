# 树篱迷宫主线/真结局闭环、随机事件、定神熏香油与秘陵祭卫重铠高模收尾发布记录（2026-12-22）

本批为 2026-12-20 至 2026-12-22 树篱迷宫随机事件、锚点与大地图、主线/真结局剧情闭环（Phase 1–2 & 3C）、药品设计图体系、定神熏香油与圣泉白鸢尾全链路、大过渡房圣泉水渠及「秘陵祭卫重铠」Stage 1 高模母版 V3 的收尾发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆归档、SKILL 沉淀与基于 `origin/main` 的干净隔离索引增量提交，不包含其他并行会话的未发布改动，也不向公开 Git 仓库提交任何 UE 二进制 `.uasset`、模型/贴图/音视频或审片媒体。

## 1. 本批核心交付

1. **树篱迷宫 3 件新随机事件资产与过渡房/大地图基础设施**
   - 荆棘独轮车（`thornWheelbarrow`、`SM_HM_TWB_Wheelbarrow` Nanite `53,838` tris，去除后轮悬空残块并重塑侧边吊牌）、石像鬼喷泉（`gargoyleFountain`、`SM_HM_GF_Fountain` Nanite `73,485` tris + 3-LOD 池水与嘴部水柱）、枯树悬灯石槽 V2（`witheredLanternTrough`、`SM_HM_WLT_Trough` Nanite `79,266` tris + 半透明幽青灯笼 `Glass/Core`）。
   - 全过渡房与主题房固定事件/刷怪锚点表（`Content/ColdSteelData/hedgemaze_{transition_rooms,theme_anchors}.json` + `HedgeMazeTransitionTemplates.{h,cpp}`）及复用矿洞轮廓算法的大地图恢复（`ColdSteelDungeonMap.{h,cpp}`，严格屏蔽未揭露隐藏房与游离密室）。
2. **树篱迷宫主线（Phase 1）+ 真结局支线（Item 1 & Phase 2）+ 游离封闭密室（`HM_LeafVortex_Vault`）**
   - 完整剧情方案与规则拍板：[HedgeMaze_Story_And_TrueEnding_Quest_20261221.md](../../Dungeons/HedgeMaze_Story_And_TrueEnding_Quest_20261221.md)。
   - 游离封闭石室 `SM_HM_LeafVault_{Shell,FloorV32}`（v3.2 POM 3-LOD + 14 盒碰撞）、联机持续增援与团灭封口状态机、`strangeLeafPile` / `witheredLanternTrough`（四段真死强搜） / `hubObeliskCenser`（战前及战中可打断狂化和平女祭师） / `ossuaryMainSarcophagus`（`T1` 主石棺安葬）与 `priestess_son_remains`（离地牢自动掉落并随重置销毁）。
   - 2-Pass 固定点「落叶堆 → `T1` 主石棺」无条件强联动 + 携带熏香/未学配方联机确定性保底（`OnRep_SeedGuarantees`）。
3. **药品设计图体系（`AlchemyPlans`）×「定神熏香油」×「圣泉白鸢尾 V2」× 大过渡房下沉圣泉水渠**
   - `Source/FPSGAME/Items/AlchemyPlans.{h,cpp}` + 绿绳腰线 `MI_AlchemyGreen`（`+0 MB` 3D 显存）+ `requiresUnlock` 配方锁态过滤 + 首款 `alchemy_plan_brew_calming_incense_oil`（严格排除出《装备与武器设计图册》）。
   - 「定神熏香油（`calming_incense_oil`）」3-LOD 正式瓶模、`纯净基液×1 + 圣泉白鸢尾×1 + 复合稳定剂×1` 7 步炼金、饮用即时 `+50% SAN` + 5 分钟（`300 s`）全链路降 SAN `-25%`（`calmingIncenseEffect` / `CalmingIncenseEndsAt` `COND_OwnerOnly`）与《炼金手记》卷四专属双图版。
   - 「圣泉白鸢尾（`sunken_spring_iris`）」V2 2K 植物 PBR + `MSM_TWO_SIDED_FOLIAGE` + 8 株精雕 3-LOD 可采 Actor（`HedgeMazeSpringIris.{h,cpp}`，专服零网格、关 RT/DF/Decals），并在大过渡房（`6×5 / 6×6`）嵌入 T3 同款下沉矩形圣泉石渠（`SM_HM_SpringRill_Stone` Nanite + `SM_HM_SpringRill_Water` 3-LOD 全槽雨天动态水 + 复用园圃 HISM 湿草，`400/400` 局压测零冲突）。
4. **Phase 3C · 女祭师圣洁青光态友军助战 AI 与真结局演出闭环**
   - 复用 `AShadowWidowLord`（`ShadowWidowLord.{h,cpp}` + `Shadow*.{h,inl}` + `FPSFireballProjectile.cpp`）切零贴图 Fresnel 青光态 `M_SW_SacredTealOverlay` + 孔雀石玉环 + 头顶光轮；移除 `"Enemy"` 标签、零友伤、每 14 s 为存活玩家脉冲 `+8 SAN`、王庭破结界开场、`SpawnStageBossActorAuthority` 1 行 3B 替换口、战后 `2.15 s` 化光安息消散、`HM_TreasureVault` 真结局秘宝库去遮挡发奖。
5. **暂停交接（下个会话继续，详见 [Backlog.md](../../Backlog.md)）**
   - 装备「秘陵祭卫重铠（`PriestessGuardSet20261222`）」暂停于 **Stage 1 Blender 5.1 高模精修母版 V3**（`3,394,534` 面 / 416 件 / 5 独立可拆组件，源码 `Tools/PriestessGuardSet/HighPolyV3/`），已将未过审初版 V2.1 `60` 份 `415.47 MiB` `.uasset` 清出 `AlwaysCook` 并移入 F 盘 `trash`。
   - 怪物 Phase 3A「祭师守卫」（待装配重铠替换密室 `AChainWatcherMonster` 占位）、Phase 3B 隐藏最终 Boss「黑暗大祭师」（替换王庭 `TrueEndingBossPlaceholder`）及前序 2 个事件（`thornWheelbarrow` / `gargoyleFountain`）正式选项表留待下个会话。
6. **2026-12-22 终轮收尾 5 项 P0 排雷**
   - 清出未过审 V2.1 `415.47 MiB` `.uasset` 出 AlwaysCook；补齐密室传送/返程远端客户端 `PC->ClientSetRotation(...)`；修复 `SM_HM_SpringRill_Water` `SetMaterial` + `ClearwaterRain::Apply` 遍历全 LOD 材质槽；修复 `AShadowWidowLord::Tick` 友军每 14 s SAN 脉冲与消散期非专服 `SacredAuraMesh` 显隐闪烁；对齐 `import_gargoyle_fountain_ue5.py`（3-LOD 水体）与 `import_leaf_vortex_vault_ue5.py`（`TC_EDITOR_ICON`）。

## 2. 验证状态与测试边界

- **已验证（本机离线编译与无头校验）**：
  - `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`、`OUR_STALE=0`（`Binaries/Win64/UnrealEditor-FPSGAME.dll` 时间戳 `2026-12-22 21:13:54`）。
  - UE 5.8 `-NullRHI` 全量资产审计：`UE_AUDIT_EXIT=0`（实测全部 `25` 份 StaticMesh〔5 Nanite / 20 合规 Non-Nanite〕、`8` 份关联材质、`9` 份贴图，零错误）。
  - 400 局 4 旗标组合无头压测 `pass=400/400, overlaps=0, dups=0, linkage_viol=0`；Phase 3C D3D12 5 视角与 22 项状态机全绿；`AlchemyManualFlowAudit` `121/121 PASS`。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、实机多人联机或打包游戏 EXE；历史实机自测与构建状态不代表远端单独树可直接编译或带资源运行）。

## 3. SKILL 知识沉淀

- 新增 [地牢剧情联动、游离密室、Boss 转友军助战与水渠多槽 LOD 规范](../../../skills/_shared/ue5-dungeon-random-event-workflow/references/dungeon-quest-vault-and-ally-boss-patterns.md)
- 新增 [药品设计图体系、配方锁态与多效 SAN 药水闭环参考](../../../skills/ue5-item-asset-workflow/references/alchemy-blueprint-and-san-potion-workflow.md)
- 更新 `skills/_shared/ue5-dungeon-random-event-workflow/SKILL.md`、`skills/ue5-dungeon-random-event-workflow/SKILL.md`、`skills/ue5-item-asset-workflow/SKILL.md`
- 更新 `skills/ue5-multiplayer-netcode/SKILL.md`（新增第 48 条工程铁律）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补充暂停/废案禁留 AlwaysCook 与多材质槽 LOD 运行覆写/脚本对齐门禁）

## 4. 同盘可逆清退归档（`HedgeMazeStoryCloseout_20261222`）

- 仅移入本会话产生的冗余/废弃 V1/V2.1 产物、`.blend1` 备份、一次性 Work 探针与日志、一次性 QA/Inspect 截屏脚本、全部审片/检测截图及被替代 V1/V2 概念图；**全部最终认可的 UE 正式包、可编辑 `.blend`/FBX/PBR 源件、回退备份（`Before/SM_HM_A40_Bank.uasset`）、导入回执、以及下个会话待审的 V3 概念/三视图与 HighPolyV3 工程/3 张审片总板均原位保留**。
- **同盘移入 `trash/` 不释放磁盘空间（`freed_disk_bytes=0`）**：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/HedgeMazeStoryCloseout_20261222/`：`65` 文件（`11.30 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/HedgeMazeStoryCloseout_20261222/`：`348` 文件（`1,900.17 MiB`）
  - **合计**：`413` 文件（`1,911.47 MiB`），`skipped=0`，`empty_dirs_removed=64`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/StorageLayout/HedgeMazeStoryCloseout_20261222/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式包（`/Game/Dungeons/HedgeMaze/{ThornWheelbarrow,GargoyleFountain,WitheredLanternTrough,LeafVortexVault,SunkenSpringIris,SpringRill,PlanA40/Meshes/SM_HM_A40_Bank}`、`/Game/Items/MagicScroll/Woven/MI_AlchemyGreen`、`/Game/Items/Consumables/PotionTiersV1/SM_Potion_CalmingIncense_*`、`/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_SacredTealOverlay`、`/Game/Building/AlchemyManual20261221/Textures/T_Alch*`、`/Game/ColdSteelData/Icons/*`）及 `F:/FPSGAMEData/ArtProduction/SourceAssets/` 终稿可编辑源仅留存本机 F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次在干净隔离索引上基于 `origin/main`（`059139c99`）精确提交本批 **100% 纯净自有源码、数据表增量、29 份终稿工具脚本、7 处 SKILL 与发布文档**；对本地工作站中叠加在其他未推送并行基线（如 `AlchemyManual V2`、`MineCavernRewardChest`、`DrownedNun`/`Loadbearer`、前序树篱随机事件）之上的共享宿主文件，遵循 `WORKFLOW.md §7 / §8` 不直接整档覆盖 `origin/main`，其完整工作站归属与复核边界登记于 [Integration/order.json](Integration/order.json)（均已在本机 `D:/FPS3D/FPSGAME` 完成 `BUILD_EXIT=0 / OUR_STALE=0` 编链验证）。
