# QBZ-191 · ARGENT 银烬 · R3.1 分叉前罩圆角版

游戏接入见 [散热鳞甲枪机系统 · Game_20261217](Game_20261217/README.md)。下文为 R3.1 美术源交付时的记录。

2026-12-17　Blender 5.1 游戏外观稿

打开 `Blend/QBZ191_Argent_R3_1.blend` 查看总装。渲染视口使用场景灯光，初次加载需要一点时间。总装内嵌 15 张着色贴图。独立分件位于 `Parts/`，与同级的 `PBR/` 一起移动，保留文件夹名称。

## 本次调整

- 从 R3 分叉原稿出发，按红线重做上片 13.1 和下片 13.2 的外脊、内缘和后部转折。保留尖端与深色分缝，斜线改为随表面弯曲的浅刻纹。
- 沿用 R3 的补偿器、中央饰板、七片叠甲及灯带。只有上、下前罩两件更改几何，其余分件保留 R3 造型及绑定。
- 沿用 A、C 图集。重新排布并烘焙 B 图集，替换单件时须配套同版 B 图集。建议直接使用本版总装或完整分件目录。
- 对比图 Review/BeforeAfter.png 使用相同镜头及灯光，左列为 R3 原稿，右列为 R3.1。另有斜上、斜下和正侧面视口截图。

## 分组

| 分件编号 | 内容 |
| --- | --- |
| 01–09 | 机匣主体、后座饰面、左右面板、下框及独立可动外观件 |
| 10–14 | 黑色内层、银色甲片、七道独立灯带、上下前罩、前端分件 |
| 15–18 | 顶部导轨、前后瞄具、下方饰板 |
| 20–24 | 后握把、镂空框架、尾垫、碳纤维上梁、后部连接件 |

39 个制作网格中有一组导轨表面饰钉在封装时按前后瞄具分开，最终为 40 个网格、23 个文件、392,024 个三角面。弹匣留空，保留原有挂点。仅表现游戏外观，未建内部工作机构。

## 项目衔接

沿用 `ue_qbz191` 的原生骨架和静置姿态。总装的 `RIG`、`SNAP` 和两个 `FIT` 集合默认隐藏。FIT 内为项目已有的试装参考件，不计入新增分件。独立模型采用 `WPN_root` 局部空间，保留在总装中的相对位置。各对象的 `GAME_BIND` 与 `SOURCE_SLOT` 属性记录骨骼和分组，矩阵保存在 `assembly.json`。

两套试装分别使用原厂后部件与全息瞄具、替代后部件与二倍瞄具，并搭配不同的前端和握把。试装图为 Blender 静态比较，使用中性材质区分已有配件。尚未导入 UE，也未验证游戏中的换弹、手部动作或全部配件组合。

## 4K 贴图

| 图集 | 内容 | UV 岛 | 多边形覆盖率 |
| --- | --- | ---:| ---:|
| A | 机匣及瞄具 | 1,056 | 85.05% |
| B | 前端、叠甲、灯带、轨道及配套细节 | 721 | 80.34% |
| C | 握把与后托 | 384 | 87.31% |

每组 10 张 4096 × 4096 PNG。BaseColor 为 sRGB，其他通道按数据读取。NormalGL 用于 Blender，NormalDX 用于项目的 DirectX 工作流。另有 AO、Roughness、Metallic、16 位 Height、Emissive、ORM 和 Finish。ORM 的 RGB 对应环境遮蔽、粗糙度和金属度，Finish 的 RGB 对应涂层权重、涂层粗糙度和各向异性。PBR 文件夹的 maps.json 登记贴图名称、通道和摘要。

## 还原范围

以提供的侧面、反侧和俯视图为造型依据。小字与标识采用原创 ARGENT 字样。原图未体现的背面转折、遮挡面和局部厚度按 191 现有游戏外观推定。灯带通过独立网格、发光贴图及轻微镜头辉光表现，未添加玩法逻辑。

## 项目制作与恢复

- [总装](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Blend/QBZ191_Argent_R3_1.blend) · [独立分件](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Parts/) · [4K 贴图](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/PBR/) · [交付包](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/QBZ191_Argent_R3_1_Blender.zip) · [交付清单](release.json)
- [R3 同角度对照](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/BeforeAfter.png) · [图册](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/index.html) · [原生视口](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/Viewport/) · [红线参考](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Inputs/Marked.png) · [原始绑定与输入](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Inputs/) · [挂点矩阵](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/assembly.json) · [UV 数据](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/uv_audit.json) · [回读记录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/readback.json)
- [R3 分叉原稿](../QBZ191ArgentProw_20261217/README.md) · [制作脚本](../../Tools/QBZ191ArgentFillet_20261217/)。工作目录为 D 盘工程下的 Work/QBZ191ArgentFillet_20261217/。中途的 QBZ191ArgentArc_20261217 包覆造型只作草稿保留，未进入此版模型和交付包。
- 解压本版交付包可恢复完整 Blender 工程。复做时将 Inputs 的 uv.pkl、base_pose.json 和 mounts.json 复制到工作目录，以本版 PBR 和 05_studio.py 的 final 模式组装，08_parts.py 保存分件，07_readback.py 重新打开总装与分件。
- 修改前罩时，02_fillet.py 取用 R3 Inputs/uv.pkl，只替换 13.1 和 13.2 两个网格。03_pack.py 从工作目录的 uv_stats.json 沿用 A、C 数据，重排 B。04a_rays.py、04b_finish.py 传入 1 烘焙 B 图集。05_studio.py 传入 final nosave baseline Focus Under Blade Crest 使用 R3 原稿渲染对照。09_review.py 整理图册与同机位近景，10_release.py 生成清单并打包。
- 此版只制作 Blender 外观，未写入 UE Content，未新增 Y 盘备份。
