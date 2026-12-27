# 装备制作图纸

## 工匠教学赠册 · 20261216-FolioLesson

- [铁匠](../../Source/FPSGAME/Tasks/BlacksmithApprenticeship.cpp)和[木匠](../../Source/FPSGAME/Tasks/CarpenterApprenticeship.cpp)共用[教学发放](../../Source/FPSGAME/Tasks/ApprenticeMaterials.cpp)。新手教程进行中不赠册。完成状态从当前村庄读取，未启用教程的旧世界沿用角色完成标记或修女世界介绍记录。领取时用领取者的档案检查持有与回执，先放 2×2 图册，再放教学用料。与教学阶段、图纸和库存版本一起提交。仅补领图册不会重发材料或重置教程进度。
- [唯一性与迁移](../../Source/FPSGAME/Items/EquipmentFolio.cpp)按角色生效。共用回执 `village.lesson.equipment-folio.v1` 保存在 `CampfireWorldReceipts`，单项任务重置不清除。收录仍使用 `DesignFolioEntries`，不依赖图册在随身背包。已有多本时优先保留随身原件，其次个人仓库。旧版其他私人储物位的图册可取回。地面及共享容器视图不算本人持有。
- [对话](../../Source/FPSGAME/NPC/ChapelDialogueSmithTraining.cpp)与[教学页面](../../Source/FPSGAME/UI/ColdSteelNpcDialogueQuests.cpp)提示首次领取和单独补领。联机沿用 `ArtisanLesson` 请求、主机距离与会话校验、客机档案和原库存回执。主机拒绝通过后续档案上传新增、删除或替换图册实例，同版本纠正也会同步持有状态。
- 本批只动源码和文档，复用 `equipment_blueprint_book`、`/Game/Items/EquipmentBlueprint/` 与既有 2×2 图标。回退以 20261216-Backpacks 为前一功能版本，保留角色档案、收录与已得原件。未更改存档结构，未执行实机或联机测试。

## 背包 · 20261216-Backpacks

保留七张独立的 `craft_plan_tailor_ue_*` 卷轴、配方标识、原有图集格号和已学记录。右键学习后只开放对应裁缝配方和[卷五单款图页](design-folio-plan-20261212.md)。沿用原投放和重复图纸出售规则。

| 图号 | 款式 | 同级皮革 | 同种金属锭 | 树脂胶包 | 主包新增 | 夹层 |
|---|---|---:|---:|---:|---:|---:|
| 01 | 简易斜挎包 | 2 | — | — | 18 | 3×4 |
| 02 | 登山包 | 2 | — | — | 18 | 5×6 |
| 03 | 行军背包 | 2 | — | — | 18 | 6×6 |
| 04 | 重装远征背包 | 4 | — | 1 | 36 | 8×6 |
| 05 | 开拓者战术背包 | 4 | — | 1 | 54 | 10×6 |
| 06 | 远界智能远征背包 | 4 | — | 1 | 72 | 12×6 |
| 07 | 特勤重载远征背包 | 3 | 2 | 2 | 90 | 14×6 |

每款另用一匹自选面料，由 `InputsFor` 计入一次。新工单取消木材、层压木条，服务器按所选皮革、锭和面料生成账单。兼容已扣料的旧工单时按原材料和数量核对，不允许新工单缺少选材。背包保留裁剪达标条件、评级和材料记录，制作倍率固定为 1，原有容量不变。防具继续按自身规则结算。

[转换入口](../../Tools/Items/EquipmentBlueprint/Pages/Backpacks/catalog.py) 传入制作根目录 `F:/FPSGAMEData/ArtProduction`，从原图标透明度生成剪影，只改[裁缝表](../../Content/ColdSteelData/tailoring-recipes.json)中这七款。工程 Content 联接至 `F:/FPSGAMEData/Content`。恢复时从[原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Backpacks/Before-20261216-225645-074217/tailoring-recipes.json)按配方 ID 合并对应七行，同步恢复裁缝与图册代码版本。保留其余配方和角色图纸记录。[发布清单](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Backpacks/catalog-20261216-225645-074217.json) · [Editor 构建](../../Saved/BuildEditor/folio-backpacks-20261216-225858.log)。未进行单机或联机测试，NAS 待备份。

## 工作防具 · 20261216-Work

户外工作套装使用一张 `craft_plan_tailor_set_workwear` 设计图。右键消耗一张即可学会下列五个裁缝配方，同时收录一张总览和五张分件图稿。仍按部位分别制作。已学任意旧部位的角色归并为已学整套。未使用的旧套内部位卷轴转成套装图纸，保留实例和数量。重复卷轴可出售。没有新增投放点或改动战斗、行动及生存消耗加成。

| 部位 | 物品 | 配方 | 自选面料 | 自选皮革 |
| --- | --- | --- | ---: | ---: |
| 头部 | 野行奔尼帽 | `tailor_ue_field_hat` | 1 | 1 |
| 上身 | 工装夹克 | `tailor_ue_work_jacket` | 1 | 2 |
| 下身 | 工装裤 | `tailor_ue_cargo_pants` | 1 | 1 |
| 手套 | 厚皮革手套 | `tailor_ue_original_gloves` | 1 | 3 |
| 鞋靴 | 系带皮靴 | `tailor_ue_boots` | 1 | 3 |
| 合计 | | | 5 | 10 |

取消木材。皮靴原两份初级皮革和一份中级皮革合并为三份同级皮革。各件可独立选材，材料份数不叠加保底。面料等级占 70%，六档依次贡献 0、1.4、2.8、4.2、5.6、7 个百分点。皮革等级占 30%，四档依次贡献 0、1、2、3 个百分点。材质保底最高 10%，裁剪另加最多 15%。服装工艺只影响防御及其强化成长。

