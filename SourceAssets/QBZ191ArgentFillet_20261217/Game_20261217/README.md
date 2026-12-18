# QBZ-191 · 散热鳞甲枪机系统

当前被动、计时和背包图见 [五层过载与背包图更新](../Overload_20261218/README.md)。以下保留首次接入记录，单次击杀表现已由过载循环取代。

制作批次 Game_20261217，2026-12-18 接入。使用 [R3.1 分叉圆角总装](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Blend/QBZ191_Argent_R3_1.blend) 和 [4K 原图](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/PBR/)。保留原补偿器，不使用中途的包覆方案。

## 使用

在工匠改造台选择 QBZ-191 → 枪身主体 → 散热鳞甲枪机系统。传说设计图 `mod_plan_ue_qbz191_body_qbz191_argent_system` 沿用工匠学习、购买和切换规则。调试改造沿用原权限。未写入玩家存档或直接授予解锁。

| 槽位 | 游戏 ID | 内容 |
|---|---|---|
| body | qbz191_argent_system | 传说枪身，含原版骨架、前罩、鳞甲、内灯及随瞄具状态折叠的独立机瞄 |
| muzzle | qbz191_argent_brake | 特殊补偿器，按枪身选择原生或原厂坐标版本 |
| reargrip | qbz191_argent_grip | 特殊后握把 |
| stock | qbz191_argent_stock | 特殊镂空后托，使用总装的框架、尾垫、上梁和连接件 |

枪身预览仅补齐未安装配件的三个配套槽位，保留已有改造。首次随枪身购买的套内件不重复收取费用。原厂及螺旋过热枪身也可选择独立件。沿用既有弹匣，包含透明和加长透明弹匣。工匠、背包、掉落及角色展示使用相同的枪身切换入口，服装按新导入手臂槽位 8、9 映射。

## 击杀表现

[开火和命中](../../../Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp) 记录本枪实例及开火时改造，使用服务端致死回执触发。[鳞甲组件](../../../Source/FPSGAME/Weapons/QBZ191VentComponent.cpp) 播放短时表现，专用服务器只发送事件。离开当前武器或组件结束时停止，待机不运行组件 Tick。

- 从机匣到枪口共 7 片，材质 M_Argent_Scales 由 UV1 的横坐标区分鳞甲与内灯。每片脉冲 0.92 秒，依次延迟 0.115 秒，整轮约 1.61 秒。材质驱动鳞片抬升和复位，内灯由暗红增强后回落。
- 复用 `/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam`。两侧喷口随波峰移动，瞄准时降低蒸汽密度，整轮尾雾在 2.35 秒内结束。短时间多次击杀合并为一轮待播，不无限堆积。
- 未调整枪械基础属性，不附加增伤、削韧或控制。未修改螺旋过热的热量及伤害规则。

## 资产与恢复

[制作脚本](../../../Tools/QBZ191ArgentFillet_20261217/Game_20261217/) · [FBX 和分区](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/Exports/) · [导入清单](integration.json) · [设计图和配件记录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/catalog.json) · [正式资产](../../../Content/Weapons/QBZ191/Argent20261217/) · [枪匠目录](../../../Content/ColdSteelData/gunsmith.json)

- `export.py` 使用原厂手臂和可替换分区，保留 WPN_root、拉机柄、扳机、空仓挂机和枪机绑定。生成 1 个骨骼网格、6 个独立静态网格，各 4 级 LOD。运行时使用三套 4K BaseColor、NormalDX、ORM、Finish、Emissive，原始分通道保留在 R3.1。前端纹理按本版成组使用。
- `icons.py`、`frame.py` 生成改造台灰阶图及彩色背包回退图，`import_art.py`、`import_icons.py` 通过 UE 无界面制作命令保存包，再用 `register.py` 写入三个目录。正式包使用 `/Game/Weapons/QBZ191/Argent20261217` 和 `/Game/ColdSteelData`。工作目录为工程下的 `Work/QBZ191ArgentFillet_20261217/Game_20261217/`。
- [修改前目录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/CatalogBefore/) 及 [源码修改前副本](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/BeforeSource/) 仅用于本功能的差异恢复。保留其他任务的并行变更。接入前未存在本套游戏包，退回时按清单和选项 ID 逐项处理。未新增 Y 盘版本。
- 仅后台开发和编译，未进行实机、联机、全配件组合及渲染验收。

## 构建

2026-12-18，FPSGAMEEditor Win64 Development。[首轮编译](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/build.log) 因构建开始后才加入的 PistolFamilyR3.h 未被识别而中断。保留并行任务，等待同工程共享构建完成。[正式模块记录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/editor_modules.json) 中 FPSGAME DLL 于 00:24:43 更新，ColdSteelNet DLL 于 00:24:33 更新。随后[增量构建](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Game_20261217/rebuild.log) 返回 Succeeded，Target is up to date。没有生成独立游戏 EXE，也未进行游戏或联机测试。
