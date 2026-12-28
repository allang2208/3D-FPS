# F 版网格

[可编辑终稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R6/F/DE50_Ferro_MKIV.blend) · [渲染网格数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/assets.json)

UE 中枪身本体由 298,610 减至 175,734 个三角面。单持完整网格 219,604 面，双持每侧 197,669 面。按分件限制边折叠，保护 UV、法线、权重和形态位移，亮面和金属圆柱保留必要支撑边。

保留 F 目录内的分件、单持与双持合并场景、三份 FBX 及发布与分件记录。需要重建时用 compile.ps1 生成简化库，再用 Blender 5.1.2 依次执行 optimize.py 与 assemble.py，参数均传入 `-- F`。前者读取 Game_R2 的减面母版，后者复用 Game_R2 的绑定规则与外部原厂 RefExport。只需重新导入时使用 run_ue.ps1 的 release 步骤。original 和 after 读取正式网格，历史数据需要保留时使用独立输出批次。
