# Lockwood 300 原厂外观三视图 R1

2026-12-27，按[标准 GMod 工作流](../../../skills/ue5-gmod-workflow/SKILL.md)从用户本地 MW22 Shotguns 包读取 `mg_iw9_charlie725`。本批仅用于游戏外观建模参考。原包只读，在内存中提取和装配三角网格，不运行 Lua，不另存原始模型或贴图，未制作新枪模或接入 UE。

- [图纸及原包配色](F:/FPSGAMEData/ArtReviews/Weapons/Lockwood300_Ortho_20261227/R1/) · [DXF、SVG、交付 ZIP 与来源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Lockwood300_Ortho_20261227/R1/)
- 依据默认 SWEP、customization 和附件引用，取机匣及默认扳机 9,289 面、双管 12,753 面、护木 3,607 面与枪托 7,132 面，共 32,781 个三角面。以各自绑定矩阵对齐 `tag_barrel_attach`、`tag_guard_attach`、`tag_stock_attach`。采用闭合参考姿态，排除弹药和可选附件。
- 三视图使用第三角投影，侧视与俯视的枪口朝左。共用一个包围盒中心和正交比例。DXF R12 为可分层线段，图层名由视向、部件、线类别组成。SVG 含总图和各独立视图。投影来自 LOD0 网格，遮挡由深度缓冲采样决定，曲面以折线表达。图中仅保留外观比例，整体显示长度归一为 1000 无量纲绘图单位，无实物尺寸。
- 彩色三视图沿用原包 UV 与颜色贴图，法线来自模型顶点，光照为绘图用的统一棚光，未复刻游戏着色器。图纸下方的局部图只显示材质细节。三张透明 PNG 共用每个归一长度 9600 像素的比例，画布等距留边，中心对齐。没有叠加概念稿的金色飞雉和银叶装饰。

## 恢复 R1

在该目录使用 Python 3.11 与 NumPy、Numba、Pillow，依次运行 `python -B draft.py` 和 `python -B plate.py`。默认从本机 Workshop 3582884045 读取，也可用 `FPS_GMOD_MW22_SHOTGUNS` 指向用户提供的同一 GMA。每个输入成员的包内路径和 SHA-256 见 [assembly.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Lockwood300_Ortho_20261227/R1/assembly.json)。工作目录为 `Work/Lockwood300_Ortho_20261227/R1/`。首次发布脚本 `publish.ps1` 拒绝覆盖已有版本。
