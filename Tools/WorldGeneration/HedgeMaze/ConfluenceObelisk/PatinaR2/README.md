# 汇聚中庭 · 残环方尖碑 R2

本页记录 R2 模型制作。后续 [汇聚中庭 R3 游戏接入](../GameR3/README.md) 已用此母版制作游戏分件、丝带和门面。

[制作目录](../../../../../Docs/Production/README.md) · [入盘约定](../../../../../WORKFLOW.md#41-存储分配与文件操作边界)

- [可编辑源目录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceObeliskR2/) 沿用 [HedgeMaze 逻辑入口](../../../../../SourceAssets/HedgeMaze/README.md)，保留四个分组、母版、全套图集和内嵌材质 GLB。R1 母版与制作配方独立保留。
- [R2 制作批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-ConfluenceObeliskR2/) 记录建模、UV、烘焙和导出，delivery.json 记录交付包路径与 SHA-256，NAS 待备份。未替换 HM_HubConv 的旧碑，未改地图、生成器、碰撞和战斗逻辑。
- 源码自 [R1](../README.md) 分支。材质以原庭院低饱和灰石与棘钟铜饰色阶为基础。底座与碑身按局部几何匹配石灰侵蚀、湿润沉积和返碱，青苔偏向遮挡面与承水面。苔丛沿石作 BVH 投射，苔尖使用细小立体叶片。铜件沿结构凹处氧化，折边和外露刻度保留磨亮带。
- R2 沿用全部装配坐标与贴图规格。石件、铜件必须使用本版本 UV 和贴图组合。三套 WeatherMask 保留为离线调色数据，游戏端使用已烘焙的结果即可。未测试游戏性能或渲染画面。

## 重建

使用 Blender 5.1 和系统 Python 3.11，依赖 NumPy、Numba、OpenCV。工作根为 D:/FPS3D/FPSGAME/Work/HedgeObelisk/20261220-R2。重建时新建批次和独立输出目录，预建 Textures、Export、Reference 文件夹，复制原概念图和交付说明。步骤与 R1 相同。

1. Blender 后台执行 form.py，末参数传工作根。此步骤调用 erosion.py 和 growth.py，生成表面形变及实体苔丛，再烘入实际接触遮蔽。
2. 系统 Python 依次执行 pack.py、bake.py，两个位置参数分别是工作根和源目录。bake.py 调用 weather_fields.py。
3. Blender 后台执行 assemble.py，双横线后传工作根和源目录。tuning.py 创建可微调的石材与铜件节点组。先保存可编辑母版，后在内存内按运动轴心合并导出 FBX。
4. 系统 Python 运行 exchange.py，参数同第二步，输出内嵌贴图的 GLB。运行 package.py，传源目录、批次目录，生成归档及回执。
