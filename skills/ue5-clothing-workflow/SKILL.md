---
name: ue5-clothing-workflow
description: 为 FPSGAME 玩家、NPC 和怪物制作写实服装，处理五工具制版与实缝、多层布料、PBR 高模烘焙、游戏重拓扑、精绑、湿旧、Chaos 和 LOD，维护现有穿搭、腰臀衔接和裤靴配对。
---

# 写实服装制作与穿搭

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

新制服装或修复写实衣料，先读[五工具、PBR、高模转低模和 UE 接入](../_shared/ue5-clothing-workflow/references/garmentlab-production.md)。工具留在 D 盘，保留可编辑纸样、分件高模、贴图、重拓扑与最终骨架的对应关系。按实际工序选择工具，旧版单层试衣流程已退出正式制作。

板甲与武器联动按[甲片贴合、肩肘链和握点](../_shared/ue5-clothing-workflow/references/articulated-plate.md)分层处理。重甲袍摆、封闭盔和投影见[重甲专项](references/heavy-armor-cloth-visor-and-icons.md)。

玩家上衣、腰部、下装、手套、背包和护甲的适配，按[身体与搭配规则](../_shared/ue5-clothing-workflow/SKILL.md)执行。怪物行动、受击与死亡还需结合[怪物工作流](../ue5-monster-workflow/SKILL.md)。[制作配方与安装](../../Tools/GarmentLab/README.md)按工序提供入口。

默认后台制作、保存和必要构建。按用户指定范围检查。收尾按[任务落盘与收尾清理](../../WORKFLOW.md#任务落盘与收尾清理)保护原件、授权依赖和最终版本。