炭灰运动帽、牛仔裤、烟灰七分裤和运动鞋暂缓制作。四件保留原装备和旧档记录，备用版型在 `tailoring-recipes.json` 的 `deferred_recipes`，均已移除木材，保留一份可选皮革与一匹可选面料。旧卷轴的 `craft_deferred` 标记阻止学习、收录、F6 发放图纸与临时解锁，仍可留存或出售。

[规则源](../../Tools/Items/EquipmentBlueprint/Pages/Work/work-designs.json) · [正式规则](../../Content/ColdSteelData/work-designs.json) · [写表入口](../../Tools/Items/EquipmentBlueprint/Pages/Magic/catalog.py) 依次传入 ArtProduction 根目录和 `Work`。[原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Work/Before-20261216-211245-968853/) · [映射与用量](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Work/catalog-20261216-211245-968853.json)。恢复仅合并本批对应字段。已归并角色如需精确还原旧部位的学习状态，请使用迁移前存档。

## 射手防具 · 20261216-Marksman

野行射手和荒原盗贼各用一张套装设计图，右键消耗一张后收录相应总览和五个部位。分别在裁缝工作台制作。野行奔尼帽属于户外工作套装，野行射手的头部为翎羽帽。旧角色已经学习任意部位则归并为已学整套，背包中的未使用图纸只转换为套装卷轴。保留战斗套装效果与原装备数值。

| 部位 | 野行射手皮革 | 荒原盗贼皮革 | 荒原盗贼金属锭 |
| --- | ---: | ---: | ---: |
| 头部 | 2 | 1 | 1 |
| 上身 | 2 | 4 | 2 |
| 下身 | 3 | 2 | 0 |
| 手套 | 3 | 2 | 1 |
| 鞋靴 | 3 | 3 | 2 |
| 合计 | 13 | 12 | 6 |

每件另选一匹面料。全部取消木材、固定布料和固定皮革等级。野行长裤和靴子的两种皮革各合并为三份同级皮革。野行五件均不消耗锭，荒原盗贼猎行裤也不耗锭。每个部位的同类材料须选同种，数量只影响消耗。皮革按档位贡献 0、2、4、6 个百分点。有金属的部位，金属锭与面料分开按 0、0.4、0.8、1.2、1.6、2 个百分点相加。无金属的部位面料按 0、0.8、1.6、2.4、3.2、4 个百分点计入。材质上限 10%，裁剪另加最多 15%。

炭灰短袖 T恤、黑色皮革手套、皮革箭袋腰带的备用纸样保存在 `tailoring-recipes.json` 的 `deferred_recipes`，不进入正式配方数组。旧卷轴保留物品定义及售卖功能，`craft_deferred` 标记阻止学习、收录及 F6 发放或解锁。存量装备与旧学习记录保留。这三件未分配套装。

[规则源](../../Tools/Items/EquipmentBlueprint/Pages/Marksman/marksman-designs.json) · [正式规则](../../Content/ColdSteelData/marksman-designs.json) · [写表入口](../../Tools/Items/EquipmentBlueprint/Pages/Magic/catalog.py) 依次传入 ArtProduction 根目录和 `Marksman`。[原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Marksman/Before-20261216-205345-657251/) · [图纸迁移和用量](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Marksman/catalog-20261216-205345-657251.json)。恢复仅合并本组字段，保留其他物品的后续更改。精确还原迁移前的单件学习状态须使用原角色存档。

## 重甲防具 · 20261216-Heavy

重甲篇使用四张套装设计图与一张独立腰带图纸。每套学习一次，开放五个单件的裁制，收录总览和对应五张分件页。破阵近战腰带单独学习。沿用战术和魔法篇的旧档规则，学过任一旧部位视为学过整套，未使用的卷轴只转换为所属套装图纸。F6 临时解锁不写入学习记录，重复卷轴仍可出售。2026-12-26 新增[密陵守卫重铠](../../SourceAssets/PriestessGuardSet20261222/PlayerR1.md)，目录编号 123 单独读取胸铠图标，保留原有图集和投放规则。

| 设计图 | 学习记录 | 金属锭 | 皮革 | 面料 | 其他 |
| --- | --- | ---: | ---: | ---: | --- |
| 灰钢锁子甲套装 | `craft_plan_tailor_set_steel_chainmail` | 12 | 6 | 5 | 无 |
| 骑士重甲套装 | `craft_plan_tailor_set_knight_plate` | 18 | 10 | 5 | 树脂胶包 ×5 |
| 苍穹秘典重铠套装 | `craft_plan_tailor_set_arcane_templar` | 18 | 10 | 5 | 银叶花精华 ×5 |
| 密陵守卫重铠套装 | `craft_plan_tailor_set_priestess_guard` | 20 | 11 | 5 | 胸铠另加魔晶矿 ×1 |
| 破阵近战腰带 | `craft_plan_tailor_ue_melee_combat_belt` | 2 | 2 | 1 | 无 |

表中每套为五件合计，每件独立选择一种金属锭、一档皮革和一匹面料。苍穹秘典将钢锭和铂金锭相加，胸铠 6 块，其他部位各 3 块。重甲材质保底按档位加算，金属锭为 0、1、2、3、4、5 个百分点，皮革为 0、1、2、3 个百分点，面料为 0、0.4、0.8、1.2、1.6、2 个百分点。消耗量不参与倍率。材质上限 10%，裁剪上限 15%，总计最高 25%。

[重甲规则](../../Content/ColdSteelData/heavy-designs.json) · [三类防具的学习与迁移](../../Source/FPSGAME/Items/TacticalPlans.cpp) · [写表入口](../../Tools/Items/EquipmentBlueprint/Pages/Magic/catalog.py) 依次传入 ArtProduction 根目录和 `Heavy`。多条金属输入累加为数量，其他固定输入原样保留。[原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Heavy/Before-20261216-204011-732533/) · [旧卷轴映射和材料](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Heavy/catalog-20261216-204011-732533.json)。仅按重甲条目恢复并保留此后的其他编辑，已迁移角色若要精确还原单件学习状态须使用迁移前存档。

