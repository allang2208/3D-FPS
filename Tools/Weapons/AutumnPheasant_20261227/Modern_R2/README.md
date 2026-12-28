# 725 秋林飞雉 · 玄羽后托 R2

[六款试装](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Modern_R2/Review.html) · [同机位侧视图](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Modern_R2/Six.png) · [Blender 5.1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Modern_R2/725_X_Stock_R2.blend)

本版沿用 [Modern_R1](../Modern_R1/README.md) 的 725 游戏外观、护木、银叶金雉和两处挂座。玄羽的橡胶接触面、黑色包边、隔层和钛色背板共用一条纵向凹弧。肩垫上端加宽，下端收尖，带弧形防滑纹、模压颗粒和渐变侧缘。握颈、横梁、背板和护木上的螺钉采用有深度的六瓣凹孔、倒角和细金圈。

## 切换后托

在物体属性的自定义属性中，选中 `00 • 725 | 配件切换`，切换 `Stock`。瞄具和战术挂件仍按原有 `Optic`、`Device` 控制。默认展示原生玄羽 R2。

| Stock | 选项 | 原工程模型 |
|---|---|---|
| 0 | 玄羽竞赛后托 | Modern_R1 握颈与开放式后托，R2 肩垫和紧固件 |
| 1 | 战术骨架枪托 | SkeletonFamily R3，8 组 SKT 主件和原版 PBR |
| 2 | 镂空轻型枪托 | Super90 工程中的 CoreStock 和前端封口，复用 Meshy0914005605 贴图 |
| 3 | 高性能后托 | Super90 工程中的 SM_PerformanceStock 和前端封口，复用 MeshyPerformanceStock 贴图 |
| 4 | 战术伸缩枪托 | VKT-68S Model R2 实装 UV 版和 4K 图集 |
| 5 | 可调式战术后托 | V5 原工程的 89 件组合，保留原有的管身与红色锁扣 |

五种通用款换装时，原生后托和后握颈尾端一并收起，切换为保留木质握位的 725 专用后握颈、金属尾座和独立底盖。四种常规款使用各自的连接杆。V5 自带长管，使用短接座。所有模型均为工程源数据，套用相同项目单位转换，不单独缩放来凑抵肩位置。V5 的尾端比另外四款略长。设计图材质按 Blender 工作室环境呈现，UE 环境下的涂层与光照可能不同。

## 制作与恢复

- 工作目录为 `Work/AutumnPheasant_20261227/Modern_R2`。正式源和记录存于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Modern_R2`。图集在 `F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Modern_R2`。母版内保留原始换装控制，图集的每张图片单独冻结可见性以避免批量渲染复用上个状态。
- Blender 5.1 后台运行 `gallery.py -- build all`。如仅重新出图，读取旧母版运行 `gallery.py -- all`。用 PowerShell 7 运行 `sheets.ps1` 排版，再运行 `publish.ps1` 归档，全程保留上一版。各选项的源文件、网格数与艺术空间变换见 `sources.json`。
- `read_donors.py` 读取原始外观分组，`donors.py` 取用发版的制作源。未改动通用模型、旧版母版、游戏目录或玩家存档。这里完成的是 Blender 静态外观试装，不含 UE 配件槽、角色绑定、动态碰撞、属性或人体工学测试。
