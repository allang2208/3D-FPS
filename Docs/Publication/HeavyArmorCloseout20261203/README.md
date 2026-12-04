# HeavyArmorCloseout20261203 收尾发布说明（2026-12-03）

## 2026-12-04 归档与源码发布

本次源码更新包含两套铠甲的姿态与投影、外观联机同步、酒馆及地牢镜面、8 份铠甲制作脚本和 1 份生活区镜片作者脚本。恢复正式外观时，按清单核对 28 个 UE 网格、6 个稠密部件输入及生活区镜片材质。正式 UE 包在 F 盘，铠甲可编辑输入在 D 盘。NAS 备份待办。[资产位置与 SHA-256](asset-dependencies-20261204.json)

D、F 两盘的 8,484 个制作及审查文件已移入各自的 `trash/HeavyArmorSession20261204`，逐文件 SHA-256 相符。保留了 158 个回退文件和结果回执。历史实拍图可从下方更新后的链接打开。今后复拍使用保留下来的源码和校准参数。[分盘统计](cleanup-summary-20261204.json) · [逐文件恢复清单](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/Closeout20261204/cleanup-manifest.json) · [镜面复拍入口](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/Closeout20261204/ReusableMirrorQA/README.md)

公开基线与本次源码均通过 UHT。9 个相关 C++ 编译单元逐个对照，新增诊断为 0。原样编译通过 2 个，在诊断副本临时移除上游重复的 `IsShield` 定义后通过 7 个；另外 2 个仍受既有的角色动画成员与装备声明缺失影响。公开版本的完整链接及运行尚待验证。正式 D 盘构建和联机结果见下节。正式工程中修复 NPC 对话配色编译错误的改动仅适用于较新的界面实现。[编译对照](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/Closeout20261204/public-source-check.json) · [对应版本的可选修补](Integration/ColdSteelNpcDialogueTheme-optional.patch)

## 联机、性能与制作源复核

修订已编入正式 `FPSGAMEEditor Win64 Development`。已比对编译对象中的源码校验值与工作区相关源码、头文件；构建依赖中同步修正了 NPC 对话面板一处局部参数与全局颜色同名导致的编译错误。正式模块另外以仅有 PlayerState、没有远端 PlayerController 的角色复核镜面筛选，并确认渲染目标可以在 GC 前释放、重新创建，销毁驱动时也会释放。[本批发布回执](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MultiplayerPerf20261204/published.json) · [正式模块的镜面名单与资源生命周期](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/roster-and-release.json) · [正式模块的男女离屏袍摆状态](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/remote-cloth-budget.json)

2026-12-04，`MultiplayerPerf20261204`。正式库的 40 个穿戴网格引用均存在，先前修改的 28 个网格及其制作源逐项匹配发布散列，生活区镜片包和 Cook 目录也与回执一致。[资产核对](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MultiplayerPerf20261204/asset-integrity.json)

两个独立 UE 进程通过本机 UDP 连接，监听房主、客机分别设置 60 ms 延迟和 3% 丢包。首次加入、分别卸下不同部位、整套互换、男女体型交换、全部卸下、重新穿戴并检查镜像、断线重连共 7 个阶段通过。检查包含双方看到的实际模型、骨架、头盔遮盖、影子标志，以及重连后测试工具再次操作前的库存。另在 D3D12 客机上拍到镜中的房主和客机。此矩阵使用隔离存档并关闭身体预热，首次观测时间包含启动和流送。[网络逐项回执](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Net/verified-udp.json) · [双人镜像实拍](F:/FPSGAMEData/trash/HeavyArmorSession20261204/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Net/two-player-mirror.jpg)

最终正式链接输入只替换显式测试 GameMode 后，按项目默认身体预热设置重新执行，7 个阶段全部通过。编辑器网格就绪处理前后，同一卸甲步骤从开始到客机观察齐全分别为 22.91 秒与 3.51 秒；复跑中未再次记录该阶段的 20.32 秒网络 tick 间隔。两轮共享 DDC 且机器负载变化，不能将整段差值归因于一处改动。最终首次进入、重连到观察齐全仍分别为 67.78 秒和 53.55 秒，包含未烘焙资源处理，未测打包版本入场时间。[默认预热复跑](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/FinalWire/default-preload-udp.json) · [就绪处理前后](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/FinalWire/compile-availability-comparison.json)

