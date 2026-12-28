---
name: ue5-landscape-authoring
description: FPSGAME 户外地编构建入口，用于丘陵景观、道路景观、河流湖泊景观、平原/草原景观（Plains-R6-Standard-v1.0）、高度图、地表衔接、森林与草原 PCG 分层、野花防闪与林雾。按主题定位制作源、地图组件和恢复版本。
---

# FPSGAME 户外地编

**第一条　文件落盘与引用。** 先从[制作目录与功能索引](../../Docs/Production/README.md)找到本功能，再按[存储分配与文件操作边界](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作目录。工程资产使用 `/Game/...` 包名，制作脚本相对工程根或已配置的制作源根寻址。交付在同一功能条目登记实际位置与恢复版本。

**装饰物准入与路缘/小件全清单门禁（用户确定，2026-12-22）。** 严禁擅自向营地、据点或路缘添加未经用户点头同意的程序化低模装饰物（如简模草丛、盆花、低模杂草片或凑数小摆件）；无可靠高精度管线（Meshy、Colab Direct3D、项目正式 Megaplants/高精度库）且未经商量确认的一律不放。出场景搭建清单时，**路缘装饰、植被与小物品装饰必须与主体建筑一并列入清单**并注明资产来源，经用户同意后再落模摆场。

本工程实践见[树篱迷宫的门墙衔接、叶簇分级和落叶堆积](references/hedge-seams-and-foliage.md)。

按[标准地编流程](../_shared/ue5-landscape-authoring/SKILL.md)选择改动范围。整地、接路和材质按[高度场、道路与地表](../_shared/ue5-landscape-authoring/references/terrain-and-surfaces.md)施工。种植、树林装饰、雾气、联机或性能按[生态组合与光照](../_shared/ue5-landscape-authoring/references/ecology-and-atmosphere.md)施工。

## 本工程的入口与依据

- 复用录像中的搭建方法，先查[逐章时间码与原始资料](../../Docs/Production/HillsForestPathStudy.md#按视频定位)。原创高度图、作者测试图和正式地图分别登记在[高度图制作记录](../../Docs/Production/HillsForestPathStudy.md#fpsgame-独立制作的丘陵高度图)。
- 以[四主题操作说明](../../Docs/WorldGeneration/hills-landscape-themes.md)、[主题注册表](../../Tools/WorldGeneration/ForestVillage/landscape_themes.json)和[制作与校验入口](../../Tools/WorldGeneration/ForestVillage/landscape_themes.py)决定写哪个组件（`丘陵景观` / `道路景观` / `河流湖泊景观` / `平原景观·草原景观`）。生态层、分页及组合示例见[林地 PCG 分层](../../Docs/WorldGeneration/forest-village-ecology.md)。
- 复用草原标准主题（`Plains-R6-Standard-v1.0`）、搭建 0–1,080 m 双层草海、处理有机生态交界、根治 UE 5.8 野花 TSR 闪动/模糊、二次开发 Megaplants 阔叶树或修复木桥骑马碰撞，读[草原标准主题与野花防闪规范](references/plains-grassland-and-anti-shimmer-standard.md)。
- **新导入或接入任何可砍伐乔木**（普通静态树、Megaplants Nanite Assembly 树、骨骼树），必须按[可采伐树木导入、真几何截断与生态重生标准流程](references/harvestable-tree-truncation-standard.md)走完 `Export → Blender 几何截断(max(0,MinZ)+42cm)+年轮封盖 → UE5 入库(SM_CutStump/SM_CutUpper/DA_TreeCut+保留 Nanite 装配) → ForestStaticTreeHarvest 注册` 闭环，并排查装饰枯木/树桩顶部闭合度。
- 做出可行走的凹凸，参考[路床残差](../../Docs/Production/HillsForestPathStudy.md#trail-cover-r21)、[自然地表起伏和水坑](../../Docs/Production/HillsForestPathStudy.md#hill-relief-pools-r28)、[村墙及山脚等高线](../../Docs/Production/HillsForestPathStudy.md#village-loess-r32)。露岩与碎石分用[岩壁和岩架](../../Docs/Production/HillsForestPathStudy.md#cliff-exposure-r35)、[坡脚堆积](../../Docs/Production/HillsForestPathStudy.md#cliff-talus-r36)。
- 地表表现按[默认 B full 和全图草皮](../../Docs/Production/HillsForestPathStudy.md#continuous-meadow-r26)、[R27 细叶草替换](../../Docs/Production/HillsForestPathStudy.md#fine-meadow-r27)、[落叶随机边缘](../../Docs/Production/HillsForestPathStudy.md#road-leaf-edges-r34)复用。照明与时段按[林雾实装参数](../../Docs/Production/HillsForestPathStudy.md#forest-mist-r22)。
- 联机与运行成本参照[正式图审查记录](../../Docs/WorldGeneration/forest-village-network-performance.md)。涉及角色档案、采伐或世界时钟时沿用现有权威实现。
- 修复装饰悬空、样板大石缺失或分析用户导出的 F6 文件时，读[参考装饰和 F6 工作流](../_shared/ue5-landscape-authoring/references/ecology-and-atmosphere.md#从参考林地扩展装饰)。本工程的两机位数据、春草 mip 查证与布光取舍见[城镇与城门性能对照](../../Docs/WorldGeneration/forest-village-f6-town-gate.md)。

- 改动村内地基、路肩和林床斑块，见[村内改址与林床点缀](../_shared/ue5-landscape-authoring/references/terrain-and-surfaces.md#村内改址与林床点缀)。按需参考[村庄交付复查](../../Docs/WorldGeneration/village-delivery-review-20261125.md)。

修改扫描泥路的实物尺度和车辙裁剪，见[村外道路的扫描材质](../_shared/ue5-landscape-authoring/references/terrain-and-surfaces.md#村外道路的扫描材质)。迁移 Nanite、流送或核对客机树木与地面，见[迁移林图的渲染和联机预算](../_shared/ue5-landscape-authoring/references/ecology-and-atmosphere.md#迁移林图的渲染和联机预算)。

丘陵/村庄预设质量 CVar 分级、VSM 阴影/灯具滞回预算、远景夜灯接地剪影及林带 ISM/骨骼性能优化规范，跨参[温带丘陵与村庄性能优化规范](../ue5-performance-packaging/references/hills-village-gpu-hud-perf.md)。

外围据点洞口封堵纯黑凹凸零反光岩壁（`Specular=0` + BC5 `UnpackNormalMap` UDN 三向法线）、M 键大地图 `MapRoadPaint` 黄色道路重烘、据点 Nanite 准入及 UE 5.8 无头命令小工具陷阱，读[外围矿洞纯黑岩壁、Nanite 与大地图道路重烘规范](references/outpost-adit-rock-nanite-and-worldmap-bake.md)。

外围据点三驾货运马车 ~18:00 错峰时刻校准、酒馆三车位停靠净空、60 fps 上下车动作、车尾双人搭乘座舱尺寸及刚性马车全量 Nanite 准入规范，读[外围据点货运马车错峰时刻表、酒馆三车位停靠与 Nanite 规范](references/outpost-wagon-schedule-bay-and-nanite-standard.md)。

丘陵全路网无直切接缝 POM/高度图凹凸（`RoadVerge-R58`）、半埋碎石集群与零 WPO 路缘杂草、全境封锁式村庄接地与 `FHardKeepoutGuard` 空间叙事、路灯 `5→1` 单组件 Nanite 化及 UE 5.8 `DeferredDecal` 投影 UV 规范，读[丘陵道路无接缝凹凸、半埋碎石杂草与全境封锁式村庄接地规范](references/hills-road-verge-and-village-division-standard.md)。

野外据点五档距离休眠与马车通勤（`OutpostLifecycle.h`）、多台地双态损毁/修复门控、零空气墙 1:1 楼梯碰撞、九点旋转接地、等高线无缝过渡、FBX Interchange 尺度防线及 Nanite `0.25` 回退面与冶炼新产物全链路核查，读[野外据点五档距离休眠、双态损毁/修复、零空气墙楼梯与九点接地规范](references/outpost-dual-state-lifecycle-and-sulfur-mine-standard.md)。
