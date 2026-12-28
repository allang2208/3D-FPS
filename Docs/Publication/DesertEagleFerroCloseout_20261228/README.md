# 沙漠之鹰 · 霰弹手炮系统收尾

2026-12-28。当前游戏使用减面 F 版、赤脊防滑纹和 B「重锤」。[重建入口](../../../Tools/Weapons/DesertEagleFerro_20261227/README.md) · [联机与性能记录](../../../Tools/Weapons/DesertEagleFerro_20261227/Game_R9/README.md) · [团队技能](../../../skills/ue5-weapon-workflow/references/ferro-mode-and-assembly.md)

## 发布边界

- [清单](Integration/order.json) 列出按远端源码结构直接合入的模块、表和宿主差异。枪身、握把、设计图、六处服装映射及烘焙目录逐项合并，保留同文件的其他远端条目。
- [宿主接入补丁](Integration/ferro-host.patch) 收录本机拆分版的 54 个共享消费者，包括开火、双持、服务器登记与命中、音频、预载、界面和网络测试。为隔离同期工作，旧侧按功能摘取还原。它对应完整开发宿主，一些同名模块在远端仍为旧版，另一些仍合在旧文件中。补丁和直接发布的部分实现有重叠，应按清单择取差异，避免重复应用。已在本机完成反向可应用性检查。
- 本机完成的 FPSGAMEEditor 构建与网络复测使用完整开发宿主。仓库单独检出还需要完整宿主、当前工程 UE 队列入口、[外置资产与依赖](asset-index.json) 及未随源码分发的美术和音频原件。没有把其他任务的整份共享文件或本机临时凭据纳入提交。
- 游戏包使用 `/Game/Weapons/DesertEagle/FerroMKIV_20261228`，另有沙鹰专用 HX10 和 RD01、四个图标。D 盘工程 Content 联接至 F:/FPSGAMEData/Content。资产指纹来自 R9 的正式包读回与图标清单，不能用于推断其他日期的资产状态。

## 保留与归档

| 范围 | 保留的当前用途 |
| --- | --- |
| Game_R6/F | 分件、单持及双持合并场景、三份 FBX 和绑定与减面数据 |
| Game_R2 | 装配夹具、减面输入、专用镜具与扩容匣、鞍座和复核所需的姿势与配件几何基准 |
| Game_R1、Game_R4 | 4K PBR 原件、游戏图标、三款握把编辑场景及独立握片 |
| Model_R1、Model_R5、Model_R6 | 原始参考、装配场景引用的 Jacket.blend、CAD 母版和握把 UV 输入 |
| Game_R7、Game_R8 | B 原始素材与配对状态、认可的 WAV、第一人称与空间声母带 |
| Game_R9 | 最终联机、模型、动画及构建回执，另保留功能恢复补丁 |

制作库为 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227`。保留项按引用关系确定，不按文件夹日期取舍。其他制作阶段、回退快照、试导入、早期审图、失败日志、未选声音和专属缓存移入 `Y:/备份/trash/DesertEagleFerroCloseout_20261228`，按原盘符和相对路径分层。[退役汇总](retired-summary.json) 记录件数和本地移除字节数。既有项目主存档、共享 DDC、正式资产和其他任务的源文件保持原位。

本地完整清单位于 `F:/FPSGAMEData/ArtProduction/Weapons/DesertEagleFerroCloseout_20261228/retired.json`，NAS 归档根也存有清单。可用 [restore.ps1](restore.ps1) 按源路径定位单个文件，先取回独立目录并验证散列，再按需要合并。已登记的是本批退役物快照，当前活跃制作源的整库快照另按工程计划执行。
