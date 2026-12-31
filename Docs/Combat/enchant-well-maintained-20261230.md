# 前缀「保养精良的」Ⅰ～Ⅵ

版本 `WellMaintained_20261230`。在工作台选择附魔时，消耗对应卷轴 1 张和魔法粉尘。六档与其他前缀共用一个位置，换档会替换原前缀，后缀保留。

| 名称 | 稀有度 | 强化公式系数 | 附魔消耗（魔法粉尘/次） | 出售所得（灵魂/张） | 附魔 ID | 卷轴 ID |
|---|---|---:|---:|---:|---|---|
| 保养精良的（Ⅰ） | 普通 | ×1.02 | 100 | 500 | `wellMaintained` | `enchant_scroll_well_maintained` |
| 保养精良的（Ⅱ） | 精良 | ×1.04 | 200 | 1,000 | `wellMaintained2` | `enchant_scroll_well_maintained_2` |
| 保养精良的（Ⅲ） | 稀有 | ×1.06 | 400 | 2,000 | `wellMaintained3` | `enchant_scroll_well_maintained_3` |
| 保养精良的（Ⅳ） | 史诗 | ×1.08 | 800 | 4,000 | `wellMaintained4` | `enchant_scroll_well_maintained_4` |
| 保养精良的（Ⅴ） | 神话 | ×1.10 | 1,600 | 8,000 | `wellMaintained5` | `enchant_scroll_well_maintained_5` |
| 保养精良的（Ⅵ） | 传说 | ×1.12 | 3,200 | 16,000 | `wellMaintained6` | `enchant_scroll_well_maintained_6` |

## 适用与结算

- `weaponOrEquipment` 允许武器（含盾牌）、魔法书和有防御的装备。保留采集工具禁附魔规则。无对应属性的背包、腰带不接受本卷轴。只有固定防御的衣物按 L=0 附魔，不能花材料提升强化等级。
- [倍率读取](../../Source/FPSGAME/Combat/EquipmentMaintenance.h) 使用实例的 `_enchantEffects.enhancedFormulaMultiplier`。按本件已有的对应公式结果乘一次，强化等级 +0 同样生效。角色总属性、套装、技能倍率、格挡耗体与弹反窗口不另乘此系数。
- [武器攻击力](../../Source/FPSGAME/UI/ColdSteelEnhancementSystem.cpp) 计入强化基础值及属性成长，保留原改造、工艺与取整次序，随后接入精通等既有修正。[魔法攻击力](../../Source/FPSGAME/Combat/ColdSteelFormulaBonuses.cpp) 由法杖和魔法书按各自倍率计算，再合计。挥杖另用攻击力公式。
- [护甲与盾牌](../../Source/FPSGAME/Weapons/ShieldStats.cpp) 的物理防御和魔法防御分别在曲线和工艺取整后相乘。保留小数至后续原有结算步骤，盾牌改造及持盾加成按原路径处理。小数或低基础值可能因取整而暂时看不到整数差值。
- [附魔台比较](../../Source/FPSGAME/UI/ColdSteelEnhancementComparison.cpp)、[强化公式](../../Source/FPSGAME/UI/ColdSteelItemTooltipFormula.cpp) 和 [装备详情](../../Source/FPSGAME/UI/ColdSteelItemTooltipData.cpp) 共用实例系数。联机沿用工作台服务器重报价、扣料与保存流程。

## 目录与获取

从 D 盘工程 [ColdSteelData](../../Content/ColdSteelData/) 进入 F 盘 `F:/FPSGAMEData/Content/ColdSteelData/`。沿用 [附魔](../../Content/ColdSteelData/enhancement.json)、[物品](../../Content/ColdSteelData/items.json)、[掉落](../../Content/ColdSteelData/dungeon_loot.json) 和 [提示](../../Content/ColdSteelData/tooltip-reference.json) 四处目录。共用 `/Game/Items/MagicScroll/Woven/SM_WovenScroll` 及原编绳图标，占格 1×2，堆叠上限 99。

地牢深度 4～7 掉落普通Ⅰ，权重 2。深度 8 起Ⅰ～Ⅵ权重分别为 2、3、2、1、1、1。每次 1 张。[矿工卷轴池](../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp) 包含六档。[天文台](../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h) 仅按等级提供Ⅰ～Ⅴ，女巫小屋旧池保留。沿用[六档价格与消耗](../Database/README.md#附魔卷轴出售所得与附魔消耗)。

## 构建与数据库

[正式数据库](../Database/README.md) 与桌面副本均已重生成，03 总表第 22～27 行为本系列。全表 29 张卷轴、61 条条款、70 项参数。指定文案校验五项为 0。未另做工作簿复核或实机、联机测试。

V4.2 发布后[最终回执](F:/FPSGAMEData/ArtProduction/Enchantments/WellMaintained_20261230/0639342169784204727-0574a9821e8f4b18b1792ae59057ef87.json)复用了成功批次。

## 恢复

[阶段文件处理记录](../Publication/OutpostRelease_20261231/README.md)。新增的倍率头文件和本文在改前版本中不存在。恢复时按本系列 ID 与代码修改范围合并，保留共享文件后续编辑。
