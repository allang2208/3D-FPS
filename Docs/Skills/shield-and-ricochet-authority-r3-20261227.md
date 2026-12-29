# 复仇飞盾与连锁攻击联机排查 R3

2026-12-27 · `AvengerShieldRicochetR3` · 接续 [R2 多重弹射](shield-throw-ricochet-r2-20261227.md)。本次按现有技能、附魔、改造说明修正实现。F 盘 [技能树](../../Content/ColdSteelData/skill-tree.json)、[武技数值](../../Content/ColdSteelData/skills.json)、[改造](../../Content/ColdSteelData/gunsmith.json)、[附魔](../../Content/ColdSteelData/enhancement.json) 与 UE 包没有改动。

## 复仇飞盾

从 [施放快照与奖励模型](../../Source/FPSGAME/Skills/ColdSteelShieldThrowModel.cpp) 和 [飞盾](../../Source/FPSGAME/Weapons/Shield/AvengerShieldProjectile.cpp) 对照了 8 个节点。除通用标记外，76 个数值参数键都能在 C++ 找到读取位置。此项检查不代表每档数值已经实测。

| 专精 | 判定与结算 |
|---|---|
| 连环弹射 | 叠加搜索半径和削韧，满级额外加 1 次命中。借硬表面不扣次数。 |
| 递进震裂 | 首次壁弹带 1 层。新目标从第二击开始加层，按每个敌人的复击次数单独计数，每两次复击增加 1 层，封顶 4 层。回程不享受递进。 |
| 裁决震环 | 首段借墙才强化，末跳只引爆一次。波及多个敌人时使用同一份盾牌攻击参数，逐敌计算防御、暴击与击杀，防止击杀后背包数据更新使指针失效。震环命中计入接盾奖励，不触发新一轮弹射。 |
| 归盾铁护 | 飞行减伤在接盾或取消时结束。按本次命中过的不同敌人数计算护盾并限制上限。 |
| 单手协战 | 右手伤害加成在防御结算后的来源乘区排除盾技。取消立即清除本次协战。正常接盾时按规则延长，远端补弹同步扣除弹药袋并更新弹匣，不触发滑铲换弹提示。 |
| 疾旋远投 | 保留原速度、射程、耗体倍率。低帧下每步最多 50 ms，每帧最多补算 250 ms，避免丢失正常低帧服的飞行时间。 |
| 回旋涌流 | 普通命中与复击的权重分别为 1 与 0.5，合格直接击杀翻倍，总触发上限 5。移速要求不同敌人数达标。 |
| 多重弹射 | 新目标优先。击杀 B 后重新检查已命中的 A，A 独存时必须有合法硬表面才能继续复击。保留复击三档、回程独立去重、累计 2 击减剩余冷却和下次盾技免体。 |

### 归属、取消和网络

- [本地与预览](../../Source/FPSGAME/Weapons/Shield/OffhandShieldThrow.cpp)、[选敌与出手](../../Source/FPSGAME/Weapons/Shield/ShieldThrowTargeting.cpp) 和 [服务器入口](../../Source/FPSGAME/Multiplayer/ColdSteelShieldThrowAuthority.cpp) 使用一致的出手净空检查，覆盖静态墙和可移动掩体。远端接盾点取角色视点与瞄准方向。
- 对远端玩家检查投掷者、当前角色、投射物和施放时的影子档案。命中、接盾、取消事件带原角色与投掷编号，旧角色回执不能更新新角色。异常销毁、超时与主动取消没有接盾奖励。有效命中的修炼只结算一次。击杀经验、灵魂和地牢队伍分享仍由原死亡事务发放，飞盾不补发第二份。
- [伤害入口](../../Source/FPSGAME/Skills/ColdSteelSkillModel.cpp) 用盾技标记交给 [减伤结算](../../Source/FPSGAME/Combat/CombatFormulaRuntime.cpp) 和 [状态倍率](../../Source/FPSGAME/Combat/CombatStatusFormula.cpp) 处理单手协战。`ClientShieldThrowEvent` 参数调整，`MulticastShatterSegments` 为新增表现消息。联网双方需要同一版本。

## 其他弹射入口

