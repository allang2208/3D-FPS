# DE-50X R5.2 · 单动作制作与恢复

从[制作目录与功能索引](../../Docs/Production/README.md)进入。制作遵循[标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)，输入沿用 [R5](../DE50XMotion_R5_20261216/README.md) 与 [R5.1](../DE50XReview_R51_20261217/README.md)。[检查说明](Review.md)记录本批次的材料、对照方式与适用边界。

- [动画及模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/IdleReload_R5_2/) · [审片目录](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/IdleReload_R5_2/) · [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/IdleReload_R5_2/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/IdleReload_R5_2/Files.json)。恢复时直接恢复 DE50X_R52.blend 与同目录的 V9_R52.pc2，保留 Maps 及独立 AW52_Prop.blend。原始材料、清单、脚本和几何判据在 R5.2 的 Archive、QA 目录。不要求重建整个工作缓存才能播放。无本批次 NAS 版本记录。
- 工具位于工程 Tools/DE50XHero_R52_20261217，工作文件在 Work/DE50XHero_R52_20261217。Python 3.11 与 Blender 5.1.2 后台执行。源码依赖项目的 R4 V9 姿势库、R5 蒙皮姿势基和 R5.1 的渲染脚本、几何与场景缓存。另需 NumPy、SciPy、Pillow、OpenCV、PyAV、Numba、ModernGL、NVENC。原始 R5.1 完整重建方式见该批次说明。脚本按现有工程目录解析相对路径。需要重建时先保留现有制作源。
- pulse.py 调用 GModMotion/study.py 在内存中汇总活动峰值。prop.py 生成封闭游戏外观与独立 4K 贴图。poses.py 生成 V9 关键姿态，Blender 执行 pads.py 约束局部接触。take.py 生成独立表演，Blender 执行 polish.py。assemble.py 合成修正姿势与待机。Blender 执行 verify.py 记录整帧及修正前半帧问题。substep.py 与 Blender 的 inbetweens.py 生成最终慢放采样和复查数据。
- Blender 的 master.py、studio.py 和 stills.py 分别保存工程、独立道具和 Cycles 抽帧。film.py、detail.py 与 report.py 输出预览、外观对比和节奏图。审片通过成片解码及额外机位进行。publish.py 只在 R5.2 两个发行目录均不存在时新建文件，不覆盖已有批次。
