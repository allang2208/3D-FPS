# DE-50X 第一人称动画 R5 · 制作与恢复

从[制作目录与功能索引](../../Docs/Production/README.md)的沙漠之鹰条目进入。工作流见[标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)，制作使用[说明](Guide.md)。

## 版本与范围

- [R5 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5/DE50X_R5_Library.blend) · [动作索引](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5/Index.html) · [FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5/FBX/) · [源统计](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5/SourceStats.json) · [归档清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5/Files.json)。
- R5 沿用 [V2.2 外观](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_2/DE50X_V2_2.blend) 和 [R4 工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/ViewStudy_R4/DE50X_V9_Study_R4.blend) 的 V9 手模、项目姿势和布景。先前制作源见 [R4](../DE50XViewStudy_R4_20261216/README.md)。没有变更 UE 包、运行时代码或原项目骨架。本次没有导入或测试。未登记 NAS 快照。
- 本地源为 3529260905 的第一人称条目。包内模型、配置和指纹见 SourceStats.json。MDL v49 有 63 个序列和 92 个输入引用，指向 90 份不同的直接记录，合计 4,917 个引用采样帧，去重后为 4,913。总描述符数与直接记录数不同，无法把未直接引用的编译数据作为新动作计算。基础模组在运行时还可能选择条件分支，离线结果不含运行时合成。
- 94 个主条目包含 92 个输入和两个原创快速分支。75 条动态、7 个静态姿势、12 个中性参考，另有 22 条供 NLA Combine 使用的 AL5 差值动作。完整时间轴 11,048 帧，60 fps。每个条目的帧段、别名和参数端点见 Clips.csv。以 V9 待机姿势为蒙皮基准，从 R4 表演提取项目自己的姿势空间修正。两侧肩肘按手腕目标重新求解，独立设置进出场可见性、外观与镜头的动画曲线。向量关键帧约简时保留事件锚点。
- 原始配置仅用于分析。生产曲线由本项目独立编写，计时会随设计和 60 fps 取整改变。统计数据不能证明手指接触、遮挡、过渡及游戏效果。

## 从归档恢复

F 盘制作源的 MotionLibrary_R5 目录可直接使用。Files.json 记录此次写入文件的 SHA-256。Authoring/Tools 保存制作时脚本，Authoring/Bake 保存项目自己的姿势基、蒙皮数据和压缩曲线。将对应脚本复原至工程 Tools 子目录后，在全新工作目录 Work/DE50XMotion_R5_20261216 下按以下对应关系恢复。不要覆盖后续版本。

| 归档内容 | 工程工作目录内位置 |
|---|---|
| Authoring/Bake | Bake |
| SourceStats.json | Study/study.json |
| Library.json | Output/Library.json |
| DE50X_R5_Library.blend | Output/DE50X_R5_Library.blend |

有母版就能重新导出 FBX。有 Bake 和 Library.json，可从 library.py 重建。已有 poses.npz、skin.npz 和统计时可从 author.py 重建。重建产生新版本，原版恢复请直接使用已归档文件。

## 从头制作

在 FPSGAME 根目录使用 Python 3.11、NumPy、SciPy 和 Blender 5.1。设置 BLENDER_EXE 指向本机 Blender 可执行文件。制作源位置可通过 FPS_DE50X_ART_ROOT 指定，R4 工作缓存可通过 FPS_DE50X_R4_CACHE 指定。仅在从零生成姿势基时需要 R4 的 motion.npz 和 bind.npz。

```powershell
python -B Tools/GModMotion/study.py --gma "E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma" --class-id mg_iw9_decho --out Work/DE50XMotion_R5_20261216/Study
$recipe = "Tools/DE50XMotion_R5_20261216"
python -B "$recipe/fit.py"
python -B "$recipe/author.py"
& $env:BLENDER_EXE -b -t 10 --factory-startup --python-exit-code 1 -P "$recipe/library.py"
python -B "$recipe/catalogue.py"
& $env:BLENDER_EXE -b -t 10 --factory-startup --python-exit-code 1 -P "$recipe/export.py" --
```

导出脚本可在最后的双连字符之后选 full 或 clips 来单独生成整段或分段。publish.py 仅用于首次写入新的 MotionLibrary_R5 目录，目标已存在时停止。制作脚本不启动游戏，不调用屏幕控制，不运行包内 Lua。