### 秘陵祭卫掉落 ArmorDrop1

2026-12-27 起，击杀[秘陵祭卫](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp)固定在尸体旁掉落一卷 `craft_plan_tailor_set_priestess_guard`。拾取后右键使用，解锁头盔、胸铠、腿甲、护手和靴子的裁制。联机全队共享地上的一卷，只有使用者学习。重复卷轴仍可出售。叶穴原有的遗骸按生还者单独发放。

[死亡通知](../../Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp)调用[掉落入口](../../Source/FPSGAME/Monsters/MonsterTraits.h)与[实现](../../Source/FPSGAME/Monsters/MonsterTraits.cpp)。仅权威端结算，同一只祭卫只投放一次。读取祭卫所在的逻辑地图，在下一帧写入单机档案或联机共享库存。清场销毁、友军及召唤物不触发。长戟仍是[死亡动画](../Monsters/priestess-guard-death-r1-20261227.md)的一部分。

[改动前](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/ArmorPlan_20261227/Before/index.json) · [本版](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/ArmorPlan_20261227/Installed/index.json)。按这两份快照的差异恢复上述三个源码文件的掉落入口和对应文档段落，保留并行修改。重新构建 FPSGAMEEditor，无需回退图纸条目、装备资产或玩家存档。

## 魔法防具 · 20261216-Magic

裁缝工作台仍有 16 条魔法防具单件配方。三套各用一张设计图，一次收录总览和五个部位。星律导能腰带独立学习。每件消耗一匹自选面料和原数量的同级皮革，有金属锭的八件另选原数量的同种锭。魔法粉尘、银叶花精华和蓝髓菌结晶仍按原单件扣除。

| 设计图 | 学习记录 | 面料 | 皮革 | 金属锭 | 魔法粉尘 | 银叶花精华 | 蓝髓菌结晶 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 蓝色法师套装 | `craft_plan_tailor_set_blue_mage` | 5 | 6 | 0 | 18 | 0 | 0 |
| 观星秘学者套装 | `craft_plan_tailor_set_observatory_scholar` | 5 | 11 | 7 | 43 | 4 | 0 |
| 星曜大法师套装 | `craft_plan_tailor_set_archmage` | 5 | 8 | 4 | 43 | 4 | 0 |
| 星律导能腰带 | `craft_plan_tailor_ue_arcane_conduit_belt` | 1 | 2 | 0 | 4 | 0 | 1 |

面料与金属锭各取原六档 0% 至 10% 的档位值。四档皮革按 0 至 3 的档位序号，每档增加 1 个百分点。用锭时面料取 50%、金属锭取 20%，无锭时面料取 70%。两类都加皮革的 0 至 3 个百分点，合计最多 10%。材料数量不倍增保底。裁剪另加最多 15%，不改防御、腰带强化或套装效果的原计算方式。

沿用战术图纸的学习、出售、临时解锁与旧档归并。旧记录学过任何一件即认整套，未使用的旧单件卷轴只换图纸。未直接改写玩家存档，也未新增掉落点。合并后若需精确还原原先学习过的部位，使用迁移前角色存档。

[选材和套装规则](../../Content/ColdSteelData/magic-designs.json) · [写表脚本](../../Tools/Items/EquipmentBlueprint/Pages/Magic/catalog.py) 传入 ArtProduction 根目录。[原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Magic/Before-20261216-202346-396719/) · [卷轴映射与用量](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Magic/catalog-20261216-202346-396719.json)。回退时单独合并魔法防具的物品、图纸和配方，并保留之后的其他修改。

## 战术防具 · 20261216-Tactical

移除 15 张单件卷轴。三个套装各一张设计图，学习时消耗一卷、记录一个套装 ID，立即开放该套五个单件的裁缝配方和图页。五个部位仍分别裁制，穿齐才触发原有套装加成。腰带独立学习。未添加新掉落或商店货源。

| 设计图 | 学习记录 | 面料 | 同种金属锭 | 同级皮革 | 树脂胶包 |
| --- | --- | ---: | ---: | ---: | ---: |
| ST6 战术套装 | `craft_plan_tailor_set_st6_tactical` | 5 | 5 | 6 | 0 |
| 现代战术套装 | `craft_plan_tailor_set_modern_tactical` | 5 | 6 | 6 | 5 |
| 暗影重装战术套装 | `craft_plan_tailor_set_heavy_tactical` | 5 | 6 | 6 | 5 |
| 战术弹匣腰带 | `craft_plan_tailor_ue_tactical_magazine_belt` | 1 | 1 | 2 | 0 |

表中套装用量为五件合计。各件各自选择一匹面料、一种金属锭和一种皮革。上身用两份皮革，现代、暗影的上身用两块金属锭，其余部位各一份。现代及暗影的每件另需一份树脂胶包。本组全部取消层压木条。开拓者战术背包、其他防具配方和工艺不在本批范围内。

| 保底来源 | 从低到高各档贡献 |
| --- | --- |
| 面料 | 粗亚麻布 0%、加密帆布 0.8%、熟制柔革 1.6%、精纺呢绒 2.4%、符纹秘丝 3.2%、星银织锦 4% |
| 金属锭 | 铁 0%、铜 0.6%、钢 1.2%、银 1.8%、铂金 2.4%、金 3% |
| 皮革 | 初级 0%、中级 1%、高级 2%、特级 3% |

每项根据所选档位计算一次，与数量无关。材质保底最高 10%，另加 15% ×（裁剪评分 ÷ 100）^1.45，合计最高 25%。成品沿用原工艺作用范围，防具提升物防与魔防，独立腰带只提升随强化成长的属性。实际扣料、预览、成品和旧工艺读取见[裁缝系统](../../Source/FPSGAME/Building/TailoringSystem.cpp)、[选材面板](../../Source/FPSGAME/UI/ColdSteelTailoringManagementWidget.cpp)和[成品工艺](../../Source/FPSGAME/Building/TailoringQuality.cpp)。

