# 191 / 201 聚合物透明弹匣

2026-12-17 · 工匠改造台 → 弹匣 → 特殊改造

[201 制作源](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Blend/) · [191 制作源](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/ContourFinal_20261217/Blend/) · [烘焙与接入脚本](../../Tools/PolymerMagazine191201_20261216/) · [UE 资源目录](../../Content/Weapons/PolymerMagazine191201_20261216/) · [201 发布回执](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Import/published.json) · [191 发布回执](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/ContourFinal_20261217/Import/published.json)

两张特殊设计图分别解锁两款弹匣。每张图均适用于 QBZ-191 与 201 轻机枪。保留黑曜枪身对 191 标准版的既有解锁，以及已装备该弹匣的实例 ID。原厂弹匣、扩容弹匣、大弹鼓和布料箱仍使用原有选项。

| 选项 | 标识 | 普通和空仓换弹速度 | 换弹时长倍率 | 开镜耗时修正 | 191 容量 | 201 容量 |
|---|---|---:|---:|---:|---:|---:|
| 聚合物透明弹匣 | qbz191_obsidian_magazine | +25% | 1 / 1.25 | −10% | 30 | 40 |
| 聚合物透明加长弹匣 | polymer_extended_magazine | +15% | 1 / 1.15 | −8% | 40 | 50 |

换弹时长以当前基础耗时除以速度倍率。开镜采用项目原有的 ads_percent 叠加规则，保留其他来源的修正。表中容量未包含其他系统的额外加成。设计图复用特殊改造卷轴的装备范围、售价和交易规则。

## 201 透明弹匣整体弧线 · 2026-12-17

[同机位新旧对照](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Arc201_20261217/201_curve.png) · [上缘局部](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Arc201_20261217/201_detail.png) · [六视角检视](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Arc201_20261217/index.html) · [模型与检查数据](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Arc201_20261217/Records/)

- 标准版和加长版由 [Arc201](../../Tools/PolymerMagazine191201_20261216/Arc201/) 制作。沿用 201 骨骼挂点及厚度方向的姿态。取消从宽上沿挤向中段的局部缩放，透明窗两侧共用弧线中心，压纹、内衬和底部随同一组曲线延伸。金色饰面整排移动并旋转，保留原始轮廓、材质、UV1 和显示阈值。191 正式资源未变。
- 同一上段两处取样的投影窗宽变化由标准版 −13.21%、加长版 −13.47%，调整至 +1.64%、+1.59%。这是两处模型投影的对照，用于判断红圈内的凹折。测量结果保存在 `Records/silhouette.json`。检视覆盖临时物品的满、半、空与前后窄边，不含动态换弹或远景 LOD 逐级测试。
- 正式位置 `/Game/Weapons/PolymerMagazine191201_20261216/SM_Polymer_201_Standard` 和 `SM_Polymer_201_Long`。工作文件在 `Work/PolymerMagazine191201_20261216/Arc201_20261217`。[Blender 源文件](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Blend/) · [FBX](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Exports/) · [独立 UE 宿主](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Author/) · [发布回执](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Import/published.json) · [修改前原包](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Arc201_20261217/Before/)。未新增 Y 盘备份。

## 上一版 · 201 透明外壳与纹理过渡 · 2026-12-17

[同机位对比](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Surface201R2_20261217/201_detail.png) · [游戏检视图册](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Surface201R2_20261217/index.html) · [空仓](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Surface201R2_20261217/201_empty.png) · [满仓斜侧面](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Surface201R2_20261217/201_full.png) · [检查数据](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Surface201R2_20261217/Records/)

