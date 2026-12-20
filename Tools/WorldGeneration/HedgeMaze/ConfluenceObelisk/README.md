# 三路汇聚中庭 · 残环方尖碑 R1

[制作入口](../../../../Docs/Production/README.md) · [工程存储规则](../../../../WORKFLOW.md#41-存储分配与文件操作边界)

本批只制作 Blender 模型。原 HM_HubConv 的地图、目录、代码、光照与方尖碑资源均未改动。未生成游戏包、未拍摄、未测试。

- 正式制作源经 [D 盘入口](../../../../SourceAssets/HedgeMaze/README.md) 定位到 [ConfluenceObeliskR1](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceObeliskR1/)。保留母版、四套图集、四份厘米 FBX、内嵌贴图 GLB、UV 布局及装配表。
- [交付与恢复批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-ConfluenceObeliskR1/) 保存可编辑源归档、构建日志和 delivery.json。压缩包包含 Blender、贴图、FBX、概念图和配方，GLB 单独提供。NAS 待备份。
- [概念图](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/HubConv_ObeliskCourt_V1/Approach.png) 确定正面和构件，俯视图确定在庭院的相对体量。背面、侧面、铆接方式、裂纹和分件尺寸均为新制推定。图中的庭院地砖铜线、火盆、门和环境未纳入单体模型。
- 配色依据当前工程 BriarCloisterR1/T_BC1_Limestone_D.png、ThornBellCourtR2/T_TB_Trim.png、PreparedTextures/T_HM_stone_gate_pillar_BC.png 及 WhisperGardenR1/T_WG_Oracle_D.png 的色彩分布。石灰岩主体比回廊提亮一个层次，底座偏暗，旧铜以钟庭的深金棕为基调。贴图由本地材质算法结合几何遮挡生成，不依赖运行时采样上述资源。

## 重建

使用 Blender 5.1 和系统 Python 3.11，依赖 numpy、opencv-python、numba。指定可写的 CACHE、SOURCE 和 BATCH 目录，预先在 SOURCE 下创建 Textures、Export、Reference。使用新批次，不覆盖旧母版。参考图放在 Reference 下。CACHE 本批位于工程 Work/HedgeObelisk/20261220-R1。工作目录不参与母版读取。

1. Blender 后台调用 form.py，双横线后传 CACHE。生成几何、厘米尺度岛参数和接触遮蔽。
2. 系统 Python 调用 pack.py、bake.py，依次传 CACHE 和 SOURCE。主 UV 用 90 度旋转与矩形排列，同图集每侧 6 px 防串色。UV1 使用四个不交叠象限。
3. Blender 后台调用 assemble.py，传 CACHE 和 SOURCE。先存按工艺拆件的母版，再在内存里归并导出。最终三角面数、UV 面积与分件轴心写入 Assembly.json。
4. 系统 Python 调用 exchange.py，传 CACHE 和 SOURCE，生成内嵌贴图 GLB。复制交付说明至 SOURCE 后，调用 package.py，传 SOURCE 和 BATCH，归档。

后续接入按厘米 1.0 放置，正面朝 -X，使用 Assembly.json 的 assembly_ue_cm。旧生成器中的 1.22 属于旧方尖碑，不应再叠加。实装时需依照新底座尺寸单独匹配碰撞及落叶范围。
