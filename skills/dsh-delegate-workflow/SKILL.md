---
name: dsh-delegate-workflow
description: FPSGAME 与 DeepSeek Harness（DSH 桌面端）协同工作流入口。用于批量文案编写、本地化、数值调参与数据审计的任务包出包、L0 零主控 token 校验自修及方案 A 安全合入。
---

# FPSGAME · DSH 桌面端协同工作流

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

完整流程与 L0 校验规则读取单一维护源：[dsh-delegate-workflow](../_shared/dsh-delegate-workflow/SKILL.md)，不要复制重复镜像。

## 本工程工具与暂存位置

- **一键出包（任务单 + 校验脚本 + 剪贴板启动词）**：[prepare_dsh_handoff.py](../../Tools/DshDelegate/prepare_dsh_handoff.py)
- **L0 单文件确定性校验器**：[validate_artifact.py](../../Tools/DshDelegate/validate_artifact.py)
- **L0 整包汇总校验器**：[validate_pack.py](../../Tools/DshDelegate/validate_pack.py)
- **方案 A 暂存安全合入器**：[promote_staged.py](../../Tools/DshDelegate/promote_staged.py)
- **数值事实提取与定制 L0 校验范例**：[extract_gunsmith_stat_facts.py](../../Tools/DshDelegate/extract_gunsmith_stat_facts.py) · [validate_gunsmith_rebalance_r2.py](../../Tools/DshDelegate/validate_gunsmith_rebalance_r2.py)
- **任务暂存根目录**：`D:/FPS3D/FPSGAME/Work/DshDelegate/<task_id>/`
- **默认原则**：先写入 `Work/DshDelegate/<task_id>/outputs/`，由 DSH 内自跑 `validate.cmd` 修至 `PACK_STATUS: PASS`，主控不全文回读产出，仅核验摘要、完成 L2 机械小数/并行差异精修后合入正式目录；合入后将一次性暂存文件归档至 `trash/`。
