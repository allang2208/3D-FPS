# 正式构建依赖

首次正式编译时，[StockFitCapture.inl](../../Source/FPSGAME/UI/StockFitCapture.inl) 的 Record 函数向 UE 5.8 的 GetSkinnedVertexPosition 传入只读矩阵数组，编译器报 C2665。单处参数改为可写引用，与 [ColdSteelWeaponIcons.cpp](../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp) 已传入的 BoundsBoneMatrices 和现有取点调用一致。限编辑器离线图标采集使用。

[单独的恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/OffhandAxeRun_20261218/BuildDependency/Files.json)保留该声明调整前后的文件。仅回退副手斧姿势时无需回退这个构建依赖。