- 只更新 `/Game/Weapons/PolymerMagazine191201_20261216/SM_Polymer_201_Standard` 和 `SM_Polymer_201_Long`，含原有四级 LOD。保留上部装配坐标、已有子弹网格、显示阈值、UV1 和共用 4K 材质。191 两个原包摘要与上版一致。
- 201 外壳在顶部接合处以下平滑过渡，局部细分上沿纵筋。加长版沿长向使用连续 UV0，去掉中段重复切片。使用导入的顶点法线，四级模型在 UE 中使用全精度 UV 和高精度 MikkTSpace 切线。保留原有 DirectX 法线贴图。新增制作入口为 [Surface201](../../Tools/PolymerMagazine191201_20261216/Surface201/)，由 `art201.py` 引用上一版公共网格数据。工作文件在 `Work/PolymerMagazine191201_20261216/Surface201R2_20261217/`。
- 面积加权的 UV0 拉伸比用三角形从贴图到表面的两个主方向缩放比计算，1 表示等比。排除子弹网格后，标准版的第 99 百分位从 3.51 降至 2.20，加长版从 11.65 降至 2.38。两款相邻面法线夹角超过 140° 的边均从 6 降至 0。按双面子弹、侧壁、透明窗、内衬复查相交。完整指标见 `Records/uv.json`、`Records/shape.json` 和 `Records/overlap.json`。
- [修改前的正式包](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Surface201_20261217/Before/) · [上沿细分前的中间版](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Surface201R2_20261217/Before/) · [FBX](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Surface201R2_20261217/Exports/) · [独立制作工程](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Surface201R2_20261217/Author/)。两批备份均为 201 的两个模型包，回退到修改前用第一组。未新增 Y 盘备份。本次复查限于游戏物品检视及对应模型，不涉及动态换弹或各远景 LOD 的逐级画面。

## 191 当前版本及 201 上一版 · 轮廓精修 · 2026-12-17

[前后对比图册](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/ContourFinal_20261217/index.html) · [201 顶排局部](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/ContourFinal_20261217/201_detail.png) · [191 三种余量](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/ContourFinal_20261217/Streamed/Boards/191_side.png) · [201 三种余量](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/ContourFinal_20261217/Streamed/Boards/201_side.png)

- 201 的标准版和加长版继续沿用 A40 外壳与原装配坐标。只有外壳沿轮廓插值，窗内饰面使用 191 的原始图形逐排旋转、平移和等比缩放。191 也略微等比缩小了可见排，为两侧留出余量。原排数、外壳形状、4K 表面、显示阈值和属性不变。
- 四款内部都改为较薄的中央衬面和两片独立的下部饰面。[检查记录](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/ContourFinal_20261217/Records/) 中 `shape.json` 记录相似变换后的逐排顶点误差和正式包摘要，`overlap.json` 记录 Blender 内双面金色饰面、排间、侧壁、透明窗和内衬相交检查。外部装饰件之间的拼接、远距离 LOD 和动态换弹不在这次网格验收范围。
- 第二次导出只收窄内衬与底板的亮缝。在独立游戏检视场景用临时物品数据，复拍四个版本的满、半、空，六视角共 72 张。前后对齐采用第一版比例显示截图，不改变真实游戏的画面和余弹。
- [本次精修前的四个原包](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Contour_20261217/Before/) · [收窄底部接缝前的版本](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/ContourFinal_20261217/Before/) · [调整前脚本](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Contour_20261217/PreviousTools/) · [FBX](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/ContourFinal_20261217/Exports/) · [独立制作工程](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/ContourFinal_20261217/Author/) · [发布回执](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/ContourFinal_20261217/Import/published.json)。D 盘工作目录为 `Work/PolymerMagazine191201_20261216/ContourFinal_20261217/`。正式包路径及 ID 未变。未新增 Y 盘备份。

## 历史版本 · 比例显示 · 2026-12-17

[本轮 Blender 文件](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/Blend/) · [导出文件](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/Exports/) · [本轮制作记录](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/authoring.json)

- 使用黑曜 V5.1 原始金色饰面与 UV0。标准版保留最初十排形状和间距，加长版在末端延续两排。保留外壳、透明窗、4K 材质、原有挂点与 201 的 A40 外形适配。
- 仍使用 [现有余弹显示](../../Source/FPSGAME/Weapons/PolymerMagazine.cpp) 和 M_PolymerCounter 的第 15 号自定义数据。模型 UV1 写入换算为各款容量的显示阈值。显示排数按剩余比例四舍五入，非空至少一排，两侧同步。满匣、半匣和空匣的排数如下。

