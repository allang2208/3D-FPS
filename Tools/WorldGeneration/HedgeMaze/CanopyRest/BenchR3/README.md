# T8 沉眠之庭 · 橡叶纹石凳 R3

[项目入口](../../../../../Docs/Production/README.md) · [分盘规则](../../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [庭院 R2](../GameR2/README.md)

- 仅替换 T8 侧畔两张矮凳。生成器沿用原有轴向、偏移、1.14 倍比例和 625 厘米门洞避让。用独立 HISM_CanopyBench 复用同一个网格，保留原始坐面高度与两只凳脚的中心距离。其余场景照常读取 stone_bench 与 HISM_StoneBench，旧目录回退到原凳。
- 造型为连续的浅灰暖石、双重线脚、拱托和四叶浮雕，座面嵌窄旧铜线。接触遮蔽在 Blender 离线采样，四组 UV 分别存储石材投影、分区和边缘、接地和遮蔽、石料差异和朝向。材质只采样已有 T_StoneSurface_00A 的底色、法线、RHAOM 与 T_HMV3_branch_mossy_3d_BC，沿用 WeatherWetness。脚边和凹槽有潮色，坐面不整片铺苔。没有新增贴图、灯、逐帧更新或复制字段。
- Blender 源模型为 22,416 个三角面。UE 单材质槽，Nanite，显式切线，回退 9,414 面。3 个 UCX 分别对应座面与两只脚，底部有通透空隙。正式材质在 UE，Blender 保留可编辑几何及分区数据。
- [可编辑源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyBenchR3/OakSeat_R3.blend) · [游戏资产](../../../../../Content/Dungeons/HedgeMaze/CanopyBenchR3/) · [发布收据](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyBenchR3/published.json) · [修改前版本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyBenchR3/Before/)。
- 正式包为 /Game/Dungeons/HedgeMaze/CanopyBenchR3/SM_CR3_OakSeat 和 M_CR3_OakSeat。局部恢复时，只取回生成器与 HedgeMazeLeafLitter 的石凳分支，目录表只撤销 rest8_bench 和 HISM_CanopyBench 两键，注意保留并行修改。原 V8 石凳资产未改写。
- 重建时在空白批次中设置 CR_BENCH 为制作源目录、CR_WORK 为批次目录、CR_HOST 为批次下 Host，CR_TOOL 为本目录。执行 Blender 5.1 后台 carve.py、工程根 Python stage.py、UE5.8 的私有 TB.uproject 后台 import_ue.py。publish.py 拒绝覆盖其他版本。private_link.py 仅限在主工程被占用时隔离链接，不能以它直接替换正式 DLL。


## UE5 游戏模式实机图 · 2026-12-20

[日间近景](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Bench_R3/Day/Seat.png) · [同机位庭院](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Bench_R3/Day/Court.png) · [上午侧光](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Bench_R3/Sun/Carving.png) · [两组原图与上一版庭院](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Bench_R3/T8_Bench_R3.zip)

两组拍摄均使用隔离链接的 R3 游戏模块和正式资产。种子 73109，1920×1080，日间 12:39 与上午 10:21 各九个视角。截图时主工程链接报 LNK1104，不能写入 UnrealEditor-FPSGAME.dll，截图成功不代表主模块已更新。
