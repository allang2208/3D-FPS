# 725 竞赛战术后托、通用 QR 与护木导轨

2026-12-28 · Competition_R1

[本批制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Competition_R1/Source) · [通用 QR 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Competition_R1/Source/Meshes/Core/SM_PerformanceStock.blend) · [改造台图标](F:/FPSGAMEData/Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_725_stock_725_xuanyu.png) · [保存回执](D:/FPS3D/FPSGAME/Work/AutumnPheasant_20261227/Competition_R1/saved.json)

## 725 专属改造

- 原有安装键 `725_xuanyu` 和网格包 `SM_725_Stock_Xuanyu` 保留。展示名改为「725竞赛战术后托」，枪托栏由 `GunsmithModificationTier.cpp` 识别为特殊档。设计图键 `mod_plan_ue_725_stock_725_xuanyu`，继承 725 既有特殊图纸交易和学习规则。
- 后坐力 -20%、枪械稳定性 +20%、腰射散布 -15%、开镜耗时 +15%。最后一项为代价，使用项目的 `ads_percent` 正值。外观文字、常驻数值和条件特效各自独立。
- 从 Retopo_R1 的竞赛后托网格生成水平正交灰阶图，使用 Icons_R2 从项目标准图提取的金属空框，独立改造台取 1024² 透明 PNG，工匠台取 1254² 框图。游戏 PBR 色彩沿用原包。

## 通用后托

新配枪使用 `Source/Meshes/Core/SM_PerformanceStock.fbx` 为简化 QR 制作母版。主体源于 Retopo_R1 的 57,377 面共用部分，标准封口版 57,486 面。Mapping.npz 保存来源对应关系，QR.npz 保存简化后的共享几何。725 的握把、衬套和描金接座只在该枪上使用。其他枪械保留各自的装配坐标、材质和连接件。原版资料作为来源和回退版本保留。

适配对象包括 M4A1、AKM、QBZ191、HK416、A762、M16A2、LMG201、M249、PKM、SVD、SVCh、Super90、M870、Saiga 12K 和 725。SVCh 原有选项补入 `SniperSkeletonStock` 路由，利用其隐藏原厂件、图标、预加载和第三人称配件路径，按本枪已有后托基准使用独立包。其他武器保持既有挂点和安装选项。未给没有 QR 选项的武器强行加槽。

## 护木

- 原版导轨随握把一同拆装。R1 保留 5 套握把外形和接触面，重设上下两层导轨和金属衬座。以人体工学握把上沿为纵向范围，朝其偏出较多的一侧延伸。导轨长度约为原先的 1.39 倍，宽度为 1.105 倍，整体护木到握把的间距减少约四成。
- 继续绑定 `tag_guard_attach`。重定位原有 4 套手型参考，两个垂直型号共用一套。保留手指旋转、战术冲刺及换弹松手逻辑。空护木不带外露底座。

## 复作与恢复

修改目录的脚本为 catalog.py。改表后在项目根运行 `python Tools/UI/validate_modification_copy_standard.py`。脚本 icon.py 和 frame.ps1 处理图标。原 725 配件来自 Stock_R1、Foregrips_R1 和 Retopo_R1。models.py 和 retarget.py 分别生成 5 个护木模型与 4 组抓握数据。读入已安装的网格使用 `ue.ps1 -Stage extract`。collect.py 提取网格，align.py 和 adapt.py 配对共用表面，export_kit.py 输出各枪 FBX。archive.py 保存独立制作档。通过 V3.5 共享构建和 `ue.ps1 -Stage publish` 入库。脚本只保存清单内的正式包，工作回执在 `Work/AutumnPheasant_20261227/Competition_R1`。恢复前比较原包和发布摘要，按 Before/Content 的相对路径选择恢复。Before/Catalog 只用于对照本次选项和设计图，不可整表覆盖其他版本。未进行游戏、联机或实机性能测试。
