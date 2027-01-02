# 丘陵进图核心就绪闸门、空闲感知持续流送、远距驻留回收与酒馆傍晚 F6 性能规范

沉淀自 `TavernGpuVramPerfOpt20261205`、`RuntimeResidencyOpt20261206`、`ProactiveIdleStreaming20261206`、`HillsLoadingOpt20261206` 与 `TavernEveningAndWagons20261206`。适用于开放世界大地图入场调度、装备/技能/遭遇前瞻加载、远距营地/NPC 显存回收及高密度城镇建筑 F6 治理。

## 1. 进图 100 m 核心就绪闸门与带宽仲裁

1. **禁止未就绪提前放行加隐形空气笼**：早期 8 块教堂壳早放（`fps.Hills.ChapelEntranceEntry=1`）虽快进场，但玩家会在空气笼内罚站数十秒。正式策略关闭早放，在加载遮罩下保持 `s.AsyncLoadingTimeLimit=12 ms`、`s.LevelStreamingActorsUpdateTimeLimit=6 ms` 与 `PumpForestEntryWork=10 ms` 直至落点 100 m 核心可交互区域完全就绪（`bSurfaceReady=true`）后再撤幕放行。
2. **严格优先级队列与入场带宽让渡**：`UHillsBackgroundStreaming` 按 `VillageLevel > Settlement > Outposts > Harvest > Scenery > Roster` 严格出队，`bSurfaceReady` 前禁止 `Scenery/Roster` 抢占槽位；`UProactiveStreamingSubsystem`、`UWeaponOwnershipPreloadSubsystem` 与 `FPlayerSkillPreparation` 在 `bSurfaceReady` 前自动让渡带宽并暂停空闲提速（并按世界上下文过滤多 PIE `PreLoadMapWithContext`）。
3. **消除入场隐藏同步阻塞**：设施（仓库/工坊/风车/裁缝台）避免 `BeginPlay` 散落 60+ 次同步 `LoadSynchronous`，统一并入 `Structures.VillageFacilities` 异步队列；`StepVillageBinding` 合并墙脚/门状态多次重建为单次；撤幕严格按「先置 `HitTestInvisible` → 卸载 Overlay → 恢复输入捕获」顺序并保留输入卡死看门狗；`FPSFXAssetPreparation` 对长时间卡编的 Niagara（如 `sanctuaryDomain`）做强制重编升级兜底。
4. **外围重营地拆离距离流送子关卡**：远离落点且非核心天际线的独立营地（如伐木场 `235/270 m` `L_ForestLumberMill`、女巫小屋 `340/375 m` `L_ForestWitchHut`）拆为独立距离流送子关卡，并在任务/刷怪子系统补充子关卡未加载禁刷怪守卫；近距天际线或含大量联机复制交互件的建筑（如 197 m 高崖天文台）保留主关卡。

## 2. 空闲感知永不停滞流送与前瞻预加载

1. **五通道优先级 + 永不归零节流**：`UProactiveStreamingSubsystem` 维护 `Immediate > OwnedEquipment > LearnedSkills > UpcomingEncounter > IdleReserve` 五通道并按分组引用计数驻留。综合 Slate 交互、`InputKey` 与角色战斗态判定空闲（`fps.Streaming.IdleThresholdSec=2.0`）：活跃期低批量平滑流送（`2 / 0.22 s / 1 in-flight`）、慢帧（`>42 ms`）降档至 `1 / 0.45 s` 但**永不停载**、无输入空闲动态提速（`6 / 0.06 s / 2 in-flight`），并设物理内存余量门禁（`1536 / 2560 MiB`）。
2. **前瞻触发而非遇敌卡顿**：
   - **怪物**：统一走 `MonsterPreloadRegistry` 单一源清单；出征面板打开即预热（未出发关闭 `45 s` 后回收）、接近传送门 `1600 cm` 与矿洞事件节点 `BeginPlay` 预加载、入夜前 `180 s` 预热夜袭池；解除重型怪物 CDO 构造期 `ConstructorHelpers` 启动硬加载，改为真实例按需加载并跳过 CDO 与 `NM_DedicatedServer` 纯视觉资产。
   - **已学技能与拥有武器**：学会技能即经 `LearnedSkills` 通道加载（避免等施法时卡顿，未学技能严禁开局热载）；获得或改装武器由 `UWeaponOwnershipPreloadSubsystem`（合并防抖 `0.20–0.35 s`）自动加载模型、已装配件、专属 VFX/SFX 与对应 `FPSBodyClipGroups` 动作簇（`player_body.json` 拆为 `Core` + 7 武器族 + `Rest`，禁止启动钉死未持武器与全量前握把动作）。

