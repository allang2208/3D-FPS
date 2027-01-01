---
name: ue5-performance-packaging
description: UE5.6-UE5.8 performance budgeting, regression diagnosis, and packaging readiness. Use for FPSGAME hot-path, HUD, asset or streaming performance constraints, frame-time analysis, PIE performance work, and packaging readiness.
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

FPSGAME 共享编译耗时按[构建队列说明](../../Tools/Build/README.md)拆成等待、预读、编译和链接。使用回执区分合批复用、零动作和实际编译。全量目标的操作数不能直接当成每分钟 C++ 编译数。不要为提速绕过运行锁。

废弃设施出现进房卡顿、异步预载尖峰、显存迁移或非 Nanite 阴影队列溢出时，先读[分房调度、同机位采样与阴影定位](references/facility-r15a.md)。

涉及动态特效网格与骨骼材质分段时，参阅[动态特效网格与骨骼材质分段](../_shared/ue5-performance-packaging/references/lords-encounter-lessons.md)。

FPSGAME 的构建目标遵循[工程规则](../../AGENTS.md)。日常开发按需编译 `FPSGAMEEditor`，独立游戏 EXE 和打包仅在用户明确要求时执行。

共用流程读取仓库发布快照：[ue5-performance-packaging](../_shared/ue5-performance-packaging/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

## 怪群 GPU 与区域提前准备

PIE、原工程与独立包性能对照，资源不全/无怪但帧率更高，或评估镜面捕获和袍摆求解开销时，先读[正式战斗负载与性能基线](references/runtime-baseline-equivalence.md)。构建成功和局部资源覆盖不证明场景等价。 为什么：重复读取、同步加载和无预算工作会直接进入游戏帧，复用现有调度可控制成本。

同量蒙皮计算突然变慢、玩家装备随怪群变慢或 F6 驻留采集，读 [共享输出缓冲归因](references/shared-skinning-buffer-diagnosis.md)。提前分摊区域刷怪初始化、控制准备池内存和主客机生命周期，读 [区域提前准备](references/area-spawn-preparation.md)。 为什么：「共享输出缓冲归因」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 骨骼装备多个 LOD 仍保持全精度时，读取[连续长靴与渲染 LOD](../asset-model-workflow/references/continuous-boots-and-render-lods.md)：检查独立策略、最终渲染数据和重导入口，不能从减面比例推算帧率。 为什么：不同几何与变形需求需要不同制作路线，统一套用面数或生成参数会损失有效细节。

城市街区的实例、碰撞代理、连续道路及距离剔除优化，读取 [几何成本与城市实例口径](references/scene-geometry-cost-and-lod.md) 和 [城市分区制作](../ue5-pcg-building/references/city-district-production.md)。 为什么：「几何成本与城市实例口径」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

调整温带丘陵的快速／完整入场、延迟加入或后台植被批次时，读取[进入场景前的资源准备](references/entry-resource-preparation.md)。 为什么：「进入场景前的资源准备」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

处理丘陵或废弃设施的入场等待、矿区子关卡抢占加载、主地图包拆分时，读[落点放行、后台调度与主地图拆包](references/forest-and-facility-entry.md)。

丘陵入场、自然 GC 后再次加入、导航批次和压草编译等待，读 [入场与 GC 资源生命周期](references/hills-entry-gc-and-join.md)。

地图已经就绪但完整加载仍停在界面时，见[纹理预算与输入放行](../_shared/ue5-performance-packaging/references/entry-resource-preparation.md#纹理预算与输入放行)。

## 温带丘陵与村庄 GPU / 光照 / 骨骼专项优化

开放世界丘陵预设分级切换、关闭 CAS VRS、半分辨率局部体积雾与雾袋封顶、VSM 时钟步进与路灯/火把滞回阴影预算、远景接地夜灯剪影及 NPC/马匹 URO/RT 代理规范，读取[温带丘陵与村庄性能优化规范](references/hills-village-gpu-hud-perf.md)。

外围据点（采石场/伐木场等）停泊载具零计算、动态缰绳/工具视锥裁剪、夜间静坐零物理射线快路径、玩家距离门控扫描及 `DefaultGame.ini` Cook 打包清单，读取[外围据点营地 CPU 与打包规范](references/outpost-camp-cpu-and-cook-hygiene.md)。

常驻 NPC 保持 `BLEND_OPAQUE` 仅在淡出窗口瞬态切换共享溶解主材质、禁止对 Meshy 头模执行 Blender `DECIMATE` 以及 8K 皮肤法线降尺瘦身规范，读取[NPC 常驻不透明材质、瞬态溶解与 8K 贴图瘦身规范](references/npc-opaque-dissolve-and-texture-slimming.md)。

大规模关卡/矿洞 `>=5,000` 面不透明网格全量 Nanite 覆盖（可行走面 `fallback_percent_triangles=1.0` 与组件/运行时覆盖材质 `bUsedWithNanite` 审计防打包棋盘格）、Meshy 100k 高模 4 凸包碰撞收敛（`CTF_USE_DEFAULT`）与水密单面化、以及 UE 5.8 无头真 Nanite 流式实拍（`-run=pythonscript -AllowCommandletRendering -d3d12` + `RenderCommandletCamera` 避免根页折纸），读取[大规模 Nanite 覆盖、Meshy 高模碰撞收敛与真 Nanite 无头实拍规范](references/nanite-rollout-collision-and-commandlet-qa.md)。

村庄商铺与高面长裙店员专项门禁：高面居民 NPC 必须同时添加 `"VillageResident.NoRayTracing"` 标签防 `UVillageResidentDetail` 在 18 m 内重启光追 BLAS，且室内 Chaos Cloth + LOD0 锁距须收紧在 `1150/1350 cm`（严格低于 `1400 cm` URO 阈值防冲突）；商铺静态投影件锁定 VSM `Rigid`、非实心陈设禁 RT/DF、漫反射补光禁 GI/反射，Nanite 转化须同步保存被借用不透明基础材质的 `used_with_nanite=True` 并豁免实镜与半透玻璃网格，详见[移动长裙 NPC 零穿模三层防线](../ue5-clothing-workflow/references/moving-npc-skirt-cloth-and-hem-envelope.md)与[村庄双态商铺规范](../ue5-pcg-building/references/village-shop-couture-and-display-garments.md)。

丘陵 100 m 核心就绪闸门与带宽仲裁、空闲感知永不停滞流送（`UProactiveStreamingSubsystem` / `MonsterPreloadRegistry` / 拥有武器与已学技能即预载）、远距营地/NPC/RT 显存回收及酒馆傍晚 F6（HairStrands HWRT/MSAA、SkyLight 分帧、门口 LOD0 锁与 Nanite 640 MiB 池）规范，读取[丘陵进图、空闲流送、远距驻留与酒馆性能规范](references/hills-streaming-residency-and-tavern-perf.md)。
