---
name: ue5-food-cooking-workflow
description: FPSGAME 食物与烹饪菜肴全链路标准工作流（基础参数 + 3D 建模与材质 + 配方配置 + 厨台制作流程 + 2×1 俯拍背包图标 + 1P/3P 进食动画 + 《主厨手记》食谱页与插画）。当新建或升级游戏内菜肴、食材、烹饪配方、厨台制作表现、菜肴背包图标、端盘/端碗进食动画或《主厨手记》新食谱页面时使用。
---

# FPSGAME 食物与烹饪菜肴全链路标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

完整 7 阶段制作标准、JSON/代码登记表与美术/图标/动画/手记验收门禁统一维护于仓库快照：
- 完整食物标准工作流：[ue5-food-cooking-workflow](../_shared/ue5-food-cooking-workflow/SKILL.md)
- 数据模板、StatKey 战斗接线与 C++ 联机登记点：[food-data-and-code-hooks.md](../_shared/ue5-food-cooking-workflow/references/food-data-and-code-hooks.md)
- 建模/材质/SSS、2×1 俯拍图标、1P/3P 进食动画与《主厨手记》规范：[food-art-icon-and-manual-spec.md](../_shared/ue5-food-cooking-workflow/references/food-art-icon-and-manual-spec.md)

关联工程基线（按需查阅）：
- 任务收尾审计与 Nanite/LOD 决策：[fpsgame-task-closeout-audit](../fpsgame-task-closeout-audit/SKILL.md)
- 联机权威与网络合同：[ue5-multiplayer-netcode](../ue5-multiplayer-netcode/SKILL.md)
- 遵循工程默认规则：后台执行、仅按需编译 `FPSGAMEEditor Win64 Development`（不编独立 EXE/不打包）、不主动启动交互式 UE 或 PIE、汇报简洁直陈事实并标明 `runtime_tested=false`。