## 3. 运行时远距资源释放与显存泄漏防线

1. **营地 NPC/马车统一三段驻留**：采用 `145 m` 异步预热 → `125 m` 绑定渲染 → `155 m + 12 s` 滞回卸载释放 SK/Groom/SkinCache/Anim/工具/VFX/音频并将休眠 Tick 降频至 `0.25–0.50 s`；绑定 Groom 前必须先置 `SkinCacheUsage=Enabled` 再 `SetSkeletalMeshAsset` 并锁定 LOD0 防发丝漂移；必须保留 `!bHasView`（无头离屏渲染）与交互对话/乘车保底。
2. **杜绝常驻泄漏点**：运维子系统不保留永久 `AssetPreload` 钉死，据点清剿/修复完成后取消任务怪与音频预载句柄；NPC 释放外观须同步清空 `AnimationData.AnimToPlay` 与 `AnimInstanceClass`；UI/缩略图 RT（炼金手册、建筑预览）关闭或折叠空闲 `20 s` 后显式调用 `ReleaseResource()`；非地牢地图必须维持 `TransitLoadingSubsystem::TickResidency()` 防流纹理锁死 85% 显存池；黎明按 `fps.Hills.ReleaseNightRaidRosterAtDawn=1` 释放夜袭 47 怪种池；`DefaultEngine.ini` 开启 `gc.TimeBetweenPurgingPendingKillObjects=30.0` 与 `s.ForceGCAfterLevelStreamedOut=True`。
3. **村庄建筑室内休眠与动态组件安全回收（`2027-01-02`）**：高密度建筑（风车/酒馆/商铺）遮挡内部摆件交由 `UVillageBuildingBudgetSubsystem` 按玩家临近才建、远距滞回休眠释放；动态重建的运行时组件必用 `MakeUniqueObjectName` 并在销毁前先调 `RemoveInstanceComponent()` 再 `DestroyComponent()`，异步流送必须保存 `FStreamableHandle` 并在卸载或二次触发前取消，杜绝 GC 前重名碰撞与回调叠生成双份摆件；非核心半透/叠加世界 VFX 静态网格（如树篱迷宫入口能量球 7 层特效网）显式设 `SetVisibleInRayTracing(false)` 剔出 HWRT TLAS。

## 4. 酒馆傍晚 F6 GPU/CPU 治理与近距防切低模

1. **高密度城镇 HairStrands + SkyLight + HWRT 门禁**：
   - 全局关闭 HairStrands 硬件光追（`r.HairStrands.Raytracing=0` + 组件 `bVisibleInRayTracing=false`），Hair MSAA 锁 2×（须同步覆写 `Config/DefaultScalability.ini` `ShadingQuality@2/@3` 防被画质档覆盖回 4×），启用 `r.SkyLight.RealTimeReflectionCapture.TimeSlice=1`；
   - 剥离高面工人/研究员头模与身体动态 HWRT BLAS，按距剔除睫毛/发束并缓存高频面板恢复率（如 `ColdSteelStatusModel` 蓝/体恢复缓存），为布娃娃/软体死亡加 `8–10 s` 硬落定上限，拉车马匹启用固定骨架包围盒与 `0.05 cm` 高度死区根治 VSM 阴影缓存每帧失效。
2. **近距防切低模与 Nanite 池对齐**：
   - 可开合门窗、摆动招牌与门口近景非 Nanite 硬表面小件锁定 LOD0；
   - 严禁为已切换 Nanite 的主建筑（如 `SM_InnFacade_PolishV3`）绑定低模 `VillageExteriorDetail` 外观代理，并将 `r.Nanite.Streaming.StreamingPoolSize` 提升至 `640 MiB` 防大体积 Nanite 建筑在近距簇池降级糊模；
   - 批量不透明静态资产转 Nanite 后，须同步校验并开启所有绑定母材（含运行时覆写材质）的 `used_with_nanite=True`，并淘汰热路径上的全内存 `TObjectIterator`。
