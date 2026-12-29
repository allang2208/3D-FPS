# Viper、复仇飞盾、弹道与装备详情发布记录

批次 `ViperShieldTracer_20261229`，基于 GitHub main 的文本发布。日常开发在 D 盘工程，正式资产经 Content 联接到 F 盘。主工作区的索引包含大量并行项目，发布区使用同库临时无检出工作树的独立索引。保留本地主线和原暂存区。

## 最终版本

- [检视抛接展示弹补丁](../../../Tools/Weapons/ViperInspectRound_20261229/README.md) 更新两款传说单持载体，沿用原厂 Single / Left 动作。原收尾报告中的面数为追加展示弹之前的基线。当前包及前版指纹见[补丁清单](../../../Tools/Weapons/ViperInspectRound_20261229/assets.json)。

- [剧毒蛇咬 R5](../../../Tools/Weapons/PitViperVenomBite_20261228/README.md) 沿用 SlideRepair_R2 绑定，保留七个正式 FBX、绑定母版、枪体图集、液体接触与附伤配方。每次有效命中存活敌人有 40% 概率叠毒。
- [矢量标定 R4](../../../Tools/Weapons/PitViperPenumbra_20261229/README.md) 使用 Model_R4、Game_R4 和 J 版精密快门。原厂 15 发，扩容件 +7 发，装满 22 发。[21 套实际渲染数据与联机收尾](../../Weapons/viper-combat-closeout-20261229.md)。
- [复仇飞盾 R3](../../Skills/shield-and-ricochet-authority-r3-20261227.md) 与 [短光柱 B16.2](../../Weapons/turret-flight-stress-20261228.md)。重复使用的多塔采集脚本保留，旧测试宿主和诊断帧已退役。旧指标按原分支和场景引用。
- [装备详情](../../UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情) 与[枪身及联机流程](../../../skills/ue5-weapon-workflow/references/receiver-contact-and-replay.md)。仅蓝色特殊性质进入对应栏目，改造效果独立分组，扣除缩进后换行。

## 仓库与本机边界

公开交付为文字、制作脚本、专有模块源码、共享文件定向差异与资产指纹。枪匠表只取 Viper 行，物品表只取两个枪身设计图，另取标定状态、两个体型的 28 个外观映射和两处弓特性分类。保留主线其他数值。物品表、护甲数据、场景和构建队列的其他在制改动未整体合入。

远端仍含旧版角色和武器结构，部分本地消费者已拆成独立文件。兼容的入口直接写入源码，旧版宿主无法整文件合入的位置见 [38 项分拆版接入记录](Integration/order.json)。这些文本差异和源码片段需要在具备相应宿主时按函数接入，尤其是远端命中、快近战、预加载和机枪塔终点通知。按声明、发射、命中、表现顺序合并，不能将片段当作完整文件或重复应用主线已有改动。主工程的合批链接记录只证明本机开发版本，不代表 GitHub 检出后可独立构建。

[46 项正式资源指纹](assets.json) 记录了两套枪身目录、图标、声音和弹道基础包。UE 二进制、FBX、Blender 工程、源贴图、WAV、参考图、字体和个人存档均未公开上传。原始 Viper 造型为 D_U 的 [Low Poly TTI JW4 Pit Viper 2011](https://sketchfab.com/3d-models/low-poly-tti-jw4-pit-viper-2011-2daaf7fe78604ee7941a4ad5fd4d0153)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，本项目改造了造型、装配、贴图和结构。实际重建还依赖本机原厂骨骼、动作、V2 布局、武器制作库、已许可的机械录音及 UE 5.8 环境。

## 退役和恢复

本批 [退役摘要](retired-summary.json) 覆盖 1,700 个文件、6,722,203,474 字节。实际移出 D 盘 6,555,942 字节，移出 F 盘 6,715,647,532 字节。按已移走的文件逻辑字节统计，未将目录联接、磁盘间临时副本或共享缓存计入。8 个测试宿主的 32 个联接仅解除入口，未递归进入目标。

- 旧版分别位于 [Y 盘 trash](Y:/备份/trash/ViperShieldTracer_20261229/) 下的 D 和 F 子树。原始路径、目标、原因、替代物和散列见 [F 盘清单](F:/FPSGAMEData/ArtProduction/StorageLayout/ViperShieldTracer_20261229/retired.json)。清单另存一份到同批 NAS 目录。退役与恢复记录独立于工作树。
- [恢复工具](F:/FPSGAMEData/ArtProduction/StorageLayout/ViperShieldTracer_20261229/restore.py) 默认仅列出缺失项。传入 `--prefix v/Game_R5/SlideRepair_R1/Finish/Rigs/` 可列出旧版对照 FBX，再加 `--copy` 时核对散列，只补回缺失路径。不会自动建立工程联接，不能覆盖正式内容。只在回放旧版差异时才需要取回历史输入。当前重导入直接使用最终分轨和几何。
- 因重建需要保留 `Concept_R1/PV2011_DEB01_Concept_R1.blend`、原始参考、原厂七套 Hosts、R5 用到的 R2–R4 造型函数、修复输入、必要回执和最终图标源。未处理主工程缓存、自动存档或其他任务的产物。
