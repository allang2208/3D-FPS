# 背包、丘陵和庭院领主制作源

版本 `Consolidation-20261229-1759`。每族只从一份 `catalog.json` 选分支。当前制作源的索引、共享内容和独立分支共同构成本地母版。每个 `Portable.zip` 也是一份可单独解出的母版，内含索引与按 SHA-256 保存的内容，不依赖旧目录或相邻的原始备份。

| 入口 | 主线与差异 | 保留的边界 |
|---|---|---|
| [背包和人体 Carry](../../../SourceAssets/ProductionMasters_20261228/Shared/Family20261229/Carry/catalog.json) | 按 `rig + item + shirt` 取用。Farreach 的 SlimFitR2、Pathfinder 的 OrientationFitR2、SpecialDuty 的 MeshyFitR1 及重力斜挎包分开。共用原生身体、归一化输入、包络、接触采集和壳体数据。 | 基准版型、刚性包体与背带分别取用。保留 ST6 腰线、男女肩高、服装分支、CargoMasks、SavedLods、绑点和静态修正。正式覆盖次序见 [Contact27](../../../SourceAssets/Wardrobe20261226/Contact27.md)、[Close27](../../../SourceAssets/Wardrobe20261226/Close27.md)、[Hand27](../../../SourceAssets/Wardrobe20261226/Hand27.md)。 |
| [丘陵道路和地表 Road](../../../SourceAssets/ProductionMasters_20261228/Shared/Family20261229/Road/catalog.json) | R48 用 R25 参考色、R29 叶面、R45 和 R48 的 Fab 原料。16 处道路复用同一组石土、车辙及落叶底图。共用地表还包括草皮、崖面和草叶。 | 各处路面混合、磨损、辙迹方向、落叶分布、崖面与草地遮罩单独保留。地形高度、拓扑、水岸、矿区与建筑修正、主题、每批种植点和回退表均保持独立。现有 Fab 硬链接和 UE 包不改。 |
| [方尖碑庭院领主 Court](../../../SourceAssets/ProductionMasters_20261228/Shared/Family20261229/Court/catalog.json) | 负碑刑徒 Loadbearer 的皮肤、斧头和基础绑定与碑影圣母 ShadowWidow 的织物、表面采样分支分开。只在同一角色、同一用途和相同内容下复用。 | [V47 正式清单](../../../Docs/Publication/LoadbearerFinal20261223/README.md) 为定稿。V6 使用 Final，V3→V4、V37→正手左斧、V41→重砸和破碑的依赖保留。V46 是追击动作入口，V45 重击、其他攻击、V42 冲击与 V43 音频、法袍 V11 后续修正及其他动作分别保留。旧 .png.png 名称按原路径取用。独立可编辑场景、FBX、音频及其他怪物使用的输入不合并。 |

## 取用和修订

1. 从[本批存档](Y:/备份/FPSGAME_Consolidation_20261229_1759/)选取族名下的 `Portable.zip`，核对 `portable-verified.json` 中的整包 SHA-256。只在新的工作目录解出。包内路径和登记的每份文件都会核对，原始输出为可写单链接副本。可用 `--pick` 精确提取某一个路径或子树，跨版本重建需全量取出。
2. 共享对象的目录为 `SourceAssets/ProductionMasters_20261228/Shared/Family20261229/<族>/objects/<散列前两位>/<散列>`。索引的 `project` 从工程根算起，`art` 从 [F 盘 ArtProduction](F:/FPSGAMEData/ArtProduction/) 算起，`local` 从 [D 盘 FPSGAMEData](D:/FPS3D/FPSGAMEData/) 算起。原有读取路径用同卷只读硬链接保留。**不要取消原位只读、覆盖原件或在历史目录直接重跑生成脚本。** 用新工作副本做差异，另存修订，获准后登记新批次。不得用原始模板覆盖后续修正。
3. 带 `store` 的行只从对应共享对象读取。其他行登记各分支自有源，包括独有修正。当前源若有新版本，用对应版本的包取用，不能把新旧输入混成同一批。已有 UE 正式包、重导入、发布与运行时资产继续按原项目流程处理。工作副本中的导入和发布脚本仅作追溯，不在副本内启动 UE。
4. `SourceAssets/BackpackFit20261024` 联接到 F 盘 `ArtProduction/SourceAssets/Equipment/BackpackFit20261024`。F 盘 `ArtProduction/SourceAssets/Characters/Wardrobe20261226/Carry/Cloth` 联接到 D 盘 `FPSGAMEData` 下同一相对路径。完整母版的 `Production-*` 区收录 Cloth、Contact27、DefaultFits、Recipes、Hand27，`Transfer-*` 区收录对应修正工具与移交文件。正式选择见 `production.published` 中的 14 份背带和 18 个展示模型。历史 `*.json` 内原路径代表当时的出处。
5. `SourceAssets/HillsForestPathThemes` 联接到 F 盘 `ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LandscapeThemes-R31`。地形作者工具从同族各自的 Terrain、RoadMix 和 Themes 取输入。领主从 F 盘 `ArtProduction/SourceAssets/Monsters/ObeliskCourtLords` 取输入。

