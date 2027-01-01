---
name: ue5-character-face-groom-workflow
description: FPSGAME UE 5.8 角色捏脸、MetaHuman 模块化头模形变、零插件依赖 Groom 毛发绑定、发色/瞳色/全身肤色校准与 NPC 工人换头标准入口。
---

# FPSGAME 角色捏脸与 Groom 毛发工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

共用标准读取仓库发布快照：[ue5-character-face-groom-workflow](../_shared/ue5-character-face-groom-workflow/SKILL.md)，代码地图、资产路径与标定数值见 [code-assets-and-calibration.md](../_shared/ue5-character-face-groom-workflow/references/code-assets-and-calibration.md)。

- 关联技能：3D 实时捏脸工作台与肖像卡片 UI 规范见 [face-customizer-3d-studio.md](../ue5-ui-umg-slate/references/face-customizer-3d-studio.md)，玩家共享配置写入规则见 [player-body-config-publication.md](../../Docs/Workflow/player-body-config-publication.md)。
- **运动中 NPC HairStrands 防悬空/防漂移红线（2026-12-06 跨营地实测锁定）**：`HeadMesh` 的 `SkinCacheUsage = Enabled` **必须在 `SetSkeletalMeshAsset()` 之前设置**，头模动画类使用 `UFPSPlayerHeadAnimInstance`（`CopyPoseFromMesh`），且所有 `UGroomComponent` 保持 `bOverrideSettings = False`（切勿开启覆写导致发丝锁死在绑定姿态而脱离弯腰/移动头部）；详见 `Source/FPSGAME/WorldGeneration/FPSWorkerHeadAppearance.cpp`。
- 遵循工程默认规则：后台开发、仅按需编译 `FPSGAMEEditor`、无头 D3D12 离屏渲染验收，不主动启动交互式 UE 编辑器或 PIE。
