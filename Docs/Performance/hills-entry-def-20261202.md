# 丘陵 D、E、F 实施记录

2026-12-02 实施，12 月 3 日续核 · 正式地图 `/Game/GameMaps/L_ForestPathVillage` · [加载总计划](hills-entry-loading-audit-plan-20261202.md) · [此前的单机和联机基线](hills-entry-ab-20261202.md)

## D　外围据点

快速档按房主选择的入口准备当地地面、实际交互对象及必要阻挡。只按地址加入的客机从初始复制状态取得落点类型。生成角色和交出输入仍分别检查实际地面、夜袭准入、角色控制、移动及本机交互；采石场额外检查该连接已初始化对应子关卡。其余村庄建筑继续加载。早期据点保留 40 米活动边界，35 米内的可走地面用于保存返回位置。

| 入口 | 独立准备的内容 | 进入前的回退开关 |
| --- | --- | --- |
| 已修复伐木场 | 营地已应用修复态，附近实物阻挡就绪。可见树木与可查询树干实例对应，只对已准入范围内的真实树干开放原采伐解析。 | `fps.Hills.Entry.LumberMill 0` |
| 已修复采石营地 | 营地子关卡可见，修复态和本地可用的营地门扇到位。 | `fps.Hills.Entry.Quarry 0` |
| 洞口返程 | 洞口实例、落点阻挡、可命中的洞口目标与原有远征解锁条件就绪。 | `fps.Hills.Entry.CavernReturn 0` |
| 已占领女巫小屋 | 小屋实物与占领态就绪，在岗研究员已出现在当地，可作为真实对话目标。 | `fps.Hills.Entry.WitchHut 0` |

未修复、未占领、通勤或存在未解决的夜袭时，使用既有村庄准入条件。完整档保留原有完成标准。[外围入口](../../Source/FPSGAME/WorldGeneration/ForestOutpostEntry.cpp) · [伐木树木与碰撞](../../Source/FPSGAME/Production/ProductionTreeGrowthPresentation.cpp) · [采石场](../../Source/FPSGAME/WorldGeneration/QuarryQuestSubsystem.cpp)

## E　教堂与东门

- **教堂**先组装真实地基、台阶、入口墙体和可交互门扇。近场可走范围是从前庭出生点穿过门口至第一开间的通道。权威端创建门，客机等待相同门扇及当地碰撞；后续装配复用已经建立的实例。
- **村庄东门**按存档区分普通门、高门和未修复的缺口。近侧墙段沿用原布置与存档编号；校验门两侧地面、墙段和相应门型。缺口用玩家碰撞通道的胶囊扫掠判断可通行。近侧部分完成后，远墙可继续组装。
- 临时边界按各入口已经具备阻挡的通道计算；房主与客机分别处理就绪状态。活动夜袭与完整档保留常规恢复。进入前分别设置 `fps.Hills.ChapelEntranceEntry 0` 或 `fps.Hills.EastGateEntranceEntry 0` 可对照旧策略。[本地入口判据](../../Source/FPSGAME/WorldGeneration/ForestVillageLocalEntry.cpp) · [教堂装配](../../Source/FPSGAME/WorldGeneration/TemperateHillsChapel.cpp) · [城门与周界](../../Source/FPSGAME/WorldGeneration/TemperateVillagePerimeter.cpp)

## F　放行后的工作分摊

- 已提前交出输入时，按原顺序分帧推进铁匠院地面、村庄子关卡显示、远灯初始化、教堂余部、作坊、仓库和墙脚。必要阶段全部成功后才记录 `ForestStructuresAssembled`，绑定完成再发布 `ForestBuildingsBound`。
- 绑定按建筑、商铺、门洞和修复态分片。环境队列在绑定、外部陈设、水域、植被、近场灯、居民和雾之间轮换，保留远处任务的执行机会。可选环境最多同时读取两批。玩家接管后，单次调度参考上一帧耗时及第一人称资源准备状态，软预算为 **0.4–1.6 毫秒**。单个引擎操作可能超过这段时间；开启 `-HillsEntryTrace` 可查看慢项、装配阶段及队列清空记录。
- A、B 的资产日志还显示了脚步反馈及马匹待机动画的同步包请求，相关表现改为异步准备。脚印贴花池按实际需要增长至原上限。原有纹理分辨率、第一人称贴图上限、植被密度与导航精度沿用。
- 进入前设置 `fps.Hills.PaceEntryWork 0` 可单独比较 F。完整档仍等原有必要资源与完成条件，`fps.Hills.ProgressiveEntry 0` 保留整批对照路径。[调度与装配](../../Source/FPSGAME/WorldGeneration/ForestVillage.cpp) · [村庄绑定](../../Source/FPSGAME/WorldGeneration/HillsTavernSite.cpp) · [草地脚步反馈](../../Source/FPSGAME/WorldGeneration/GrassDeform/GrassFootstepFeedbackComponent.cpp)

## 正式交付与已有记录 · 2026-12-03

正式 `FPSGAMEEditor Win64 Development` 已链接，使用的游戏模块 SHA-256 为 `0bd05bef1abc72a343759ac437d4432cd99d2399ad45b436d43dfa2786972597`。此前有一版增量产物的草地脚印组件析构仍引用旧成员偏移；正式版本中，贴花数组与粒子记录的类型偏移和析构指令现分别一致为 448、464 字节。[构建日志](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDEF-20261202-224928/Closeout-20261203/formal-1203.log) · [正式模块与反射偏移记录](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDEF-20261202-224928/Closeout-20261203/layout-consistent-1203.json)

截至用户要求停止测试，以下两趟单机 NullRHI 记录在该正式模块上完整退出，均使用独立存档副本。时间差在同一次进入内计算，基准为玩家接管输入与村庄全部就绪两个事件。[完成的原始记录及汇总](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDEF-20261202-224928/Closeout-20261203/outcomes.json)

| 已完成的入口记录 | 输入比全村就绪早 | 观察到的实际结果 |
| --- | ---: | --- |
| 白天、已修复的伐木场 | 19.86 秒 | 角色产生实际位移，准星命中带原有采伐资源 ID 的树干。本趟未记录到树木生命值下降。 |
| 教堂 | 16.05 秒 | 输入在共享建筑装配开始前约 0.89 秒放行；放行后约 2.79 秒，原生 E 键成功打开实体门。 |

伐木场这趟的地面、树木和当地交互条件先就绪，共享建筑随后装配，夜袭许可仍是输入放行所需的前置条件。因此 19.86 秒表述的是玩家领先全村完成的时间，两条记录都不构成改前与改后的总入场节省值。采石营地、洞口返程、女巫小屋、东门各存档态与 D/E 的联机矩阵，暂未在这版上全部完成实机验收。

F 的后台预算与分片已接入。旧 C 版的隔离 D3D12 对照在输入放行前发生设备移除，未获得有效帧窗。用户要求停止后，隔离运行已结束，未继续 CPU 或 GPU 帧耗对照；本次不报告 P95、显存或清晰度改善。[无效样本的设备日志](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDEF-20261202-224928/reference-c/device-event.log)

各入口和 F 可按上表在进图前分别置 0 回退。同一批次保存了逐文件前后版本和按本次所有权提取的差异，恢复时应保留共享文件此后的独立修改。[逐文件恢复清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryDEF-20261202-224928/recovery.json) · [仅本批改动](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryDEF-20261202-224928/owned-changes.patch)
