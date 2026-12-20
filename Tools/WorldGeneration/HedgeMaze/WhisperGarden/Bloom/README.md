# T5 低语界碑花园 R3 · 白蔷薇、花穗和低语

[制作目录](../../../../../Docs/Production/README.md)和 [WORKFLOW 4.1](../../../../../WORKFLOW.md#41-存储分配与文件操作边界) 规定的位置如下。

- 制作源 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR3/`，含 WhisperGarden.blend、FBX、图集、三份 WAV、provenance.json 和 Fab 分项源记录。工程逻辑入口为 SourceAssets/HedgeMaze/。
- 独立制作宿主 `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-WhisperGardenR3/`。Before/ 保存 R2 的生成器、碑体和目录，Review/ 为单独取景宿主，Review/Final/Content 与 Plugins 引用正式目录，不是备份。原图在 `F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T5_WhisperGarden_V1/UE_R3/`。
- 正式包根 `/Game/Dungeons/HedgeMaze/WhisperGardenR3`。保留现有 8×8 房间、碑轴、四叶地拼、V3.2 座圈、转动与地面烟尘。入口为 HedgeMazeDungeonGenerator.cpp 和 HedgeWhisperStele.cpp/.h，模型目录为 Content/ColdSteelData/hedgemaze_catalog.json 的 wg3_*。旧版恢复只反向合并本轮对应的 T5 段落和字段，不要整体覆盖并行修改。

## 来源与恢复步骤

1. 设置 WG_SOURCE 为上述制作源，WG_STAGE 为制作宿主，WG_RECIPE 为本脚本目录。Fab 目录保留两套 Quixel Megascans 2K 免费素材的原件和下载时的条款数据。仅在缺失时运行 obtain.py。[Rose Plant](https://www.fab.com/listings/d129c083-e257-40e2-964e-97a3cb2f729c) 提供叶脉、粗糙度和纹理；[Rose Flowers](https://www.fab.com/listings/76883aaa-5ae0-4203-b6df-af338f0c383e) 提供浅色花瓣与表面微纹理。用项目原有的常春藤枝组补墙面，不要将原始 Fab 文件作为独立素材再分发。
2. 系统 Python 运行 maps.py 从上述纹理与 R1 原始蒙纱碑构建图集、流动噪声、独立唇缝遮罩和三段原创 48 kHz 24 bit 无词气声。Blender 后台执行 flowers.py，末参数为 WG_SOURCE，厘米导出。花冠、花瓣、花蕊、叶片、花穗、弧形冠枝与下垂花藤均为三维结构。请保留两套 UV。
3. UE 5.8 私有 PythonScript 宿主使用传统 FBX，预置原始 T_WG_Oracle_* 贴图与 MPC_FPS_Weather 依赖副本。执行 import_ue.py，仅取 R3 目录的正式包。近距保留原模型，花丛、花穗、花拱和垂枝建立四级 LOD，花瓣与雾体不参与导航和碰撞。
4. 只在白花主题房的苗圃按局部高度场种植，保留入口避让。门楣按原 V11 椭圆半轴与拱顶位置排布。材质的 WGPhase 与声音间隔按每碑初始朝向错相，局部体积雾附着转动碑身，近处才发声。未添加玩家操作、触发谜题或改变战斗规则。独立截图不开声音，音频以单独的 WAV 为准。

## 最终版本 Ivory
UE_R3/Ivory 为最终日间实拍，Day 为已替换的第一轮材质。以 index.html 展示，保留 Before/ 八个同角度 R2 机位。花卉第二 UV 通道用 1−V 恢复 Blender 器官编号。口部是封闭代理网格内的 20 步局部视线积分，唇纹与气息分别使用遮罩与双频变化。近距无词气声按 2.7 秒间隔分时触发。截图没有录制场景音轨。

[R4 后续](Overgrowth/README.md)已替换原墙藤，并取消碑旁直立花丛与耳语播放。此处 R3 音频为历史制作记录。
