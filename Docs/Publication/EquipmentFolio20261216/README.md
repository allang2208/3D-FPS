# 装备图册与工坊发布记录 · 2026-12-16

## 使用范围

本批涵盖工程材料、卷轴纸张与编绳、魔法书包边、装备图册与图纸、腰带、工作台配方、护甲和背包分卷。正式生产位置为 D 盘工程，工程内的 Content 联接到 F 盘正式资产库。当前本机模块与公开主线存在其他功能的版本差异。

- [收录规则与页面](../../UI/design-folio-plan-20261212.md)和[学习、配方与工匠赠册](../../UI/equipment-plans-20261212.md)。铁匠、木匠共用角色回执。图册放入个人仓库仍会收录。角色学会的图纸与持有的图册分别保存。
- [护甲制作步骤](../../../skills/ue5-armor-set-workflow/SKILL.md)及[存档、唯一物品与重复奖励](../../../skills/ue5-save-load-replication/references/unique-equipment-folio.md)。背包按款学习，裁剪评级不改变容量。
- [图册制作工具](../../../Tools/Items/EquipmentBlueprint/) · [工程材料](../../../SourceAssets/EngineeringMaterials/README.md) · [卷轴](../../../SourceAssets/MagicScroll5080_20260911/Woven20261212.md) · [魔法书包边](../../../SourceAssets/SpellbookEvildeer20261009/Binding20261212.md) · [腰带](../../../Tools/BeltAtelier20261216/README.md)。

## 代码和表格

从 `4d87ee417129c4b5ec0a30ad9d94fdebfe7c37d7` 分离本批文本。物品表、制作清单、服装表、技能说明、图集与 Cook 配置按相关记录合入。独立源码和作者工具按工程相对路径放置。原工作区其他功能的变更和暂存区不参与本批。

共享文件采用[定向增量](Integration/workshop.patch)和[逐文件前后散列](Integration/manifest.json)。补丁基线是从本机集成版本按选定功能段反向提取的中间态，供迁移到匹配的宿主。清单散列按 UTF-8、LF、去除行尾空白、文件尾单换行计算。仅对 `MineCavernRewardChest.cpp` 先按四列制表位展开 Tab。它不等同于远端父提交。仅在副本中按清单核对，已匹配结果散列的文件跳过。其他版本按功能段合并，避免覆盖同期工作。补丁回放只证明能在相应基线上还原选取的文本。

恢复完整工程还需本机同版本的裁缝与工单宿主、任务和对话、多人库存、改造系统、图纸及工作台基础代码，裁剪数据生成工具和各材料定义。独立图纸与套装的学习记录依赖相同目录版本。公开源码包不包含完整宿主或独立可运行游戏。

## 资产与回退

- 通过工程 `Content/ColdSteelData` 使用文本定义。UE 包从 `/Game/Items/EquipmentBlueprint`、`/Game/Items/EngineeringMaterials`、`/Game/Items/MagicScroll` 与 `/Game/Characters/ModularOutfit20260924/BeltAtelier20261216` 等正式位置恢复。字体、模型、用户图片、贴图、原始第三方资源、缓存、游戏存档和构建产物均未推送。
- 可编辑原件位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Items` 下相应功能目录。发布回执、旧表和旧包保留于 `F:/FPSGAMEData/ArtProduction/EquipmentBlueprint`、`BeltAtelier20261216` 及各物品批次。使用对应 `Before-*`、`PreviousContent` 和发布回执按键或包恢复。图册上一个功能版本为 `20261216-Backpacks`。NAS 本批待备份。
- [清理摘要](cleanup-summary.json)只记录数量和分类。原件位置、目标和 SHA-256 见工程 `trash/EquipmentFolio20261216/files.csv` 和 `F:/FPSGAMEData/trash/EquipmentFolio20261216/files.csv`。按原路径恢复前先检查目标位置是否已有新版。已退役审图的历史链接指向本机归档目录。

## 交付边界

本机 `FPSGAMEEditor` 已完成开发构建。配方和图稿数量见[收尾记录](../../Production/EquipmentCloseout20261216.md)。本次整理覆盖发布差异、配置、补丁和退役散列。没有运行游戏、联机或公开仓库的独立构建。
