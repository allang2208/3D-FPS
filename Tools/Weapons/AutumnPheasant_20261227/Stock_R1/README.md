# 725 秋林飞雉 · 原厂枪托改造栏

版本为 `AutumnPheasant_20261227/Stock_R1`。原厂 725 直接使用现有 `stock` 栏。无需额外枪身，未装改件的存档继续使用原厂胡桃木后托。双联快速装填、瞄具、战术挂件和长短管沿用原配置。

## 选项和数据

- 原厂枪托、无托、玄羽竞赛后托、战术骨架枪托、镂空轻型枪托、高性能后托、战术伸缩枪托、可调式战术后托。高性能和可调式两款沿用共享特殊与传说设计图。玄羽使用 [Modern_R3](../Modern_R3/README.md) 的精修肩垫，作为外观选项，不额外改变属性。
- 无托选项 `725_stockless` 保留胡桃木握把和包边，不显示后托、杆件或空套筒。腰射散布 -25%、开镜耗时 -25%、后坐力 +40%、枪械稳定性 -50%。[Icons_R2](../Icons_R2/README.md) 已纠正旧版方向，开镜耗时按 `ads_percent=-0.25` 与枪管、瞄具的耗时词条相加。弹丸散布不变。
- Blender 5.1 打开 [725_Rears.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Stock_R1/Source/725_Rears.blend)。选中 `00 • 725 | 配件切换`，用 Stock 切换 0 玄羽、1 骨架、2 轻型、3 高性能、4 伸缩、5 可调式和 6 无托。原厂后托另存于原版母版。新握颈、六瓣螺钉和金属轮廓贴合到曲面。游戏保持原厂护木，不强制使用竞赛版的护木嵌片。

## 接入与恢复

- 原厂枪管及短枪管各有一份移除后托的载体网格，沿用原动作骨架、手臂形态键和材质。7 套后部外观以 `WPN_root` 为基准，沿用项目的后托组件、预载、背包图标、掉落与第三人称装配。无托使用独立握把网格，第三人称保留原有持枪参考，避免把握把尾部当成枪托抵肩点。还原原厂时换回既有整枪网格。入口为 `Weapons/OverUnder725Fittings.cpp` 和 `Weapons/SkeletonStockVisual.cpp`。
- 正式资产位于 `/Game/Weapons/OverUnder725/Stocks`，项目 Content 联接到 `F:/FPSGAMEData/Content`。图标位于 `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms`。制作源和原表快照归档至 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Stock_R1`。工作目录为 `Work/AutumnPheasant_20261227/Stock_R1`。回退时只还原本枪选项、共享设计图新增的 725 条目与新增的两组载体服装映射，不能整表覆盖其他修改。
- 从项目原版和 Short_R1、Modern_R3 母版复作，先用 Blender 后台运行 `carriers.py`、`palm.py`、`stock_meshes.py`、`icons.py`，常规 Python 生成 `palette.py` 的 4K 表面图集。使用 `Tools/Build/Build-Editor.ps1` 共享构建与 `import.ps1` 排队发布。仅在新目录生成，已有资产按保存记录续接。执行 `catalog.py` 后运行 `Tools/UI/validate_modification_copy_standard.py`，最后用 `publish.ps1` 归档。
- 仅进行必要构建、导入及规定的文案门禁。没有启动游戏或联机验收。
