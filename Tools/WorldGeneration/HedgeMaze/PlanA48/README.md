# V48　黑曜日晷中庭 · 9.6 米树篱样墙

[制作索引](../../../../Docs/Production/README.md) · [对照图和帧时](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261217-PlanA48/index.html) · [正式发布记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA48/published.json) · [上一版](../PlanA47/README.md)

## 作用范围

[生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在 HM_Theme_ObsidianSundial 左右侧墙寻找连续三个未被门洞和转角截断的 320 cm 网格。优先选择 +Y 一侧。只替换这一段的墙面和小枝。墙芯、碰撞、植被底层、V42 上部垂枝、V46 墙冠、藤门、日晷和其它区域不变。没有完整三格、资源不全或不在 T6 时沿用原有路径。专用服务器跳过装饰。

单机或房主在树篱迷宫内执行 `fps.HedgeMaze.TeleportRoom T6`。种子 9496338 对应中路第一间。站在入口、朝日晷的初始方向向右看，样墙中心在 X 18580、Y 1280 cm。其它种子随房间和通道位置调整。

## 资产和恢复

- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA48/) 包含 HM48_T6_Hedge.blend、Meshes、T_HM_A48_Cover.tga 和 kit.json。经 [build.py](build.py) 和 [growth.py](growth.py) 制作一个连续墙身、三组跨格生长的枝叶。复用 V22 叶缘轮廓、V10 叶脉图集和 V3 底材。V48 植被共 552 根枝、7,867 片叶。顶点属性存放叶龄和受光差异。1024 × 1024 像素的覆盖贴图保存贴墙阴影、层次、色调三路信息。
- 枝组使用不透明双面叶片材质与四级手工网格。三组枝条合计从 155,152 三角面逐级减到 10,810 三角面。保留 26 m 内叶簇，26–32.6 m 逐渐收回，34 m 剔除。原墙身位移仍贴合两端。[实际导入记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA48/settings.json)
- [stage.py](stage.py) 准备私有制作工程。[author.py](author.py) 保存材质与网格，[finish.py](finish.py) 复用保存的材质图更新着色参数。初次保存 7 包后 SemanticSearch 在退出时异常，后续材质进程正常退出，独立游戏已加载正式资源。[bind.py](bind.py) 和 [publish.py](publish.py) 将 7 个包发布到 /Game/Dungeons/HedgeMaze/PlanA48 并追加[目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json)条目。磁盘资产合计约 12.5 MiB，不代表运行显存。
- 正式 [FPSGAMEEditor 构建日志](../../../../Saved/BuildEditor/build-20261217-134336.log)。[V47 回退原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA48/Before/) 含生成器和目录。回退仅合并本次相关段落，保留后续独立修改，再按标准构建。NAS 待备份。

## 对照条件

[检查模块](Review/CourtObserver.cpp) 只在 [独立宿主](Review/host.py) 下通过 FPSGAMEEditor 构建。由 [attach.py](Review/attach.py) 复制正式游戏 DLL 并附加独立检查模块。正式 Content 保持引用，Saved 分离。仅在带 -HM48Compare 的编辑器开发游戏进程生成原版对照组件，正常运行不创建此副本。种子和传送使用游戏控制台的 RerollSeed 和 TeleportRoom，镜头基于这面墙的局部坐标。时间在测试进程中固定，拍摄时隐藏玩家模型。

- 14:00 日光、17:00 傍晚各拍 5 组相机。1920 × 1080、100% 渲染比例、D3D12、动态分辨率关闭。原始 PNG 保持渲染输出，[plates.ps1](Review/plates.ps1) 仅做并排缩略展示。
- 正式模块日光三轮依次为 Day、Repeat 和 Check。每机位按旧新、新旧、新旧、旧新的顺序交替，丢弃预热、切换和截图帧，每组 100 帧。[metrics.py](Review/metrics.py) 逐轮整理 GPU、Game、Draw 和实时间隔，[gallery.py](Review/gallery.py) 复核相机并合并展示。Dusk 只拍照。早期隔离链接的 Sun 试片采用修改前的材质，不并入正式数据。
- 结果仅代表一段样墙在该地图、机位及硬件上的整帧对照。两套资源均驻留，未做全迷宫部署、多人验证或独立渲染通道归因。
