# FPSGAMEEditor 构建依赖

- 首次链接时新增的 GenericMagazineWire.cpp 还未进入构建清单。UE 随后的构建已收录这一编译单元，未更改该文件。
- [晾鱼组件](../../Source/FPSGAME/WorldGeneration/ForestHangingFishSway.cpp)中旧式 UWorld::GetPawnIterator 在本工程的 UE 5.8 头文件中不可用。使用 EngineUtils.h 的 TActorRange<APawn> 遍历同一世界，沿用原来的有效性判断、位置、速度和摆动计算。
- [单独的构建依赖恢复文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/GunplayCalibration_20261218/BuildDependency/Files.json)保留适配前后的内容。只回退枪械标定时不需要改动场景组件。
