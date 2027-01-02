# 树篱迷宫与全游戏 · 风雨环境联动

[制作目录](../../../Docs/Production/README.md) · [上一版水体](../ClearwaterV2Rain/README.md) · [正式资源清单](F:/FPSGAMEData/ArtProduction/GardenWeather/20261217/published.json) · [材质对应关系](F:/FPSGAMEData/ArtProduction/GardenWeather/20261217/links.json)

## 迷宫全区域

- [生成器](../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 放置石盆后按实际实例注册。水盘按原 V12 模型的八边形轮廓制作，外接半径 47 cm，本地水位 134.5 cm。固定营地和分流庭院均保留石材及雕刻，只有第 2 号材质槽接收水面交互。Boss 喷泉在哥特水材质确定后重新绑定，清除指向旧动态材质的记录。重新生成种子时解绑。
- [地砖](paving.ush) 在原高度、裂缝、边缘遮罩和两级连续噪声基础上做湿膜和浅积水。低处先连片，随天气湿度消退。反光由原生场景光照决定。T3 保留专用拼花，营地泥地独立处理。实际水面之外的积水是材质表现，不加水体碰撞、浮力或游泳。室内密道保留原地面。
- [树篱](sway.ush) 沿用 V53 的叶形、几何分级和退入墙面位移，只增加局部运动和小面积湿亮变化。垂藤上端减弱、墙冠放大，迎风与横风分开计算。[叶堆](litter.ush) 以原网格高度、叶龄和色变数据区分堆底与散叶。附近叶片可随脚步和风抬起，受潮后降低活动幅度，积水区加入小范围浮动。沿用原落叶昼夜调色。
- [石材](stone.ush) 结合方向、高度、湿度与遮挡给石凳、门柱、石盆、火盆石座、骸骨庭院、日晷及隐藏门外侧增加湿痕、渗水和局部青苔。金属、灯玻璃、燃烧材质和交互件不整件覆盖。

## 全游戏

[共用天气组件](../../../Source/FPSGAME/WeatherSurfaceComponent.cpp) 沿用 0.1 秒更新，[环境联动](../../../Source/FPSGAME/Water/GardenWeather.cpp) 根据局部玩家、天气和遮挡驱动已有 Niagara 资产及小范围湿痕。露天迷宫按实际遮挡处理，保留地牢世界和玩法身份。硬顶、桥面按碰撞遮挡，树冠和藤拱做部分衰减。没有碰撞的藤拱和凉亭额外取附近实例。迷宫局部遮挡场覆盖 9 × 9 个采样点，2 m 格距，滚动更新。树种和屋顶近似分类，可用组件标签 `RainCanopy` 或 `RainOpen` 指定。地牢室内不额外降雨，主神空间不安装环境材质。

`fps.RainQuality` 的 0/1/2/3 分别对应关闭新增雨效、低、均衡和高。近景预算为最多四个滴水点、两个脚步飞溅组件。非迷宫区域可复用两个落水湿痕。水面、地面、近处滴水和本地 UDW 降雨粒子按档位处理。采用 30/80/160 m 分段淡出，各类资产原有更短的几何或粒子剔除距离继续有效。没有给单块地砖、单株植被或单个房间增加更新组件。

## 生产与恢复

[stage.py](stage.py) 在 Work/WaterV2/GardenStage 创建隔离宿主。[sources.py](sources.py) 提取正式目录和实际材质连接，[grove.py](grove.py) 编译 31 个独立材质及材质实例和 1 个局部参数集合。[publish.py](publish.py) 只发布 /Game/Fluids/GardenWeather 的新包，实际目录由工程 Content 联接至 F 盘。原水体、原材质、原关卡均保留。

[上版源码备份](F:/FPSGAMEData/ArtProduction/GardenWeather/20261217/Before/) 保留 12 份生成器、天气、接触与配置改前文件。旧版备份不含新增文件及 FPSUDSBridgeComponent.cpp 的桥接行。回退时仅按差异合并，保护后续修订。

## 制作入口 ENV-GARDEN-R01

[登记源](../../../SourceAssets/ProductionMasters_20261228/NatureSources/ENV-GARDEN-R01/index.json) 使用本目录的 [共用表达式](garden_recipe.py) 和既有 F 盘材质采集记录。项目根运行以下命令会在全新目录生成 29 份着色表达式、两个实例父级、局部参数、包名和映射。此步骤不生成 UE 包。

```powershell
python -B -X utf8 SourceAssets/ProductionMasters_20261228/NatureSources/ENV-GARDEN-R01/rebuild.py Work/GardenSource-R01
```

后续 UE 制作遵循[队列要求](../../Build/README.md)。新宿主只在自身 GardenReceipts 下记录采集、改前源码、链接与发布清单。首版 20261217 仍供恢复与对照，空的 SourceAssets/GardenWeather 不再创建。正式关联和[双盘恢复记录](../../AssetHygiene/SourceConsolidation/NatureSources/ENV-GARDEN-R01/README.md)按最新分支取用，勿整批回放旧水面或覆盖活动关卡。
