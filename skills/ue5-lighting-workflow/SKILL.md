---
name: ue5-lighting-workflow
description: FPSGAME UE 5.8 光源标准与性能优化入口。覆盖无刺眼近亮远暗距离衰减、昼夜与雨天曝光闭环、IES/伪体积光锥、联机与专用服安全约束及 D3D12 无头实拍验收。
---

# FPSGAME 光源标准工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

废弃设施出现 VSM 警告时，按[非 Nanite 标记队列与物理页的区分方法](../ue5-performance-packaging/references/facility-r15a.md#分清阴影警告)检查投影体和实际运行代理，保留局部光与材质效果。

共用流程读取仓库发布快照：[ue5-lighting-workflow](../_shared/ue5-lighting-workflow/SKILL.md)，代码索引与全部 CVar 表见 [lighting-code-map-and-cvars.md](../_shared/ue5-lighting-workflow/references/lighting-code-map-and-cvars.md)。

- 关联技能：昼夜时钟与天气见 [ue5-weather-workflow](../ue5-weather-workflow/SKILL.md)，通用性能底线见 [ue5-performance-packaging](../ue5-performance-packaging/SKILL.md)。
- 遵循工程默认规则：后台开发、仅按需编译 `FPSGAMEEditor`、无头 D3D12 离屏验收，不主动启动交互式 UE 编辑器或 PIE。
