# 725 秋林飞雉 · 玄羽竞赛型

这是 FPSGAME 的游戏武器外观设计，版本 Modern_R1。沿用 R6 的银叶金雉机匣、胡桃木握颈和水滴形顶杆，保留 Fittings_R1 原有的上下座位置。现代化部分采用悬浮木质托腮板、石墨灰开放式后托、弧形下梁、深色编织纹嵌片和细金线。主方案是长管配全景红点、赐福镭射。短管无挂件的造型对照来自 Short_R1 的前端轮廓。

## 设计参考

- [Browning Citori 725 Trap Max](https://www.browning.com/news/articles/shotguns/citori-725-trap-max-product-review.html) 的可调托腮板和高瞄准肋给出了竞赛型的设计方向。
- [Browning 725 系列手册](https://www.browning.com/support/owners-manuals/citori-725-shotgun.html) 介绍了部分版本的可调托腮板和 Pro Balance 配重系统。
- [Precision Fit Stocks](https://precisionfitstocks.com/pfs-grip-for-browning-725/) 列有 725 专用握把。

开放式下梁、石墨灰金属和金色羽脉为原创美术方案。图中沿用项目的可拆导轨，未照搬竞赛型高肋，未表现真实内部机构或实际配重装置。本图不代表厂方实物型号、尺寸或适配承诺。

## 交付

- 图板 01 为配色与材质，图板 02 为同机位的外观线稿。三视图使用第三角投影，侧视和俯视均枪口向左，前视位于侧视左方。三张透明底图的正交比例一致。
- CAD 文件夹包含 R12 DXF 和 4 个 SVG。按视图、外观部件、线型分层，图线取自外观网格的可见棱边。延续原版 R1 的无量纲绘图单位，基准长度约为 1000，仅用于游戏美术。
- 制作源在 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Modern_R1`。Blender 5.1 外观母版为 `725_X.blend`，另存于 CAD 包之外。沿用原版 Optic、Device 外观切换。后托和嵌片是独立静态设计件，尚未制作游戏绑定、量产贴图或 LOD。
- 图板存放在 `F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Modern_R1`。工作区为 `Work/AutumnPheasant_20261227/Modern_R1`。
- 从同一工程复作时，使用 Blender 后台执行 `studio.py`，Python 3.11 依次运行 `draw.py`、`board.py`。投影和矢量图层复用 `Tools/Weapons/Lockwood300_Ortho_20261227`，相机与灯光复用 `Fittings_R1`。数据来自本地项目，不重新提取模组。归档使用 `publish.ps1`，已有版本不可覆盖。