客机镜面通过复制的 PlayerState 查找远端角色，保留世界铠甲并排除第一人称副本。外观流送按所属玩家加载对应网格，换体型和头盔时沿用已显示的组合直至新组合就绪。房主上的远端人物绑定该客机的权威库存更新。静止玻璃复用投影参数，闲置 25 秒后释放颜色目标，销毁镜面驱动时同步清理捕获组件。远端袍摆在离屏后暂停物理解算并保留骨骼投影；本机镜面激活时保留近处队友袍摆模拟。近处沿用原 4 子步、8 次迭代。在未烘焙的编辑器开发运行中，背包或模块衣甲的 UObject 已加载时，蒙皮数据仍可能在编译。换装入口保留现有组合，等待实际网格就绪；若这段时间再次换装，旧请求失效。RTX 3080 Ti 的镜面 GPU 时间按实际捕获计，单件袍摆的 CPU 时间按同步求解计，二者不能直接相加为游戏帧耗时。[GPU 与 CPU 采样](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Perf/performance-findings.json)

苍穹世界前臂、内衬、材质接缝和袍摆的已发布修改归入[本机可编辑部件](D:/FPS3D/FPSGAME/SourceAssets/ArcaneTemplarSet20261202/Cuirass/Components/)。[胸铠作者入口](../../../Tools/ArcaneTemplarSet/at_cuirass.py)可重建男女世界及本人四件完整模型；相同输入再次制作会保留原压缩源及已批准的碰撞配方。[布料重做](../../../Tools/ArcaneTemplarSet/at_robe_cloth_optimize.py)读取当前胸铠，历史备份仅用于恢复。已在 F 盘隔离重做并比对全部模型字段和重复制作的 SHA-256。[从头重建](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MultiplayerPerf20261204/rebuild-proof.json) · [已有源和旧备份共存时重做](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MultiplayerPerf20261204/production-replay.json)

原酒馆二楼和校准台审查 DLL 的内联代码曾通过 CRT 分配旋转缓存，随后由 UE 释放。后续后台复拍使用[带 UE 模块分配器的审查工具](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/Closeout20261204/ReusableMirrorQA/README.md)。两处均完成图像保存、垃圾回收和正常退出。[退出码回执](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Cleanup/result.json)

单角色固定机位对照中，每套、每状态取 80 个样本。修订模块的镜面 GPU 捕获中位数为酒馆 1.21–1.97 ms、生活区更衣室 2.42–2.45 ms，相应 P95 为 2.10–3.71 ms、3.17–3.25 ms。两处停用或背对镜子的对照均为零次镜面捕获，闲置至 26.1 秒时确认专用颜色目标已释放。i7-13700K 上单件苍穹 1,352 粒子跑步袍摆的同步求解中位约 15–19 ms，游戏可在工作线程调度；多件可见袍摆的预算仍取决于实际同屏情况。将近景改为 2 子步的候选使下摆位置 P95 偏离约 8 cm，因此保留原精度，节省离屏队友的求解。[布料精度与成本](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Perf/ClothBudget/cloth-budget.json) · [离屏、近镜与返回视野读数](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Perf/remote-offscreen-policy-after.json)

专用服务器与独立客机也通过 UDP 完成两套整甲切换。服务器保有五件权威装备数据，客机装配五件世界模型；专服的重甲网格、模块衣物、袍摆和镜面捕获均为零，两个进程均正常退出。另以酒馆同机位做空镜、单人和双人交错采样，两套同镜时 GPU 中位 1.24 ms、P95 1.93 ms，每状态 80 次。双人样本使用固定姿势，测的是捕获画面的成本；这些读数不能推算移动中多人布料或整局帧率。[专服与客机回执](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/Dedicated/dedicated.json) · [双人捕获读数](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MultiplayerPerf20261204/PairCost/pair-cost.json)

## 酒馆与地牢生活区实时镜面

