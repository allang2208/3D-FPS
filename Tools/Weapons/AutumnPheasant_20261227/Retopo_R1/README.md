# 725 秋林飞雉 · 第一批重拓扑样板

2026-12-28　Retopo_R1　Blender 5.1.2　Cycles

[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Retopo_R1) · [同机位对比](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Retopo_R1) · [发布清单](D:/FPS3D/FPSGAME/Work/AutumnPheasant_20261227/Retopo_R1/published.json)

| 样板 | 制作母版 | UE 现用 LOD0 | 样板 LOD0 | LOD1 | LOD2 | LOD3 | 较现用减少 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 玄羽 | 259,879 | 235,242 | 79,393 | 38,901 | 15,481 | 5,160 | 66.3% |
| QR | 652,388 | 237,908 | 87,079 | 42,668 | 16,980 | 5,660 | 63.4% |
| BL01 | 86,853 | 86,853 | 34,792 | 17,048 | 6,958 | 2,504 | 59.9% |

全部为三角面数。MASTER 表示由原始制作文件得到的高模，RETOPO R1 是再次制作的样板。UE 数据取自 [Closeout_R1 冷读](D:/FPS3D/FPSGAME/Work/AutumnPheasant_20261227/Closeout_R1/assets.json)，两款后托已在旧版导入时简化过。本批保留正式游戏包、共享配件、骨架和现用材质。未执行 UE 导入、玩法或联机测试，样板三角面数取自 Blender。两款后托互斥，不能把两者相加作为单枪收益。

## 打开与复作

- 每个 blend 保存同一正交相机下的母版和样板，工作站字体为 Bahnschrift，PBR 图片已内嵌。后托文件的隐藏集合 02 含轮廓编辑用的四边面，修改后需重新展开并烘焙。三角化交付网格按源零件建立顶点组。比较排版的父级平移不属于装配数据。使用 Meshes 目录下的中性坐标 FBX，保持原有轴向和材质槽名。BL01 的 Emitter 和 AimGuide 挂点沿用 Game_R2 记录，在 BL01.json 内保留。
- 玄羽按原始截面重建肩垫、饰边、肩垫横纹和螺钉的环线。QR 保留原握把，重排背板和过渡段。密集三角化表面按边界、材质和硬边分配简化权重。BL01 还原两侧铭牌、星纹盘、菱形饰片和三道横向导轨共 19 个独立外壳，保留局部高光。其余三角网格沿用受约束的简化。没有整件强制四边面化。
- UV0 继续读取原厂饰面、木纹和设备图集。UV1 Projection 独立展开。Maps 为 3 组 4096² 的切线空间法线 DetailDX、局部 AO、16 位相对高度、曲率。烘焙用独立表面标识和材质匹配，投射未命中时保留低模法线。法线与 AO 接入 Blender 对比材质，后两张留作编辑，未增加运行时视差。若接入 UE，应让烘焙细节使用 Projection 的切线基，不能把 UV1 法线直接当作 UV0 法线。避免把全部工作贴图常驻显存。
- 原始输入在 F 盘 Weapons/AutumnPheasant_20261227 下的 Stock_R1/Source、Fittings_R1、Game_R1/Source、Game_R2。QR 沿用工程 SourceAssets 下的 MeshyPerformanceStock20260913 和 Super90CommonStocks20261013。制作脚本位于 [Retopo_R1](D:/FPS3D/FPSGAME/Tools/Weapons/AutumnPheasant_20261227/Retopo_R1)，中间数据位于工程 Work/AutumnPheasant_20261227/Retopo_R1。
- 依次在 Blender 后台运行 cage.py，再用 Python 3.11 运行 reserve.py 恢复 BL01 饰件，unfold.py Xuanyu QR BL01 展开 UV。Blender 后台运行 tangents.py 和 export.py。Python 运行 transfer.py Xuanyu QR BL01 创建投射贴图，每次 AO 采样 24 条半球射线。Blender 后台运行 studio.py 并在双横线后传入 final Xuanyu QR BL01。Python 依赖 NumPy、SciPy、Numba、OpenCV，以及工作目录 deps 中的 xatlas 0.0.11、embreex 4.4.0.post1。
- publish.ps1 仅向独立制作目录和审图目录发布，拒绝覆盖已有文件。需要恢复时可直接取用原 Stock_R1 与 Game_R2 的 FBX 和原有 UE 包。原件未移除。
