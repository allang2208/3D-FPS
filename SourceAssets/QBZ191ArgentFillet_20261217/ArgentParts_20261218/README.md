# QBZ-191 · 鳞甲独立改造件

2026-12-18。沿用 [散热鳞甲枪机系统](../Game_20261217/README.md) 的 R3.1 模型、独立静态网格、金属框图标、部件 ID 与配件接口。此次只新增三张可单独获得的特殊改造件设计图，调整改造台单件外观和基本说明。

| 工匠槽位 | 改造件 | 特殊设计图 ID |
| --- | --- | --- |
| 枪口 | 鳞甲补偿器 | `mod_plan_ue_qbz191_muzzle_qbz191_argent_brake` |
| 后握把 | 鳞甲后握把 | `mod_plan_ue_qbz191_reargrip_qbz191_argent_grip` |
| 枪托 | 鳞甲后托 | `mod_plan_ue_qbz191_stock_qbz191_argent_stock` |

独立图覆盖对应的 191 槽位，使用后记入设计图册，工匠按现有特殊改造规则报价。可以在 QBZ-191 原厂、碳纤维螺旋过热和散热鳞甲三种枪身上选装。学会鳞甲枪身图的角色仍可选装三件，无需再学习单件图。单件不会解锁枪身或附带其过载，不改变弹匣、枪械被动或数值。未修改存档，未向角色发放物品。

- [枪匠目录](../../../Content/ColdSteelData/gunsmith.json) 和 [物品目录](../../../Content/ColdSteelData/items.json) 共用既有 [改造学习与奖励](../../../Source/FPSGAME/Items/ModificationPlans.cpp) 和 [工匠选项](../../../Source/FPSGAME/Weapons/ArtisanRefitAccess.h)。常规特殊图纸奖励按目录选取，原有整套权限保留。
- [制作脚本](../../../Tools/QBZ191ArgentFillet_20261217/ArgentParts_20261218/register_parts.py) · [发布记录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/ArgentParts_20261218/registered.json) · [修改前目录](F:/FPSGAMEData/ArtProduction/QBZ191ArgentFillet_20261217/ArgentParts_20261218/Before/)。按单件 ID 恢复相应的说明字段和设计图记录，避免覆盖其他目录改动。
- 本次不改 C++ 或 UE 模型包，无需编译。枪匠子系统在游戏实例初始化时读入目录。已运行的实例需重新进入游戏。未启动游戏或进行实机验收，未新增 Y 盘备份。
