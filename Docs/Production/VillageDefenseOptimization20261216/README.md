# 村庄城防设施排查与调整 · 2026-12-16

本批覆盖[建造目录](../../../Source/FPSGAME/Building/VoxelBuildPalette.cpp)中的 12 项设施，以及地图自带城防、能源魔晶与机械工坊。保留建造费用、解锁、升级公式、手动分配和自动供电优先级、存档格式与战斗数值。

## 源码处理

| 对象 | 排查结果与处理 |
| --- | --- |
| 石头围墙、石砌高墙、石砌高塔楼、城墙石阶 | 受伤后依然存活时，保留血量同步与存档，跳过重复的碰撞、导航、支撑和修复目标重建。坍塌与重建改查占用索引，保留六面相邻和承重节点原有的两格查询范围。塔楼仍保留 5 盏附属灯，石阶仍按 22 个踏步碰撞盒判定。 |
| 木质大门、石城门 | 停电后木门遇阻曾会保留开启意图却停止运动。改为障碍移开后随电网刷新续开。东西铁闸保留各自行程与门楼固定承重，减少吊链的远处渲染和光追开销。 |
| 固定式弩炮、配重投石机 | 停机或损毁时停止周期任务和声音，恢复供电后重新调度。快速摧毁再修复时，客户端即使没有收到中间的零血量，也会恢复被隐藏的机构。 |
| 符文引雷塔 | 修正开局读档覆盖缺电状态，重新通电时恢复灯光。上部晶体或圆环可见时，即使下部被墙挡住仍有动画。 |
| 智能机枪塔 | 使用装备变更和工坊等级刷新缓存，避免逐帧拼接完整物品数据。活动时唤醒网络复制，待机后休眠。卸装时清除旧姿态，保留直接摧毁与承重断裂的原物掉落流程。 |
| 热油锅 | 气泡和飞溅只提交实例变化。气泡关闭无用的光追和间接照明贡献。保留油面、蒸汽和落地效果。 |
| 自动探照灯 | 避免反复注册底座导航。复用标记集合，超过本地光柱可见范围时跳过光柱裁切查询。保留 360° 转向、初始 60° 与 50 米、每盏 4 点供电和 4% 到 20% 标记规则。 |
| 能源魔晶、机械工坊、碎片 | 设施破损重建时在下一帧合并刷新电网。不同世界各自持有单位缓存。工坊小摆件增加远距离剔除。碎片复用原物理表现，减少逐帧重复设置和光追成本。 |

主要入口为 [VillageDefenseSection](../../../Source/FPSGAME/WorldGeneration/VillageDefenseSection.cpp)、[VoxelBuildDefenseSupport](../../../Source/FPSGAME/Building/VoxelBuildDefenseSupport.cpp)、[VoxelSupportRegion](../../../Source/FPSGAME/Building/VoxelSupportRegion.h)、[TownEnergy](../../../Source/FPSGAME/WorldGeneration/TownEnergy.cpp) 和 [VillageSiegeUseTargets](../../../Source/FPSGAME/WorldGeneration/VillageSiegeUseTargets.cpp)。

## 供电记录

在本批代码链接前，工程已有的 `Saved/Logs/FPSGAME_3.log` 于北京时间 19 时 39 分和 19 时 41 分分别记下 4 盏灯的状态。两次均为 1 盏通电并启用扫描、标记，3 盏未供电。这些日志无法区分手动停用与容量不足。未改动村庄存档或玩家的配电选择。

## 模型与恢复

[122 个网格明细](DefenseMeshes.csv)记录包名、材质、碰撞、Nanite、各级三角面数和屏占比。119 件从正式工程读取，另 3 件共用灯具从原包副本读取。65 件已启用 Nanite。复杂门楼和塔楼的碰撞盒参与通行及承重，本批保留。运行时动态几何和引擎自带的球体、圆柱不计入表内。

| 离线制作结果 | 模型数 | 近景三角面 | 最远档三角面 | 减少 |
| --- | ---: | ---: | ---: | ---: |
| 建造预览 | 4 | 208,120 | 18,722 | 91.0% |
| 实体部件 | 13 | 54,568 | 16,891 | 69.0% |

以上为各包相加的几何量，预览与实体分别统计。17 个包合计约增加 83 KiB。二次读取保留了 LOD0 面数、材质绑定、碰撞模式与各个盒体参数。UE 多级渲染外包尺寸最大增加 2.08 厘米，出现在弩炮预览。建造继续使用原有占格和锚点。

- 制作工具为 [网格清单](../../../Tools/WorldGeneration/HighVillageDefense/defense_mesh_inventory.py) 和 [分级简化](../../../Tools/WorldGeneration/HighVillageDefense/optimize_defense_meshes.py)。
- 城防网格沿用 `/Game/WorldGeneration/TemperateHills/HighVillageDefense/` 和 `/Game/WorldGeneration/TemperateHills/HotOil/`，具体包名见表。
- [制作批次](F:/FPSGAMEData/ArtProduction/HillsVillageDefenses/20261216-Optimization/) 中，`before.json` 是原始清单，`original/` 按 Content 相对路径保留原包。`Stage/changed.json` 保存 17 个包的原始和制作后 SHA-256、碰撞与分级参数，`Stage/stage_read.json` 为重新加载结果。回退时逐包比对，保留后续改动。NAS 新批次待备份。
- 17 个优化包已经按原路径写入正式工程。[发布回执](F:/FPSGAMEData/ArtProduction/HillsVillageDefenses/20261216-Optimization/published.json)记录了每个正式包写入前后的 SHA-256。首次读取时项目的毛发画质项触发引擎配置告警，未改全局配置。独立制作宿主随后完成了优化包的重新加载。
- 本批 16 个 C++ 文件均已按编辑器目标参数单独编译。后台 UE 释放文件后，正式 [UnrealEditor-FPSGAME.dll](../../../Binaries/Win64/UnrealEditor-FPSGAME.dll) 于 20 时 10 分更新。[FPSGAMEEditor Win64 Development 构建日志](../../../Saved/BuildEditor/build-20261216-201018.log)显示目标已是最新，构建成功。
- 只做了请求范围内的代码和模型排查。未启动游戏，未做实机画面对照、联机回归或帧率测量。