修复已进入 `FPSGAMEEditor Win64 Development` 正式模块。UE 5.8 D3D12 复拍覆盖骑士重板甲、苍穹秘典重铠的男女体型。酒馆二楼角色横移 40 cm 时，头盔画面位移由约 99 px 修正至 160 px，理论值 161.03 px。酒馆三楼镜片校准中，标记横移 36 cm 的理论画面位移是 137.84 px，修前 79.00 px，修后 137.06 px。地牢更衣淋浴间和娱乐室的横移读数分别为 88.29 / 88.88 px、88.25 / 88.91 px（实测 / 理论）。四面洗手池镜与卫生间银镜逐面激活，离开后均可恢复原槽；固定视点下姿势变化可见，苍穹男女世界袍摆在照镜时恢复 LOD0 与 Chaos 模拟。复拍使用正式酒馆场景与按正式目录搭建的地牢房型，未进行完整随机地牢路线或联机试玩。二楼和校准台的后台进程在图片和读数写完后退出清理时报错，三楼与地牢进程正常退出。[酒馆前后对照](F:/FPSGAMEData/trash/HeavyArmorSession20261204/ArtReviews/HeavyArmorCloseout20261203/MirrorRoomsFix20261204/tavern-before-after.jpg) · [地牢前后对照](F:/FPSGAMEData/trash/HeavyArmorSession20261204/ArtReviews/HeavyArmorCloseout20261203/MirrorRoomsFix20261204/facility-before-after.jpg) · [逐房型实拍读数](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/MirrorRoomsFix20261204/formal-verification.json) · [构建、资产与源版本](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MirrorRoomsFix20261204/published.json)

2026-12-04，`MirrorRoomsFix20261204`。修复计划依次处理酒馆观察点与动作刷新、地牢五面银镜接入、同机位铠甲与光学位移复核。酒馆沿用四个二楼客房和三楼主卧的原镜框。地牢将更衣淋浴间四面洗手池镜和娱乐室卫生间一面银镜作为独立组件，在随机布局显示后注册、退役时注销。两处均按玩家眼点在镜后的对称位置和实际玻璃四边成像。靠近并注视镜子时按约 12 Hz 更新，第一人称手臂与低头身体不参加捕获，世界身体负责头盔、胸铠和近处袍摆。

代码在 D 盘的[镜面组件](../../../Source/FPSGAME/WorldGeneration/TavernMirrorReflection.cpp)、[地牢生成器](../../../Source/FPSGAME/Dungeons/AuthoredDungeonGenerator.cpp)和[玩家身体](../../../Source/FPSGAME/Characters/FPSPlayerBodyComponent.cpp)。地牢在激活时将槽 1 切换到专用[实时镜面材质](F:/FPSGAMEData/Content/Dungeons/FacilityStaffLivingToneR6/Materials/M_StaffLiving_LiveMirror.uasset)，离开后恢复原银镜。游戏引用 `/Game/Dungeons/FacilityStaffLivingToneR6/Materials/M_StaffLiving_LiveMirror`，工程 `Content/` 联接到 `F:/FPSGAMEData/Content/`。对应的[作者脚本](../../../SourceAssets/FacilityHillsFinish20261201/StaffLivingAuditR8/author_staff_live_mirror.py)、[材质发布回执](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MirrorRoomsFix20261204/Material/published.json)及[改前源码](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/MirrorRoomsFix20261204/Before/)用于恢复。本批 NAS 版本待备份。

## 第三人称钢甲动作与投影修订

两套共 28 个正式网格已原位保存，包括 8 件男女世界版／本人版胸铠和 20 件男女腿甲裤靴配对。各包保有 3 级 LOD，苍穹 4 件胸铠的 `RobeSkirt` 已重新绑定 Chaos Cloth。制作源、正式包及改前包的 SHA-256 逐项登记。[正式发布清单](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/published-packages.json) · [宿主逐包读回](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/Stage/stage-receipt.json)

发布后从正式库读回 40 个穿戴网格，全部 3 级 LOD 的 706 个区段均已开启投影。用 UE 5.8 D3D12 在同一机位拍摄两套 × 男女 × 蹲行／挥砍共 8 组，隐藏投影在 LOD0 与 LOD2 的轮廓交并比为 98.88%–99.28%。苍穹男、女胸铠从蹲行切到挥砍时肩部移动 26.94、22.52 cm，肩部与身体骨骼误差均低于 0.001 cm。检查使用后台宿主，未进行联机或关卡内试玩。[投影实拍](F:/FPSGAMEData/trash/HeavyArmorSession20261204/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/Engine/published/armor-shadow-contact.jpg) · [轮廓逐组读数](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/Engine/published/shadow-metrics.json) · [隐藏世界胸铠姿态](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/Engine/copy-pose-hidden-policy.json) · [六类动作的正式模型采样](F:/FPSGAMEData/trash/HeavyArmorSession20261204/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/After/third-person-skinning-samples.png)