[套装映射及迁移](../../Source/FPSGAME/Items/TacticalPlans.cpp)把已学的任一旧单件归并为所属整套。多件学习记录只保留一条。旧背包和仓库卷轴保留数量、位置与实例 ID，改为对应的套装设计图。未使用的卷轴不触发学习，重复图纸可出售。F6 临时查看不写入正式记录。

- [规则源](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/tactical-designs.json) · [写表入口](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/catalog.py) 传入 ArtProduction 根目录。[正式规则](../../Content/ColdSteelData/tactical-designs.json) · [配方](../../Content/ColdSteelData/tailoring-recipes.json) · [图纸](../../Content/ColdSteelData/items.json)。
- [原表备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Tactical/Before-20261216-191001-147988/) · [卷轴映射记录](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Tactical/catalog-20261216-191001-147988.json)。回退只恢复本组原配方和单件图纸，保留兼容映射及新获得的卷轴。合并后的学习记录无法反推原先具体学过的部位，精确还原角色需使用迁移前的角色存档。未主动改写玩家存档。

## 打铁修炼 · 20261216-SmithLesson

玩家向福克斯接取「打铁修炼」后，铁匠发放铁矿 ×3、烧炉木材 ×1、锻造合金坯 ×2。未学习且未持有「制作图纸·锻钢双手剑」时，随材料加发一卷 `craft_plan_forge_forged_steel_greatsword`。图册保留初始样页。领取或持有图纸不会解锁配方，需在背包中右键使用。已经学习的玩家从冶炼开始。

任务 ID 仍为 `village.blacksmith.apprenticeship`。只为任务显示新增 `learn` 目标，后续目标 ID 与既有存档阶段不变，接取时自动跟踪个人任务。切换跟踪目标时不再显示打铁教学提示。

| 阶段 | 进度来源 | 游戏内引导 |
| --- | --- | --- |
| 学习配方 | 角色实际的图纸学习记录 | 顶部提示 Tab / I，背包金框标出对应卷轴，右键学习。 |
| 冶炼取锭 | 高炉实际发到角色背包的金属锭，累计 3 块 | 到铁匠铺西侧炉棚，普通高炉和连续冶炼分别按当前按钮指引，支持分批领取。 |
| 备料开炉 | 锻钢双手剑的锻造工件 | 选择锻钢双手剑、同种金属锭 ×3 及锻造合金坯 ×2。 |
| 锻造小游戏 | 原有工件的亲手落锤记录与锻造结算 | 按倒计时、光圈、回锤、命中、冷却状态显示提示。未亲手敲到剑坯的成品不计出师。 |
| 领取成品 | 合格工件已领取并写入背包 | 成品领取后结束修炼，背包不足时工件继续保留。 |

[铁匠任务](../../Source/FPSGAME/Tasks/BlacksmithApprenticeship.cpp) 与 [教学发料事务](../../Source/FPSGAME/Tasks/ApprenticeMaterials.cpp) 由权威端执行。新开任务一并保存旧材料回执与图纸回执 `village.blacksmith.lesson.steel-plan.v1`。已领取 v3 材料但尚未学会、没有图纸的旧角色，可以在铁匠处单独补领图纸一次，不重发材料，不重置取锭记录和已付工件。客户端按个人档案和当前追踪任务显示提示。新手教程拥有更高显示优先级。

- [铁匠讲解](../../Source/FPSGAME/Tasks/BlacksmithLessonText.h) · [任务日志](../../Source/FPSGAME/NPC/ChapelDialogueSmithTraining.cpp) · [对话与当前步骤](../../Source/FPSGAME/UI/ColdSteelNpcDialogueQuests.cpp) · [顶部引导](../../Source/FPSGAME/UI/ColdSteelProgressNotification.cpp) · [背包金框](../../Source/FPSGAME/UI/ColdSteelInventoryPresentation.cpp) · [背包刷新](../../Source/FPSGAME/UI/ColdSteelInventoryWidget.cpp)。
- [高炉界面](../../Source/FPSGAME/UI/ColdSteelSmeltingLayout.cpp) · [高炉提示](../../Source/FPSGAME/UI/ColdSteelSmeltingWidget.cpp) · [铸造台](../../Source/FPSGAME/UI/ColdSteelForgingWidget.cpp) · [小游戏提示](../../Source/FPSGAME/UI/ColdSteelForgeActionWidget.cpp)。
- 复用锻钢双手剑的原图纸、配方及图稿。无新增资产或掉落表改动。前版为 20261215-Staffs，回退时保留已领取的图纸、图册学习记录和原始任务阶段。

本次 10 个源文件完成[独立编译](../../Intermediate/EquipmentBlueprint/SmithLesson/20261216-000010/)。[共享构建](../../Saved/BuildEditor/build-20261216-SmithLesson-shared.log)与[后续增量构建](../../Saved/BuildEditor/build-20261215-235724.log)均已完成 FPSGAMEEditor 正式模块链接，包含木工修炼的两处最终入口提示。未启动游戏，单人、主客机及旧档流程待实机测试。

## 学徒长杖与木工修炼 · 20261215-Staffs

学徒长杖消耗木材 ×16 与自选木芯 ×1。[配方表](../../Content/ColdSteelData/woodworking-recipes.json) 只记固定的 16 份木材，木工台另加所选木芯。木芯保底 0～10%，加工另加 0～15%，合计最高 25%，只加成本件魔法攻击。沿用原工件、图样和学习记录。

[木匠教学](../../Source/FPSGAME/Tasks/CarpenterApprenticeship.cpp) 由角色权威端调用木工台报价，选用原木芯发料。未学习且未持有图纸时加发一卷「制作图纸·学徒长杖」。材料和图纸在同一存档事务内提交，背包不足时整批保留待领。原 v1 已领料但尚未开工的角色可在木匠处补领差额 14 份木材和缺少的图纸，不重复发放木芯。新领取与补领记录为 `village.carpenter.lesson.materials.v2`。旧工件继续沿用原支付快照，已完成教学不重复给料。