在工程根使用 [family_source.py](family_source.py)。示例中的输出路径须尚未存在。省略绑定参数可获得逐字节原件。重新打包当前登记版本可以用 `pack Carry --art F:/FPSGAMEData/ArtProduction --out <新的压缩包>`，无需旧的共享副本。登记的单独输入若已更新，核对不符时停止。

```powershell
$source = 'Tools/AssetHygiene/SourceConsolidation/family_source.py'
$archive = 'Y:/备份/FPSGAME_Consolidation_20261229_1759'
python -B $source checkout "$archive/Carry/Portable.zip" --out "Work/Carry-New" --bind-fit
python -B $source checkout "$archive/Road/Portable.zip" --out "Work/Road-New" --bind-road
python -B $source checkout "$archive/Court/Portable.zip" --out "Work/Court-New"
```

- `--bind-fit` 只在刚取出的副本内重定位采集表中的本地目录与货物顶点表，以及三款背包的 R2 作者入口及共用背带模块。保留 UE 包名。早期版型从副本内对应的 `author_r2.py` 重建。后续贴合用 `BACKPACK_FIT_RUN_DIR` 指向副本中 `BackpackFit20261024` 下的具体分支，再从副本执行 `BackpackFit/author_contact.py`。独立版型生成不替代 Hand27。
- `--bind-road` 只重定位副本里 `WorldGeneration/ForestVillage/prepare_road_mix_r48.py` 的三处跨批输入。依次传入副本中的 `HillsForestPath/RoadUpgrade-R48`、该目录的 `Terrain`、全新的输出目录。路面底图和各地点独有场分开维护。
- 领主的 `Loadbearer/Pursuit/motion.py` 以副本的 `ObeliskCourtLords/Loadbearer/Pursuit_V46_20261222` 为参数。织造脚本 `ShadowWidow/loom.py` 从 `SW_DIR` 取全新输出根，预建 `Maps` 子目录。织造原版不可回填到修正版法袍上。

## 原始资料与恢复

[回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261229-1759/)按族保留原件清单、备份回读、合并范围、独立解出、重算、隔离与实占记录。每个族的 `Originals.zip` 是原始资料，清单在 `manifest.json`，逐文件与整包回读在 `verified.json`。背包补充包为 `CarryBase`、`CarryCorrections`、`CarryProduction`。领主补充包 `CourtEdition` 保存 V47 的动作到 FBX 对照及回退记录。原件恢复按清单里的 `member` 仅提取所需项至新目录并核对 SHA-256，保留原始目录映射和既有的硬链接关系。禁止在活动工程整包覆盖。各清单中的 `separate` 记录未纳入作者工作副本的包和字节码，其原件均在对应原始备份内。领主原始 GLB 的一个下载来源数据流也单独收进了原件包，原文件留在原位。

### 这次实际重建的范围

| 族 | 独立取出的文件数 | 在空输出目录重算并与留档逐字节比对 |
|---|---:|---|
| Carry | 13,204 | 三款背包 38 套版型的 114 份数据，加上密陵守卫与大法师两套装备的 28 份穿戴网格、12 份刚性包体。另核对 2,762 条采集记录和 32 个 Hand27 正式包。 |
| Road | 8,318 | R48 的 11 张图及生成记录。15 张共享底图全部解码。1,044 个 UE 资产包和 2 张地图只收进原始备份。 |
| Court | 1,748 | 负碑刑徒追击、步态、左手步态和跳劈四组数据及其记录，碑影圣母四套织物的 12 张贴图。另核对 V47 的 43 份 FBX 和 155 个正式包。 |

取出整个母版时核对全部索引文件。上表的重算只覆盖所列作者流程。没有重新导入或发布 UE 正式包，没有重跑游戏和联机。