2026-12-04，骑士重板甲与苍穹秘典重铠，Jason 与 Kaitlin。胸铠与腿甲的原位蒙皮修订沿用原装备 ID、模型包名及骨架。第三人称上臂甲和大腿甲按同侧肢段绑定，护膝叠片、胸背板、骑士护颈及其饰件按实际甲片绑定。原长不足 1.1 cm 的上臂甲边在挥砍姿势曾被拉至 10.58–13.54 cm，修订后同一条边回到原长。男、女骑士硬护颈在 14 个采样姿势中的最大边长偏差分别为 0.35、0.32 cm。[上身采样](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonModels20261204/UpperPlateCorrection/) · [腿甲采样](F:/FPSGAMEData/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/leg-plates-after.json) · [护颈与邻接件采样](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/Gorget/published-sources.json)

世界胸铠在第一人称投影时继续复制身体姿态，并沿用身体的隐藏投影 LOD。封闭盔遮盖的头发和胡须同步退出投影。战锤第一人称的头盔与身体采用相同的世界投影设置。切换装备时，当帧按已显示的装备重新遮住原身体，异步装载下一套的期间沿用上一套遮盖。[胸铠姿态与布料](../../../Source/FPSGAME/Characters/FPSOutfitRobeCloth.cpp) · [换装与投影](../../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp) · [头盔与毛发](../../../Source/FPSGAME/Characters/FPSPlayerBodyAppearance.cpp) · [开发构建回执](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/runtime-build.json)

