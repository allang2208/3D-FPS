# QBZ-191 · 散热鳞甲枪机系统 · 鳞甲过载

2026-12-18，接续 [R3.1 游戏接入](../Game_20261217/README.md)。保留现有枪身、独立配件、已学设计图与改造 ID `qbz191_argent_system`。

## 属性与状态

| 层数 | 本枪合计射速增幅 | 物理攻击力增幅 | 鳞甲每轮时长 |
| ---: | ---: | ---: | ---: |
| 0 | +15% | 0% | 停止 |
| 1 | +20% | +5% | 1.61 秒 |
| 2 | +25% | +10% | 1.36 秒 |
| 3 | +30% | +15% | 1.18 秒 |
| 4 | +35% | +20% | 1.05 秒 |
| 5 | +40% | +25% | 0.94 秒 |

表中增幅只计这套枪身。常驻后坐力-25%、稳定性+15%、射速+15%、暴击伤害+25%。装备鳞甲枪身时射击击杀增加 1 层过载，最多 5 层。每次击杀都把共用倒计时重置到 30 秒，包括满层击杀。到期只减 1 层并重新计时。满层停止击杀时依次在 30、60、90、120、150 秒降到 4、3、2、1、0 层。状态栏显示当前层数及本次退层剩余时间。

- [组件](../../../Source/FPSGAME/Weapons/QBZ191VentComponent.cpp) 按武器实例保留本次角色存续期内的层数。收起后计时继续，切到其他枪不继承。复制服务端授予的层数、时间和动画相位，各端按同步时钟计算衰减。没有客户端自行授层或逐帧网络广播。
- [开火](../../../Source/FPSGAME/FPSGAMECharacterFiring.cpp) 与 [服务端发射](../../../Source/FPSGAME/Multiplayer/ColdSteelGenericLaunch.cpp) 使用同一射速倍率。常驻间隔乘 1/1.15，过载再乘 1.15/(1.15+0.05×层数)。每发保留开火时的层数，击杀所得加成从后续开火起生效。机枪塔按自身挂载实例处理。
- 191 使用智力与精神计算武器伤害。角色面板更新物理攻击力，命中时依开火记录只调整本枪的物理通道，不放大魔法通道。暴击伤害走既有枪械属性和命中流程。
- 七片鳞甲从机匣向枪口依次抬起和复位，内灯共用相位。层数变化保持相位连续。过载期间循环，两侧共用两只喷气组件，沿张开位置向下、向后喷射，每股白汽约 2.35 秒衰减。瞄准时降低遮挡。复用原有白汽资产，未改动 HK416。

## 背包图标

[图标装配](../../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp) · [异步资源](../../../Source/FPSGAME/UI/ColdSteelIconResources.cpp) · [背包定向刷新](../../../Source/FPSGAME/UI/ColdSteelInventoryWidget.cpp)

背包复用完整装配配方、透明弹匣余弹、异步准备和就绪刷新。收到已改造物品时按实例提高新配方优先级，单纯扣弹不会反复抢占配件更新队列。使用 UE 的 ColdSteelWeaponIconCatalog 生成与库存格比例一致的 800 × 320 目录图，代替先前缺弹匣的鳞甲图和另一张画幅不同的螺旋过热图。保留原厂目录图及改造台灰阶卡。

[原厂](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/Overload_20261218/ue_qbz191.png) · [螺旋过热](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/Overload_20261218/ue_qbz191_qbz191_obsidian_system.png) · [鳞甲](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/Overload_20261218/ue_qbz191_qbz191_argent_system.png) · [鳞甲混装](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/Overload_20261218/ue_qbz191_argent_mixed.png)

混装图包含全息镜、战术消音器、垂直前握把、加长透明弹匣、黑曜后托和黑曜后握把。图标图像来自 UE 离线装配拍摄，未进入玩家背包界面或进行战斗及联机测试。

## 落盘与恢复

[本轮制作工具](../../../Tools/QBZ191ArgentFillet_20261217/Overload_20261218/) · [过载目录数据](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/overload.json) · [图标发布记录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/icons.json) · [变更前副本](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/Before/) · [制作批次](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/)

`register.py` 更新 gunsmith.json、items.json、status_effects.json 的目标记录。`stage_icons.py` 与 `import_icons.py` 用独立宿主整理两款目录图。恢复只合并这些目标条目和本轮源文件差异，保留并行开发修改。工作文件在工程 Work/QBZ191ArgentFillet_20261217/Overload_20261218/，未新增 Y 盘备份。

## 交付记录

[正式构建](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/build.log) · [模块时间](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/modules.json) · [图标导入](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/import_icons.log) · [混装二](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191ArgentFillet_20261217/Overload_20261218/ue_qbz191_argent_refit.png) · [混装二生成日志](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/Overload_20261218/Refit.log)

共享构建已生成 FPSGAME 和 ColdSteelNet 模块，随后 FPSGAMEEditor Win64 Development 增量构建返回 Succeeded、Target is up to date。两套目录回退图已分别发布 PNG 与 uasset。另用更新后的编辑器模块通过项目命令行生成鳞甲枪身、原版消音器、二倍镜、标准透明弹匣、稳固防滑后握、轻量后托与棱镜止滑器的混装图，使用同一背包装配流程。未运行交互式游戏或进行战斗、多人验收。
