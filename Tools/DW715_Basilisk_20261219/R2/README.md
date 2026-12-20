# Dan-Wesson 715 单持 · R2 游戏机位

[第一人称预览](F:/FPSGAMEData/ArtReviews/DW715_Basilisk_20261219/R2/DW715_R2_GameCamera.mp4) · [母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R2/DW715_Basilisk_R2.blend) · [动作 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R2/FBX/Animations/) · [时间表](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R2/Timeline.json)

沿用 [R1](../README.md) 的 11 段、音轨、机械行程、手部形态、原始动作时钟与近战分支时刻。此次针对肩臂进入视野的反馈重新解算双臂，并替换离线母版的镜头参数。没有改动 UE 工程运行代码、游戏资产、全局视野或游戏伤害与命中时机。

## 机位与动作

- 原厂无镜、右手主持、16∶9。游戏静止腰射垂直视野 75°，相对镜头前移 1 cm、右移 3.2 cm、下移 7 cm，按项目手枪的 -90° 偏航换算。原厂机瞄的垂直视野为 55°，按瞄准姿势前后瞄具和枪根上轴恢复瞄线，照门距眼 38 cm。
- 取值来自 FPSGAMECharacter.h、FPSGAMECharacterInitialization.cpp、FPSGAMECharacterViewmodel.cpp、FPSGAMECharacterCamera.cpp、Weapons/M4GunsmithVisual.cpp、Characters/FPSPlayerBodyCamera.cpp 和 DefaultEngine.ini。手枪视模沿眼点等比缩放 0.25，投影大小保持一致。1 cm 近裁面换算到未缩放视模为 4 cm。
- 沿真实画幅下边界限制两侧锁骨、肩和肘，使用球面约束保留原骨长。上臂和前臂的扭转骨与相应骨段同步，腕部反算到手掌握姿。第一、三组极限前伸将持枪手和枪身沿眼点至枪根方向一起收回，保持枪根在屏幕上的落点。未隐藏手臂网格。
- 从新母版逐帧读取 180 Hz 的蒙皮后几何，共 1,883 帧。按最高权重属于锁骨或上臂含扭转骨的顶点计算相对视锥下边界的有符号距离。全部位于下方，记录在 [framing.json](F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/R2/framing.json)。前臂、手腕与手指仍然正常显示。
- 视频前 15.75 秒包含所有原速动作，随后在同一机位三分之一速重放首次装备和三组近战命中。视频为离线预览，未叠加游戏移动、碰墙、镜头震动和动态配件效果。R1 的局部握持穿插未做针对性调整，未实机验收。

## 恢复位置

D 盘脚本位于 Tools/DW715_Basilisk_20261219/R2，过程目录为 Work/DW715_Basilisk_20261219/R2。F 盘母版与交换件位于 ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R2。前版 R1 留存。恢复批次见 [R2.json](F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/R2/R2.json)，NAS 待备份。

脚本使用目录所在工程根和 FPS_ART_PRODUCTION。恢复副本需保留 R1 成品的 Calibration、Audio、Actions、Timeline.json 和原始 715 可编辑模型。用 Python 3.11 运行 fit.py，以 Blender 5.1 后台依次运行 master.py、film_readback.py，再用 Python 运行 film.py，最后运行 archive.py。影像沿用工程 Work/DE50XReview_R51_20261217/py 内的 ModernGL 环境。