制作配方在 D 盘 [KnightPlateSet](../../../Tools/KnightPlateSet/) 和 [ArcaneTemplarSet](../../../Tools/ArcaneTemplarSet/)，可编辑输入沿用 [本机骑士源目录](D:/FPS3D/FPSGAME/SourceAssets/KnightPlateSet20261201/) 与 [苍穹源目录](../../../SourceAssets/ArcaneTemplarSet20261202/)。工程 `Content/` 联接到 [F 盘正式资产](F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/)。改前源码、资产和发布回执保存在 [ThirdPersonShadow20261204 制作批次](F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/)，动作和投影图已移入 [F 盘审查图归档](F:/FPSGAMEData/trash/HeavyArmorSession20261204/ArtReviews/HeavyArmorCloseout20261203/ThirdPersonShadow20261204/)。苍穹世界版前臂沿用发布模型的拓扑，恢复时使用该批源清单对应的现存 `Cuirass/Authored/*.json.gz`。原批次发现的前臂重做差异已在[联机、性能与制作源复核](#联机性能与制作源复核)中补齐。NAS 版本待备份。

## 1. 发布范围（仅源码、配置数据、HLSL/Python 制作工具与技能文档，零二进制资产）

- **骑士重板甲（`KnightPlateSet20261201`）与苍穹秘典重铠（`ArcaneTemplarSet20261202`）全套制作链、护手 v25.0 与数值标准**：
  - 10 件装备正式数值接入 `Content/ColdSteelData/items.json` 与 `source-combat-items.json`（强化仅成长物理防御/魔法防御 `quadratic`，附加属性定型固定不再随强化变动），全 26 骨架（男女世界体 + 1P 全武器/双持骨架）映射接入 `modular_outfits.json`，男女封闭头盔装配接入 `player_body.json`。
  - **v25.0 双套板甲护手甲片根治**：采用法向过滤 kNN + 中面 KDTree 表面锁定蒙皮、Rodrigues 平行输运背向校准、`thumb_01` 双片铰接（`18%` 叠压）及 `100% lowerarm_twist_01` 刚性腕环 + 内翻密封领，彻底消除 1P 空手 `M4 Idle[0]` `128.4°` 扭转悬空（`AT thumb_01_l p50 1.33 → 0.27 cm`，`KP thumb_01_l p50 1.352 → 0.248 cm`，`inverted_steel=0`）。
  - **苍穹秘典重铠下摆 Chaos Cloth 方案 A**：`Source/FPSGAME/Characters/FPSMageRobeAuthoring.cpp` 扩展 JSON 驱动 `spheres` 与 `cloth_profile`（含原生 Backstop 止回与方向校验），配套男女碰撞体配方 `SourceAssets/ArcaneTemplarSet20261202/at_robe_collision_{jason,kaitlin}.json`。
  - 沉淀 23 份完整无头制作/LOD/标准目录图标渲染脚本（`Tools/KnightPlateSet/` 11 份、`Tools/ArcaneTemplarSet/` 12 份）及两套设计简报（`SourceAssets/KnightHeavyArmorDesign20261201/design-brief.md`、`SourceAssets/ArcanePlateRobeDesign20261202/design-brief.md`）。
- **重甲封闭式头盔第一视角遮罩 + 高倍镜实时挖空柔焦过渡（`HelmetVisor20261203`）**：
  - 统一程序化着色器与发布脚本（`Tools/HelmetVisor/helmet_visor_sdf.hlsl`、`save_helmet_visor_assets.py`、`publish_helmet_visor.py`），同步覆盖锁子甲闭面盔（`ue_steel_armet`）、骑士重板甲头盔（`ue_knight_plate_helmet`）与苍穹秘典重盔（`ue_arcane_templar_helmet`）男女 `first_person_overlay` 与 `hide_head_mesh`（含 NPC `UnknownHumanoidPresentation.cpp` 同步隐藏头部与毛发）。
  - `FPSHelmetVisorWidget.h/.cpp` 接入 `ComputeLiveScopeRelief` 实时投影目镜椭圆与 S 曲线边缘光学柔焦过渡（默认 `fps.Helmet.ScopeFade=0` 保留头盔外框 + `fps.Helmet.ScopeCutout=1` 镜片无挡清晰）、普通 ADS 柔和淡化、家具休息去位移与 `GetWorld()` 空指针守卫；`FPSPlayerBodyComponent.h` / `FPSPlayerHeadEquipment.cpp` / `FPSPlayerBodyAppearance.cpp` 补齐 `hide_head_mesh` 隐藏与捏脸/工作台/隐 HUD 自动退出守卫。
- **重甲移动金属拟音系统（`HeavyArmorFoley20261201`）**：
  - `FPSFootstepAudioComponent.h/.cpp` 接入 `StreamableManager` 异步加载、五槽加权重甲权重曲线（走/跑/蹲/跳/闪避/落地与涉水阻尼）、专用服零音频守卫、本地 1P 2D 独立并发（避免附近重甲队友抢占本地拟音）与远端 3P `> 2350 cm` 平方距离提前剔除；`Config/DefaultGame.ini` 注册 `+DirectoriesToAlwaysCook=(Path="/Game/Audio/HeavyArmorFoley20261201")`。
  - 保留 CC0 选材、合成脚本与溯源/导入清单（`SourceAssets/HeavyArmorFoley20261201/{scout_armor_cc0.py,compose_armor_foley.py,provenance.json,import_spec.json,master_spec.json,master_manifest.json}`）。
- **套装效果、全链路负面状态减时与联机安全修复**：
  - 骑士重板甲 5 件套（暴击抵抗 `+25%`、负面状态持续时间 `-25%`）与苍穹秘典重铠 5 件套（暴击抵抗 `+15%`、全动作体力消耗 `-15%`）接入 `ColdSteelStatusModel.h/.cpp`、`ColdSteelFormulaBonuses.cpp`、`CombatItemFormula.cpp`（含 `setName` 同步）与 `ColdSteelItemTooltipSummary.cpp`。
  - `UCombatStatusFormula::DebuffDurationMultiplier` 贯通 `CombatStatusFormula.h/.cpp`、`AncientBreakingSealComponent.cpp`、`HandBrainFearComponent.h/.cpp`、`PoisonMaggotProjectile.h/.cpp`、`ColdSteelEnchantmentCombat.h/.cpp`、`MeleeGuardComponent.cpp` 及 HUD 时长显示 `StatusEffectsComponent.cpp`。
  - `ColdSteelProfileLoading.cpp` 与 `ColdSteelProfileRuntime.cpp`（新增 `RefreshHeavyArmorPresentation` 覆盖本地存档、联机客机影子与共享箱子）同步目录 PNG 图标、清空旧 `ue_equipment_icon_mesh` 并刷新套装文案；`ColdSteelWeaponIcons.cpp` 提升暗钢影棚光照。
- **技能文档沉淀（SKILL）**：
  - 新增 `skills/ue5-fps-arms-animation/references/plate-gauntlet-articulation-and-skinning.md`（板甲护手甲片衔接、表面锁定蒙皮与腕口防漏标准）与 `skills/ue5-clothing-workflow/references/heavy-armor-cloth-visor-and-icons.md`（重甲下摆 Chaos Cloth、封闭头盔遮罩 + 高倍镜实时挖空、标准目录图标双端迁移与联机边界），并在 `skills/ue5-fps-arms-animation/SKILL.md`、`skills/_shared/ue5-fps-arms-animation/references/glove-clothing-surface-production.md`、`skills/ue5-clothing-workflow/SKILL.md`、`skills/_shared/ue5-clothing-workflow/SKILL.md` 建立直达索引。
  - 在 `.gitignore` 为本批 `SourceAssets/{KnightPlateSet20261201,ArcaneTemplarSet20261202,HeavyArmorFoley20261201,KnightHeavyArmorDesign20261201,ArcanePlateRobeDesign20261202}` 添加精确文本配方白名单与二进制隔离规则。

## 2. 清理归档与内容依赖（不入公开 Git）

- **已归档退役/冗余文件**：**1,268 个文件（`1,528.51 MB`）** 已同盘迁移至 `trash/`，逐文件 SHA-256 读回校验零误差（`sha256_mismatches=0`）；完整逐文件恢复清单保存在隔离目录外 `F:/FPSGAMEData/ArtProduction/HeavyArmorCloseout20261203/cleanup-manifest.json`，仓库摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `F:/FPSGAMEData/trash/HeavyArmorCloseout20261203/`：`ArtReviews/{ArcaneTemplarSet20261202,KnightPlateSet20261201,HelmetVisor20261203}` 全部渲染审查图与对比图（1,126 文件，`1,451.24 MB`）。
  - `D:/FPS3D/FPSGAME/trash/HeavyArmorCloseout20261203/`：`SourceAssets/*/Review`、一次性审查/预演脚本 12 份、退役 V1/V2 概念图 6 份、一次性日志 68 份与 `v22_chaos_sim_jason.json`（142 文件，`77.27 MB`）。
- **本地二进制资产依赖（不入公开仓库）**：
  - 骑士重板甲正式 `.uasset`（含 v25.0 全 26 骨架护手、3 LOD 网格与 PBR 材质贴图）：`F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/KnightPlateSet20261201/`。
  - 苍穹秘典重铠正式 `.uasset`（含 v25.0 全 26 骨架护手、Chaos Cloth 方案 A 法袍、3 LOD 网格与 PBR 材质贴图）：`F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/`。
  - 封闭头盔程序化遮罩主材质与 3 款材质实例 `.uasset`（4 份）：`F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/HelmetVisor20261203/`（`/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/`）。
  - 重甲金属拟音 17 条 48kHz `USoundWave` + `ATT_ArmorFoley_3D` + `CON_ArmorFoley` `.uasset`：`F:/FPSGAMEData/Content/Audio/HeavyArmorFoley20261201/`。
  - 10 枚标准目录图标 PNG：`Content/ColdSteelData/Icons/{KnightPlateSet20261201,ArcaneTemplarSet20261202}/*.png`，以及 `SourceAssets/` 下可编辑 `.blend` / `.json.gz` / PBR 原图 / 音频母带与 `Before/` 回滚快照。
- **与并行未推送会话的隔离**：
  - 本次发布基于 `origin/main` 独立临时工作树精确重放本会话文件与代码块，未夹带本地工作区中其他并行未推送会话的代码或数据改动（如 `AKMRedRidge`、`PistolShield`、`StableHorseGear`、`TavernDrinksMultiUse`、`VillageWarehouseUpgrades`、`TransitLoadingSubsystem`、`NunWorldIntro` 等均保留在本地工作区，互不干扰）。

## 3. 构建与测试状态

- **本地工作区编译验证**：`FPSGAMEEditor Win64 Development` 编链零错（`UnrealEditor-FPSGAME.dll`，`2026-12-03 20:48:56`，`64,702,976 B`，`BUILD_EXIT=0`，`STALE_COUNT=0`，日志 `Saved/BuildEditor/heavy-armor-mp-safety-fix-20261203.log`）。
- **无头资产与实拍验证**：UE 5.8 D3D12 双套护手 v25.0（`0 error(s)`）、头盔遮罩与高倍镜过渡实拍、10 枚标准图标导出验证均已通过。
- **运行验收**：`runtime_tested=false`（遵循后台开发规则未启动交互式 UE 编辑器/PIE；待用户在单机与双人联机 PIE 实机复验 1P 空手护手衔接、高倍镜遮罩过渡、联机客机/共享箱图标同步及重甲拟音表现）。
