---
name: ue5-dungeon-random-event-workflow
description: FPSGAME 地牢随机事件全流程开发标准工作流（作用域路由、场景/材质/Nanite、光效音效、T1~T10 判定与奖励、对话/选项框 UI 与标准文案结构、联机/专服门禁、无头验收与 Excel 事件表同步）。当用户要求开发地牢随机事件、隐藏通道/机关/子事件、调整事件文案与判定档位，或要求按标准工作流开发时使用。
---

# FPSGAME 地牢随机事件开发标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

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

## 延时破坏与联机通行

服务器先结算选择，复制结果、动作方式和服务器开始时间。需延时放行的事件由服务器到时再提交独立的通行状态，同步更新阻挡、导航和奖励交互。失败分支保持封闭。复用和结束时清理计时器，防止旧回调打开下一轮机关。

客户端按复制结果恢复最终状态。震动、碎屑、冲击及音效按事件阶段去重，晚加入已结束的事件跳过旧特效。监听服避免重复表现，专服跳过表现。通行与奖励均不能依赖一次性广播或本地动画计时。
