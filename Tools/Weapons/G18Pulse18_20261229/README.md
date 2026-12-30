# G18「追猎脉动」与独立智能标记子弹发射器

[制作索引](../../../Docs/Production/README.md) · [发布和恢复](../../../Docs/Publication/G18Pulse18_20261230/README.md) · [动作、音效与联机规则](../../../Docs/Publication/G18Pulse18_20261230/Integration.md) · [双持开火选择](../../../Docs/UI/pistol-fire-selector-20261230.md)

## 现行版本

这是同一套交付的不同组成部分。目录名保留实际产出编号，便于找回源文件。枪身、专属反射镜、手枪战术挂件各自独立。标记弹在工作台制作，每次击发消耗一枚，无冷却。标记敌人或硬表面后，装有发射器的手枪按实际弹丸数追踪，保留暴击。换模式保留已入座弹。共振和处决只属于追猎脉动枪身。

| 组成 | 保留入口及作用 |
|---|---|
| 美术模型 | [R5](R5/make.ps1) 为定稿 CAD、光滑外壳、精修拨片和瞄具基准。R2、R3、R4 留下 R5 实际调用的几何、纹理和出图函数。最初的用户参考图仍由 R2/finish_detail.py 读取。 |
| 游戏模型 | [瞄具和骨架供体](Game_R1/b_split.py)、[单圆口](Game_R9/body.py)、[枪身与发射器拆分](Game_R14/split.py)、[最终绑定](Game_R14/bind.py)和[正式表面](Game_R14/publish_finish.py)。最终六套骨骼 FBX 使用 Game_R14/Rigs。早期 R1、R9 的临时整枪 FBX 已移出，若从头建包需要先按相应 b_bind.py 或 bind.py 生成中间文件。不能向已有正式包整批重放首次导入。 |
| 标记弹和活动件 | [弹体](Game_R4/marker.py)默认输出 TangentR2，原图标另存。FrontFeed 只保留[托架](Game_R6/front.py)。[SinglePort](Game_R9/collar.py) 的环口和就绪灯与[小件 LOD 策略](Game_R25/p18_prop_policy.py)配套。 |
| 手部动作 | [提取母本](Game_R15/extract.py)、[曲线生成](Game_R15/author.py)、[导入](Game_R15/publish.py)。六枪共九个配置，含原厂和脉动两种 G18 及三种 RSh-12。重建九套时设置进程变量 `P18_REBUILD_ALL_PROFILES=1`。默认 batch.json 只描述最后一次局部修订。双持从各自原生换弹片段取下收和回位，跳过抛匣。 |
| 屏幕和 HUD | [枪身屏幕](Game_R19/publish_display.py) · [装填与共振条](Game_R23/publish_meter.py) · [心电图及蓄力](Game_R26/publish.py)。Game_R21 和 Game_R24 提供首次建图，读取 R26 最终着色器。 |
| 音效 | [混音](Game_R28/mix.py)使用三个原始声源。选定 E、F 后由 [Game_R29](Game_R29/prepare.py)制作立体声和空间声母带，调用[首次导入](Game_R29/publish.py)。 |
| 最终爆发 | [R30 能量粒子](Game_R30/README.md)。两种效果均以服务器命中事件为准。 |
| 专项诊断 | [Game_R25](Game_R25/)保留动作矩阵、联机和网格回读入口。旧审查版本只用于历史归档，不表示 R30 已复测。 |

## 本机依赖

- 工作区 D 盘工程 `Content` 指向 F 盘运行库。正式包以 `/Game/Weapons/G18/Pulse18_20261229/` 为根。另需 ColdSteelData 图标、X13、MW19 手臂与换弹、基础战术挂件、字体和效果供体。二进制与用户原图不随 Git 源码发布。
- 美术源为 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18Pulse18_20261229/`。保留 R5 母版和 CAD、R1/Reference 中的原始概念、R1 活动供体和反射镜、R9 圆口及手部母本、R14 模块、R15 曲线、R28 混音输入、R29 母带与关键回执。模型和游戏导出属于不同用途。
- `F:/FPSGAMEData/ArtReviews/Weapons/G18Pulse18_20261229/Game_R15/` 下的 Base、GripLeft 和 Release 只留拟合代码读取的姿势和几何数据。不要用新动作覆盖这些输入。Release 的 rsh_prism_handstop_R0 用于求手腕撤出偏移。
- `Work/G18Pulse18_20261229/` 保留分件清单、当前发布回执和本机归档清单。制作工具见 [构建队列](../../Build/README.md)。有权执行时 UE Python 一律从项目根经 Invoke-UEPython.ps1 提交，C++ 使用 Build-Editor.ps1。