任务仍用 `village.carpenter.apprenticeship`。在原有存档阶段上根据图纸学习记录显示学习、备料、切割、领取四步，沿用原有后三个目标 ID。学习步骤读取真实收录记录。接取时跟踪任务，已学者跳过图纸步骤。任务奖励为在工作台领取的合格成品。单机和主客机用各自档案，提示只呈现在本地。

- [任务与目标](../../Source/FPSGAME/NPC/ChapelDialogueSmithTraining.cpp) · [讲解](../../Source/FPSGAME/Tasks/CarpenterLessonText.h) · [任务对话](../../Source/FPSGAME/UI/ColdSteelNpcDialogueQuests.cpp) · [新手提示栏](../../Source/FPSGAME/UI/ColdSteelProgressNotification.cpp) · [背包金框](../../Source/FPSGAME/UI/ColdSteelInventoryPresentation.cpp) · [工作台操作提示](../../Source/FPSGAME/UI/ColdSteelWoodworkingManagementWidget.cpp) · [切割引导](../../Source/FPSGAME/UI/WoodworkingPanel.inl)。
- [配方发布](../../Tools/Items/EquipmentBlueprint/Pages/Staffs/catalog.py) 使用 ArtProduction 根目录参数。[改前备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Staffs/Before-20261215-233357-947601/) · [图册记录](design-folio-plan-20261212.md)。恢复时只合并长杖配方、说明及对应代码，不回写整张木工表，不清空旧发料回执。[独立编译产物](../../Intermediate/EquipmentBlueprint/Staffs/20261215-234204/)。

[主功能构建](../../Saved/BuildEditor/build-20261215-234437.log) 完成正式链接。最后两处任务入口文字对应 [独立编译产物](../../Intermediate/EquipmentBlueprint/Staffs/20261215-234700/) 和 [增量构建状态](../../Saved/BuildEditor/Staffs-20261215-2346.status)。未启动游戏，教学交互、存档与联机效果待实机测试。

## 木质小圆盾 · 20261215-Shields

木工配方 `woodwork_wooden_buckler` 消耗木材 ×8、同种金属锭 ×4、皮革 ×1。取消木芯和原先固定的铁锭、初级皮革。保留原工作台、图纸、工件样板和学习记录。长弓仍用木芯，边境复合弓仍用同种金属锭 ×12。

金属贡献为原金属档位保底的 70%，皮革贡献按初级至特级等分其余 30%。金属和皮革各自的贡献相加一次，加工评分另计 0～15%。最终工艺修正同时作用于物防和魔防，最高 25%。不改变格挡体力消耗和弹反窗口。

| 金属锭 | 铁 | 铜 | 钢 | 银 | 铂金 | 金 |
| --- | --- | --- | --- | --- | --- | --- |
| 金属贡献 | 0% | 1.4% | 2.8% | 4.2% | 5.6% | 7% |

| 皮革 | 初级 | 中级 | 高级 | 特级 |
| --- | --- | --- | --- | --- |
| 皮革贡献 | 0% | 1% | 2% | 3% |

以钢锭和高级皮革为例，材质保底为 4.8%，加工满分后为 19.8%。[木工选材](../../Source/FPSGAME/Building/WoodworkingMaterials.cpp) 与[木工界面](../../Source/FPSGAME/UI/ColdSteelWoodworkingManagementWidget.cpp) 使用同一配方定义。[联机请求](../../Source/FPSGAME/Multiplayer/ColdSteelStationNetwork.cpp) 传入金属 ID 和从 1 开始的皮革档位，服务端根据可选列表确定投入及保底。工件通过 `Core`、`_woodworkingQuality.leather`、`MaterialBonus` 保存选材及合计保底，返料沿用原实付快照。旧圆盾继续读取旧木芯品质，不追加扣料。

[正式配方](../../Content/ColdSteelData/woodworking-recipes.json) · [工件说明](../../Content/ColdSteelData/woodworking.json) · [发布脚本](../../Tools/Items/EquipmentBlueprint/Pages/Shields/catalog.py) 接收 `F:/FPSGAMEData/ArtProduction` 参数。[修改前两张表](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Shields/Before-20261215-232034-846578/) · [图册](design-folio-plan-20261212.md)。回退仅恢复圆盾记录和说明，保留已付款工件的两种材料记录。独立反射头及 [10 个源文件目标文件](../../Intermediate/EquipmentBlueprint/Shields/20261215-231944/) 已生成。正式链接见 [FPSGAMEEditor 队列](../../Saved/BuildEditor/TwoHanded-20261215-2301.status)。

## 单手武器锻造 · 20261215-OneHanded

三款均在锻造工作台制作，锻造合金坯 ×1，不消耗木材。继续使用 `single_handed` 工件和既有六种金属锭，单件只选同一种金属。弯刀保留原有图纸编号和旧工件返料记录。战斧、匕首新增灰白绳卷轴，学习后消耗一卷并收录对应图页，重复图纸可出售。此次未配置新掉落来源。

| 图号 | 装备 | 同种金属锭 | 图纸物品 ID |
| --- | --- | --- | --- |
| 01 | 尼泊尔弯刀 | 8 | `craft_plan_forge_kukri` |
| 02 | 碳钢战斧 | 6 | `craft_plan_forge_tactical_hatchet` |
| 03 | 晶牙匕首 | 10 | `craft_plan_forge_crystal_dagger` |

[正式配方](../../Content/ColdSteelData/forging-recipes.json) · [图纸物品](../../Content/ColdSteelData/items.json) · [发布脚本](../../Tools/Items/EquipmentBlueprint/Pages/OneHanded/catalog.py) 使用 `F:/FPSGAMEData/ArtProduction` 参数。[修改前备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-OneHanded/Before-20261215-230756-146181/) · [图册入口](design-folio-plan-20261212.md)。恢复时仅合并弯刀原用料、两条新增配方和两张新增图纸，保留其他条目。

