# 矿场、居民和枪械联机交付

## 主线直接修改

[第三人称装备采集](../../../Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp)沿用 G18 备用匣过滤，在采集替换件和编号前同时识别沙漠之鹰的 DE_MagazineB、双持副手和子件。枪内主匣和物理掉匣继续沿用原逻辑。

[矿场图集](../../../Tools/OutpostUpgrades/pack_sulfurmine_art.ps1)保留营地主图及前三栏。第四栏通过[附加精炼](../../../Tools/Smelting/author_additional_refining.py)单独制作。另附[五口径弹种](../../../SourceAssets/AmmoCartonCAD_20261231/AllAmmo_20261231/TierExpansionR3/)、[主客机弹药对账](../../../Tools/AmmoTierWire_20261231/)、[重甲筛选](../../../Tools/Weapons/ThirdPersonGunAndLaser_20261230/)、[矿工模型](../../../Tools/WorldGeneration/MinerDetailR1_20270101/)、[动作采样](../../../Tools/WorldGeneration/MinerDetailAudit_20270101/)、[观察者记录](../../../Tools/WorldGeneration/ObserverCloseout_20270101/)与[场景优化](../../../Tools/WorldGeneration/ResidentBudget_20270101/)工具。几何减面依赖 meshoptimizer 1.3.0，附原作者 MIT 许可。通过项目构建队列使用 UE 工具。矿工测距所需角点由 rebuild_surfaces.py 从原始供体导出，五份最终索引的摘要在 surface_hashes.json。

## 需在匹配的完整工程中整合

主线缺少本机部分工坊、动作和审计基础文件。以下内容留在文档目录，未启用或编译。不要用片段覆盖整表或一键套用到不同基线。

| 目录 | 内容 |
|---|---|
| [Integration](Integration/) 的 01–02 | 第三人称动作、双槽镭射和重甲修正 |
| 03–06 与 [Refining](Integration/Refining.md) | 硫磺矿运营、四车交通、三日再生、个人提纯和铅钨精炼。对话与界面只给出相关片段 |
| 07–10 | 工坊与枪械工作台、弹种与穿透、跨连接对账、当日派送与掉落 |
| 11–14 | 矿工服、手部与矿镐、远端外观同步、居民与马匹调度 |
| 15 | 24 个本批新增的完整实现文件，按原路径与相关改动一同整合 |
| [Data](Data/) | 35 个配方、33 个常规弹种、带两种专用产物的物品条目和两种新锭。三条冶炼配方均按输出物 ID 关联 |

补丁对应各自在本机的接入基线。文件编号用于定位主题，部分共享文件包含不同阶段的增量。按目标文件及函数核对上下文，保留现有任务、音效、存档和其他升级栏位的更改。数据按稳定 ID 合入并执行项目总库同步规则。原画、模型、贴图、UE 包、构建产物、个人存档、原始采样与本机回执没有上传。

## 证据边界

本机定稿与远端分支独立。上一轮弹药记录覆盖九把枪、两种双持和 11 次重连。观察者切换记录适用于当时的矿工和车辆场景。其后的居民调度只沿用已有构建与落盘记录，未据此断言所有 NPC 都能卸载。此次收尾只复核依赖、同卷移交、五组减面输入与 Git 内容，没有启动游戏或重新进行联机实测。
