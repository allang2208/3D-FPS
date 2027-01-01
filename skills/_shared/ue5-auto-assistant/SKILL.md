---
name: ue5-auto-assistant
description: UE5 任务入口。用户未指定技能或涉及引擎模块时，选择对应领域流程；已有明确领域技能时直接使用，不重复路由。
---

# UE5 任务入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 以含 `FPSGAME.uproject` 的当前工程根为准，先读 `Docs/Production/README.md` 和 `WORKFLOW.md` 第 4.1 节。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

为 FPSGAME 做增量备份时，先把本批文件写进独立快照，并从备份端重新读取、核对内容。确认后只更新本批覆盖的索引条目，再将更新后的索引收进同一快照并核对最终版本。工程技能和用户安装的技能在还原清单中分别登记目的目录。

遵守用户全局规则：默认后台制作、必要构建与落盘；不主动测试或跨对话协调。构建和资产操作按需读取[后台开发与接入规则](references/editor-open-development.md)，同一任务不重复读取。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。

按实际目标选择一个主要技能，跨领域时补充确有必要的参考，不向用户输出路由 JSON 或要求用户记住技能名。 原因：用户给的是任务目标，内部技能路由应减少操作负担而非成为额外输入格式。

| 任务 | 技能 |
| --- | --- |
| 枪械、近战、枪匠、ADS | [武器](../ue5-weapon-workflow/SKILL.md) |
| 第一人称动作、抓握、手套衣袖 | [手臂动画](../ue5-fps-arms-animation/SKILL.md) |
| 玩家服装、上衣裤装衔接、扎腰与裤靴搭配 | [服装](../ue5-clothing-workflow/SKILL.md) |
| 怪物、骨架、AI、布娃娃 | [怪物](../ue5-monster-workflow/SKILL.md) |
| 生成或制作模型、精确机械接口 | [模型制作](../asset-model-workflow/SKILL.md) |
| 药水、材料、包装、图标 | [物品](../ue5-item-asset-workflow/SKILL.md) |
| 技能、施法、修炼 | [魔法](../ue5-skill-magic-workflow/SKILL.md) |
| 烟火、水花、毒血、冷雾 | [流体特效](../ue5-fluid-vfx-workflow/SKILL.md) |
| 天气与昼夜 | [天气](../ue5-weather-workflow/SKILL.md) |
| 冷钢 UI、UMG、Slate | [UI](../ue5-ui-umg-slate/SKILL.md) |
| C++ 玩法 / Blueprint 图 | [C++](../ue5-cpp-gameplay/SKILL.md) / [蓝图](../ue5-blueprint-workflow/SKILL.md) |
| 存档、网络复制 | [存档与复制](../ue5-save-load-replication/SKILL.md) |
| 拾取、生成、交互 | [世界交互](../ue5-world-interaction/SKILL.md) |
| PCG、建筑、地面 | [建筑](../ue5-pcg-building/SKILL.md) |
| 模块边界 / 故障排查 / 性能与打包 | [架构](../ue5-architecture/SKILL.md) / [调试](../ue5-debug-validation/SKILL.md) / [性能](../ue5-performance-packaging/SKILL.md) |

- 需要按 RenderCore、AIModule、AssetRegistry 等模块精确查找时，读取[模块映射规则](../ue5-module-router/ROUTING.md)和其中 CSV；没有模块名时无需加载整表。 原因：「模块映射规则」记录该任务的专属入口和边界，按主题引用可避免另写一套相互冲突的步骤。
- FPSGAME 功能涉及 HUD、属性读取、灯光、模型或纹理加载时，读取[性能开发约束](../ue5-performance-packaging/references/fpsgame-performance-development.md)。这不授权额外采样或测试。
- 专用工具能完成任务就直接使用；只有动态依赖、批处理或专用工具不足时才组合脚本。工具名和参数以当次可用 schema 为准。

维护技能或引用历史参数时，读取[维护源与历史资料约定](references/skill-maintenance.md)。

修改 FPSGAME 共用 `player_body.json`，或恢复/发布第三人称动作、身体和头部装备时，读取[共享玩家配置与发布](references/shared-body-config-publication.md)。保留其他动作入口，区分本地接入与 Git 推送。 原因：重建需要真实的上游输入及先后顺序，仅保留最终输出无法恢复可编辑制作链。

- 涉及编辑器内脚本的写法与排障纪律（2026-09-23）时，读取[编辑器内脚本的写法与排障纪律（2026-09-23）](references/editor-script-discipline.md)。

- FPSGAME 的 SSD、DDC、Content 联接与恢复留存整理，读取 [项目存储与目录联接](references/project-storage-junctions.md)。

丘陵高度场、道路与森林 PCG、地表及林雾制作，见[户外地编](../ue5-landscape-authoring/SKILL.md)。
