# DE-50X 外观制作 V2

- 用户参考图保存在 [SourceAssets/DesertEagleConcept20261216/V2](../../SourceAssets/DesertEagleConcept20261216/V2/DE50X_Reference.png)。原图各视角比例略有差异，本次以侧面为轮廓依据，另两面用于补足造型。背侧和不可见区域为美术推定。模型只呈现游戏外观。
- [V2 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2/DE50X_V2.blend) 内嵌两组着色所需的颜色、法线、ORM 和棚灯图。原版可从 [V1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V1/ArgentWing_V1.blend) 恢复，V2 未写入 V1。原始文件位置和哈希见 [Files.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2/Files.json)。尚无 NAS 快照记录。
- [贴图目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2/Maps/) 内含两套 4096 × 4096 PNG。色彩使用 sRGB，数据通道使用线性值。ORM 的 R、G、B 分别为环境遮蔽、粗糙度和金属度，独立通道同时保留。Blender 使用 OpenGL 法线。另附 DirectX 法线和 16 位高度图，高度细节已计入法线，默认不再叠加位移。
- 160 个可单独编辑的网格归入 5 个造型集合。每个网格有一个 UV_Art 图层。A 与 B 两个材质分别取各自的 0–1 图集。有效面积分别为 85.26% 和 84.88%。总计 67,282 三角面。见 [工程重开读回记录](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/V2/Readback.json)。
- [成品图库](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/V2/) 中的 ThreeViews 由同一模型按统一比例生成，仅渲染时使用临时实例。Blender_Viewport、Blender_Wire 为真实界面截图。其余包括主视角、背面、单独的三个投影、两张特写及 UV 和贴图排布图。
- 2026-12-16 用 Blender 5.1.2 进行建模与 Cycles 渲染。调整了凹区边缘倒角、白缝、上表面细节和反光强度，移除了 V1 贴图残留。仅交付美术源，未导入 UE 或运行游戏。

## 脚本

本目录保存该版配方。制作中间文件位于工程 Work/DesertEagleArtV2_20261216。sculpt.py 从 V1 取部分封闭装饰曲面。若原工作目录不在，可将 AW_LEGACY_MASTER 指向上述 V1 母版。layout.py 和 prepare.py 排列图集并写入切线数据。paint.py、bake.cmd、appearance.cpp、maps.py 用于外观烘焙。finish.py 和 studio.py 写入母版与棚拍设置。turnaround.py 负责三视图，screens.py 只在本次独立的 Blender 会话获取截图，audit.py 与 readback.py 用于模型和 UV 读回。
