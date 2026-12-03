# AKM 传说枪身收尾

2026-12-03。本批登记「铁鲟·赤脊」与「玄隼」的游戏接入、制作配方和本机恢复位置。两款改造都使用 AKM 的枪身槽。现有存档沿用各自的选项 ID。

## 已接入的版本

- **铁鲟·赤脊**（`iron_sturgeon_red_ridge`）使用 R19 枪身与导轨、R20 镜座和 R21 红色光束。游戏内子弹物理伤害 ×3.5，射程 +25%，后坐力 +50%，攻击间隔 430 ms，单发半自动，暴击伤害 +100%。子弹暴击击杀在目标死亡位置复用玩家当前火球的爆炸与数值。光束保持 0.12 秒后用 0.20 秒淡出。[数值与镜座交付记录](F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R20_ReceiverFit/delivery.json) · [光束交付记录](F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R21_RedBeam/delivery.json)
- **玄隼**（`black_falcon_chassis`）使用 R4 `photo-window-02` 外观、R2 原厂派生机瞄和 AKM 原厂数值。正式枪身网格沿用 `/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior` 包名，R4 单独制作外板、上脊和窗内衬三套材质。正式资产曾完成枪匠台与第一人称实拍，记录中 1920 × 1080 的准星、照门投影均在画面中心。[正式发布记录](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R4_Release/published.json) · [交付记录](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R4_Release/delivery.json)

用户试玩项目列在[待办事项](../../Backlog.md)。本次收尾执行了归档与 Git 发布检查。

## 本机资产与恢复

[资产清单](local-assets.json)记录项目 `Content/` 下两款枪身的专属 UE 包和物品图标，含相对路径、字节数和 SHA-256。还原游戏外观时需同时保留项目已有的原厂枪械、镜具、握把与特效等共享依赖。

- 玄隼的可编辑母版、最终 FBX、内嵌 PBR 的 GLB 和纹理保存在[制作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R4)。R4 发布回执记录各材质及替换前的网格，图标恢复对应[图标回执](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R4_Release/icon.json)。
- 赤脊的制作源分别在 [R19 枪身](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit)和 [R20 镜座](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R20_ReceiverFit/PSO)。材质用到的概念源图、制作所需的中间母版与授权资产保留在本机。

## 公开仓库

两款游戏枪身的枪匠选项、装配与外观消费者，以及赤脊的数值、开火表现和火球触发改动按功能发布。公开版的角色宿主仍使用合并文件，接入点和专用服宿主的补丁前置见[运行时清单与接入说明](Integration/README.md)。

制作配方从[玄隼 R4](../../../SourceAssets/AKM/BlackFalconR4)、[赤脊 R19](../../../SourceAssets/AKM/IronSturgeonR19)与[R20 镜座](../../../SourceAssets/AKM/IronSturgeonR20/PSO)进入，随附所需的前版制作模块。重建需要本机作者母版、原始参考与授权游戏资产、Blender 和 UE 工具链。参考照片、模型、纹理、图标、隔离宿主和检测画面在本机保存。

两处 SKILL 记录了局部参考图有遮挡时的外形判断，以及用同一机位区分轮廓、漆面和内衬问题的方法。[模型制作](../../../skills/_shared/asset-model-workflow/references/blender-hardsurface-checklist.md) · [武器外观](../../../skills/_shared/ue5-weapon-workflow/references/weapon-finish.md)

## 退役材料与截图

两款枪身的迭代产物共 65,422 个普通文件，逻辑大小 26,691,316,415 字节。其中包括 396 张 PNG、45 张 JPG（含五张退役设计图）、被替代的导出和隔离构建宿主。本批 GIF 数量为 0。1,743 个目录联接另存为可重建的目标记录。D、F 盘分别使用本卷的 `trash/AKMLegendaryBodiesCloseout20261203/`，保留原相对路径。文件移动前后已校验 SHA-256。

历史交付回执保留拍摄当时的路径。需要取回某张截图时，用本机逐文件清单定位，按散列恢复；正式模型和图标继续从制作索引访问。[恢复说明](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261203/RESTORE.md) · [逐文件清单](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261203/all-files.jsonl.gz) · [归档回执](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261203/summary.json)
