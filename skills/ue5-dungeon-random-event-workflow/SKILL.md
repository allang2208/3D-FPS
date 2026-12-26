---
name: ue5-dungeon-random-event-workflow
description: FPSGAME 地牢随机事件全流程开发标准工作流（作用域路由、场景/材质/Nanite、光效音效、T1~T10 判定与奖励、对话/选项框 UI 与标准文案结构、联机/专服门禁、无头验收与 Excel 事件表同步）。当用户要求开发地牢随机事件、隐藏通道/机关/子事件、调整事件文案与判定档位，或要求按标准工作流开发时使用。
---

# FPSGAME 地牢随机事件开发标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

完整标准工作流与对话 UI/文案规格统一维护于仓库共享目录：
- 完整 8 阶段开发流程：[ue5-dungeon-random-event-workflow](../_shared/ue5-dungeon-random-event-workflow/SKILL.md)
- 对话与选项框 UI 排版参数及标准文案规格：[event-dialogue-ui-copy-spec.md](../_shared/ue5-dungeon-random-event-workflow/references/event-dialogue-ui-copy-spec.md)
- AI/Meshy 事件模型清修、顶点色幽光、悬挂摆动与泥土覆盖：[meshy-prop-vfx-sway-and-soil.md](../_shared/ue5-dungeon-random-event-workflow/references/meshy-prop-vfx-sway-and-soil.md)
- 地牢剧情联动、游离封闭密室、Boss 转友军助战与水渠多槽 LOD：[dungeon-quest-vault-and-ally-boss-patterns.md](../_shared/ue5-dungeon-random-event-workflow/references/dungeon-quest-vault-and-ally-boss-patterns.md)
- 红标事件预锁门闸、多阶段防逃逸联机同步与高精桌面道具/流体工艺：[crimson-lock-multistage-and-tabletop-craft.md](../_shared/ue5-dungeon-random-event-workflow/references/crimson-lock-multistage-and-tabletop-craft.md)

关联工程基线（按需查阅）：
- 收尾全景自检与 Nanite/LOD 规则：[fpsgame-task-closeout-audit](../fpsgame-task-closeout-audit/SKILL.md)
- 联机权威与网络合同：[ue5-multiplayer-netcode](../ue5-multiplayer-netcode/SKILL.md)
- 写实硬表面浮雕地面/砖壁：[ue5-hard-surface-relief-v32](../ue5-hard-surface-relief-v32/SKILL.md)
- 场景光源与距离休眠标准：[ue5-lighting-workflow](../ue5-lighting-workflow/SKILL.md)
- 遵循工程默认规则：后台执行、仅按需编译 `FPSGAMEEditor Win64 Development`（不编独立 EXE/不打包）、不主动启动交互式 UE 或 PIE、汇报简洁直陈重点并标明 `runtime_tested=false`。
