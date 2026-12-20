# 城防近距离交互卡片 · 2026-12-17

## 入口与布局

在准星现有的冷钢交互卡内扩展城门行，沿用物理像素宿主、16/14/12 字号、金色选中轨和 E 键帽。按 [12-19 卡片布局](interaction-card-width-plan-20261219.md) 统一 320px 外宽，窄窗按视口缩窄。最多三个选项，长文字在选项内折行，拆除确认预留高度。外侧铁闸仍保留停留开启和骑乘交互，扳手继续直接操作。

| 目标 | 默认选项 | 其余选项 |
| --- | --- | --- |
| 投石机、弩炮、引雷塔 | 操纵设备 | 修复设备、拆除设备 |
| 机枪塔、热油锅 | 管理枪械、双手取油 | 修复设备、拆除设备 |
| 城门 | 原开关门交互 | 修复，玩家建造的门可拆 |
| 探照灯、城墙、塔楼、石阶、损毁设施 | 修复 | 玩家建造的设施可拆。保留灯的供电提示 |

## 状态与执行

滚轮双向循环，E 执行。满耐久、附近有敌人、占用和缺电按功能分别提示。拆除选中后需再按一次 E 确认，三秒超时、滚动或移开准星即取消。只有玩家建造且仍有对应建筑记录的设施可拆，服务端复核瞄准、身份、操作状态与承载关系。维修沿用灵魂报价和敌情限制。机枪塔主动拆除优先返还拆除者背包，再进入其仓库，两者均无空间才落地。直接损毁及失去承重仍走原掉落路径。接入源码和后台编译，不启动游戏。

## 开发与恢复入口

- [交互卡内容与执行](../../Source/FPSGAME/UI/ColdSteelDefenseCard.cpp) 和 [HUD 行复用、选中与确认](../../Source/FPSGAME/UI/ColdSteelHUDInteractHint.cpp) 直接使用现有卡片宿主。单行不拦截滚轮。切换设施或设施损毁时重置选择。未新增 UI 资产。
- [世界焦点](../../Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp) 和 [控制器](../../Source/FPSGAME/FPSGAMEPlayerController.cpp) 区分默认 E 操作与手动选择的维修。[城防设施](../../Source/FPSGAME/WorldGeneration/VillageDefenseSection.cpp) 沿用现行维修费用，部分受损也按该设施一次维修报价结算。守军的缺口判定保持独立。
- [近距拆除](../../Source/FPSGAME/Building/VillageDefenseDismantle.cpp) 通过 [建筑请求](../../Source/FPSGAME/Building/VoxelBuildNetwork.cpp) 传递放置实例 ID、锚格、配方与目标。联机由建筑和背包共同结算，单机走同一拆除入口。继续使用 [原构件移除流程](../../Source/FPSGAME/Building/VoxelBuildWorldPrefab.cpp) 恢复门洞并处理承重。
- [机枪塔返还](../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp) 优先查主背包和夹层，仓库按已解锁页和可旋转占格尝试。库存提交失败会中止拆除。两处都装不下时沿用 [地面掉落](../../Source/FPSGAME/WorldGeneration/VillageTurretDrops.cpp)。保留原物品实例、配件、改造数据与弹量。
- 2026-12-17 城防近距交互初版保留原有存档结构。更新后联机各端需使用同一版程序，木门新增开关方向同步。
- [FPSGAMEEditor Win64 Development 后台构建](../../Saved/BuildEditor/build-20261217-154003.log)成功。未执行单机或联机实测。

## 2026-12-17 第二版 · 客机拆塔与热油锅

| 热油锅取油冷却等级 | 0 | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 每次取油后等待秒数 | 20 | 18 | 16 | 14 | 12 | 10 |
| 升至该级的灵魂费用 | — | 100 | 180 | 450 | 1090 | 2300 |
| 工程材料（包） | — | 0 | 0 | 0 | 0 | 1 |

2026-12-19 起按[机械工坊新版升级费用](defense-workshop-prices-20261219.md)结算。

同一口锅的冷却由所有玩家共享，不同锅独立计时。取油成功后由服务器写入截止时间，客户端只显示剩余秒数。被拒绝的请求不消耗冷却。放下或泼出不会退还冷却。升级按下次取油时的等级生效。等级保存在村防档案新增的 `OilDrawRank` 中，旧档默认 0 级，之前两组等级位保持不变。倒计时属于当前世界，支持中途加入和建筑回滚，不跨主机重启。

- [服务器取油](../../Source/FPSGAME/WorldGeneration/VillageOilCarry.cpp) · [锅与共享截止时间](../../Source/FPSGAME/WorldGeneration/VillageHotOil.cpp) · [升级公式](../../Source/FPSGAME/WorldGeneration/VillageSiegeUpgrades.h) · [工坊显示](../../Source/FPSGAME/UI/SSiegeWorkshopMarket.cpp) · [购买回执](../../Source/FPSGAME/NPC/ChapelDialogueComponent.cpp)
- [建筑移除](../../Source/FPSGAME/Building/VoxelBuildWorldPrefab.cpp) 对齐了近距拆除、建造拆除、撤销的实际操作者。近距确认期间更换挂载物品会让原确认失效。塔上无实物但存档仍有枪时中止主动拆除。拆除下层承重不视作主动拆塔。
- [联机提交](../../Source/FPSGAME/Multiplayer/ColdSteelHarvestAuthority.cpp) 按实例 ID 核对挂载枪的去处。拆除前已存在同一实例、共享容器或地面记录冲突、结算后缺失或重复均拒绝提交。正常路径只向拆除者的档案提交返还。建筑回滚使用移除时的弹量，挂载档案在建筑保存后清理。回滚失败或交易结果不明时暂停相关转移，避免再发一把枪。
- 排查依据为源码、已有日志和 [第二版编译链接记录](../../Saved/BuildEditor/build-20261217-161139.log)。没有双机实测、断线重连或存档故障注入结果。
