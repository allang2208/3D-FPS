# 普通骨架枪托 R3 · 2026-12-18

本批为游戏外观资源。普通 stock / skeleton 覆盖 14 款枪的 26 组枪身。除 QBZ-191 沿用已发布的 R2 外，13 款使用 18 个 R3 适配网格。保留物品标识、枪托属性及独立的狙击骨架枪托。未改黑曜后托规则。

[检查图册](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/SkeletonFamily_20261218/R1/index.html) · [整枪总览](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/SkeletonFamily_20261218/R1/Overview.jpg) · [交付包](F:/FPSGAMEData/ArtProduction/SkeletonFamily_20261218/R1/Skeleton_R3_Art.zip)

## 适配和画面

- M4A1 原厂、霜穹秘仪和能量加速分别选座。AKM 原厂、火长矛、魔晶护盾分别选座。A762 电磁加速单独选座，原厂和魔力紫水晶共用。仅换枪身时同步刷新装配及背包缓存。
- M16A2、HK416 各覆盖原厂与两个特殊枪身。191 的原厂、螺旋过热和散热鳞甲作为 R2 对照。
- SVD、SVCh、M249、PKM、201、Super90、M870 和 Saiga 12K 各有独立网格。SVCh 收短，斜面接座分别随机匣走向过渡。Super90 和 M870 沿用各自握把颈部。
- 共用母版拆为 8 组。横桥护片、斜向筋、内嵌紧固件、琥珀色标记和肩垫纹路分层。九张 4K 源图包含 BaseColor、AO、Roughness、Metallic、Height、NormalGL、NormalDX、ORM 和 SurfaceMask。UE 包使用四张运行纹理、四个材质实例和每网格四级 LOD。
- UE 正式资产通过背包摄影棚离屏装配。Review/Views 的 PNG 是 UE 原图，JPG 的三个局部视图和后部图来自可见 LOD0 网格投影。图册记录加载路径、装配接触和接触三角形的区域。蓝色为枪身，橙色为枪托。接座允许隐藏搭接。以各版本接座末端为局部边界，接触三角形在其范围内标记为 contactInsideSeat。仅检查静态装配，不涵盖动态动作、PIE、多人及低 LOD 切换。

## 制作与恢复

- 正式工程 D:/FPS3D/FPSGAME，工具 Tools/SkeletonFamily_20261218/R1，工作目录 Work/SkeletonFamily_20261218/R1。制作源 F:/FPSGAMEData/ArtProduction/SkeletonFamily_20261218/R1，图册 F:/FPSGAMEData/ArtReviews/SkeletonFamily_20261218/R1。解压后直接打开 Review/index.html。
- SK_Frame_R3.blend 为分组母版，SK_Frame_R3_Variants.blend 包含 18 款适配。隐藏母版并在 Fitted 集合中逐个显示子集合。Exports 为分枪 FBX，PBR 为源贴图。正式网格 /Game/Weapons/SkeletonFamily20261218，通用图标 /Game/ColdSteelData/AttachmentIcons20260913/stock_skeleton 及 FramedFirearms 同名项。
- 对应脚本按 01 到 13 排列。families.json 为装配范围，layouts.py 为局部适配，profiles.json 为导出索引。正式构建 FPSGAMEEditor Win64 Development，参见制作源 Receipts/finish.log、Final.log、FinalHighlights.log 和 fit_summary.json。原始分组、UV 数据和参考矩阵在 Inputs。release.json 为本批正式包清单。
- 恢复到本批前版本时，按 Before/Source 及 Before/Config 逐处合并回原有分派、缓存、预载和配置，撤回新增 SkeletonFamily.h、StockFitCapture.inl 的引用，使用 Before/Content 下四个图标原件。旧网格仍在原包，保留同文件中其他工作后重建 FPSGAMEEditor。本批未新增 Y 盘备份。
- ReviewHost 仅为隔离制作工作副本，其 Content 是正式资产库的目录联接。不要沿联接清理、复制或打包。交付包只收录明确列出的模型、贴图、图册及说明。
