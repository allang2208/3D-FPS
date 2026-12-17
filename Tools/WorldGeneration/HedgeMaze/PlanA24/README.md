# 树篱迷宫 V24 · 残破庭院

2026-12-15　[功能索引](../../../../Docs/Production/README.md) · [制作源索引](../../../../SourceAssets/HedgeMaze/README.md) · [V23 基线](../PlanA23/README.md) · [批次与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24/)

## 场景与生成规则

- [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 的 GenerateWithSeed 供首次生成、NetworkSeed 同步和 RerollSeed 调用。所有求解成功的种子都经过 BuildGeometryFromLayout。房间格的归属为非负编号，通道格为 -(CorrId + 2)。前者、混合墙角和门口不再安装 9.6 米的高壁柱。唯一保留的高柱放置点受通道归属、515 cm 门口避让和格点节奏约束。保留 V7 黄杨墙皮、两侧转角收口、V11 现役藤门和原有门灯。仪式物件与房间中心主题保持各自用途。
- [静态入口](level.py) 中的 13 根高壁柱和 6 件附属挂链隐去且停用碰撞，露出连续的黄杨墙面。保留原件以便恢复。32 株静态灌木按 V18 地形及 V6 石面重新定位，固定前庭仍使用原来连续的雕刻地形。地下密室不随地表调整。
- [落叶](build.py)以 V23 单组叶片数乘 3，表层受邻近叶片和朝向影响逐层堆高，下层压暗。砌边中心线到外壁是 12 cm，随机区叶堆中心约在外壁外 5.5 cm，摆件外约 3–5.5 cm，完整叶片可伸入边缘。成对的路沿端点额外补角。移除了旧分流环的落叶禁区，保留门口净空。入口 316 组，固定区变化包括取消旧柱脚散点。随机区继续分 16 组 HISM，最多 4200 簇。3 倍指近景单组的叶片生成数，实际可见数量随遮挡、土坡、间距和 LOD 而变。中远景大簇分别保留约三分之一及九分之一的单叶，保留扫描底层。
- [苗圃土面](soil.py)由 3 块 320 cm 的 33×33 高程网格组成。不同块共用可正反拼合的四边，边界法线也按周期邻点求取。内区加入斜向浅沟、低脊和小幅土块。允许任意直角旋转，三块表面的高度范围合计为 1.7–10.2 cm。沿用 V18 湿泥、壤土和腐殖层，世界坐标混合与法线方向不跟随地块旋转。碰撞使用真实三角面。[共享采样](../../../../Source/FPSGAME/Dungeons/HedgeMazeNursery.h) 让灌木根部和[积叶](../../../../Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp)按同一块、朝向和对角三角形取高。
- [丘陵灌木](author.py)来自 /Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_A 至 D，沿用原 Nanite 枝叶和材质。A–C 按枝梢组合、D 按叶簇修剪，共调整 570 个外层节点，保留分枝连接点和枯枝。迷宫使用独立副本。生成时按冠幅、株高和偏转分别适配，墓园石棺旁留空。布局求解和植物使用独立随机流。
- [地砖](paving.ush)去掉分流圆环、亮线和沿路的额外装饰砖带。保留原 V3.2 铺石的四通道、逐砖坐标、烘焙法线、湿润响应与 POM。通过 [relief.ps1](relief.ps1) 在 2K 高度数据的 G 通道中构造 16 组不同的断口、崩角和缺边。约 24% 的砖按种子参与破损抽取，未改铺石间距或碰撞面。破损色、环境遮蔽和粗糙度在浮雕命中点取样，主步进保持一次高度采样。

## 制作和恢复

- 工程入口 D:/FPS3D/FPSGAME/Content/ 联接到 F:/FPSGAMEData/Content/。新增 /Game/Dungeons/HedgeMaze/PlanA24/ 下的 24 个网格、2 个材质及 1 张高度贴图。更新 /Game/Dungeons/HedgeMaze/Materials/M_HM_V6_FlagstoneRelief 和 /Game/GameMaps/Design/L_HedgeMaze_Subject。[正式目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)接入 23 个随机区网格槽位，入口直接绑定其余一个网格。
- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA24/) 含 Autumn24.blend、Meshes、T_HM_A24_Height4.png、soil-grid.bin、beds.json、kit.json、roots.json 和 approach.json。重制以本批 [recipe.json](recipe.json)、V23 单叶轮廓与固定锚点为基础。按新批次保存基线，执行 baseline.py、inputs.py、hazel.py，Blender 后台运行 build.py 与 roots.py，再运行 relief.ps1。UE 无界面执行 author.py，canopy.py 可单独续做灌木与材质。用 level.py 保存静态地图，用 publish.py 合并正式配置。
- [V23 原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24/Before/)保留原地图、目录、铺地与泥土材质、生成器与旧落叶源码。按差异恢复本轮修改，保留并行工作，V24 新增文件及独立包可留库。NAS 待备份。
- [构建记录](../../../../Saved/BuildEditor/build-20261215-154517.log) · [材质与灌木](../../../../Work/HedgeMazeCamp/A24_canopy_154845.log) · [地图保存](../../../../Work/HedgeMazeCamp/A24_level_154945.log)。已查阅实际材质、灌木结构与生成路径，已构建 FPSGAMEEditor。构建时未做实机验收。

## 2026-12-15 追加截图检查

[原片与对比页](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA24-Selected/index.html) 包含 38 张 1920×1080 原片。黄昏 73109 共 18 张，其中 6 个机位与 V22 留档的相机、视场角及光源设定一致。日光 32861 共 20 张。审片使用临时灯光，未写回关卡。旧版强制 LOD0 并关闭 Nanite，本次采用项目的细节等级和 Nanite 设置。两组仅供场景构图与材质参考，不能直接推断游戏运行中的天气、曝光、帧率或多人表现。

- [正式离屏拍摄](warm.py) 使用后台 UnrealEditor-Cmd 的 ExecutePythonScript 及 RenderOffscreen 模式。先生成关卡，然后每个机位连续调用 SceneCapture，等待至少 29 帧再取样。输出在 [Warm](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA24-Review-R2/Warm/) 与 [Day](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA24-Review-R2/Day/)，由 [album.py](album.py) 收集到对比页。[首次拍摄](capture.py) 的黄色块状叶片及简化石龛在预热后消失，首轮和自动捕获的试片均未入选。
- 两个种子的分流房内均未记录 9.6 米高壁柱，房外通道保留。庭院全景中已无旧圆环和三路线。石凳、火盆与石沿均可见靠边积叶。苗圃部分空地偏大，日光下叶堆接触阴影弱，部分石钵和火盆的朝向使迎面视角看不出明显堆积。仅抽查两组种子。
