---
name: ue5-architecture
description: UE5.6-UE5.8 architecture planning and module boundary design for Unreal projects. Use when requests involve module layout, Build.cs dependencies, reflection exposure strategy, Public/Private API boundaries, naming conventions, and preventing circular dependencies.
---

# UE 模块边界

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 以含 `FPSGAME.uproject` 的当前工程根为准，先读 `Docs/Production/README.md` 和 `WORKFLOW.md` 第 4.1 节。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

仅在模块划分、Build.cs 依赖或跨模块 API 确有变化时使用；普通类修改直接用 C++ 技能。 原因：模块架构工作涉及依赖边界，普通类修改不需要重走完整模块设计。

- 读取实际依赖与资产引用，再确定 Runtime、Editor、UI 等边界；不要因类归属不明默认塞入 Runtime 后留 TODO。 原因：模块边界决定依赖方向和打包可用性，随意归入 Runtime 会把不适用的依赖带入运行目标。
- Public 依赖由公开头文件实际需要决定，其他依赖留在 Private；保持现有反射和 Blueprint 调用兼容。
- 移动或重命名反射类型时处理资产类路径与重定向，不能只搬源文件；跨模块变更完成必要构建。 原因：源码、磁盘资产、二进制和运行效果属于不同交付阶段，需要各自的完成依据。
- 模块索引生成工具保留在 `scripts/generate_module_index_v2.py`；仅需要更新索引时执行。
- 遵守[后台开发与接入规则](../ue5-auto-assistant/references/editor-open-development.md)。不强制输出图表，不追加测试。 原因：制作步骤与检查步骤需要分别获得对应授权，历史验收流程不能自动扩展当前任务。

- 行为保持的去重、长文件拆分与反射/生成数据保留，读取 [模块边界与清理](references/module-layout.md)。原因：拆分应保持职责、状态和作者链，不能只按行数搬运。