| 入口 | 排查结果 |
|---|---|
| [碎裂子弹](../../Source/FPSGAME/Weapons/FPSBallisticsShatter.cpp) 与 [飞行子弹](../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp) | 补动态和物理身体查询，按身体可见采样点瞄准。继承初击防御前的四通道伤害和暴击结果，子弹只给指定目标结算，挡路场景不领取伤害或命中效果。服务器每名射手每帧至多广播 32 条已结束的轨迹，使用不可靠消息，表现丢失不影响权威命中数量。 |
| [ASH-12 蔷薇线](../../Source/FPSGAME/Weapons/ASH12RoseLinePassive.cpp) | 检查弱点起跳、最多两跳、原弹和跳弹共用返弹额度、原枪实例校验及与碎裂子弹的隔离。沿用首击 50% 返 1 发和首次击杀额外 3 发的规则，受弹匣容量限制。 |
| [感电的](../../Source/FPSGAME/Weapons/FPSMeleeLightningComponent.cpp) 与 [雷神锤线圈](../../Source/FPSGAME/Production/ThunderHammerCoil.cpp) | 动态门、冰墙等不再随范围内单位一并忽略，使用多采样遮挡和同轮去重。放电继承击杀回执，线圈保留独立闪电次数。 |
| [闪电与孤雷回弹](../../Source/FPSGAME/Skills/FPSLightningComponent.cpp)、[A762 电磁导轨](../../Source/FPSGAME/Weapons/A762EMRail.cpp) | 从上次实际命中位置继续传导，前一目标立即销毁也保留起点。中途只剩一敌时可消耗余跳。天雷保留一次合并伤害结算，逐段附加感电并汇总削韧，延迟段沿用本轮过载与回流上限。 |
| [闪电箭](../../Source/FPSGAME/Skills/ElementalArrowBurst.cpp) 与 [雷暴领域](../../Source/FPSGAME/Skills/FPSElectricMagicComponent.cpp) | 保留直接击杀前的弹射起点，补齐碰撞类型。领域在上一跳及过载结算后重新找敌，避免预排路线跳过已死中间目标，造成超距或穿墙。 |
| [星蚀·月晶纹](../../Source/FPSGAME/Combat/AstralCrystalMarkComponent.cpp) | 满层折射保留引爆前的位置，范围查询去重，按可见性选取至多 4 名敌人，目标死亡后不再写入失效组件。 |
| [天罚神雷](../../Source/FPSGAME/Skills/FPSThunderJudgmentZone.cpp)、[村庄雷塔](../../Source/FPSGAME/WorldGeneration/VillageLightningSpire.cpp)、[M1911 裂栓协议](../../Source/FPSGAME/Weapons/M1911SplitBolt.cpp) | 核对神雷每波去重和权威范围结算、雷塔选敌与逐跳遮挡、裂栓追踪弹作为独立直击进入公共命中链。未改这些专属机制。 |

[闪电伤害](../../Source/FPSGAME/Skills/ColdSteelLightningModel.cpp) 在扣血前留存修炼资格。[电弧](../../Source/FPSGAME/Skills/FPSLightningArc.cpp) 保留客户端复制字段，专用服省去样条、粒子、灯光更新。

## 版本与边界

正式源码位于 D 盘工程 `Source/FPSGAME/`。本轮[改前副本（归档）](../Publication/ViperShieldTracer_20261229/README.md)按源码相对路径存放。共享文件含其他并行改动，恢复时仅摘取本批差异，避免整文件覆盖。未创建 NAS 版本，未改存档结构。未启动游戏、PIE、专用服或真实多人对战。

2026-12-28 [共享构建日志摘录](../../Saved/ShieldThrow/RicochetR3-20261227/EditorBuild-20261228-000952.txt)记录了本轮 17 个实现文件的编译。第一轮因其他模块占用与手枪代码编译错误失败。并行工作修正后，`FPSGAMEEditor Win64 Development` 于 00:09:52 完成链接，00:10:30 增量构建返回成功。00:22 核对 [UnrealEditor-FPSGAME.dll](../../Binaries/Win64/UnrealEditor-FPSGAME.dll) 时间为 00:13:38，25 个本批源码及头文件均未晚于该产物。已撤销本任务仍在排队的重复构建。
