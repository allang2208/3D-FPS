# 沉眠之庭 T8 · UE R2

[制作目录](../../../../../Docs/Production/README.md) · [存储规则](../../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [Blender R1](../README.md)

- 正式输出位于 /Game/Dungeons/HedgeMaze/CanopyRestR2。对应工程 Content/Dungeons/HedgeMaze/CanopyRestR2，实际位于 F:/FPSGAMEData/Content。项目的 [目录表](../../../../../Content/ColdSteelData/hedgemaze_catalog.json) 注册 T8、rest8_bed、rest8_leaves、rest8_verge 和 HISM_CanopyBed 的落叶接触范围。[生成器](../../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 与[地面落叶](../../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp) 沿用原有布局管线。地图本身无需存入布景副本。
- 主题池从 7 项扩展为 8 项。继续洗牌取 6 间，每路两间且不重复。种子重建结果会因池大小改变，联机两端需同版。T8 走轴向进出，10×8 格，名义尺寸 32×25.6 米。主体按 1.12 倍摆放，中心横向偏移 4.55 米，主通道保留。侧边长凳按门洞留空。烛台、蕨类、飘叶和地面落叶使用现有资产。
- 石榻、主干和石基为单个 Nanite 主体，显式切线，17 个独立凸包。树冠为一个双材质网格，四档均复用同一组图集。每档 UV0 为图集，UV1 为叶尖权重，UV2/3 保留线性色调和相位。近景橡叶图集按 R1 取样的 T5 / A53 色彩基准，并为树冠内部叠叶调整暗部和饱和度。叶片的遮罩保留 mip 覆盖率。枝条、收边砖与树叶均无碰撞。
- [叶尖风动](wind.ush) 读取既有 /Game/Fluids/GardenWeather/MPC_GW_Local 的 GWAir，由 GardenWeather 的风向、风力和阵风驱动。29 至 43 米逐渐减弱，44 米停止计算偏移。干湿响应读取天气 MPC。复用渲染端位移，不增加逐叶 Tick 或网络传输。专用服只保留石榻主体与石凳等实体。
- 新建 30 块切角倒边石组成独立踏边网格，沿用 /Game/Dungeons/HedgeMaze/BrokenWingCourtR2/M_BW2_Cap 的 v3.2 四路投影、尺寸与遮蔽通道。踏边搭入第一级石基。游戏版导出修整了绒毯落点与极小 UV 面，保留 Blender 原件。
- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyGameR2/) · [批次与原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyGameR2/) · [重新载入记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyGameR2/Host/readback.json) · [发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyGameR2/published.json)。恢复时保留并行编辑，仅合并 Before 下两个源文件对应的 T8 片段和 catalog_before_merge.json 的对应目录键，其他房间及共享材质不回退。
- 复现顺序为 Blender 5.1 后台 export.py、外部 Python stage.py、UE 5.8 隔离宿主的 import_ue.py 和 readback.py、仅本批次的 publish.py。T8_R1 指向 CanopyRestR1，T8_GAME 指向 CanopyGameR2，T8_RECIPE 指向本目录，T8_HOST 指向本次独立 Host。capture.py 和 shoot.ps1 为独立实机镜头，未部署入正式游戏。


## 实机记录

[正式工程构建](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CanopyGameR2/furnish.log) · [Nanite 和树冠四档读回](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyGameR2/Host/readback.json) · [镜头与视口](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/UE_R2/Final/run.txt) · [九张原图](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/UE_R2/T8_SleepingCourt_73109.zip)

最终镜头使用 FPSGAMEEditor 正式模块副本及正式 Content。L_HedgeMaze_Subject 在游戏模式按种子 73109 生成，游戏时间 12:39，D3D12 SM6，1920×1080，屏幕比例 100%。截图相机隐藏玩家与 HUD。Day 为修整前工作图，交付取 Final。静帧不衡量风动、帧率或联机表现，本轮未做独立性能或联机测试。
