---
name: ue5-hard-surface-relief-v32
description: FPSGAME「v3.2 锁相 AI 浮雕地砖与硬表面地面」工程入口。触发口令：v3.2 锁相浮雕方案、v3.2 浮雕拼缝工作流、AI 浮雕硬表面地面。融合上游 AI 浮雕同基底多态资产生产 + Blender 2.5D 高模法线/AO 烘焙 + 下游 v3.1 坐标锁相零双缝、逐砖哈希破单一、单采深 POM、微粒粗糙度、水洼反光及性能联机门禁。
---

# FPSGAME「v3.2 锁相 AI 浮雕地砖与硬表面地面」工作流

**第一条　FPSGAME 文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

共用标准读取仓库快照：[ue5-hard-surface-relief-v32](../_shared/ue5-hard-surface-relief-v32/SKILL.md)，完整深度校准、Blender 5.1 烘焙配方与 SM6 锁相浮雕 HLSL 模板见 [v32-relief-and-lockphase-hlsl.md](../_shared/ue5-hard-surface-relief-v32/references/v32-relief-and-lockphase-hlsl.md)。

- 关联技能：存量贴图室内翻新与统一后处理/发布契约见 [ue5-facility-photoreal-v31](../ue5-facility-photoreal-v31/SKILL.md)，立面城墙/院墙扩展规范见 [vertical-wall-v32-application.md](references/vertical-wall-v32-application.md)，光源衰减见 [ue5-lighting-workflow](../ue5-lighting-workflow/SKILL.md)，性能与打包见 [ue5-performance-packaging](../ue5-performance-packaging/SKILL.md)，联机复制见 [ue5-multiplayer-netcode](../ue5-multiplayer-netcode/SKILL.md)。
- 铁律红线：
  1. **只用于地砖、大块石板、裂岩板块与建筑硬表面地面**；松软泥土、湿沙溶洞、大面积散碎野地禁止套用本方案（退回多频实拍扫描 + 3D 散件）。
  2. 遵循默认后台制作规则：不主动启动交互式 UE/PIE，不主动覆盖共享 `R6_MAT_ROOT` 母版，日常按需仅编 `FPSGAMEEditor`。
