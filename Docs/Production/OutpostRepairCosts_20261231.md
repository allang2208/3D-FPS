# 九处野外营地首次修复

版本 OutpostRepairCosts_20261231 · [价格和前置](../Database/README.md#野外营地修复和升级条件) · [报价源](../../Source/FPSGAME/WorldGeneration/VillageOutpostRepairs.h) · [数据库生成](../../Tools/DesignDatabase/build_game_database_xlsx.py)

## 玩家操作

- 在修女「村庄建设」里选中营地。节点有费用摘要，顶部资源栏切换为灵魂、层压木条和石材。右侧前置条件与落成效果之间列出库存、需求和缺口。费用为零的灵魂行隐藏。未满足条件时可预览材料，缺料或正在交付时禁用按钮。已投产营地不再要求交费。
- 生产栏负责伐木场、采石场、铁矿场。清剿后向修女汇报，打开对应节点交付建材。主线伐木场在投产后推进至探寻矿洞，白崖深窟在采石场投产后开放。
- 生活栏保留硫磺矿场、狩猎小屋、钓鱼小屋和蒸汽工坊的独立清剿与建设条件。原有建筑切换和全员避让检查仍在扣费之前。
- 奥术栏保留女巫小屋救人、汇报、魔法商店和伐木场条件。天文台三楼解救仍完成剧情，研究助理、每日结算、夜间增益和升级在正式修复后开放。
- 四个基础营地仅扣建材，五个高级营地另扣灵魂。原料转换仍在工作台办理，不在建设时自动折算。营地升级、村庄建筑、怪物和掉落价格不变。

## 联机与存档

[本轮付款恢复、重连和运输收尾记录](OutpostCombatCloseout_20261231.md) · 房主读取最新有效的 A/B 档。客机付款前核对角色与专属档位，首笔交易先建立未付款的持久档案。正常车队和抢运分开记账，缺少个人回执时保留待发记录。


[修女对话](../../Source/FPSGAME/NPC/ChapelDialogueComponent.cpp) · [科技树](../../Source/FPSGAME/UI/ColdSteelVillageTree.cpp) · [支付与恢复](../../Source/FPSGAME/WorldGeneration/VillageOutpostRepairs.cpp) · [村庄计划](../../Source/FPSGAME/WorldGeneration/TemperateVillagePlans.cpp) · [全地图时钟](../../Source/FPSGAME/WorldClockSyncSubsystem.cpp)

- 服务器按当前会话、角色、世界和营地状态决定是否受理，仅由发起人支付。材料依次从背包、夹层、个人主仓扣除，灵魂与材料在同一份个人档案中结算。客机收到主机库存镜像，营地状态全村共享。
- 提交前把待生效的修复结果和付款凭证写入原世界记录。个人档案付款成功后再启用营地。遇到不确定的写入结果暂停世界写入，重新载入时按付款档案中的回执恢复，避免重复收款。
- 三个生产营地保留原已修复枚举值 4，新增已汇报待交付值 5。天文台任务存档 v3 单独保存修复状态，旧版已经获救或任务完成的天文台继承运营。旧档已投产营地与各项升级不追缴。
- [首次修复报价](../../Source/FPSGAME/WorldGeneration/VillageOutpostRepairs.h) · [清单与回执](F:/FPSGAMEData/ArtProduction/OutpostUpgrades/OutpostRepairCosts_20261231/)。
