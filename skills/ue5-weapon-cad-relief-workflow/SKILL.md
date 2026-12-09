---
name: ue5-weapon-cad-relief-workflow
description: FPSGAME 武器与冷兵器「CAD 贴面珠宝浮雕工艺」（含 V5 传说纯 3D & 混合 V4 CAD×v3.2 AI 微浮雕 POM）工程入口。触发口令：CAD 珠宝浮雕工艺、CAD 贴面珠宝浮雕、V5 精雕标准、混合 V4 通用符文。覆盖纯解析 CAD 放样、多孔对称轴与尖角闭环、CNC 双阶斜切与 EdgeSplit、BVH AO 烘焙、v3.2 POM 贴图入库及 UE 5.8 无头导入与联机/双趟 D3D12 门禁。
---

# FPSGAME 武器 CAD 贴面珠宝浮雕工艺工作流

**第一条（FPSGAME）　文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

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
