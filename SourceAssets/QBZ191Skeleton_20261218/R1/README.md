# 191 骨架枪托 · R2

2026-12-18，FPSGAME 外观制作版。只替换 QBZ-191 的 skeleton 选项，保留原有槽位、枪根绑定及改造属性。游戏环境中的光照、天气和动作尚未实机验收。

- QBZ191_Skeleton_R2.blend 为可编辑总装，包含 7 个制作部件和默认隐藏的游戏近景模型。两套网格共用一套独立 UV0。可通过集合分别显示。
- SM_QBZ191_Skeleton_R2.fbx 为 UE 游戏网格，导出时保留 191 的原始装配坐标。高精度母版 135,416 个三角面，游戏近景导出 51,652 个三角面。UE 使用四级 LOD。
- PBR 目录含 4096 × 4096 BaseColor、NormalGL、NormalDX、Roughness、Metallic、AO、Height、ORM 和 SurfaceMask。Blender 使用内嵌底色、OpenGL 法线和 ORM。UE 的四个 WS1 私有材质实例使用底色、DirectX 法线、粗糙度与表面遮罩。金属度由实例区分，表面遮罩四个通道分别为凸边、凹腔、环境遮蔽、接触区。
- Review 目录为 Blender 静帧和改造台卡片。原网格使用中性材质作轮廓对照。Game 为轻量网格在 Blender 的预览。Mounted 和 Junction 展示与散热鳞甲 R3.1 美术源的组合，沿用美术源的弹匣留空设置。
- 适用于游戏美术制作，无内部机构或制造用途。

## 正式入口与恢复

- [Blender 母版](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/QBZ191_Skeleton_R2.blend) · [游戏 FBX](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/SM_QBZ191_Skeleton_R2.fbx) · [模型与纹理交付包](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/QBZ191_Skeleton_R2_Source.zip) · [制作脚本](../../../Tools/QBZ191Skeleton_20261218/R1/)
- [同角度对比](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Skeleton_20261218/R1/Comparison.png) · [游戏网格预览](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Skeleton_20261218/R1/Game.png) · [装配近景](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Skeleton_20261218/R1/Junction.png) · [侧板](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Skeleton_20261218/R1/Inlay.png) · [肩垫](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Skeleton_20261218/R1/Heel.png) · [图标](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Skeleton_20261218/R1/Workbench.png)
- 原版为 [SM_QBZ191_skeleton.fbx](../../QBZ191Attachments20260913/SM_QBZ191_skeleton.fbx)。新模型 [UE 包](../../../Content/Weapons/QBZ191/Skeleton20261218/) 使用 `/Game/Weapons/QBZ191/Skeleton20261218/SM_QBZ191_Skeleton_R2`，配件与预加载从 191 专用入口取用。其他枪型的骨架枪托、共用图标、镂空轻型枪托与鳞甲后托不变。
- [UE 保存记录](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/saved.json) · [正式发布回执](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/release.json) · [导入日志](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/06_import.log) · [Editor 构建](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/build.log)。原始 FBX 和工程旧枪托包均保留。工作缓存位于 D 盘工程 Work/QBZ191Skeleton_20261218/R1/，本批次未创建 Y 盘备份。
- 黑曜后托只保留 `qbz191_obsidian_stock`。旧安装、解锁及调试标记中的 `qbz191_obsidian_stock_bare` 在读取时映射到保留版本，后续工匠改造按现有序列化写回。未批量改写玩家存档。旧无托腮板网格和两套旧图标共 5 个文件已移出正式 Content。可按[归档路径及摘要](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/retired.json)从 [Retired](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/Retired/) 精确恢复。涉及共用文件时只合并[修改前副本](F:/FPSGAMEData/ArtProduction/QBZ191Skeleton_20261218/R1/Before/)的相关差异。
- 制作顺序为 01_source、02_art、03_pack、04a_rays、04b_surface、05_studio final、icons、frame、06_import、07_register、08_mount、09_delivery。制作端烘焙复用 191 银烬的 Embree 工具，Blender 中的材质预览与 UE 的 WS1 材质分别制作。
