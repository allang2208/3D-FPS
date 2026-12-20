# 赐福激光镭射 · BL-01 游戏接入 R3

本批将已选定的 [R2 成品模型与 4K 图集](../Model_R2/README.md) 用于原枪匠选项 `blessed_laser`。夹座铭牌采用 B 款切角工业字。装备 ID、枪匠属性、存档、静态图标和普通红镭射的材质保持原样。金色流丝和光点继续使用 `/Game/Weapons/TacticalDevices20260913/BlessedLaser20261006` 下已有特效，模型使用自己的 Emitter、AimGuide 双插座。

## 接入

- 正式工程入口（本机资料） 经 Content 联接写入 [F 盘正式库](F:/FPSGAMEData/Content/Weapons/TacticalDevices20260913/BL01_R3/)。包名 `/Game/Weapons/TacticalDevices20260913/BL01_R3`，沿用 [已有烘焙目录](../../../../Config/DefaultGame.ini)。
- 20 个独立武器定义、30 种开放枪身配置、49 套主副挂位。每套用三个单独 FBX 生成一份静态网格。屏占比为 1、0.061、0.019。5 张 4096² 纹理为基础色、NormalDX、ORM、发光和外壳遮罩，合用石墨黑与 715 聚合物两种材质。镜片的发光强度按 R2 烘焙倍率 22 解码。
- [装配选择](../../../../Source/FPSGAME/Weapons/RedLaserAssets.h) 共用 [枪身和挂位表](../../../../Source/FPSGAME/Weapons/RedLaserSeats.inl)。[战术设备组件](../../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 先按原始选项 ID 区分红色与赐福，再按装备网格及左右槽位匹配。保留 M16A2、AKM 现代枪身已使用的赐福专属偏移，SVCh 使用 SVD 导轨翻转轴。沿用现有枪身限制及第一人称、左手、第三人称装备与远端光点同步逻辑。
- [武器预载（定向补丁）](../../../../Docs/Publication/TacticalRelease_20261220/Integration/01-WeaponOwnershipPreloadSubsystem.patch) 和 [背包及改枪台三维预览](../../../../Source/FPSGAME/UI/ColdSteelIconResources.cpp) 按同一张表取包。普通款前缀仍为 RL01_R4。不会将旧红色光学材质覆盖到新赐福模型。

## 制作与恢复

- FPSGAMEEditor 构建（本机资料）。本批运行时装配和编辑器制作入口共用同一份挂位表。恢复红色款时仍使用原来的 `-FinishRL01`，两款不同时处理。

- [后台制作脚本](stage.ps1) 与 [UE 导入脚本](import_bl01.py) 的制作宿主为 [Game_R3/Stage](F:/FPSGAMEData/ArtProduction/BlessedLaser_20261219/Game_R3/Stage/)，FBX 和贴图直接使用 [Model_R2](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/)。发布脚本（本机资料） 按枪型、枪身、槽和包名配对投放新目录。随后 `-FinishBL01` 在主工程按 [源网格处理流程](../../../../Source/FPSGAME/Development/RedLaserFinish.inl) 处理三档切线，退化法线按面恢复，保留其他导入法线与 UV。此命令独立于图标和玩法功能。
- [正式发布回执](F:/FPSGAMEData/ArtProduction/BlessedLaser_20261219/Game_R3/published.json) · [逐槽清单](F:/FPSGAMEData/ArtProduction/BlessedLaser_20261219/Game_R3/Release/bindings.json) · [改动切片](F:/FPSGAMEData/ArtProduction/BlessedLaser_20261219/Game_R3/Release/BL01_Game_R3.patch) · [接入前源码](F:/FPSGAMEData/ArtProduction/BlessedLaser_20261219/Game_R3/Before/)。工作日志归入 `Work/BlessedLaser_20261219/Game_R3/`。
- 老款网格与特效包原位保留。恢复时只还原本功能引用和预载改动，保留并行任务的变更，重新构建 FPSGAMEEditor。初始导入仍有近零切线提示的 Stage 副本不代替主工程最终保存版本。NAS 待备份。
- 本次仅后台制作、导入与构建。没有启动交互式编辑器或运行游戏，未做实机、装枪动作或多人验收。
