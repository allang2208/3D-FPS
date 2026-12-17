# 树篱迷宫 · V48 全域精修（资产版本 V49）

[制作索引](../../../../Docs/Production/README.md) · [原 T6 样墙](../PlanA48/README.md) · [交互实机对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261217-PlanA49/index.html) · [发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA49/published.json)

## 接入范围

- [运行时生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在房间及通道分配墙芯后，根据网格、朝向、门洞与转角的实际截面放置新墙。[FWallCover](../../../../Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h) 从种子、墙线和位置确定植株，不消耗布局随机流。同向相邻标准墙按奇偶站位使用互斥的三种造型。只在无门、无柱的连续平面上允许叶尖跨越接缝，墙面端点保持在原位置。内外角由正向端收边。通道石柱两侧预留各 62 cm，在剩余的 98 cm 宽度布置小叶簇，房间不新增装饰柱。
- 保留原藤门、门柱、灯具及 V46 贴合门套。普通门肩只覆盖回墙的直段，封顶门两面在 555 cm 以上补叶，暗道入口保留专有石门和下部轮廓，补齐上方树篱。碰撞和导航仍由原结构负责。地下石室不改成树篱。
- [固定区](level.py) 沿用营地、入口和过渡区原 234 个墙面实例的位置、朝向、高度和开口。窄于或等于 42 cm 的收口只铺墙面，保留原有墙冠。[地图和模型读回](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA49/map.json)
- 每个普通客户端仅启用新版墙面，专用服务器跳过新装饰。八套资源中有缺件时保留原有生成路径。仅检查用开发参数 -HM49Compare 额外建立旧版墙面用于同一场景比较。

## 制作和性能

[源目录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA49/) 中有 HM49_Gardens.blend、Meshes、botany.json、kit.json 和 T_HM_A49_Cover.tga。[build.py](build.py) 和 [growth.py](growth.py) 按 V22 的叶片轮廓、V48 的枝组方法制作六套 320 cm 宽的标准墙和两套 112 cm 宽的窄墙。近景叶缘从 14 点提升至 20 点并平滑轮廓，远景保留外侧分枝和叶团。叶背使用双面植被散射，改善背光时的色调。八套共用一张 2048 × 1024 覆盖图。保留已有扫描贴图、叶脉、天气和高度位移。未改动全局照明、画质配置或游戏规则。

- [stage.py](stage.py) 创建隔离目录和改前副本，[author.py](author.py) 导入网格及四级枝叶，生成 [枝叶材质](spray.ush) 和 [墙身材质](relief.ush)。初次导入保存 19 个包后，SemanticSearch 在退出时异常。后续独立加载读回材质绑定、贴图和模型级数成功，地图保存进程正常退出。
- [bind.py](bind.py) 与 [publish.py](publish.py) 将 16 个静态网格、2 个材质和 1 张覆盖图发布到 /Game/Dungeons/HedgeMaze/PlanA49，并更新[目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)及 /Game/GameMaps/Design/L_HedgeMaze_Subject。19 个资产包约 28.95 MiB，为磁盘大小。[网格层级和边界](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA49/settings.json)
- 标准枝叶从 60,736–77,022 三角面降至远景的 1,890–2,570，窄枝叶降至 460–480。HISM 按网格批量创建，注册结束后统一构建树。23.9–29.4 m 收回，31 m 剔除。墙芯投影，不使用逐叶实时阴影、逐株 Tick 或额外碰撞。
- [正式 FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261217-143143.log)。[V48 回退副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA49/Before/) 保存原地图、目录、生成器及 HedgeMazeGardenArt.h。回退时保留同期独立修改，同步恢复相关文件并重建编辑器模块。NAS 待备份。

## 实机复现

通过 [host.py](Review/host.py) 在 Work/HedgeMazeCamp/A49Play 建立私有宿主，[attach.py](Review/attach.py) 使用正式项目游戏 DLL，引用正式 Content，Saved 独立。使用 -game -RenderOffscreen -d3d12 -sm6 -ClearwaterNoMenu -SkipStartupMenu -CourtOutput 指定目录。单机角色保留碰撞并关闭受伤。日光对照开启 -HM49Compare，测量切换整个随机布局的旧版与新版墙体时的 GPU 整帧变化。固定区和门套结构共用，不以整帧差值推算单个渲染通道、显存增量或多人表现。正常模式 -WallSurvey 逐种子观察角色落地和组件位置，不载入旧版对照分组。

[实机记录模块](Review/CourtObserver.cpp) · [逐帧统计](Review/metrics.py) · [出图](Review/plates.ps1) · [多种子汇总](Review/sheets.ps1) · [交互页](Review/gallery.py)

### 2026-12-17 正式版实测记录

[五种子实测日志](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49/Seeds/run.txt) · [九机位逐帧记录](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49/FinalDay/frames.csv) · [汇总统计](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49/FinalDay/stats.json) · [傍晚实机](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49/FinalDusk/run.txt)

- 最终版用 Seeds、FinalDay、FinalDusk 三组结果。早期 Survey 按组件名前缀检索藤拱，改为按 V11 精确网格标识并独立记录门洞数。旧试拍不参与统计。
- 9496338、73109、32861、2048971、7654321 合计 155 间房、170 条通道、4,356 段普通墙面。345 套门框与藤拱位姿匹配，242 根装饰柱的两侧窄枝位置和宽度符合预留值，生成器记录 721 处转角。各局加载八种枝组，地图连通，布局报告无重叠，T1 至 T6 共 30 次传送均落地。未逐叶检测相交。
- RTX 3080 Ti，1920 × 1080，D3D12，100% 渲染比例。每机位每版记录 400 帧，共 7,200 帧。最大 GPU 帧时中位数增量为中庭 0.411 ms，通道为 0.245 ms。采用 V48 样墙已存在的随机迷宫作为对照。非全新场景的绝对成本，未测多人及独立显存增量。
