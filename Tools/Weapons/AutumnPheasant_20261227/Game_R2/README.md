# 秋林飞雉 · Game_R2

沿用 [Game_R1](../Game_R1/README.md) 及 [Fittings_R1](../Fittings_R1/README.md)。本版本只修改 725 的展示、瞄具与战术挂件接入。保持既有动作、V 键模式、双联装填、枪店与配方、弹丸数量及属性成长。

## 运行时入口

- `Weapons/OverUnder725Fittings.h` 依据上管、下管和随动骨骼定义显示方向。原枪没有可用于确定朝上的弹匣挂点。图标的世界坐标、拾取包围盒的组件坐标、改造台和炮塔共用这个参考系。仅 725 变更图标缓存键。
- `Weapons/OverUnder725Fittings.cpp` 和 `OverUnder725Offsets.inl` 确定共享瞄具和专用桥座。上座、镜体和底部挂件各自随 `tag_barrel_attach` 运动，变倍环或选择旋钮另挂在镜身的原厂插槽上。柜台、切枪、拾取和物品预载使用同一配方。第三人称装配保留活动骨名及旋钮原始插槽偏移。
- 游戏内根目录为 `/Game/Weapons/OverUnder725/Fittings`。上座采用通用、EOTH 和 KV 三款。下挂三款分别合并双箍、夹脚和灯体，保留 Emitter 与 AimGuide。原厂选项卸下整套，瞄具和单个底挂互不依赖。
- `Content/ColdSteelData/gunsmith.json` 的 `ue_725` 条目开放 optic、tactical、reload_device。沿用共享配件规则、通用图标和设计图，不启用第二战术槽。视模、照明、倍率以及游戏性由项目原有系统负责。前期展示用的空座状态只在 Blender 母版中保留。

## 制作和回退

- Blender 5.1 后台执行 `export.py` 与 `factory.py`，常规 Python 运行 `atlas.py` 和 `registration.py`。导出源为上一版带配件的 Blender 母版。切线和局部 UV 修正只处理 725 使用的导出副本。保留原共享资产。
- 先运行 `run.ps1 -Stage Import` 保存 725 资产，再运行 `catalog.py` 登记 725 武器行和两张原厂图标，随后运行 `Tools/UI/validate_modification_copy_standard.py`。通过 `Tools/Build/Build-Editor.ps1` 构建 FPSGAMEEditor。
- 按需检查展示时使用 `batch.py` 生成独立图标清单，`run.ps1 -Stage Review` 捕获背包图标，`fallback.py` 用原厂图更新静态图标。`run.ps1 -Stage Station` 在临时档案中把 725 放进背包，分别捕获原厂状态和经改造台选择配件后的状态。结果在 `Review/Station/shots`，装配清单在 `Review/Station/anchor_audit.json`。`run.ps1 -Stage Desk` 另存全景红点与赐福激光镭射的指定组合图，归档名为 `LaserDesk.png`。复作使用独立版本目录，保留原档。
- 脚本位置为 `Tools/Weapons/AutumnPheasant_20261227/Game_R2`。中间文件和日志保存在同名 `Work/AutumnPheasant_20261227/Game_R2`。制作源归档至 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Game_R2`，预览存入 `F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Game_R2`。原表快照仅供提取历史 725 条目，回退时保留其他武器的并发改动。

## 2026-12-28 交付记录

编辑器目标构建成功。UE 离屏捕获 10 张背包图标与 3 张改造台画面。原厂和三项试装各 3 个指示点，均无引线交叉、穿卡或隐藏点。改造台为临时背包中的试装预览，未提交到玩家档案，未进入实际游戏或联机。

末次底挂重导入保存完成后，UE 在退出阶段发生访问异常，手电 FBX 导入阶段有近零切线警告。独立 UE 进程重载已落盘的底挂后，三款各三级 LOD 渲染网格的异常切线计数均为 0。详见工作目录的 `Import-20261228-115325.log` 和 `Desk-20261228-131744.log`。恢复使用 `Refined` 目录中的 6 个 FBX。
