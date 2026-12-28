---
name: ue5-lighting-workflow
description: FPSGAME UE 5.8 光源标准与性能优化入口。覆盖无刺眼近亮远暗距离衰减、昼夜与雨天曝光闭环、IES/伪体积光锥、联机与专用服安全约束及 D3D12 无头实拍验收。
---

# FPSGAME 光源标准工作流

**第一条（FPSGAME）　文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

废弃设施出现 VSM 警告时，按[非 Nanite 标记队列与物理页的区分方法](../ue5-performance-packaging/references/facility-r15a.md#分清阴影警告)检查投影体和实际运行代理，保留局部光与材质效果。

共用流程读取仓库发布快照：[ue5-lighting-workflow](../_shared/ue5-lighting-workflow/SKILL.md)，代码索引与全部 CVar 表见 [lighting-code-map-and-cvars.md](../_shared/ue5-lighting-workflow/references/lighting-code-map-and-cvars.md)。

- 关联技能：昼夜时钟与天气见 [ue5-weather-workflow](../ue5-weather-workflow/SKILL.md)，通用性能底线见 [ue5-performance-packaging](../ue5-performance-packaging/SKILL.md)。
- 遵循工程默认规则：后台开发、仅按需编译 `FPSGAMEEditor`、无头 D3D12 离屏验收，不主动启动交互式 UE 编辑器或 PIE。
