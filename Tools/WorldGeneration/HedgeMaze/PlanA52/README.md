# V52　树篱迷宫 · 门侧闭合和叶面反光

[制作索引](../../../../Docs/Production/README.md) · [正式发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA52/published.json) · [FPSGAMEEditor 编译日志](../../../../Saved/BuildEditor/build-20261217-195854.log)

## 结构

- [固定入口](level.py) 沿用原带灯门柱、藤拱和门洞。营地原墙圈内切线距中心 1264.3 cm，通道内半宽 249.3 cm。第一段用半径 78 cm 的圆弧连接斜墙和直廊，过渡房两端用半径 70 cm 的圆弧收口。隐藏多余的旧柱状端面及顶盖，原墙芯调整范围后继续负责阻挡。实体叶片、墙冠和藤蔓按对应轮廓移位。旧墙芯不另投影。
- [闭合件](build.py) 从原地图中读取的坐标构建。固定出口止于 X 4580 cm，分流庭院西门位于 X 4660 cm。新 Dock 将首段通道和庭院内侧面连成整体，接缝背侧设内嵌搭接，门柱中间保留可走宽度。左右两片为同一资产。入口网格不随切换种子改变。
- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 依照 [门洞登记表](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 计算应当开放的两格房间边界。同一房间或通道内部不加墙。若正交拐弯的 2×2 铺路块贴到额外的房间边，房间侧只生成一次 31.4 cm 厚、带简单碰撞的完整分隔面。合法的入口继续开放。未改主题池和寻路随机流。
- [材质制作](author.py) 在独立目录派生六份材质。底墙和门套近景高光参数从 0.274–0.329 降到 0.125–0.16，粗糙度下限从 0.385 提高到 0.608。墙冠、墙叶、攀枝及垂藤分开设置，保留叶脉、透光、天气响应、V51 遮蔽和原位移。石材、金属、灯具和场景曝光不变。

## 生产与恢复

[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA52/) 内含 HM52_GateReturns.blend、Meshes 及 kit.json。[stage.py](stage.py) 准备私有工程，[geometry.py](geometry.py) 读取旧墙的变换和边界。[bind.py](bind.py) 写入 [目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)，[publish.py](publish.py) 发布 4 个模型和 6 份材质到 /Game/Dungeons/HedgeMaze/PlanA52，并更新 /Game/GameMaps/Design/L_HedgeMaze_Subject。旧件及植被调整详见 [地图回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA52/map.json)。

[V51 回退原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA52/Before/) 保存旧地图、目录、HedgeMazeDungeonGenerator.cpp 和 HedgeMazeGardenArt.h。回退时只合并本次变化，保留其它迭代，重新构建 FPSGAMEEditor。NAS 待备份。旧场景读取进程退出时曾遇到异步网格编译断言。正式制作、地图保存、编译与发布已完成。未启动游戏或进行实机验收。
