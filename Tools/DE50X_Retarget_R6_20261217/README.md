# DE-50X 与 V9 · R6 标准换弹

从[制作目录与功能索引](../../Docs/Production/README.md)的沙漠之鹰功能条目进入。[审片与数据说明](Notes.md) · [骨骼说明](Rig.md) · [原版离线播放](../DE50XCompare_R52_20261217/README.md) · [目标骨架](../DE50X_V9_Target_20261217/README.md)。

版本为 2026-12-17 R6。仅对用户在本次对话中提供的 GMA 源素材进行这一条动画的重定向。旧工程和上一批审片产物保持原样。外部素材的游戏发布授权未评估。

- [母版与数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6/) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6/Files.json)
- [左右同步审片](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Direct_R6/Index.html) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Direct_R6/Files.json)
- 项目 Tools/DE50X_Retarget_R6_20261217 为制作配方目录，Work/DE50X_Retarget_R6_20261217 为可重建的工作区。没有新 UE 资产、游戏配置、构建或 NAS 版本登记。
- 原样恢复使用制作源清单中的 Blender 母版。参考视图与 FBX 的用途见 Notes.md。母版是单文件，包含 V9 蒙皮、道具和两个动作。临时几何缓存不随成品分发。制作源的 Recipe 子目录保存本批次脚本和页面。
- 重建依赖前述批次的 Blender 5.1、项目 V9 与 R5.2 工程及配套工作缓存、Python 3.11、SciPy、NumPy、Numba、PyAV、OpenCV、Pillow、ModernGL 与 NVENC。transfer.py 读取本次提供的标准 P0，使用 180 Hz 目标时钟。collision.py 生成 pressure。对 pressure 执行 Blender 后台 intersect.py 后执行 relax6.py 得到 solve。对 solve 同样生成相交记录再运行 clearance.py 得到 fixed。再对 fixed 生成相交记录，运行 finish6.py fixed clean，生成 clean 的相交记录后运行 tissue.py 得到 R6。按此顺序可重建姿势和接触层。bake6.py 将世界空间的采样转换成局部骨骼曲线与蒙皮前的校正。Blender 后台依次执行 master6.py 和 exchange6.py 保存工程和两个 FBX。stills6.py 输出抽帧。films.py 使用工程读回的表面与原始视模同屏出片。delivery.py 依赖最终读回网格的三角面记录。发布工具只创建本版的新目录。
