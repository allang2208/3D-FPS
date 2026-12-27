# 腰带与背包穿戴复查 · Carry20261226

> [本批清退与恢复](Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

> 2026-12-27 的现行穿戴版本为 [Contact27](Contact27.md)。本页记录 12 月 26 日的恢复基线。女蓝色法师髋侧暗斑及后续蹲姿修订见同机位图册（已归档）。

本批接续 [Wardrobe20261226 · Release](README.md)。[生产索引](../../Docs/Production/README.md)登记正式入口。[逐包清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/After/original151.json)保留原顺序、原包散列、替代件和每条配置路径。穿戴对照（已归档）可按编号、套装、体型和部件切换。

## 正式覆盖

- 原边界取自 [Release/report.json](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Release/report.json) 的 `untouched_accessories`。其中 63 份腰带、88 份背包关联资产，共 320 个原始层级。151 个原编号对应 169 个最终网格，共 560 个层级。
- 依照当前装备槽补入箭袋及关联配对。全量源表共 355 个原始网格。349 个源经分型、同源复用或修面，形成 397 个正式修订网格，另保留 6 个无缺陷关联件。正式引用 403 个唯一网格，合计 1,068 个层级。未开启暂停中的制作入口。
- 88 份腰带涵盖 4 款、两种身体及 11 类实际版型。暗影重装战术与骑士重甲拆分。ST6、现代战术、野行射手保留各身体的默认腰线，取三套的联合包络。本人低头、世界装配共用相应版型。箭袋保留骨盆挂载、固定环、原摆动参数和 5 支木箭。按实际袋腔重设 22 份箭尖阵列和包围盒，按持枪、下蹲的手臂与相邻背包确定每个版型的轴向。
- 210 份背带或一体软包，另有 90 份单独刚体包壳和 9 份拾取、独立展示或斜挎包体。7 款背包逐一覆盖 Jason 与 Kaitlin 的 13 套上衣、炭灰毛衣、默认路线。观星秘学者与荒原盗贼射手均按自身版型制作。
- 只改穿戴、关联模型、悬挂和贴合数据。没有改动角色动画、第一人称武器手臂、角色属性、配方或背包容量。腰部配件由世界装备与本人低头路线显示。

## 制作与证据

[工具目录](../../Tools/GarmentLab/Wardrobe20261226/Carry/) · [源文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/Carry/) · [批次](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/) · [报告](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Compare/report.json)

1. `carry.py`、`capture.py` 与 `Readback.cpp` 读取保存包、可见分段、各层级网格、颜色、UV 和骨骼。识别号取包路径，不受对象后缀影响。每个新包独立保存，原包保持可回退。
2. `surface.py` 按当前套装对应的上衣、裤型与实际身体建立截面。姿势来自 UE 的持枪和蹲姿动作。按参考区域排除手、膝、独立模拟代理。腰围用 180 个角向和 3.5 毫米高度步长求三角面交点。包体使用背向投影，排除背部正中 4 厘米通风区域后另报背垫。启用各自重力下坠和悬挂变换。
3. `spans.py` 按材质分段在长跨面补共享中点，保留原 UV 接缝和权重。`sockets.py` 对四组弹匣和插槽用刚体变换。`waist_distance.py` 修正远景错版，保留近景数据。
4. `sew.ps1` 与 `tailor.py` 使用 GarmentCode、FashionCraft 和 Newton/Warp VBD 制作男女左右肩的承压织带样片，16 片、64 道缝。样片为肩顶局部变形提供参考。材料参数是制作设定。保留游戏内原织带和扣件。`packs.py`、`saddle.py`、`lumbar.py`、`fallback_fits.py` 使用分段曲线、Robust Weight Transfer 传递低模贴合位移，沿用原蒙皮与运动颜色。开拓者包体再通过 `pad_surface.py` 限制下袋压缩，外侧拉链保留原形。贴背点、悬索和包体支承范围随对应部件调整。
5. Material Maker 1.8 的织纹节点生成共享法线图。6 个独立背带材质沿用原颜色与运动连接，保留纹理采样和编译记录，见 [surfaces.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/R1/surfaces.json)。90 个单独包壳有四档几何。保留已有有效远景。部分原单层轻量背带仍用单层。
6. [完整回读](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/After/audit.json)记录输入和重开后的骨架、材质、顶点、三角面、无效法线、未绑定权重和退化面。`seams.py` 反向核对 [原有顶点](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/After/corners.json) 与各通道遮罩，`distance_edges.py` 处理减面后的新退化面，`reindex.py` 修复旧登山包远景共享点号冲突。
7. [组件回执](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/After/native_contacts.json)覆盖 210 条成套及备用装配和 14 个未知上衣回退。逐个姿势、逐档测量见 [修前](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Before/Measurements/) 和 [修后](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/After/Measurements/)。超过 2 毫米的负间隙用于筛查穿入。腰带和背包同穿的投影重叠另以 1 厘米筛查深重叠。轮廓、透空饰件和侧面投影可产生候选点。肩顶用[独立的三维最近表面测量](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Compare/saddles.json)复核。层级不足四档的部件按最后一档取样。
8. 图组单项含正面、背面和蹲姿。每套每种身体另选一组同穿视角，含远景。四款腰带与七款背包的全部组合采用数值测量。图像为后台 UE 录制的固定姿势。未进行 PIE、实时布料长时间运动、网络客户端或打包性能验收。

## 接入、存储和恢复

- 包根为 `/Game/Characters/ModularOutfit20260924/BeltAtelier20261216/Carry20261226/R1` 及 `/Game/Characters/BackpackFit20261024/Carry20261226/R1`。以 [正式引用](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/After/inventory.json) 为准。`R1/jobs.json` 叠加 `R1/replacements.json` 表示最终配方，不能仅按制作目录总文件数统计，试制和被替换件均未挂到正式表。
- 新建时 F 盘可用容量不足。本批两处网格、织物源与审图的 After、Compare 路径均由原正式入口联接到 [D 盘数据目录](D:/FPS3D/FPSGAMEData/)，具体映射见 [locations.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/locations.json)。恢复及备份须覆盖该目录的真实文件。修前图与生产回执留在 F 盘。工程入口和包名不改。
- `Content/ColdSteelData` 下 `player_body.json` 只通过 `Tools/PlayerBody/config_transaction.py` 写入。另两张表为 `modular_outfits.json`、`items.json`。核对[首轮事务](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/After/PreDistance/published.json)、[后续事务](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Finish/published.json)和[中远景和外袋增量](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Finish/incremental.json)。另见[箭尖校准](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Finish/arrows.json)、[箭袋最终增量](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Holster/incremental.json)和[最终入口](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/After/published.json)。合并后的逐字段旧值、新值在 [changes.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/After/changes.json)。`After/BeforePublish` 仅用于历史比对。
- 恢复指定装备时，先确认现值仍等于该条新值、原始包散列仍匹配。只恢复同一款的世界、本人、刚体及运动关联字段。若旧值为空且原来没有这个键，按新增映射审阅并通过项目允许的字段操作恢复，禁止整表覆盖。保留其他工作和所有原始包。重建受影响的 `Tools/BackpackFit/fit_registry.json` 依赖指纹，历史记录见 `After/BackpackFit`。
- [最终归档清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/Carry/Cloth/source.json)指向压缩的逐顶点修形与补面数据、动作矩阵、原始裁片和缝制工程。`archive.py restore` 校验文件后仅补回缺失的本批工作数据。重做时使用独立版本，不覆盖现有保存包。


## 实测说明

近景对身体的负间隙比例按对应位置的有效采样点计算。每个格子按修前到修后的顺序列出。新旧版局部轮廓不同，采样数量随之变化。

| 位置 | 参考姿势 | 持枪 | 下蹲 |
| --- | --- | --- | --- |
| 整圈腰带 | 1.853% → 0.019% | 2.545% → 0.058% | 2.417% → 0.454% |
| 胸背带 | 43.002% → 0.658% | 42.482% → 1.246% | 40.597% → 3.240% |
| 肩顶 | 56.912% → 1.531% | 41.466% → 1.254% | 66.982% → 5.959% |
| 背垫 | 31.673% → 0.842% | 25.340% → 0.800% | 22.014% → 1.765% |

- 728 种同时穿戴配对按参考、持枪、下蹲各取 4 个层级，共计 8,736 组。最终 23,706,977 个有效投影样本中，3,234 个超过 2 毫米，3 个超过 1 厘米。3 个深重叠样本都在女荒原盗贼射手的破阵腰带和特勤背包的低模上。逐条求交后，各层之间最小间隙分别为 2.31、6.54、6.80 毫米，见[深重叠射线复核](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Compare/deep.json)。未把其他候选点判定为零穿模。
- 背带移出服装后，肩顶按单轴测得的外侧空隙也会增大。另按肩顶内缘到三角面采样云的三维最近距离复核，三个姿势下横截面间隙超过 3 厘米的比例分别为 0%、0.428%、0.017%。下蹲时仍有局部压入和离身。包体外侧容积、扣件与悬挂端留有空间。
- 箭袋按 22 份实际独立版型分别取 3 档、3 姿势和 5 支木箭，每支取内衬 100 个截面。按箭头及箭杆投影包络，实测[最小侧向净空](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Holster/shaft_clearance.json)约 2.69 毫米，最低箭尖距内底 11.2 毫米。袋身和箭阵列一起转动。蹲姿下前臂与箭杆、袋体的最近采样距离分别为 4.74、1.99 厘米。木箭与 7 款背包在三姿势下的[最近采样距离](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Holster/forearms.json)约 1.14 厘米。复做见 `arrows.py`、`select_seat.py`、`holster.py` 和 `holster_pass.ps1`。最终包在 `R1/Holster`，`R1/Seat` 仅是固定角度试制。
- 独立展示件在同样的灯光和机位下关闭距离场、光追可见与额外投影，最终两版采用 `Product` 子目录。实际穿戴仍用原场景渲染。现代战术组曾有毛发缓存读取错误，最终采用无此错误的 `ModernRefresh` 重拍结果。
- 蓝色法师女角色髋侧（已归档）在腰带下方有一处暗斑。修前同角度（已归档）及换用不同腰带时均可见。此处位于袍裙，未修改原法袍和布料解算。
