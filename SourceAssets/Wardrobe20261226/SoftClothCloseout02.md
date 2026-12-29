# 写实衣物与 R01 收尾复查 · 2026-12-29

[制作目录](../../Docs/Production/README.md) · [交付范围与恢复](SoftClothRelease.md) · [分区重拓扑](PanelRetopo.md) · [同机位归档](SoftClothRelease.md) · [本批回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/SoftClothCloseout02/receipts.json)

## 交付与修复

本次复查针对三款软袖、五款本人及世界衣物、两种身体、相关预载与装备同步，包含本轮替换的四个女性 R01 包。武器袖型与主体分开选择。苍穹秘典与密陵守卫只对布摆应用本人跳跃控制，未增加硬甲模拟或队友增强袖口。旧动画、材质、原网格均保留。

- R01 接入后，旧的 [read_tags.py](../../Tools/GarmentLab/Wardrobe20261226/SoftClothCloseout/read_tags.py) 会把退出选择的 Cover46 当成未登记文件。已按切换回执分开现用及回退路径，支持独立批次，统计实际绑定的原材质及其贴图，识别 AT_ 等命名。原有 159 个网格逐包与上轮散列一致，新增 4 个 R01 也与[发布清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/PanelRetopo01/saved.json)一致。
- [report.py](../../Tools/GarmentLab/Wardrobe20261226/SoftClothCloseout/report.py) 按批次对表并对冲突返回失败。[wire_report.py](../../Tools/GarmentLab/Wardrobe20261226/SoftClothCloseout/wire_report.py) 将观测与采集时的装备表散列关联，补查软袖缺失、卸装残留、弱网参数与重生次数。旧采集可传入历史装备表。补充了[已绑定衣物异常拆点标准](../../skills/_shared/ue5-clothing-workflow/references/first-person-soft-cloth.md)。本次没有更改运行时代码、物理参数或正式包。

## 当前版本实际联机

Windows 本机回环 UDP，独立测试档，监听主机、访客、晚加入观察者和同档重连客户端。每端配置 PktLag 60、PktLoss 3，使用异步预载。三场共用同一装备表散列和同一 Editor DLL。实际测试使用无头进程，不含公网、独立专服、联机画面和多人战斗帧率。

| 组合及结果 | 通过阶段 | 本人 / 远端记录 | 观察端加入后参与 | 重生 / 同档重连 |
|---|---:|---:|---:|---:|
| [蓝袍、密陵守卫](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Wire1/clothing.json) | 15 / 15 | 15 / 54 | 12 | 2 / 1 |
| [星曜、观星](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Wire2/clothing.json) | 15 / 15 | 15 / 54 | 12 | 2 / 1 |
| [苍穹秘典、蓝袍](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Wire3/clothing.json) | 15 / 15 | 15 / 54 | 12 | 2 / 1 |

- 覆盖男女切换、主客机穿不同衣物、异步换装、快速卸装再穿、重生、晚加入与重连。服务器影子库存、复制槽位、实际组件资产路径、挂接父级及本人可见标记一致。45 次本人观测中有 27 次为三款软袖，均存在增强袖型。162 次远端观测无本人袖型或低头身体泄漏。隐藏预载组件可能计入袖型数量。四份新包均实际命中，[逐包次数](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/panel-connections.json)为蓝袍本人 6、世界 36，守卫本人 3、世界 11，次数不代表同屏人数。
- [服务器装备来源](../../Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp)按玩家读取影子档案，只有本人可以用本地库存。[角色复制](../../Source/FPSGAME/Characters/FPSPlayerBodyComponent.cpp)沿用装备槽与定义，初始应用和 OnRep 均有入口。未新增粒子、材质或逐帧布料同步。[服装组件](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp)在专服 BeginPlay 关闭纯外观 Tick，权威库存保留。专服结论来自源码。
- [12 份进程日志检查](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/network-logs.csv)未命中错误、断言及所查衣物缺包或绑定警告。同机运行多个开发进程时 UE 报过骨骼资产编译内存估算超出可用预算。日志还有无关的 ParagonKhaimera 地图注册表提示。两者均未定位为本批服装加载错误。

## 网格与性能结论