[锻造面板及图册独立目标文件](../../Intermediate/EquipmentBlueprint/OneHanded/20261215-230659/) 已编译。正式模块和双手武器共用 [FPSGAMEEditor 构建队列](../../Saved/BuildEditor/TwoHanded-20261215-2301.status)，最终链接以队列记录为准。

## 双手武器锻造 · 20261215-TwoHanded

本组十款均消耗 2 个锻造合金坯，取消木材。铁匠入门教学按锻钢双手剑配方发放合金坯，教学中的木材用于冶炼。单手近战装备、弓与其他工作台用料保持原状。

| 图号 | 游戏内装备 | 另需投入 |
| --- | --- | --- |
| 01 | 锻钢双手剑 | 同种金属锭 ×3 |
| 02 | 魔晶双手剑 | 高密度魔晶锭 ×8、10、12、14、16 或 18 |
| 03、04 | 高地双手剑、苍蓝星辉·双手符文剑 | 同种金属锭 ×8 |
| 05、07 | 玄螭镇岳、斩马刀 | 同种金属锭 ×10 |
| 06 | 唐刀 | 同种金属锭 ×6 |
| 08、09 | 锻钢战锤、符文战锤 | 同种金属锭 ×12 |
| 10 | 雷神之锤 | 同种金属锭 ×20 |

[配方表](../../Content/ColdSteelData/forging-recipes.json) 的魔晶双手剑专用 `fixed_metal=magicCrystalIngot`，`metal_count=8` 与 `metal_step=2` 对应保底 0%、2%、4%、6%、8%、10%。锻造命中另加最高 15%，合计最高 25%。[选材面板](../../Source/FPSGAME/UI/ColdSteelForgingWidget.cpp) 仅切换本配方的选项。[锻造系统](../../Source/FPSGAME/Building/ForgingSystem.cpp) 用同一份配方数据作报价及服务端扣料，工件保留实际物品 ID、实付数量和保底加成。旧工件按已付快照及原有旧档规则结算。

[雷神之锤制作图纸](../../Content/ColdSteelData/items.json) 的 ID 为 `craft_plan_forge_thunder_god_hammer`，复用灰白绳卷轴，关联 `forge_thunder_god_hammer` 和 `ue_thunder_god_hammer`。使用时消耗一卷、收录第 10 号图稿、解锁锻造。已学习时不消耗，允许出售。未指定新增掉落。魔晶双手剑的首通来源保持原状。

[发布脚本](../../Tools/Items/EquipmentBlueprint/Pages/TwoHanded/catalog.py) 参数为 `F:/FPSGAMEData/ArtProduction`。[原配方与物品备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-TwoHanded/Before-20261215-224301-292189/) · [图版制作与恢复](design-folio-plan-20261212.md)。回退时仅合并本批九条原配方与新增的雷神之锤配方和图纸，配套恢复代码与教学说明，避免覆盖并行修改。

编译记录见 [独立反射头](../../Intermediate/EquipmentBlueprint/TwoHanded/20261215-225218/Generated/FPSGAME/UHT/) 和 [七个源文件的目标文件](../../Intermediate/EquipmentBlueprint/TwoHanded/20261215-225419/)。UE 占用期间未替换已加载模块。正式构建以 [FPSGAMEEditor 队列状态](../../Saved/BuildEditor/TwoHanded-20261215-2301.status) 和[构建日志](../../Saved/BuildEditor/TwoHanded-20261215-2301.log)为准，独立目标文件不代表正式 DLL 已链接。

## 弓类木工用料 · 20261215-Bows

| 游戏内装备 | 固定消耗 | 决定材质保底的选材 |
| --- | --- | --- |
| 猎手长弓 | 木材 ×6、树脂胶包 ×1、层压木条 ×1 | 木芯 ×1 |
| 高地长弓 | 木材 ×12、树脂胶包 ×1、层压木条 ×1 | 木芯 ×1 |
| 边境复合弓 | 树脂胶包 ×2 | 同种金属锭 ×12 |

三款沿用木工工作台及原有图纸。[配方表](../../Content/ColdSteelData/woodworking-recipes.json) 的 `inputs` 只记固定消耗。[木工选材](../../Source/FPSGAME/Building/WoodworkingMaterials.cpp) 在报价和扣料时按 `metal_count` 取用锻造金属目录，否则取用一枚木芯。六档材质保底均为 0%、2%、4%、6%、8%、10%，加工评分另计 0～15%，合计最高 25%。只影响弓的物理伤害。法杖和盾牌仍用木芯。

沿用原有选材请求字段，在服务端按配方限制种类并计算扣款。工件的 `Core` 记录选材物品 ID，`MaterialBonus` 和 `PaidMaterials` 继续保存开工时的保底与实付信息。已付款旧工件保持木芯和原扣款，恢复进度与废弃返料不重新套用新价格。复合弓金属版实付数量对应 [存档规则](../../Source/FPSGAME/UI/ColdSteelInventoryRules.cpp) 中的 12 枚快照，未来调整数量须兼容旧记录。

[发布脚本](../../Tools/Items/EquipmentBlueprint/Pages/Bows/publish_costs.py) 参数为 `F:/FPSGAMEData/ArtProduction`。[改动前两张表](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Bows/Before-20261215-220319-689564/) · [选材面板](../../Source/FPSGAME/UI/ColdSteelWoodworkingManagementWidget.cpp) · [图册](design-folio-plan-20261212.md)。恢复时仅合并原表中三弓配方、说明和表注释，保留新旧工件的读档兼容。

## 手枪用料 · 20261215-Pistols

M1911、G18、Pit Viper 2011、Dan-Wesson 715、RSH-12 分别使用同种金属锭 6、6、8、8、12 个，装配组件盒 1、1、1、1、2 个。五款均不消耗木材，每款只需 1 个精密机件组。沿用现有图纸和学习记录，对应 [卷二手枪图版](design-folio-plan-20261212.md)。原有选材、旧档返料和图纸来源不变。

