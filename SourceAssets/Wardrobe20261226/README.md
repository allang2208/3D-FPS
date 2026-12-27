# 全套装复查 · Wardrobe20261226

> [本批清退与恢复](Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

> 2026-12-27 [Hand27](Hand27.md) 接续了 14 份背带与 18 个独立展示件的分级和贴合修订。[Close27](Close27.md) 记录其余模型、UE 回读和当时的本机多人结果。下文保留早期基线。

[正式生产索引](../../Docs/Production/README.md) · [复查与发布脚本](../../Tools/GarmentLab/Wardrobe20261226/) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/) · [回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/) · [审图](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/)

## 正式发布 · Release

可拖动同机位审图册（已归档） · [正式表核实](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Release/live_verified.json) · [实际字段变更](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Release/binding_changes.json) · [最初来源到最终包](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/baseline_to_live.csv) · [主表事务](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Release/published.json)

正式可变资产位于 `/Game/Characters/ModularOutfit20260924/Wardrobe20261226/`。590 份修订件来自多个生产阶段，生效版本以 [Release/inventory.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Release/inventory.json) 内的包名、引用和散列为准。不要按文件夹名或最新修改时间选择版本。已近景保留的手指和握持区、封口内折、回折边增加了少量近景几何。

| 修订件的三角面总和 | 最初版本 | 正式版本 | 变化 |
|---|---:|---:|---:|
| 近景 | 47,562,799 | 48,177,416 | +1.29% |
| 中景 | 28,012,945 | 19,846,663 | −29.15% |
| 远景 | 16,178,435 | 9,027,165 | −44.20% |

这些数字汇总 590 份资产的不同骨架及穿法，不能换算为帧率。此表追溯到本批之前的来源，部分中间包的局部差异表使用直接上一版本作基线。正式配置变更含穿戴表 1,670 项、身体表 6 项、物品展示引用 6 项，另有早期补入的 19 个女性来源。

### 交付与复查范围

- [装备图册结果](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Folio/catalog.json) 有 128 个独立跨页，防具占 81 个。隔离的 ArmorSetAudit 使用最新正式表，1,881 项为通过。文案门禁覆盖 933 个改造选项及 18 个卷轴，零违规。
- [分层复查汇总](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/report.json) 记录 13 套 65 件、独立坐骑装备 4 件。共回读 1,583 个包、4,318 档网格。直接属于套装的 1,167 包、3,496 档中，未检出退化三角面、无效法线、未绑定顶点或无效骨骼索引。马具沿用独立马骨架，四件和对应展示模型逐档读取，保留原件。
- [第一人称全档明细](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/all_levels.csv) 覆盖 13 × 24 × 3 组、42,744 个单侧样本。12 套长袖的腕口、前臂和上臂轴向采样无漏点。荒原盗贼短袖的腕口和肩口无漏点，裸露前臂的屈肘射线存在偏离，[肘部皮肤开边检查](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/bandit_elbows.json) 在两种体型 10 cm 范围内均为零。按相同几何与独立分支分别记录 [男女表](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/arms.csv)。
- [三档穿戴截面](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/junctions.json) 共 702 处，1,617,408 条射线。参考姿势由 2,518 个漏点降为 0。[组合路径](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/fittings.json) 有 4,394 种上下装与鞋靴组合、78 个腰带配对及 182 个背包配对。
- 本轮 Release 保留的 151 份独立配件旧包列在 report.json 的 untouched_accessories。后续 [Carry20261226 · After](Carry.md) 已按原编号修复接入，包含 4 款腰带和 7 款背包。最新 [Contact27](Contact27.md) 同步了男女腰带、背包与女蓝色法师袍。历史清单保留供版本恢复。未启动 PIE，未验证游戏内持续布料解算、物理碰撞、公网联机和实测帧耗。
- [机位对照](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/camera_pairs.json) 对应 441 个匹配机位，共 882 张图。每套含男、女各 10 张及第一人称 13 张，马具 12 张。相同输入复用实际截图，变化的角色与网格重新拍摄。保留原始诊断图和 [复用依据](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/Studio/matched_inputs.json)。相机内采用默认角色的戴帽发型。收口等微小前后差异可在原图放大查看。
- [材质修订源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/SurfaceR2/Maps/) 保存成套织纹节点、绗缝和微表面参数。[材质回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/SurfaceR2/saved.json) 确认 12 张新贴图的第二次烘焙，先前样本留于同目录。布料绑定在保留模拟的副本中对照槽和区段数量，不据此断言每帧均无穿插。

### 恢复版本

用 live_verified.json 与 baseline_to_live.csv 核实当前包。逐项检查 binding_changes.json 的 new 与正式值相同后，才按 old 恢复相应字段。先处理终版引用，再按 ArmsRoutes.json 恢复女性来源。物品表其它字段及并行工作保持现状，身体配置仍通过 [config_transaction.py](../../Tools/PlayerBody/config_transaction.py) 限定字段。若需回退图册补页，核对 [图纸登记](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/folio_published.json) 和原图册文件，保留原来已存在的重铠配方、图纸及各阶段源件。没有提交或推送更改。

## 裁缝与图册

密陵守卫重铠沿用 [PlayerR2](../PriestessGuardSet20261222/PlayerR2.md)。学习 `craft_plan_tailor_set_priestess_guard` 取得五件独立裁缝工单和卷四重甲总览、五个部件的跨页。五件均为大师难度，限时 70 秒，容差 0.014，裁剪图采用各件背包图标的实际轮廓。

