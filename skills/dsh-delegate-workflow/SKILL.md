---
name: dsh-delegate-workflow
description: FPSGAME 与 DeepSeek Harness（DSH 桌面端）协同工作流入口。用于批量文案编写、本地化、数值调参与数据审计的任务包出包、L0 零主控 token 校验自修及方案 A 安全合入。
---

# FPSGAME · DSH 桌面端协同工作流

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

完整流程与 L0 校验规则读取单一维护源：[dsh-delegate-workflow](../_shared/dsh-delegate-workflow/SKILL.md)，不要复制重复镜像。

## 本工程工具与暂存位置

- **一键出包（任务单 + 校验脚本 + 剪贴板启动词）**：[prepare_dsh_handoff.py](../../Tools/DshDelegate/prepare_dsh_handoff.py)
- **L0 单文件确定性校验器**：[validate_artifact.py](../../Tools/DshDelegate/validate_artifact.py)
- **L0 整包汇总校验器**：[validate_pack.py](../../Tools/DshDelegate/validate_pack.py)
- **方案 A 暂存安全合入器**：[promote_staged.py](../../Tools/DshDelegate/promote_staged.py)
- **数值事实提取与定制 L0 校验范例**：[extract_gunsmith_stat_facts.py](../../Tools/DshDelegate/extract_gunsmith_stat_facts.py) · [validate_gunsmith_rebalance_r2.py](../../Tools/DshDelegate/validate_gunsmith_rebalance_r2.py)
- **任务暂存根目录**：`D:/FPS3D/FPSGAME/Work/DshDelegate/<task_id>/`
- **默认原则**：先写入 `Work/DshDelegate/<task_id>/outputs/`，由 DSH 内自跑 `validate.cmd` 修至 `PACK_STATUS: PASS`，主控不全文回读产出，仅核验摘要、完成 L2 机械小数/并行差异精修后合入正式目录；合入后将一次性暂存文件归档至 `trash/`。
