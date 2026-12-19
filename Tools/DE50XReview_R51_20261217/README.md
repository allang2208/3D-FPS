# DE-50X R5.1 · 第一人称审片与恢复

- [制作入口](../../Docs/Production/README.md) · [R5 原版制作源](../DE50XMotion_R5_20261216/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)。
- [审片入口](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/MotionLibrary_R5_1/Index.html) · [检查记录](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/MotionLibrary_R5_1/Review.md) · [可恢复母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5_1/DE50X_R51_Review.blend) · [恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5_1/Files.json)。未登记 NAS 版本。
- 恢复原版审片工程时保持 DE50X_R51_Review.blend、Timeline.json 和 V9 下 5 个 PC2 文件的相对位置。Archive 中各脚本按本目录运行，制作时使用 Blender 5.1.2、Python 3.11、PyAV、Pillow、NumPy、SciPy、OpenCV、Numba、ModernGL 与 NVENC。临时工作目录位于 Work/DE50XReview_R51_20261217，ModernGL 及 glcontext 置于其 py 子目录。恢复工程本身无需运行脚本。
- 重建时沿用原始 R5 制作源、压缩库的 skin.npz、V2.2 的 Maps、项目 V9 皮肤纹理和原场景。先用 Blender 后台运行 capture.py，再加 -- backdrop 输出布景。将原 R5 的 Authoring/Bake/skin.npz 放回 Work/DE50XMotion_R5_20261216/Bake/skin.npz。运行 field.py、contact.py、solve.py、touch.py、fingers.py、bounds.py、polish.py。依次运行 Blender 后台 project.py、Python render.py、reels.py slow、reels.py、compare.py、finish.py。sheets.py 用于初稿抽帧。需要新的发布目录才能执行 publish.py。
- 修正通过逐帧缓存保留，未修改 UE 包、项目运行代码或 R5 FBX。原始和复查结果的机器可读摘要保存在制作目录的 QA 子目录。
