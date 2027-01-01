---
name: ue5-weapon-cad-relief-workflow
description: FPSGAME 武器与冷兵器「CAD 贴面珠宝浮雕工艺」（含 V5 传说纯 3D & 混合 V4 CAD×v3.2 AI 微浮雕 POM）工程入口。触发口令：CAD 珠宝浮雕工艺、CAD 贴面珠宝浮雕、V5 精雕标准、混合 V4 通用符文。覆盖纯解析 CAD 放样、多孔对称轴与尖角闭环、CNC 双阶斜切与 EdgeSplit、BVH AO 烘焙、v3.2 POM 贴图入库及 UE 5.8 无头导入与联机/双趟 D3D12 门禁。
---

# FPSGAME 武器 CAD 贴面珠宝浮雕工艺工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

完整标准总纲与分章细节统一维护于仓库快照目录：
- 工艺总纲与四阶段闭环：[ue5-weapon-cad-relief-workflow](../_shared/ue5-weapon-cad-relief-workflow/SKILL.md)
- 子章节一（Blender CAD 放样、CNC 硬边与 BVH AO 烘焙）：[cad-geometry-and-ao-baking.md](../_shared/ue5-weapon-cad-relief-workflow/references/cad-geometry-and-ao-baking.md)
- 子章节二（UE 5.8 导入、SM6 材质、模块挂接与联机审计）：[ue5-import-shader-and-wiring.md](../_shared/ue5-weapon-cad-relief-workflow/references/ue5-import-shader-and-wiring.md)
- 子章节三（混合 V4 CAD×v3.2 POM、多孔对称闭环与双趟 D3D12/联机防雷）：[hybrid-v4-streamline-pom-and-mp-guard.md](../_shared/ue5-weapon-cad-relief-workflow/references/hybrid-v4-streamline-pom-and-mp-guard.md)

关联工程技能与参考（按需查阅）：
- 武器数值、模块化挂接与通用近战符文：[ue5-weapon-workflow](../ue5-weapon-workflow/SKILL.md)
- 通用高精度雕塑与灰度高度浮雕分流：[asset-model-workflow](../asset-model-workflow/SKILL.md) · [ornamental-relief-and-solid-shapes.md](../asset-model-workflow/references/ornamental-relief-and-solid-shapes.md)
- Nanite vs 3 级 LOD 决策边界：[nanite-decision-rules.md](../_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md)
- 遵循工程默认规则：后台开发、仅按需编译 `FPSGAMEEditor Win64 Development`（不编独立 EXE/不打包）、不主动启动交互式 UE 或 PIE，交付时更新 `Docs/Production/README.md` 并标明 `runtime_tested=false`。
