---
name: ue5-food-cooking-workflow
description: FPSGAME 食物与烹饪菜肴全链路标准工作流（基础参数 + 3D 建模与材质 + 配方配置 + 厨台制作流程 + 2×1 俯拍背包图标 + 1P/3P 进食动画 + 《主厨手记》食谱页与插画）。当新建或升级游戏内菜肴、食材、烹饪配方、厨台制作表现、菜肴背包图标、端盘/端碗进食动画或《主厨手记》新食谱页面时使用。
---

# FPSGAME 食物与烹饪菜肴全链路标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

完整 7 阶段制作标准、JSON/代码登记表与美术/图标/动画/手记验收门禁统一维护于仓库快照：
- 完整食物标准工作流：[ue5-food-cooking-workflow](../_shared/ue5-food-cooking-workflow/SKILL.md)
- 数据模板、StatKey 战斗接线与 C++ 联机登记点：[food-data-and-code-hooks.md](../_shared/ue5-food-cooking-workflow/references/food-data-and-code-hooks.md)
- 建模/材质/SSS、2×1 俯拍图标、1P/3P 进食动画与《主厨手记》规范：[food-art-icon-and-manual-spec.md](../_shared/ue5-food-cooking-workflow/references/food-art-icon-and-manual-spec.md)

关联工程基线（按需查阅）：
- 任务收尾审计与 Nanite/LOD 决策：[fpsgame-task-closeout-audit](../fpsgame-task-closeout-audit/SKILL.md)
- 联机权威与网络合同：[ue5-multiplayer-netcode](../ue5-multiplayer-netcode/SKILL.md)
- 遵循工程默认规则：后台执行、仅按需编译 `FPSGAMEEditor Win64 Development`（不编独立 EXE/不打包）、不主动启动交互式 UE 或 PIE、汇报简洁直陈事实并标明 `runtime_tested=false`。
