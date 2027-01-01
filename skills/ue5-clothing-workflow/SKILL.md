---
name: ue5-clothing-workflow
description: 为 FPSGAME 玩家、NPC 和怪物制作写实服装，处理五工具制版与实缝、多层布料、PBR、重拓扑、精绑、湿旧、Chaos、LOD 和穿搭。玩家第一人称软袖、低头裙摆、起跳拖影、碰撞开销、换装预载与联机可见性也从这里进入。
---

# 写实服装制作与穿搭

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及恢复版本。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**新衣物的动态分区。** 立项时先按[软袖、裙摆与性能标准](../_shared/ue5-clothing-workflow/references/first-person-soft-cloth.md)区分武器视模、低头身体、世界角色和刚性附件。按面料选择蒙皮、局部解算或既有 Chaos。涉及玩家软袖与布摆时采用 120 Hz 局部控制、前帧插值、按体型拟合碰撞和本地视角隔离。保留旧动作、材质与异步回退。蓝袍的圈数、面数和碰撞体数量只作案例。

**斜挎包与扶包手。** 先分清肩带的承重点、包盖、吊环与凸出的物品。以包体局部坐标量指腹落点，按肘部自然弯曲方向解两段手臂，前臂分摊转腕，拇指和小指分别避开笔杆与锁扣。动画线程读取最近一次包体相对骨盆的姿态，再乘本帧骨盆变换，避免手和背带互相拖拽。换装保留同一只包与惯性，注意每档 LOD 的背带槽。参见[午后手部约束](../../Plugins/AfternoonTraveler/Source/AfternoonTraveler/Private/AfternoonHandSupport.h)。

**修身长袍与交叉袖口。** 保留身体参考、单层模拟面、可见衣片和锁定骨架。先量腰背和肩胛的静态间隙，再用抬臂、双手交叉、横扫、震退的连续姿势分清拉伸与碰撞。袖口折返与滚边共享袖身边界运动，前臂扭转渐进过渡到腕。别把手指或离身面具的权重带到袖口。胸巾、坎肩、披片分别检查内外层顺序，别靠整体撑宽腰部消除局部穿插。

修形曲线要同时落在动画、骨架元数据和正式网格上。核对实际材质槽所用的母材质是否已保存 Morph Targets 用途，尤其是复用旧版材质时。若获授权验收，从正式包重新读取曲线、每级 LOD 和衣物绑定，保留重绑所用的模拟网格，即使运行时资产图没有直接引用它。

新制服装或修复写实衣料，先读[五工具、PBR、高模转低模和 UE 接入](../_shared/ue5-clothing-workflow/references/garmentlab-production.md)。工具留在 D 盘，保留可编辑纸样、分件高模、贴图、重拓扑与最终骨架的对应关系。按实际工序选择工具，旧版单层试衣流程已退出正式制作。

板甲与武器联动按[甲片贴合、肩肘链和握点](../_shared/ue5-clothing-workflow/references/articulated-plate.md)分层处理。重甲袍摆、封闭盔和投影见[重甲专项](references/heavy-armor-cloth-visor-and-icons.md)。

玩家上衣、腰部、下装、手套、背包和护甲的适配，按[身体与搭配规则](../_shared/ue5-clothing-workflow/SKILL.md)执行。怪物行动、受击与死亡还需结合[怪物工作流](../ue5-monster-workflow/SKILL.md)。[制作配方与安装](../../Tools/GarmentLab/README.md)按工序提供入口。

背带的局部贴合、分级布线和同机位对照见[背带与分级修形](../_shared/ue5-clothing-workflow/SKILL.md#背带与分级修形)。

默认后台制作、保存和必要构建。按用户指定范围检查。收尾按[任务落盘与收尾清理](../../WORKFLOW.md#任务落盘与收尾清理)保护原件、授权依赖和最终版本。