[制作规则](../../Tools/GunWorkbench/assembly_recipe_policy.py) 和[用料更新入口](../../Tools/Items/EquipmentBlueprint/Pages/folio_costs.py) 共用 Pistols 清单。更新命令参数为 `F:/FPSGAMEData/ArtProduction Pistols`，正式表为 [gun-assembly.json](../../Content/ColdSteelData/gun-assembly.json)。[变更前备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Pistols/gun-assembly-before-20261215-214308-145910.json) · [变更记录](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Pistols/costs-20261215-214308-145910.json)。回退仅恢复五条记录的 `inputs` 并同步调整导出规则。

## 散弹枪用料 · 20261215-Shotguns

新制作均不扣木材。M4 Super90、M870 Tactical、Saiga 12K 分别使用同种金属锭 16、16、18 个，另各需装配组件盒 2 个和精密机件组 1 个。沿用三张原图纸，对应 [卷二散弹枪图版](design-folio-plan-20261212.md)。已付款工件、旧档返料、其他分类和图纸来源不变。

[制作规则](../../Tools/GunWorkbench/assembly_recipe_policy.py) 和[用料更新入口](../../Tools/Items/EquipmentBlueprint/Pages/folio_costs.py) 共用 Shotguns 清单。更新命令参数为 `F:/FPSGAMEData/ArtProduction Shotguns`，正式表为 [gun-assembly.json](../../Content/ColdSteelData/gun-assembly.json)。[变更前备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Shotguns/gun-assembly-before-20261215-205644-220965.json) · [变更记录](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Shotguns/costs-20261215-205644-220965.json)。回退只合并三条记录的 `inputs` 并配套调整导出规则。

## 狙击枪用料 · 20261215-Snipers

卷二的三份游戏配方都在枪械装配台使用同种金属锭，铁、铜、钢、银、铂金和金任选一种。不消耗木材。既有工件按原付款记录处理。

| 图号 | 成品 | 金属锭 | 装配组件盒 | 精密机件组 | 学习物品 |
|---|---|---:|---:|---:|---|
| 01 | SVD | 18 | 2 | 1 | `craft_plan_assemble_svd` |
| 02 | SVCh | 20 | 2 | 1 | `craft_plan_assemble_svch` |
| 03 | M24 | 20 | 2 | 1 | `craft_plan_assemble_m24` |

新增 M24 图纸复用灰白绳卷轴，背包占 1×2，单格堆叠上限 9，回收价 100 灵魂。按原学习流程消耗一卷并写入角色记录。未添加掉落、首通奖励或商店上架来源。[装配菜单](../../Source/FPSGAME/UI/ColdSteelGunAssemblyWidget.cpp) 将三个目录条目归在同一组，已学条目按图号排列。M24 使用五片图稿拼合的工作台小游戏，沿用工作台原有评分、进度保存和成品领取流程。

[制作入口](../../Tools/Items/EquipmentBlueprint/Pages/Snipers/) 保留批次脚本。以 `F:/FPSGAMEData/ArtProduction` 为参数执行 `catalog.py` 生成待排版数据。完成图版与印版制作及首发后，用同一命令加 `--publish` 按字段合并两张表。[数据回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Snipers/catalog.json) · [原装配表](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Snipers/gun-assembly-before-20261215-195130-001875.json) · [原物品表](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Snipers/items-before-20261215-195130-001875.json)。恢复时仅合并这三份配方及新增卷轴，保留其他改动和角色记录。退回旧版前应保留未完成工件的结算入口。

## 自动步枪与机枪用料 · 20261215-MetalOnly

卷二已制图的 7 款自动步枪和 3 款机枪全部取消木材。M249 改为 24 个同种金属锭、3 个装配组件盒、2 个精密机件组。其余九款的金属锭、装配组件盒与精密机件组数量不变。其他装配台条目、图纸 ID、学习记录和 `legacy_inputs` 未动。

- [正式配方](../../Content/ColdSteelData/gun-assembly.json) 在开局初始化时加载。[装配系统](../../Source/FPSGAME/Building/GunAssemblySystem.cpp) 的 `InputsFor` 从固定用料和所选金属数量组成本次新制作的清单，已投入工件优先按实际付款记录处理。当前已在运行的游戏需重新进入才会加载新配方。
- [导出规则](../../Tools/GunWorkbench/assembly_recipe_policy.py) 和[更新脚本](../../Tools/Items/EquipmentBlueprint/Pages/folio_costs.py) 共用同一份适用清单。以 F 盘 ArtProduction 为参数，按成品 ID 更新指定条目，避免改写其他工序及旧档字段。
- [改前配方备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-MetalOnly/gun-assembly-before-20261215-190917-169476.json) · [逐项变更记录](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-MetalOnly/costs-20261215-190917-169476.json) · [新版合订图册](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-MetalOnly/Volume-II.pdf)。如需回退，只合并本批的 `inputs` 和 `metal_count`，同步恢复旧图版、生成规则和旧脚本。

## 上一版机枪 · 20261215-MachineGuns

[装配表](../../Content/ColdSteelData/gun-assembly.json) 的 `assemble_m249` 将原固定扣除的铁锭 ×5 移到 `metal_count=5`，可选同种铁、铜、钢、银、铂金或金锭。装配组件盒 ×3、精密机件组 ×2 保持原值。未增加木材费用，未改变 PKM、201 轻机枪配方或已投入工件的返料记录。图纸仍沿用原 ID，学会后显示[对应图版](design-folio-plan-20261212.md)。

[变更脚本](../../Tools/Items/EquipmentBlueprint/Pages/MachineGuns/costs.py) 使用 F 盘 ArtProduction 根路径为参数。[批次记录](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-MachineGuns/costs.json) 保留原始文件名和改动前后字段，恢复时仅合并该条的 `inputs` 和 `metal_count`。

