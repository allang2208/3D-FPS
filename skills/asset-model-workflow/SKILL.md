---
name: asset-model-workflow
description: 用参考图和三视图制作游戏资产，支持 Direct3D-V3 1.1 Colab 单图及 Multiview、5080 管线、Blender 清网、PBR 和 UE 交付。用于岩石、矿物、配件、怪物、道具和建材。
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**枪体的面数口径。** 参见[按分件重拓扑与 LOD](references/retopology-and-lod.md)。分别统计渲染顶点、纯枪三角面、手臂、可隐藏件和额外挂件。比较同姿态、同档位；按索引共边、位置重合、零面积与单面绕序分别定位问题，避免盲目焊接 UV 缝或封闭设计开口。

**FPSGAME 任务收尾。** 按[任务落盘与收尾清理](../../WORKFLOW.md#任务落盘与收尾清理)执行。区分可编辑模型、外部贴图、重导入数据和一次性试做。追踪 Blender 链接库与旧版输入，保留独有源和许可。

**装饰物准入与清单前置门禁（用户确定，2026-12-22）。** 严禁擅自制作或向场景塞入未经用户点头同意的低模程序化装饰物（如简模草丛、花卉、杂草片或凑数小件）。凡无可靠高精度管线（Meshy、Colab Direct3D、项目正式高精度库/Megaplants 或经认可的精细硬表面建模）且未与用户商量确认的装饰物一律不得添加；场景模型清单必须完整包含**主体建筑、英雄设备、路缘装饰与小物品装饰**及各自生成/复用路线，用户拍板后再开工。

岩石参考图选型、Direct3D-V3 1.1 单图或多视图生成、Blender 与 UE 接入见 [Colab R3 工作流](../_shared/asset-model-workflow/references/direct3d-colab-r3.md)。

共用流程读取仓库发布快照：[asset-model-workflow](../_shared/asset-model-workflow/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

- 连续靴体、脚踝断面、渲染 LOD 及旧装备实例外观：读取[连续长靴与渲染 LOD](references/continuous-boots-and-render-lods.md)。保留近景与原生权重，区分几何检查、联网检查和帧率实测。 为什么：不同几何与变形需求需要不同制作路线，统一套用面数或生成参数会损失有效细节。

- 枪械尾座连续面、donor 角点法线和切线回写：[M24 材质与法线修订](../ue5-weapon-workflow/references/m24-modular-recovery.md#材质与法线修订)。 为什么：「M24 材质与法线修订」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 已保存硬表面网格的切线、UV 与 Nanite 回退修复：读取[已保存硬表面网格的切线、UV 与 Nanite 回退修复](references/saved-static-mesh-tangent-basis.md)。 为什么：「已保存硬表面网格的切线、UV 与 Nanite 回退修复」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 生成部件的精确安装端、局部形变和布尔开窗残片：读取 [模块连接面](references/modular-part-interfaces.md)。 为什么：「模块连接面」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 近景镂空金属剑首、护手与刃根连续过渡：[镂空配重与连续刃根](references/openwork-metal-pommel.md)。按实际接口建模，固定圆角和烘焙三角化，区分正式母版与被替换输出。 为什么：「镂空配重与连续刃根」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 多工作台写实材质统一与重导入后绑定恢复，读取 [工作台材质绑定](references/workbench-material-binding.md)。 为什么：「工作台材质绑定」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 程序化绳索（盘绳、绞盘缠绳、吊索）复用马车／仓库的 `M_StableWeatheredRope`，按平行移动框架、径向平滑法线与 22 cm 沿绳 UV 扫掠：读取 [程序化麻绳](references/procedural-braided-rope.md)。 为什么：旧风车绳材在部分宿主呈白模，面法线扫掠会出现纸花状棱面与尖刺。
- 武器/冷兵器「CAD 珠宝浮雕工艺 / V5 精雕标准」（曲面共形纯解析 CAD 放样、CNC 双阶斜切 + `EdgeSplit` 与 BVH AO 顶点色）已独立拆分为 [武器 CAD 贴面珠宝浮雕工艺](../ue5-weapon-cad-relief-workflow/SKILL.md)（与灰度图/多面锥实体雕刻 [ornamental-relief-and-solid-shapes.md](references/ornamental-relief-and-solid-shapes.md) 分流）。 为什么：CAD 共形珠宝浮雕有独立的清隙门禁、顶点色编码与 3 槽 SM6 入库规范，独立归口查阅更清晰。
- Meshy 复合装饰套装的统一透视/三视图拼版喂图、Blender 孤岛拆分接地、二次色阶校准、单母版派生 4–5 款轮廓变体及 Nanite/碰撞分流：读取 [Meshy 多视图合图生成、拆分精修与轮廓变体派生](references/meshy-multiview-prop-splitting-and-variants.md)。 为什么：直接导入原包 Meshy 资产常出现悬空零件、通道净空不足、色差割裂与单款重复摆拍问题。

地表岩石接入与 Nanite 回退见 [可采集岩石的导入交接](../_shared/asset-model-workflow/references/direct3d-colab-r3.md#可采集岩石的导入交接)。

## 近景硬表面减面

先识别真正调用的网格、各级 LOD 与绑定点，按连通分区简化。锁定安装颈、轮廓极值、开口、材质分界和几何折角。保留角点法线、每套 UV 的语义和原材质槽顺序，空槽也可能是接口。保留可复用的约束参数和保护点，交付最新派生成品。

对有偏差约束的换版，按分区双向采样顶点与面中心。局部越界、翻面、退化面或新增极小面优先在邻域恢复细节。记录采样方法与单位。采样最大值只描述已取样位置。UE 切线警告单列，不能凭几何误差推断光照表现。

**穿戴件与交互物的重拓扑。** 先区分佩挂、掉落、预览与长袍内穿，再按[多用途网格换版](references/retopology-and-lod.md#多用途网格换版)处理接触带、成员关系和真实渲染顶点。
