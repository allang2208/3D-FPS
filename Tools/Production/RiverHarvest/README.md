# 丘陵石块采集与数值图鉴

2026-12-20 起，丘陵场景按网格资源与实例实际尺寸筛选采集对象。模型在溪流、湖边、池塘和其他关卡摆放时共用同一套规则。采集资格与地名、河道坐标和实例序号无关。

## 接入

- `/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_00A_Stone` 至 `03A` 保留原有资格。模型及各自 3、4、4、3 个 UCX 在导入前等比放大至 1.25 倍，地下底座 45 厘米。静态点沿用原坐标，动态采石场的标准化宽度和净空上限同步调整，让放大在生成时不被抵消。原主动采集点继续用于主线指引。
- 河湖模型清单、大小门槛和尺寸定义在 [ProductionOreRocks.cpp](../../../Source/FPSGAME/Production/ProductionOreRocks.cpp)。新增 7 款，水平跨度取局部包围盒 X、Y 乘绝对实例缩放后的较大值，满 100 厘米接入。小卵石和砂砾不加入。混合批次中符合条件的卵石独立到可碰撞的实例组件，保留原变换。共享 `vgincgwmw_tier_2` 新增 26 向简单凸包，普通装饰批次仍不启用碰撞。
- [ProductionHarvestSubsystem.cpp](../../../Source/FPSGAME/Production/ProductionHarvestSubsystem.cpp) 登记流入的关卡、批量实例和独立静态组件，按世界、矿种和厘米级平面坐标标识采集进度。独立组件采尽时隐藏并关闭碰撞。客户端先登记位置，再通过采集镜像移除，避免晚加入丢失再生位置。保留 7 游戏日和避开近处玩家的规则。
- 镐头采矿伤害为四舍五入的 (8 + 面板物伤 × 0.8 + 面板魔伤 × 0.4) × 采集改造倍率，最低 1。面板含角色属性、强化与附加伤害，不能再次叠加。伐木和战斗伤害不变。
- [ProductionTreeHealth.cpp](../../../Source/FPSGAME/Production/ProductionTreeHealth.cpp) 按局部三轴有效尺寸（厘米）计算。地下延伸不计。有效尺寸 = 最长边 × 0.35 + 三边乘积的立方根 × 0.65。普通生命 = 20 + 有效尺寸 × 0.4，限制在 36 至 180 后应用矿种硬度及原全局倍率并取整。洞穴临时魔晶保留既有基准生命。普通石基础产量在有效高度满 98 厘米或水平跨度满 165 厘米时为 2，其余为 1。铁矿等按既有掉落结算。

## 来源、截图和恢复

[重导源](F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/HillsRiverHarvest_20261220/) · [正式发布和备份清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/HillsRiverHarvest_20261220/published.json) · [导入回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/HillsRiverHarvest_20261220/imported.json) · [构建日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/HillsRiverHarvest_20261220/FPSGAMEEditor-Win64.log) · [宿主临时文件隔离记录](F:/FPSGAMEData/ArtProduction/HillsForestPath/HillsRiverHarvest_20261220/host-scratch.json)

[可浏览图鉴](F:/FPSGAMEData/trash/DefenseHarvestGit_20261220/ArtReviews/HillsRiverHarvest_20261220/StoneGallery.html) · [每款数值及截图](F:/FPSGAMEData/ArtReviews/HillsRiverHarvest_20261220/outputs/<review-id>/丘陵石块图鉴.xlsx) · [模型数值来源](F:/FPSGAMEData/ArtProduction/HillsForestPath/HillsRiverHarvest_20261220/models_summary.json)。数值范围来自丘陵主体 PCG 和开放采石场的生成数据。独立场景实例继续按其缩放计算，范围不构成全局上下限。截图用 UE 正式资产统一棚拍，单独适配取景。

重导使用 [scale_granite.py](scale_granite.py)，从两个原始 1× Blender 工程同时缩放可视模型和 UCX。将纹理、材质、原卵石及其依赖放入隔离 Host，在 UE 5.8 命令行通过 [import_granite.py](import_granite.py) 导入。先备份再按明确路径发布，[publish.py](publish.py) 仅用于本次迁移。恢复时保护后续变动，依据清单的 before 和 after 散列将五个包和两份元数据从 Before 恢复，并与对应代码版本一同回退。主项目打开时不要在外部改写加载中的包。

截图和数据生成走编辑器后台命令行。RIVER_RAW 指向生产回执批次，RIVER_SHOTS 指向交付目录，先按 export_sites.py、model_list.py、capture_models.py、export_table.py、catalogue.py 生成素材和模型统计，再用 gallery.mjs 生成工作簿。未执行 PIE 或联机测试。
