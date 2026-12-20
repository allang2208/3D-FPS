# T4 棘钟石碑广场 R1

- 逻辑入口为 SourceAssets/HedgeMaze，物理根为 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ThornBellR1，保留用户 Meshy GLB、ThornBell.blend、三份 FBX、4K D/N/ORM 和原声 SW_ThornBell.wav。
- 系统 Python 运行 prepare.py 并传入物理根，Blender 5.1 后台运行 split.py 并在 -- 后传入物理根。原始 GLB 以 Y 为高，转 Blender 后以 Z 为高。模型单位乘 4.88。地面、钟轴、舌端切口高度分别为 -0.724、0.368、-0.201。切掉钟体两侧与荆棘粘连的短段并封口。更换模型需重定切面。
- UE 5.8 隔离宿主禁用 Interchange FBX，TB_SOURCE 指向物理根，TB_HOST 指向宿主。PythonScript commandlet 运行 import_ue.py，正式包根 /Game/Dungeons/HedgeMaze/ThornBellR1。命令行使用工程 WORKFLOW 4.1 的缓存参数。
- T4 随种子生成，HedgeMazeDungeonGenerator 管理 AHedgeThornBell 生命周期。ColdSteelSkillCombat::ApplyHit 及 UE 点伤害调用 Strike。服务端限制冲量，以世界重力、阻尼、摆角止挡与钟舌碰撞模型推进，向客户端同步角度及敲击声。钟体与钟舌不阻挡角色，框架保留碰撞。新原生类型需要 FPSGAMEEditor 常规构建。
- 音频为原创 48 kHz 24 bit 单声道 9 秒模态合成，无外部采样。生成脚本和参数在 prepare.py。

R1 恢复批次 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-ThornBellR1（材质、贴图、声音）及 20261219-ThornBellR1c（三件网格、FPSGAMEEditor.log）。隔离宿主下按 Content 同名路径恢复。

## R1cm 房间实拍与尺寸修正

三件网格以 R1cm 为准。FBX_SCALE_UNITS 导出的顶点为米，UE 旧版 FBX 导入关闭自动单位换算并显式乘 100，钟轴与切面用厘米。材质、音效和贴图沿用 R1。20261219-T4ViewsR1 位于 F:/FPSGAMEData/ArtProduction/HedgeMaze/，ImportCm/Content/Dungeons/HedgeMaze/ThornBellR1/ 保存修正后的三个 SM_TB 包，Before/ 保留初版过小的网格与导入脚本。初版不用于当前关卡。
实拍采用独立 CourtObserver 模块与正式游戏 DLL，场景 /Game/GameMaps/Design/L_HedgeMaze_Subject，种子 73109。取景脚本、机位及日志存于该批次。画面在 F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T4_ThornBell_V1/RoomR1/DayCm/ 和 DuskCm/。Day/ 为修正前参考。

## T4 扩建与地面铜饰 R2

- 房型入口为 Content/ColdSteelData/hedgemaze_catalog.json 的 HM_Theme_ThornBell，正式生成入口为 Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp。10×8 格，32×25.6 米。钟架、钟舌、铜钟、音效与单独钟摆继续使用 R1cm。
- SolveLayout 在计算三路终点与最小间距之前预留 10 格进深。沿用三格下限及全路余量均摊，八格宽度留在当前分路边界内。保留原来的随机数调用，将 T4 横向居中，进出门优先对准钟下，夹在相邻房间合法门位交集内。算法版本变化会改变同种子房间的绝对位置，联机各端用同版生成器和目录。
- 四角各预留 2×2 格花圃，遇门内通路退让。沿用苗圃泥土、石沿和原石铺材质，火盆沿对角向外放，避开入口。碑脚种植使用独立随机流，落叶配方借用地环实例的原点和两处碑脚包围范围。
- R2 制作源为 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ThornBellCourtR2/，保留 BronzeRipple.blend、FBX 与两张程序纹理。以该目录为末参数，依次用 Blender 5.1 后台执行 build_court_inlay.py、系统 Python 执行 bronze_trim.py。FBX 顶点已按厘米建造，和旧钟架的单位不同，导入比例为 1。
- 隔离宿主为 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-ThornBellCourtR2/。用 TB_SOURCE 和 TB_HOST 分别指定制作源和宿主，禁用 Interchange FBX 后通过 PythonScript commandlet 执行 import_court.py。正式输出为 /Game/Dungeons/HedgeMaze/ThornBellCourtR2/。Before/ 中的旧生成器和目录只供提取本次字段，回退按 T4 局部合并，保留并行修改。R1cm 的实拍图为扩建前版本。
