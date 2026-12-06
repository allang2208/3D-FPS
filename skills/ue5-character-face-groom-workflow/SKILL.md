---
name: ue5-character-face-groom-workflow
description: FPSGAME UE 5.8 角色捏脸、MetaHuman 模块化头模形变、零插件依赖 Groom 毛发绑定、发色/瞳色/全身肤色校准与 NPC 工人换头标准入口。
---

# FPSGAME 角色捏脸与 Groom 毛发工作流

**第一条（FPSGAME）　文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

共用标准读取仓库发布快照：[ue5-character-face-groom-workflow](../_shared/ue5-character-face-groom-workflow/SKILL.md)，代码地图、资产路径与标定数值见 [code-assets-and-calibration.md](../_shared/ue5-character-face-groom-workflow/references/code-assets-and-calibration.md)。

- 关联技能：3D 实时捏脸工作台与肖像卡片 UI 规范见 [face-customizer-3d-studio.md](../ue5-ui-umg-slate/references/face-customizer-3d-studio.md)，玩家共享配置写入规则见 [player-body-config-publication.md](../../Docs/Workflow/player-body-config-publication.md)。
- **运动中 NPC HairStrands 防悬空/防漂移红线（2026-12-06 跨营地实测锁定）**：`HeadMesh` 的 `SkinCacheUsage = Enabled` **必须在 `SetSkeletalMeshAsset()` 之前设置**，头模动画类使用 `UFPSPlayerHeadAnimInstance`（`CopyPoseFromMesh`），且所有 `UGroomComponent` 保持 `bOverrideSettings = False`（切勿开启覆写导致发丝锁死在绑定姿态而脱离弯腰/移动头部）；详见 `Source/FPSGAME/WorldGeneration/FPSWorkerHeadAppearance.cpp`。
- 遵循工程默认规则：后台开发、仅按需编译 `FPSGAMEEditor`、无头 D3D12 离屏渲染验收，不主动启动交互式 UE 编辑器或 PIE。
