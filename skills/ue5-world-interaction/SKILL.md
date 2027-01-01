---
name: ue5-world-interaction
description: UE5.6-UE5.8 world interaction systems for pickups, spawners, overlap/trace checks, and visual feedback. Use when requests involve interactive world actors, spawn logic, pickup behavior, interaction radius checks, success/failure feedback, and actor lifecycle control.
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

共用流程读取仓库发布快照：[ue5-world-interaction](../_shared/ue5-world-interaction/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

涉及设施搜索柜、掉落池、共享取物与旧档迁移时，读取本项目镜像 [搜索容器合同](references/facility-search-containers.md)。个人维护源保留同名参考。 为什么：「搜索容器合同」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- FPSGAME 炼药台的器具命中、金色悬停提示、捕获搅拌、旋钮、温度计和装瓶液体，读取 [炼药台交互](references/alchemy-tabletop-interaction.md)。 为什么：「炼药台交互」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- [生活区收集品与排水工具箱](references/staff-living-collectibles.md)：2026-10-18 本轮实现经验与恢复边界，按问题读取；不授权自动测试。 为什么：「生活区收集品与排水工具箱」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 椅子、沙发、床铺的占位、范围内上床与 SAN 恢复，读取 [家具坐卧交互](references/furniture-rest.md)。 为什么：「家具坐卧交互」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 地牢双池随机事件路由（30% 通用 / 70% 区域专属无重复洗牌袋）、`[10%, 99%]` 五档软边界属性判定、**随机事件对话框统一格式与文案写作标准（统一卡底 + 主标题同行六维色属性判定 + 事件进度条色带柔光脉冲成功率 + 纯事件叙事正文/下方精确汇总分层）**、随身探险道具真实支付（仅扣随身背包/夹层/已装备火把，严禁扣家中仓库 `Place==4`）、零新包 3D 活火与满房毒雾机关、以及 Meshy 100k 事件道具精修入库规范，读取 [地牢随机事件全链路制作、随身支付与可复用 3D 机关规范](references/dungeon-random-event-pipeline.md)。 为什么：统一洗牌袋契约、对话框格式/纯叙事分层、随身支付边界与可复用 3D 特效配方可避免仓库隔空扣货、事件池失衡、界面杂色错位及高模碰撞性能退化。

城防交互、拆除返枪、工坊扣费或地表资源再生，按需读取[城防与采集的联机结算](references/defense-harvest-authority.md)。

- **2026-12-26 宽容拾取 8 行滚轮扎堆卡与高炉异步持久化防卡顿**：① 地面掉落拾取采用宽容锥形筛选与最多 8 行可滚轮扎堆选项卡（`ColdSteelWorldInteraction.{h,cpp}` / `ColdSteelHUDInteractHint.cpp`），客户端提示与服务端拾取校验必须共用 `CanInteractWithPickup`（`GetReachViewPoint`）防止“看得到捡不起”；② 高炉等体素世界放置工坊在加燃料/投料热路径中**严禁同步落盘**（会导致从仓库添木料瞬间掉帧卡顿），统一改走 `VoxelBuildWorldSave` `QueueUrgentAsyncSave` 后台队列 + `SmeltIntents` 意图缓冲 + `OnWorldPersistenceConfirmed` 确认回调（详见 [提示栏、工作台与拾取堆叠规范](../ue5-ui-umg-slate/references/notification-rail-workbench-and-pickup-pile.md)）。 为什么：双端共享拾取口径可杜绝联机交互错位，异步落盘意图队列可在不丢存档的前提下根治体素世界加料同步 I/O 卡顿。
