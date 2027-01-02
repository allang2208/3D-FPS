# 普通面包与法棍制作和恢复

2027-01-01 · `BreadClose-20270101-01a2cd38` · [收束台账](outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)

## 法棍模型和原图

[可编辑母版](../../SourceAssets/Baguette20261003/Baguette_Authored.blend) · [现役游戏 FBX](../../SourceAssets/Baguette20261003/Export/SM_Baguette.fbx) · [复建对照](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedExports/SM_Baguette.fbx) · [来源映射](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/SourceMap.json)

未找到 Fab 原始扫描 FBX 的下载字节。现有游戏 FBX 与 UE 的导入摘要相符。由已认可母版生成的复建件保留游戏轴向、30 cm 长度、UV、材质槽和碰撞。不得冒用原始扫描文件名回填。旧 manifest.json 保留原始来历。现行[作者入口](../../SourceAssets/Baguette20261003/author_baguette.py)转到独立复建，按需重导使用[导入脚本](../../SourceAssets/Baguette20261003/import_baguette.py)并通过 V4.2 排队，勿直接启动旧的构建发布脚本。

以下五张 4K JPEG 直接从已保存的 UE 贴图源数据复取，每张都匹配原始导入 MD5。底色、粗糙度、法线还与 Blender 内嵌原图一致。保留 DirectX 法线原始通道。导入从 [VerifiedSources 清单](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedSources/manifest.json)核对文件，默认按项目 Content 的物理卷定位 ArtProduction。

[底色](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedSources/Textures/Baguette_Bread_ujqhebs_High_4K_BaseColor.jpg) · [法线](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedSources/Textures/Baguette_Bread_ujqhebs_High_4K_Normal.jpg) · [粗糙度](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedSources/Textures/Baguette_Bread_ujqhebs_High_4K_Roughness.jpg) · [环境遮蔽](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedSources/Textures/Baguette_Bread_ujqhebs_High_4K_AO.jpg) · [高光](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/VerifiedSources/Textures/Baguette_Bread_ujqhebs_High_4K_Specular.jpg)

## 五组制作入口

| 操作说明 | 正式索引 | 版本与取用 | 复取记录 |
|---|---|---|---|
| [普通面包](../../Tools/AssetHygiene/SourceConsolidation/BreadCloseout/LOAF/README.md) | [BRD-LOAF-R01](../../SourceAssets/ProductionMasters_20261228/BreadEditions/BRD-LOAF-R01.json) | 核对原始归档的 11 个成员。5064 个三角面、单凸包、五张原图和背包图标。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-LOAF-R01/Official.json) |
| [法棍面包](../../Tools/AssetHygiene/SourceConsolidation/BreadCloseout/BAGUETTE/README.md) | [BRD-BAGUETTE-R01](../../SourceAssets/ProductionMasters_20261228/BreadEditions/BRD-BAGUETTE-R01.json) | 4986 个三角面、单凸包。用已保存的 Blender 工程独立复建。五张贴图取原始 JPEG。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BAGUETTE-R01/Official.json) |
| [第一人称握姿](../../Tools/AssetHygiene/SourceConsolidation/BreadCloseout/GRIP/README.md) | [BRD-GRIP-R01](../../SourceAssets/ProductionMasters_20261228/BreadEditions/BRD-GRIP-R01.json) | 普通面包 2.4 秒、法棍 2.7 秒。14 帧关键姿态各一组。V7 候选与 V9 运行版分开。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-GRIP-R01/Official.json) |
| [第三人称进食](../../Tools/AssetHygiene/SourceConsolidation/BreadCloseout/BODY/README.md) | [BRD-BODY-R01](../../SourceAssets/ProductionMasters_20261228/BreadEditions/BRD-BODY-R01.json) | Jason 两条 60 Hz 动作共 308 帧、342 骨。保留手肘、上臂和拇指修订及 Kaitlin 的重定向关系。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BODY-R01/Official.json) |
| [场景陈列与物品取用](../../Tools/AssetHygiene/SourceConsolidation/BreadCloseout/SCENE/README.md) | [BRD-SCENE-R01](../../SourceAssets/ProductionMasters_20261228/BreadEditions/BRD-SCENE-R01.json) | 面包房 R2 陈列、矿场、木工坊、酒馆和商店。普通面包与法棍分别进入 10 个和 6 个搜索池。 | [回执](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-SCENE-R01/Official.json) |

## 复用和保留

- 旧 [author_grips.py](../../SourceAssets/FoodGrip20261003/author_grips.py) 只生成普通面包私有候选。需要重建正式动作时取 GRIP，不要把 V7 中间稿或旧法棍握姿覆盖到共享表。离线复建的 326 个采样与运行表一致。现有普通面包握姿仍有 7 个采样点穿入超过 0.15 cm，最大 0.29 cm。法棍为零。手型和动作维持当前认可版，未在游戏内验收。
- 普通面包归档、五张原图和[可编辑工程](../../SourceAssets/Bread20261003/Bread_Authored.blend)保留。旧 prepare_sources.py 会重写三个制作脚本，仅限隔离目录恢复历史输入。两款食品均有专用制作入口。
- 面包房的两个陈列模型在导入时旋转 90 度。R2 按 27 个点位取用，包含炉内 3 个圆面包和 2 根法棍。历史布局单独记录，未重新发布地图。现有烹饪台供体沿用 CK-BENCH-R01 和 CAT-COOKDONORS-R01，接触数据沿用 CF-GRIP-R01 与 CAT-RECOVERY-R01，面包师沿用 NP-BAKER-R01。
- [F 盘恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/物品/面包与法棍/)按分项编号查找本批目录。Baseline 是修改前输入，Tools 包含当前脚本、正式复取结果及补充依赖。按各自 verified.json、manifest.json 在独立空目录逐件核对。恢复法棍和第一人称入口时采用 Tools 的修订件。不得用旧卷覆盖共享配置、地牢代码、角色或其他项目。