| 部件 | 选材金属锭 | 皮革 | 自选布料 | 魔晶矿 |
|---|---:|---:|---:|---:|
| 头部 | 3 | 2 | 1 | 0 |
| 上身 | 6 | 3 | 1 | 1 |
| 下身 | 4 | 2 | 1 | 0 |
| 手套 | 3 | 2 | 1 | 0 |
| 鞋靴 | 4 | 2 | 1 | 0 |
| 合计 | 20 | 11 | 5 | 1 |

- 正式表在 `Content/ColdSteelData/` 的 heavy-designs、items、tailoring-recipes。重铠图纸索引 123。正式图页在 `/Game/Items/EquipmentBlueprint/Pages/Heavy/`。[上游印刷原件](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261226-PriestessGuard/Spreads/)。
- FPSGAMEEditor 已构建。独立工程 [工单逐项结果](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/FinalOrders/tailor.txt) 覆盖十三套和三条独立腰带。模拟访客背包和品质领取，无公网实机结论。
- 图册补页使用 `craft_plan_assemble_desert_eagle`、图纸索引 124 和原装配台配方。新增 `/Game/Items/EquipmentBlueprint/Pages/Pistols/T_Workshop_ue_desert_eagle` 和 `T_Workshop_DE50Icon`。[印刷原件](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261226-Complete/) · [UE 保存记录](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/folio_saved.json)。
- [修前绑定](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Before/inventory.json) 以 13 套、65 件、3 条独立腰带、7 个背包和东门骑兵马具 4 件为边界。未启用暂缓条目。
- [Kaitlin 第一人称映射](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/ArmsRoutes.json) 补入 18 条武器来源和一条 Manny 通用预览来源。保留各来源独立隐藏区段，继续用女角色既有的腕部蒙皮。两种体型各有 118 条非世界身体来源，24 组骨架。要恢复本步，仅当现值与回执一致时移除该回执记录的新增键。保留其他并行修改。
- 原始包原位保留。配方、图纸和穿戴配置的修前副本在 [Before](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Before/)，恢复时按对应清单逐键比较。禁止整份还原共享配置。


## 裁剪与工艺证据

五件轨迹（已归档） 从工作台实际 outline 和 iconBox 绘制。重甲总览和五个部件（已归档） 使用正式图册印刷原稿。[收录回执](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Folio/catalog.json) 包含全部分类的跨页路径。

## 衣袖制作源 · SleeveR1

[制版、解算和绑定](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/SleeveR1/) 以现役 M4 各型袖筒的材料内侧尺寸为依据。原始输入的路径和散列在 measure.json。四种面料分别用于锁甲与板甲、战术、法袍和日常织物。

| 步骤 | 可复用内容 |
|---|---|
| GarmentCode | 16 片纸样和 160 段对缝。Pattern/ArmourLining_specification.json 记录各片原形。 |
| FashionCraft 0.2.9 | 使用四个依测量塑形的独立袖模，保存 Pattern/Sleeve.fcraft 及 Sewn.obj。Logs/Sew.jsonl 记录缝线收敛。 |
| Newton 1.9 与 Warp 1.20 | 在缝合后的版型上，用 5,328 个粒子解算 96 步。VBD.npz 留存缝合态、运动和解算后网格。 |
| Material Maker 1.8 | 用软件安装包的 weave_random 节点和项目离屏 GLSL 适配器烘焙经纬纱。与项目 Charcoal 斜纹扫描结合，保存节点、配方、4 组色彩、DirectX 法线及 ORM。 |
| Robust Weight Transfer 1.2 | 对双层袖片的内外面分别匹配，在新关节环上插值、补权重，依据影响骨和露肤区限制到最多 4 根骨。Retopo.json 逐件记录来源、三角面数和绑定统计。 |

复查依据以 [Before](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Before/) 和各版本重载回执为准。Draft（已归档） 只代表作者网格。原生手臂沿用密陵守卫 PlayerR2 的冻结动作，肩轴、手腕及前臂按同一骨架在相同时间点测量。荒原盗贼保留短袖，腕口和肩口照常检测，屈肘时把射线偏离和裸臂网格开边分开记录。两种体型的肘部边界记录（已归档） 保留使用同一网格的不同来源。

## 真实穿搭与距离细节

- 服装组合（已归档） 按每个体型 13 件上身 × 13 条裤装 × 13 双鞋靴解析。取靴型裤网格后，依实际裤网格、物品、默认内收、标准上衣的顺序选择上身。另列本人低头、法袍内层、腰带和背包。组合解析只验证路由。
- [三档关节截面](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Before/junctions.json) 使用默认身体原姿势。每处以 32 个截面、72 个方向采样，检查穿戴状态下腕、肘、膝、靴口和腰口。位置单位为厘米。
- [领口修订源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/WorldR1/Collars/) 基于实际头部 neck_01 周围曲面。逐顶点保留源坐标和偏移，局部旋转法线和切线，避开后背接触区和拉链中线。
- [世界穿戴工作清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/WorldR1/jobs.json) 以包为单位列出修订原因。保留特殊布料绑定和形态键，区分实际保存和跳过。远景战术手套移除微型缝线、保留针织腕圈。密陵守卫裤腰前中线在胸铠下方内收搭接。
