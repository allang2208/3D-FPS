# 淬火水面、冷却桶与挂点 · SMT-QUENCH-R01

在 FPSGAME 根目录运行[铸造台共用入口](../STATION/rebuild.py)，使用 Python 3.11、NumPy、Blender 5.1.2 和工程既有 UE 5.8 CPU 解压库。每次换一个新批次名。

~~~powershell
$entry = 'Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/STATION/rebuild.py'
python -I -B -X utf8 $entry QUENCH trial LocalTrial01
python -I -B -X utf8 $entry QUENCH official LocalRead01
~~~

[输入指纹](inputs.json)限定真实作者工程、[几何配方](../../../../../SourceAssets/CastingStationRealism20260927/author_geometry.py)、[动作配方](../../../../../Tools/Forging/author_quench_motion.py)及必要的手部姿态与握点。每轮先在空目录烘焙，进程结束后再取正式 FBX、UE 源网格及已保存动作进行比对。工作目录不作为后续输入。

## 水面导入摘要

[水面 FBX](../../../../../SourceAssets/CastingStationRealism20260927/Authored/SM_CoolingWater.fbx)现存 MD5 为 `ca2fcd5789bbeac42a84d17131c82632`。UE 保存的原导入文件时间为 2026-09-27 18:06:34，MD5 为 `d38519606774bf2c1febc2fd0ffa9f84`。[18:18 的导入回执](../../../../../SourceAssets/CastingStationRealism20260927/install-20260927-181834.json)包含独立水面。20:31 的几何导出也写入水面，[20:37 的工具架保存清单](../../../../../SourceAssets/CastingStationRealism20260927/tool-rack-20260927-203741.json)没有重新保存独立水面。未找回 18:06 的 FBX 原始字节，不将差异归结为单一文件头字段。

- 重出后水面 11 组数组与现存 FBX 全部一致。对 UE 源数据逐项复核，1,153 个顶点坐标、2,208 个定向三角形和每面 Water 槽一致。UV 最大偏差约 0.00000003。保留现存作者源、FBX 和 UE 包的原导入记录，不回写摘要。
- 整台与空架内置水面通过 QuenchSurface 挂点定位在 (42, -30, 46) cm。对照独立盘面，两者各有 8 个共面四边形的对角线不同，外围有向边界及每个顶点 UV 一致，安装后位置分量最大偏差小于 0.00001 cm。分别保留，不跨对象替换。
- [炼药台](../../../../../Source/FPSGAME/Building/PotionWorkbenchVisualComponent.cpp)使用独立水面及 M_QuenchWater；[淬火](../../../../../Source/FPSGAME/Building/ForgeQuenchPresentation.cpp)用台体挂点和实例材质。冷却桶单件还用于矿洞。独立冷却桶和整台的 UE 源网格角点存白，空架桶板存零。原 FBX 含单独的 BarrelWetness 层，分开保留[已发布角点颜色](published-colors.json)，编码说明见[铸造台](../STATION/README.md)。
- 动作全长 5.8 秒，0 至 580 帧，100 fps。逐值对照双臂、手持锻钳、锻锤、工件、相机与焦距的 1,045 条曲线及 6 个标记。已保留原角色姿态输入、可编辑动作、淬火水材质和挂点。没有重新导入资产或验收运行表现。

[本批正式回执](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-QUENCH-R01/)记录实际差异和每轮来源。
