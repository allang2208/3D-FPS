# 725 双管散弹枪 · 短枪管与双联快速装填

恢复版本为 `AutumnPheasant_20261227/Short_R1`。原厂数据沿用 [Game_R1](../Game_R1/README.md) 和 [Game_R2](../Game_R2/README.md)。本次只更改 725 的改造内容。

## 改造件

| 槽位 | 原厂 | 特殊改造 | 设计图 ID |
| --- | --- | --- | --- |
| 枪管 | 原厂长枪管 | 短枪管 | `mod_plan_ue_725_barrel_725_short_barrel` |
| 装填装置 | 逐发装填 | 双联快速装填 | `mod_plan_ue_725_reload_device_725_fast_load` |

- 两张设计图只适用于 `ue_725`，按项目特殊改造规则独立学习，允许同时安装。装填装置继续使用 `725_fast_load`、原动作和入膛时钟。
- 短枪管的五项常驻效果为腰射散布 -50%、开镜耗时 -35%、后坐力 +25%、枪械稳定性 -15%、换弹耗时 -9.1%。最后一项按换弹速度 +10% 折算，换弹和空仓换弹两个时长都乘以 `1 / 1.10`。双联快速装填的时长倍率独立相乘。弹丸散布、弹丸数量、伤害与有效射程保持原表。
- 游戏中的长短管共用原骨架、动作、皮肤形态键、服装绑定与材质。短版使用 `/Game/Weapons/OverUnder725/SK_725_Manny_Short`。枪口相对原厂模型后移约 16.27 个 UE 长度单位。上、下挂座沿用原位置，继续绑定 `tag_barrel_attach`。短版网格上的双管口、准星和瞄准辅助插槽随折开骨骼运动。
- 展示入口为 `Weapons/OverUnder725Fittings.cpp`。改造位于 `Content/ColdSteelData/gunsmith.json`，蓝图位于 `items.json`，手臂映射位于 `modular_outfits.json`，图标位于 `AttachmentIcons20260913/FramedFirearms`。

## 复作与恢复

1. 由 `parts.py` 获取 R6 与原厂游戏模型的几何分组。Blender 5.1 后台依次执行 `model.py`、`icons.py`，保留原版文件。只对蓝钢双管的直段和前端做局部改动，口沿、凹腔及黄铜准星整体平移。
2. 工程根运行共享入口 `Tools/Build/Build-Editor.ps1`，目标为 FPSGAMEEditor。通过本目录 `import.ps1` 在无界面环境下导入骨骼网格和 3 张图标。导入使用 `Development/OverUnderBarrelAuthoring.cpp` 写入仅此网格拥有的插槽。
3. Python 执行 `catalog.py`，随后运行 `Tools/UI/validate_modification_copy_standard.py`。归档使用 `publish.ps1`，已有版本禁止覆盖。
4. 中间文件位于 `Work/AutumnPheasant_20261227/Short_R1`。制作源与回退快照位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Short_R1`。回退时从 `Before` 提取相应条目，只处理本次新增的槽位、725 配方、两张设计图和短管手臂映射。不要用旧表覆盖共享目录。保留已有玩家存档。
