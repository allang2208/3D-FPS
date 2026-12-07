---
name: ue5-clothing-workflow
description: FPSGAME 玩家服装制作、上衣裤装衔接、扎腰、腰臀覆盖和裤靴搭配的本机维护源入口。
---

# 玩家服装与搭配

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

读取 [玩家服装维护源](../_shared/ue5-clothing-workflow/SKILL.md)。工程生产入口、配方与交付范围见 [腰部衔接工作流](../../Docs/Characters/garment-waist-workflow.md)。共用规则在个人技能目录维护，不叠加旧镜像；跨机器交付时须另行导出依赖。 为什么：个人目录不随工程仓库传输，明确依赖可避免换机后入口失效。

- 腰带作为独立槽位接入、男女腰臀包络和侧挂箭袋，读取 [腰带与箭袋](../ue5-item-asset-workflow/references/belts-and-quivers.md)。 为什么：「腰带与箭袋」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 女体独立领口的头身表面、内折边及 LOD 配对见[ST6 女性领口](references/st6-female-collar.md)。 为什么：不同几何与变形需求需要不同制作路线，统一套用面数或生成参数会损失有效细节。

- 连续工装上衣腋下体素桥撕裂修复（+46° 外展重裁、`|X| < 13.5 cm` 领口护栏、`boundary_loops == 3` 门禁与内层 `BodyMesh` 槽位遮罩），见[连续工装腋下修复](references/workwear-armpit-abduction-repair.md)。 为什么：A-pose 体素化粘连与领口误切会在抬臂动作反复暴露为腋下漏空。

- 处理板甲关节、世界袍摆、本人投影、房间镜像、封闭盔遮罩或套装图标与拟音时，读取[板甲定型、隐藏投影与房间镜像](references/heavy-armor-cloth-visor-and-icons.md)。

- 制作或优化移动长裙/袍摆类 NPC（防腿部穿模三层方案 A 布料 + `TG_LastDemotable` 连续下摆包络 + LOD0/URO/NoRayTracing 协同）时，读取[移动长裙 NPC 零穿模三层防线](references/moving-npc-skirt-cloth-and-hem-envelope.md)。为什么：避免仅靠硬调距离导致首帧弹飞、漏设 `VillageResident.NoRayTracing` 引发 245k 顶 RT BLAS 泄漏，或布料半径跨过 14 m URO 阈值产生帧间抖动。

- 制作或改造重装战术五件套、Meshy 重甲左手系法线校准、透明防爆面罩（12 通道 `MFC_*` 自适应下巴带 + 1P 零贴图玻璃层）、现实瘦身作战靴/精干塞靴显式安全 LOD（`BBOX_GATE <= 0.60 cm`）及 3P 腰带分衣路由时，读取[重装战术甲、瘦身靴/塞靴、防爆面罩与腰带路由](references/tactical-heavy-armor-boots-visor-and-belts.md)。为什么：防止 Meshy 反面法线发黑、自动减面引发裤/靴 LOD2 炸面尖刺、36 张贴图常驻显存膨胀与腰带跨甲穿模。