## 上一版自动步枪 · 20261215-Rifles

枪械装配台的七款自动步枪新制作均消耗精密机件组 ×1。ASH-12 原本已包含一组，[材料更新脚本](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/costs.py) 对另外六条的 `inputs` 增补该项。其余材料、金属数量、`legacy_inputs`、已付工件结算、图纸来源与其他分类保持原样。按各自原图纸学习后收录[自动步枪图版](design-folio-plan-20261212.md)。

[变更前配方](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Rifles/gun-assembly-before-20261215-183038-861995.json) · [各配方原消耗记录](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Rifles/costs-20261215-183038-861995.json)。回退时仅合并六条改动，保留其他并行编辑。正式表为 [gun-assembly.json](../../Content/ColdSteelData/gun-assembly.json)，通过工程 `Content` 联接至 F 盘正式库。

## 获得、学习与出售

- 物品定义为 `craft_plan_<小写配方ID>`，字段 `craft_recipe`、`craft_output`、`craft_station` 与 `craft_plate` 分别对应配方、成品、工作台及图集中位置。沿用设计图卷轴的 1×2 占格、9 卷堆叠、齿轮圆规印记和三档网格，灰白色只染绳股。普通品质，当前回收价每卷 100 灵魂。
- [图纸学习](../../Source/FPSGAME/Items/EquipmentPlans.cpp) 以背包或夹层的实例 ID 查找角色实际持有物品，再从可信物品表解析目标。成功时同一笔库存事务扣一卷，并把图纸定义 ID 记入角色 `DesignFolioEntries`。无需持有实体图册。重复获得或使用给出已学习提示，重复使用不扣图纸。
- [图册收录](../../Source/FPSGAME/UI/DesignFolioCollection.h) 跳过制作卷轴的被动收录。[阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) 将已学 ID 解析为成品资料和图标。锻钢双手剑只自带阅读页，学习后更改目录状态，不重复添页。魔晶双手剑成功学习后才加入目录。[3D 图册与目录跳转](design-folio-plan-20261212.md) 沿用本批图版，翻阅不改变学习进度。
- [商店](../../Source/FPSGAME/UI/ColdSteelShopModel.cpp) 统一回收灰白绳图纸。原先只出售商品的居民商店仅增加制作图纸这一类收购。原有酒馆、服装店的其他分类限制保留。售价通过物品表 `sell_souls` 读取，不从玩家实例读取。
- [矿洞 R12](../../Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp) 命中同时带 `DungeonBoss.RewardChest` 和 `MineBranch.BossArena` 标签的箱体时，按 E 领取一卷 `craft_plan_forge_frost_crystal_sword`。按角色记录首次领取，旧档从本版首次合格领取开始。服务端重新判定位置及 R12 通关状态，随物品写入 `MineCavern.R12.FirstClear.CrystalPlan.v1`。未领取或背包满不消耗资格。不会向其他宝箱、角色或普通掉落池发放图纸。
- [联机请求](../../Source/FPSGAME/Multiplayer/ColdSteelInventoryRequests.cpp) 走库存序号、角色、版本和权威状态检查。[回执](../../Source/FPSGAME/UI/ColdSteelNetworkInventory.cpp) 同步学习的定义 ID、消耗及库存变动。未运行游戏或联机验证。

## 目录范围

| 工作台 | 受控条目 | 配方入口 |
|---|---:|---|
| 锻造 | 10 | [forging-recipes.json](../../Content/ColdSteelData/forging-recipes.json) |
| 木工 | 5 | [woodworking-recipes.json](../../Content/ColdSteelData/woodworking-recipes.json) 的配方 ID，经锯切样式绑定 |
| 裁缝 | 77 | [tailoring-recipes.json](../../Content/ColdSteelData/tailoring-recipes.json) |
| 枪械装配 | 21 | [gun-assembly.json](../../Content/ColdSteelData/gun-assembly.json) |
| 普通工作台 | 7 | [crafting-recipes.json](../../Content/ColdSteelData/crafting-recipes.json) 中的两件工具、一件火把和四件马具 |

只过滤新制作选择，原始配方目录仍用于已投入的旧工件、结算和返料。免材料制作不授予配方。木芯、面料、弹药及其他非装备配方按原有规则运行。图纸来源本次只指定了魔晶双手剑。

## 制作与恢复

1. [制作脚本](../../Tools/Items/EquipmentBlueprint/Learning/) 位于 D 盘。使用 Blender 5.1 运行 `icon.py`，参数依次为 [原卷轴批次](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MagicScroll/20261212-Woven/) 和 [本批次制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-Learning/)。`scroll.json` 为灰白绳色，`import.ps1` 创建 `/Game/Items/MagicScroll/Woven/MI_CraftIvory`，不替换旧的蓝金红实例。
2. 运行 `catalog.py F:/FPSGAMEData/ArtProduction` 从当前目录生成 `plans.json`。传入 `--publish` 时只增补新条目和独立图标。图集按 12 列、10 行排布，每格 320 像素。调整配方顺序时，配套更新图集和定义中的格号，避免旧条目错位。继续增加超过 120 项时需扩展图集布局。
3. 在装有 Playwright 的 Node 环境运行 [spread.cjs](../../Tools/Items/EquipmentBlueprint/Pages/Engraved/spread.cjs)，使用上述制作源、[目录图批次](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261212-Learning/)、Edge 路径和 `--learning` 参数。通过 `pages.ps1` 保存 [目录与装备图集](../../Content/Items/EquipmentBlueprint/Pages/Learning/)。原图册的锻钢、魔晶详情和续页底图沿用既有路径。
4. 工程 Content 联接至 `F:/FPSGAMEData/Content`。[材质回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-Learning/material.json) · [物品清单回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-Learning/plans.json) · [图版回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-Learning/import.json) · [编辑器正式链接](../../Saved/BuildEditor/build-20261212-151556.log)。NAS 待备份。
