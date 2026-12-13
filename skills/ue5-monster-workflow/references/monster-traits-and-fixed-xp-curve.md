# 怪物词条标签（克制/免疫/韧性/掉落）与固定经验艾尔登法环 150% 曲线规范

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。

> 适用范围：全游新旧怪物接入词条标签、异常状态免疫/克制判定、韧性倍率、词条专属掉落，以及升级经验公式与怪物固定经验/灵魂配比（2026-12-13 全游定案）。

## 1. 四类怪物词条标签唯一真源（`Source/FPSGAME/Monsters/MonsterTraits.{h,cpp}`）

所有新增或改版怪物必须在 `MonsterTraits` 登记准确词条组合，由统一查询接口驱动全系统消费，严禁在技能/状态文件里散落硬编码类名白名单：

| 词条标签 | 战斗与系统硬规则 | 消费源码入口 |
| --- | --- | --- |
| **僵尸类** | **圣光类技能唯一有效目标**；不带此标签的目标一律判为无目标不造成伤害 | `Skills/HolyLightTargets.cpp`、`Skills/FPSHolyLightComponent.cpp` |
| **魔晶类** | 免疫**流血、中毒**；死亡后有 **25% 概率额外掉落 1 枚魔晶锭** | `Combat/CombatStatusFormula.cpp`、`Combat/CombatBleedingPresentation.cpp`、`Monsters/MonsterCoreStats.cpp` |
| **构造类** | 免疫**流血、中毒、眩晕** | `Combat/CombatStatusFormula.cpp`、`Combat/CombatBleedingPresentation.cpp`、`Monsters/MonsterParryReaction.cpp` |
| **大体积类** | 韧性上限统一 **`× 2`** | `Monsters/MonsterToughnessProfiles.cpp` |

## 2. 升级经验公式与怪物固定收益铁律

- **玩家升级所需经验（`Source/FPSGAME/Combat/PlayerExperienceFormula.h`）**：严格采用 **艾尔登法环（Elden Ring）每级升级所需经验 × 150%** 曲线，由唯一公式头文件提供全 UI 与升级结算读取，严禁各面板手写近似多项式。
- **怪物固定经验与灵魂配比**：
  - 击杀怪物获得的经验为该怪物的**固定模板值，绝不随玩家当前等级动态缩放或衰减**；
  - 怪物死亡掉落灵魂数统一锚定为 **怪物经验值的 `1/2`**；
  - 数值调参以区域同阶级基准怪为模板（如白崖深窟普通档以十字镐矿工丧尸为基线，精英/首领按档位系数统一收拢伤害与属性，防止同档怪物面板撕裂）。
- **多阶段首领血量语义**：
  - 切阶段不自动满血的二阶段首领（如侵蚀骑士安娜 `ABlueCrystalKnight`）：转二阶段以当前剩余生命值续战；
  - 独立二阶段形态（如魔晶构造体 `AMagicCrystalConstructBoss`）：二阶段生命值按设计倍率（`× 1.5`）显式配置并与 `MaxHealth` 复制同步。
- **地牢刷怪统一音效与黑烟缩放（`Dungeons/DungeonSpawnAudio.{h,cpp}`）**：凡地牢主题房开门触发或过渡房伏击事件刷怪，统一经 `DungeonSpawnAudio` 播发地牢刷怪音效（主客全端同步，专用服跳过）并按怪物模型包围盒缩放召唤黑烟；铁栅门开关复用城镇铁栅门同款开关音效。