| 类型 | 实际容量 | 满匣 | 半匣 | 空匣 |
|---|---:|---:|---:|---:|
| 191 标准 | 30 | 10 | 5 | 0 |
| 191 加长 | 40 | 12 | 6 | 0 |
| 201 标准 | 40 | 10 | 5 | 0 |
| 201 加长 | 50 | 12 | 6 | 0 |

- 第一、第三人称、远端、改造台、物品展示及掉落复制件继续使用各自的余弹数。纯目录展示仍按满匣显示。实际余弹、改装数值、图标和联网数据未改。
- D 盘工作文件在 `Work/PolymerMagazine191201_20261216/Ratio_20261217/`。本轮独立宿主为 [Ratio_20261217/Author](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/Author/)，四个同名模型保存到该宿主的 Content/Weapons/PolymerMagazine191201_20261216。原制作脚本保存在 [PreviousTools](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/PreviousTools/)。

- [正式发布记录](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/Import/published.json) · [替换前的四个原包](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Ratio_20261217/Before/)。正式位置为 `/Game/Weapons/PolymerMagazine191201_20261216/`，沿用四个原包名。只发布模型，共用材质、图标与改造属性不变。本轮未新增 Y 盘备份。

## 精修前的游戏内检视 · 2026-12-17

[六视角图册](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Ratio_20261217/index.html) · [191](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Ratio_20261217/Streamed/Boards/191_side.png) · [201](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Ratio_20261217/Streamed/Boards/201_side.png) · [网格相交与截图记录](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/PolymerMagazine191201_20261216/Ratio_20261217/Records/)

在独立游戏进程运行物品检视界面。临时物品设置满、半、空三种余量，经游戏的装配和显示逻辑读取原模型和材质。每个组合保存正侧面、两个斜侧面、背面斜视和两条窄边共六张图。相同款式固定取景，跨款式按各自外形居中。使用四款模型的实际显示数据确认 72 张图的输入。未测试连续开火、换弹动画或联机。

- 标准版满仓、半仓、空仓依次显示 10、5、0 排，加长版为 12、6、0 排。原始十排在各自外形适配后的顶点和 UV0 与 V5.1 参考源一致。201 顶排靠右侧窗框处随外形有所弯折。
- Blender 原始网格的排与排之间、可见排与透明窗之间没有检出相交。可见排与不透明内衬、侧边和压纹存在局部相交，六个视角未见明显穿出。后窄边局部有其他部件遮挡，结果限于本次视角和模型精度。
- [开发工具](../../Source/FPSGAME/Development/PolymerDisplayReview.cpp) 仅在编辑器构建中使用，需带专用参数和隔离存档。制作目录的 `review_game.ps1` 分别以 Streamed、Edges 运行，`review_sheets.py` 拼图，`review_source.py`、`review_intersections.py` 和 `review_edges.py` 提供复核记录。工作文件在 `Work/PolymerMagazine191201_20261216/Ratio_20261217/RuntimeReview`。本次未变更正式模型或玩法。

## 初版接入与恢复 · 2026-12-16

- 发布目标为 `/Game/Weapons/PolymerMagazine191201_20261216/`。SM_Polymer_191_Standard、SM_Polymer_191_Long、SM_Polymer_201_Standard、SM_Polymer_201_Long 各保存 4 级 LOD。独立美术宿主位于 [Author](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Author/)，不直接编辑枪身源资产。
- 图标在 `/Game/ColdSteelData/AttachmentIcons20260913` 及其 FramedFirearms 子目录。共用两个选项键，保留 191 的旧图标和黑曜 V5.1 的原始资产。
- [目录快照](F:/FPSGAMEData/ArtProduction/PolymerMagazine191201_20261216/Before/)保存修改前的 gunsmith.json 和 items.json，恢复时只合并相应条目。后续增量制作使用 `Work/PolymerMagazine191201_20261216/` 作为缓存。独立宿主及制作源与其他任务隔离。未制作独立游戏包或 Y 盘备份。
