# 白崖深窟实机三轮精细打磨、空间水体音效、金色随机事件 #9–#10 与地图探索波纹逐级显影脉冲收尾归档（`QuarryCavernEventsCloseout20261209`）

本批公开 2026-12-08 至 2026-12-09 完成的「白崖深窟 (`L_QuarryCavern_Subject`)」三轮实机试玩打磨（10 项 + 8 项 + 水体/瀑布/Mantaflow 体积雾/钟乳石滴水 V2 + 4 项精修）、3D 空间水滴与瀑布环境音效、矿洞专属金色随机事件池 #9「喀斯特滴水石泉 (`karstMineralSpring`)」与 #10「矿灯暗号 (`lanternCode`)」、全地图探索事件自动开图与波纹由近及远逐级显影金色脉冲 VFX、联机/专用服/碰撞/Nanite 收尾排雷修复、4 项正式沉淀 SKILL 参考与退役清理摘要。

> **构建与验证状态**：最新 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-09 16:33:43`，`73,342,976 B`，`BUILD_EXIT=0`，`STALE=0`）；千种子全 10 事件矿洞专属洗牌袋自检全绿（`univ_dup=0 / excl_dup=0`、`karstMineralSpring` 仅绑定 12 间潮湿/溶洞小房）；双新事件道具 `SM_DungeonEvent_KarstMineralSpring`（`42,688` 面 Nanite）与 `SM_DungeonEvent_LanternCode`（`195,936` 面 Nanite）均实测 `nanite=True / convex_elems=4 / explicit_tangents=True`；`96` 帧实机 Slate GPU 离屏 GIF 与 9 帧关键进度联排图核验波纹由近及远逐级显影、白金轮廓蚀刻、通道流光与地标/标签分批浮现全绿；三轮实机精修与水体/水雾 V2 均通过 D3D12 无头实拍门禁；交互式双人 PIE 为 `runtime_tested=false`，待用户进 PIE 复验。

---

## 1. 公开交付范围

1. **白崖深窟三轮实机精细打磨、主题房/矿道精修、真水体/Mantaflow 水雾 V2 与女神像全途径复活**
   - `Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.{h,cpp}`、`MineCavernOreCluster.{h,cpp}`、`MineCavernPortcullisGate.{h,cpp}`、`MineCavernProgressionSubsystem.{h,cpp}`、`Source/FPSGAME/Monsters/FPSCombatHealthComponent.{h,cpp}`、`Source/FPSGAME/FPSGAMEGameMode.cpp`、`Content/ColdSteelData/mine_cavern_catalog.json`、`Source/FPSGAME/Production/{ProductionOreRocks,ProductionResource,ProductionTreeHealth}.{h,cpp}`、`Source/FPSGAME/Multiplayer/ColdSteelHarvestAuthority.cpp`、`Source/FPSGAME/UI/{ColdSteelProductionDrops,ColdSteelProductionTools}.cpp`：
     - **实机第一批 10 项修复**：流水与柔和去条纹反射 `M_CAV_FlowingCanalWater`；矿车四轮铁轨顶面 3D 贴合 `0.0 cm`；`T4/T5` 按 v3.1 锁相拼缝重做石砖地面；`T4` 世界空间 Z 严格向下流动瀑布；`T2/M3/T4` 等高线贴地浅水坑与出入水口、根治 `R11` 与后续房间淹水；`M4` 断桥坠渊即死（`KillFromAbyssFall` / `ClientAbyssDeathFeedback`）并回 `R8` 女神像前复活；`T5` 剔除沙袋并修复帐篷材质与结构；`C2_Close*` 补齐高度图碎石地面与门框封缝；`T3` 天井开口直连丘陵 `UDS/UDW` 实时天气系统（已优化缓存天气管理器指针，零每帧场景遍历）。
     - **实机第二批 8 项修复 + 水体/水雾/滴水 V2**：`T3` 删除木台与双坡道；`M4` 桥底崎岖岩石贴壁重塑；`T4/T5` 换回 `T_ChapelFlagstone` 青石底图叠加 v3.1 3-tap 六角去重复锁相拼缝；`T5` 复用 R8 认证写实石圈火塘/炖锅/双层 3D 体积活火；地牢全途径死亡统一经 `MarkControllerForGoddessRespawn` / `ConsumeCavernGoddessRespawnTransform` 回 `R8` 女神像复活（多人 5 槽位扇形防叠人与 `ECC_WorldStatic` 地面探测）；`T2` 升级为纯法线涟漪 + `NS_CAV_T2_StalactiteDrips` 3 发射器重力滴水/微溅/湿雾；`T4` 升级为 2 槽绕墩瀑布 `M_CAV_T4_WaterfallCataract` + 冲击白沫 + Blender Mantaflow 8×8 体积水雾 `NS_CAV_T4_WaterfallImpactMist`；`R11→R12` 与 Boss 入口水密岩壁封喉（`0/216` 零漏空）。
     - **实机第三批 4 项修复**：`T5` 悬空歪木架改为四腿落地加固储物架并精修双座敞篷帐篷垂坠褶皱与绳束；`R12` 淘汰旧矩形水面改为沿地形 BVH 贴合的完整弧形环绕流动水渠（`488/488` 零干缝）；`T3` 天井 360° 全部 `68/68` 支撑木逐根射线延长嵌壁加切石牛腿与铁靴（避让 `25/25` 闸门净空）；全地牢彻底淘汰立方体白碎石并升级 3 变体自然岩裂灰碎石（`+0 MB` 显存复用材质）。
2. **白崖深窟 3D 空间水体环境音效（`QuarryCavernAudio20261208`）**
   - `SourceAssets/QuarryCavernAudio20261208/{compose_cavern_water_audio.py,import_cavern_water_audio_ue5.py,verify_cavern_water_audio_ue5.py,provenance.json}` 与 `MineCavernDungeonGenerator.cpp`：
     - `T2` 钟乳石大溶洞接入 4 组无重复随机混播滴水声（`SC_CAV_T2_StalactiteDrips_RandomMix`）与空间衰减；`T4` 水渠瀑布房接入 `T4_Waterfall_B_HiddenCavernCascade` 选定母带（`S_CAV_T4_AqueductWaterfall`）3D 循环衰减（专用服零音频组件开销）。
3. **矿洞专属金色随机事件池 #9–#10 与收尾联机/性能加固**
   - `Source/FPSGAME/Dungeons/{DungeonAttributeCheck,DungeonEventPoolRouter,DungeonRandomEventNode}.{h,cpp}`、`Content/ColdSteelData/status_effects.json`、`Source/FPSGAME/UI/{StatusEffectIconPainter,StatusEffectsComponent}.cpp`：
     - **#9「喀斯特滴水石泉 (`karstMineralSpring`)」**：V6 高精流石拱廊 + 13 根多层次钟乳石 + 拼板旧橡木水勺/锻铁/三股麻绳木桩（`42,688` 面 Nanite / 4 凸包 / `explicit_tangents=True`）+ `SingleLayerWater` 同心涟漪水面（关闭 HWRT 与 Nav 影响）；绑定 12 间潮湿/溶洞过渡小房（`bIsWetKarstRoom`）；接入双状态卡【泉润清心 (`karstSpringVitality`)】【寒泉滞息 (`karstSpringChill`)】。
     - **#10「矿灯暗号 (`lanternCode`)」**：用户 Meshy 信号灯桩（`195,936` 面 Nanite / 4 凸包 / `explicit_tangents=True`）拆出槽 1 独立零 CPU Tick HLSL `· · · —` 摩斯脉冲灯罩，与信标 `SignalActive` 状态联动熄灭；分支覆盖感知破译（+3 层地图探索）、力量扳动信号杆、顺光探路（失败伏击）与离开。
     - **收尾审计 P0 联机/性能修复**：修复 Listen Server 客机完成共享事件时主机本地 `MarkCompletedLocally` 未同步熄灭信标/灯罩与开盖动画的缺陷；为 `SetBeaconActive` 补齐 `NM_DedicatedServer` 零 MID 防护；为 `SpringWaterMesh` 与 `BeaconPillarMesh` 关闭冗余 HWRT 与导航开销；修复两件新事件静态网格简碰与显式切线并回写导入脚本。
4. **全地图探索事件自动开图与 V2 波纹由近及远逐级显影金色脉冲 VFX**
   - `Source/FPSGAME/UI/{ColdSteelDungeonMap,ColdSteelGameMenuWidget,ColdSteelWorldMapData,SColdSteelWorldMap}.{h,cpp}`、`Source/FPSGAME/FPSGAMEPlayerController.{h,cpp}`、`Source/FPSGAME/Dungeons/DungeonAttributeCheck.{h,cpp}`：
     - 所有附带 `RevealMapDepth > 0` 的地图探索事件结算后，触发玩家先 `CloseDungeonRandomEvent()` 再自动打开矿洞地图（队友仍静默揭雾不抢焦点）。
     - V2 波纹驱动逐级显影：`RevealNodesByDepth` 记录 `NewlyRevealedNodes` / `UpgradedFromAdjacentNodes` / 真实步行网格径向距离 `NodeCenterDistCm` / `MaxWaveRadiusCm`；`BuildMineSilhouettePixels(..., PrePulseMask)` 生成脉冲前基础剪影；`SColdSteelWorldMap` 以 `48×48` `FSlateDrawElement::MakeCustomVerts` 径向顶点遮罩随波前实时由近到远揭开新矿室、同步蚀刻白金前沿轮廓与推进通道流光并按距分批浮现地标/标签；新增 `PlayedScoutPulseLayout` 修复多局重进漏播；配套 `CaptureMineScoutPulseGifFrames` 无头 Slate GPU 96 帧验证入口。
5. **可复用离线工具链、沉淀 SKILL 与退役清理摘要**
   - `Tools/WorldGeneration/QuarryCavern/`（3 批实机打磨/水雾 V2/门封/R12 弧形水渠与天然碎石制作/安装/D3D12 验收脚本，及 `UniversalEvents/` 下 `karstMineralSpring` 与 `lanternCode` 的 Blender/UE5 导入/D3D12 与 GIF 验收脚本）。
   - 更新 4 项 SKILL 参考：
     - `skills/ue5-ui-umg-slate/references/dialogue-overhaul-and-mine-warfog-map.md`
     - `skills/ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md`
     - `skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md`
     - `skills/ue5-performance-packaging/references/nanite-rollout-collision-and-commandlet-qa.md`
   - `cleanup-summary.json`：记录本次同盘归档至 `trash/QuarryCavernEventsCloseout20261209/`（D 盘 `31` 文件 / `31.93 MB` + F 盘 `184` 文件 / `164.49 MB` = 共 **`215` 份 / `196.42 MB`**，移除 `15` 空目录，逐文件 SHA-256 读回校验 **`0` 错**）。

---

## 2. 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产与 48 kHz/24-bit WAV 母带遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机（`F:/FPSGAMEData/Content/Dungeons/UniversalEvents/` 含 `SM_DungeonEvent_KarstMineralSpring` / `SM_DungeonEvent_LanternCode` 及材质贴图、`F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/QuarryCavern/` 含三轮精修房间/水体/Mantaflow 水雾/钟乳石滴水/3D 水体音效、`F:/FPSGAMEData/Content/GameMaps/Design/L_QuarryCavern_Subject.umap`、`SourceAssets/QuarryCavernAudio20261208/{FinalMasters,Raw}/`）。
- 全部可编辑制作源（Blender `.blend`/`.fbx`、用户 Meshy 原始 `.glb`、2K PBR 贴图与 CC0 音频源）完整保留于本机 `F:/FPSGAMEData/ArtProduction/` 与 `D:/FPS3D/FPSGAME/SourceAssets/`；3 份量化回执 JSON 与逐文件退役 SHA-256 清单保留于本机 `F:/FPSGAMEData/ArtProduction/StorageLayout/QuarryCavernEventsCloseout20261209/`；NAS 备份待归档。
