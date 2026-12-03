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

- 重甲法袍下摆零穿模 Chaos Cloth（方案 A 椭圆内切双胶囊 + 胯甲投影同权锁定 + 原生 Backstop 止回 + 18–22 m 滞回启停）、封闭头盔 1P 程序化遮罩与高倍镜实时挖空过渡、暗金属目录 PNG 图标双端迁移与联机 Debuff/拟音边界，见[重甲下摆、封闭头盔遮罩、标准图标与联机边界](references/heavy-armor-cloth-visor-and-icons.md)。 为什么：重甲长摆与闭面盔涉及物理布料、1P 光学过渡、暗钢图标偏色与多人客机同步四类高频坑点，集中沉淀可避免后续新套装重复返工。