[163 份逐网格数据](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/all-meshes.csv)包含当前 89 份网格和 74 份旧版或恢复网格。其中 159 份在本次 [UE 回读](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/mesh.log) 中检查了 477 档和 [2,224 个分段](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/sections.csv)。另外 4 个 R01 前身按[存盘标签](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/rollback_registry.csv)与上轮相同散列的 UE 记录核对。所有网格均为三级骨骼 LOD，Nanite 开关关闭且无有效 Nanite 几何。本批没有新增静态网格。按[项目规则](../../skills/_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md)，保留当前 WPO、蒙皮、Chaos 绑定及精确的 LOD0。装备跟随组件禁用普通碰撞，布料另有姿态驱动的碰撞资产。回读 0 错误，10 个警告来自 D3D12 控制台变量及 Python 名称重复。未发现缺级、面数不递减、退化面或启用分段的材质用途冲突。

| 检查对象 | LOD0 总三角面 | 当前处理 |
|---|---:|---|
| 三款增强袖口 | 10,832 或 21,664 | 12 份单臂、57 份双臂，符合第一人称标准 |
| 蓝袍 | 本人 101,832，世界 169,532–176,300 | 禁绘代理各 3,712 面。女版非布料绑定且可绘的分段内，按完整渲染属性统计相同顶点为 0。内衬较密，若将来要减面应先查内外层实际可见面积和镜头穿插 |
| 苍穹秘典 | 本人 120,586–121,043，世界 166,262–166,837 | 禁绘代理各 1,024 面。世界铂钢 49,956 面、古金 20,388 面，可作为后续分区简化候选。保留镂空与高光轮廓，不对整件自动减面 |
| 密陵守卫 | 本人 37,812，世界 59,463 | 女版仍有 96,984 / 138,264 顶点。剔除禁绘及布料绑定分段后，分段内完整属性相同的潜在冗余仅 74 / 1,101，尚未排除不连通区域。继续合并可能损失金属硬边 |
| 星曜与观星 | 本人 20,738–22,165，世界 49,122–51,460 | 保留已有分区、活动裙边与独立垂带 |

[材质依赖](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/material_dependencies.csv)覆盖 68 份原材质和覆盖材质、[109 张贴图](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/texture_tags.csv)。均允许流送，未关闭 mip。10 张 4096² 贴图属于旧版密陵守卫锁甲、板甲和羊毛。其余最长边不超过 2048。88 张的格式标签 unknown，不能据此估算实际显存。当前清单的 227 个网格和材质包有[打包目录配置](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/SoftClothCloseout02/Inventory/cook_paths.json)覆盖，未执行 Cook。旧包仍保留，不能把四份新网格的体积差当作安装包缩小量。

沿用已核对散列的 [R01 离屏对照](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/PanelRetopo01/jump/times-ms.csv)和[解算复测](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/PanelRetopo01/Variance01/jump/control-cost.csv)。四份网格 LOD0 顶点合计减少 48.73%，场景 GPU 平均变化 −0.099 至 +0.039 ms。低头同步测量的女性蓝袍本人整裙约 8.10 ms，独立无绘制复测约 10.22 ms。场景不同，不相加。120 Hz 仅用于局部控制，保留原布料迭代、碰撞与材质。[世界裙摆](../../Source/FPSGAME/Characters/FPSOutfitRobeCloth.cpp)在可见时按 18 米恢复、22 米暂停，含镜面例外和淡出。近距离模拟可能维持 LOD0，多人同屏仍需关注整裙与显存。没有证据支持继续全局减面、降解算频率或降低贴图规格。既有领口遮挡、膝部布面堆叠和前臂暗斑见 [R01 对照说明](PanelRetopo.md)。

## 构建、归档与恢复

- 当前检查复用了项目已批准的 Editor，相关发布批次 `0639341220410745610-d220a47efe4c47a985d17b922d311753` 实际链接并发布，退出码 0。采集 DLL 时间为 2026-12-29 14:22:52，[28 份相关原生文件](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/SoftClothCloseout02/binary-scope.json)均未晚于该 DLL。本轮仅更新审计脚本及工作流。
- [新旧包切换回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/PanelRetopo01/Selection/selection.json)及[回退方式](PanelRetopo.md)保留。临时采集和原先隔离的重复读数已统一移入[本批归档](SoftClothRelease.md)，保留正式包及原版回退依赖。
