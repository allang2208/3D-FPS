# T5 低语界碑花园 R4 · 自然攀生

[制作索引](../../../../../../Docs/Production/README.md)和 [存储规则 4.1](../../../../../../WORKFLOW.md#41-存储分配与文件操作边界) 对应的位置如下。

- 正式网格为 `/Game/Dungeons/HedgeMaze/WhisperGardenR4/SM_WG3_Wild00` 至 `SM_WG3_Wild11`。沿用 R3 的 M_WG3_Flora 与 Quixel 叶片、花瓣图集。D 盘入口为 SourceAssets/HedgeMaze/，制作源为 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR4/，保留 WildCanes.blend 和 12 个 FBX。
- 制作批次为 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-WhisperGardenR4/。saved.json 记录厘米包围范围。Before/ 保存原生成器、房型目录和碑体源码。原 R3 两种挂藤及三段声音仍保留在旧包中，不再由 T5 运行时调用。若需恢复，仅合并本功能变更，勿覆盖其他工作。R3 图集与声音示例仅作历史参考。
- 恢复制作时先用 Blender 5.1 后台执行 canes.py，末参数为上述外置制作源目录，复用上级 flowers.py 的叶、花和导出函数。独立 UE 5.8 宿主中准备 MPC_FPS_Weather、M_WG3_Flora 和 T_WG3_Flora 系列依赖。WG_STAGE 指向宿主、WG_SOURCE 指向制作源。传统 FBX 导入，PythonScript commandlet 执行 import_ue.py，仅发布 R4 子目录。重新制形后按 saved.json 同步 HedgeWhisperOvergrowth.h 中的半宽和垂直尺寸。
- HedgeMazeDungeonGenerator.cpp 提供实际墙面段。HedgeWhisperOvergrowth.h 合并同一面墙上相连的区段，在门口断开，按迷宫种子与墙坐标生成连续花枝群落。00–03 为长垂，04–07 为横生斜伸，08–11 为下部攀生。各组抽完再洗牌，局部随机流不推进布局与事件流。门拱沿原椭圆错开花枝，保留原拱和灯位。只用无碰撞装饰 HISM，四级 LOD。
- 取消四座界碑旁石砖上的独立花丛、花穗，保留苗圃、零散落瓣、碑脚草叶、烛群和拼花。HedgeWhisperStele 只保留唇光、体积雾、旋转、扬尘和石磨声。耳语播放组件、音源加载及定时器均已移除。
