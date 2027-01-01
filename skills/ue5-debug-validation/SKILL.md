---
name: ue5-debug-validation
description: UE5.6-UE5.8 debugging and validation workflow for logs, asset checks, and regression triage. Use when requests involve troubleshooting why gameplay does not work, validating expected output, narrowing minimal repro, and producing concrete fix steps.
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

共用流程读取仓库发布快照：[ue5-debug-validation](../_shared/ue5-debug-validation/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

- 预览世界释放、EndPIE 或 DynamicWind 渲染线程异常：读取 [预览场景生命周期](references/preview-scene-lifecycle.md)。 为什么：「预览场景生命周期」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

用户要求多进程主客机或渲染检查时，读 [运行负载与构建证据](references/multi-process-runtime-evidence.md)：独立 DLL 宿主仍共享硬件负载，源/对象校验、成功链接和运行结果分别记录。用户叫停后，整理与发布不恢复测试授权。 为什么：「运行负载与构建证据」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

地图文件存在但联机载入失败，或无界面地牢卡在渲染预热时，读 [地图预加载与无界面诊断](references/map-preload-and-headless-dungeon.md)。 为什么：「地图预加载与无界面诊断」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 隔离权威命中夹具、真实 RPC 分派与覆盖边界：读取 [authority-hit-fixture](references/authority-hit-fixture.md)。 为什么：「authority-hit-fixture」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 无界面 `-game` 加载动画触发编辑器事务崩溃：读取[骨架曲线迁移](references/uncooked-animation-curve-migration.md)，按真实调用链处理骨架元数据，不能只重存动画或删重定向引用。 为什么：「骨架曲线迁移」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

温带丘陵出现入场长时间等待、地面模糊或联机出生时缺碰撞时，读取[动态地形材质与出生区流送](references/dynamic-terrain-material-loading.md)。 为什么：「动态地形材质与出生区流送」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 丘陵生产地图联机检查

共享拾取、同档重连、真实队伍换图、NullRHI 准备与室内视图证据，读取 [丘陵联机生命周期检查](references/hills-network-lifecycle.md)。仅在用户明确要求相应检查时运行。 为什么：「丘陵联机生命周期检查」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 静止时植被整模型闪灭

树与草已生成却原地周期性消失时，读 [PCG 属性通知导致的重建](references/pcg-property-change-flicker.md)，先区分组件销毁与漏绘。 为什么：「PCG 属性通知导致的重建」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

地图系统的多进程联机证据、无渲染边界与临时宿主归档，读取 [地图联机证据与归档](references/map-marker-network-evidence.md)。

丘陵截图宿主、材质包装引脚与落盘回执，读取 [丘陵截图宿主、材质包装引脚与落盘回执](references/hills-capture-and-material-receipts.md)。

用户要求村庄主客机联测时，读取 [村庄对话与防御联机边界](../ue5-save-load-replication/references/village-dialogue-and-defenses.md)，区分真实拒绝、随机施工占位与测试环境问题。

UE 5.8 无头离线脚本与 D3D12 截帧优先纯 Commandlet `-run=pythonscript` 规避 SemanticSearch/Turnkey 挂起，并传入 `-NoTextureStreaming` 防止近景贴图退化为 32×32 尾 Mip，读取 [UE 5.8 无头 Commandlet 渲染与全 Mip0 独拍规范](references/ue58-headless-commandlet-mip0-qa.md)。
