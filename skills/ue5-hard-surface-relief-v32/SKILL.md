---
name: ue5-hard-surface-relief-v32
description: FPSGAME「v3.2 锁相 AI 浮雕地砖与硬表面地面」工程入口。触发口令：v3.2 锁相浮雕方案、v3.2 浮雕拼缝工作流、AI 浮雕硬表面地面。融合上游 AI 浮雕同基底多态资产生产 + Blender 2.5D 高模法线/AO 烘焙 + 下游 v3.1 坐标锁相零双缝、逐砖哈希破单一、单采深 POM、微粒粗糙度、水洼反光及性能联机门禁。
---

# FPSGAME「v3.2 锁相 AI 浮雕地砖与硬表面地面」工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

共用标准读取仓库快照：[ue5-hard-surface-relief-v32](../_shared/ue5-hard-surface-relief-v32/SKILL.md)，完整深度校准、Blender 5.1 烘焙配方与 SM6 锁相浮雕 HLSL 模板见 [v32-relief-and-lockphase-hlsl.md](../_shared/ue5-hard-surface-relief-v32/references/v32-relief-and-lockphase-hlsl.md)。

- 关联技能：存量贴图室内翻新与统一后处理/发布契约见 [ue5-facility-photoreal-v31](../ue5-facility-photoreal-v31/SKILL.md)，立面城墙/院墙扩展规范见 [vertical-wall-v32-application.md](references/vertical-wall-v32-application.md)，光源衰减见 [ue5-lighting-workflow](../ue5-lighting-workflow/SKILL.md)，性能与打包见 [ue5-performance-packaging](../ue5-performance-packaging/SKILL.md)，联机复制见 [ue5-multiplayer-netcode](../ue5-multiplayer-netcode/SKILL.md)。
- 铁律红线：
  1. **只用于地砖、大块石板、裂岩板块与建筑硬表面地面**；松软泥土、湿沙溶洞、大面积散碎野地禁止套用本方案（退回多频实拍扫描 + 3D 散件）。
  2. 遵循默认后台制作规则：不主动启动交互式 UE/PIE，不主动覆盖共享 `R6_MAT_ROOT` 母版，日常按需仅编 `FPSGAMEEditor`。
