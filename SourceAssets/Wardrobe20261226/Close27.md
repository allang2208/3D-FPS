# 密陵守卫与全套装 · Close27

> [本批清退与恢复](Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

> 后续版本见 [Hand27](Hand27.md)。下文保留 Close27 当时的结果。原先保留的 14 份单档背带已有三级替代包，18 个独立展示模型也已更新，相关散列与回退位置以 Hand27 清单为准。

2026-12-27　[生产索引](../../Docs/Production/README.md) · [正式模型总表](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/meshes.csv) · [审查汇总](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/summary.json) · [发布与恢复清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/applied.json)

本轮接续 [Release](README.md)、[Carry](Carry.md) 和 [Contact27](Contact27.md)。正式包沿用原名。旧版报告、散列和机位图代表各自的生成时间，重建与恢复以当前清单为准。

## 联机与制作

- [UDP 主机结果](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/Network/20261227-162912/ue_special_duty_backpack/host.json)记录 14 个换装阶段和一次同档重连，15 项全部通过。其中 12 项包含晚加入旁观者，重生 2 次。主客机交换男女体型，换穿密陵守卫胸铠、蓝色法师袍、破阵近战腰带、特勤重载远征背包和重装远征背包。核对访客权威档、复制槽、背带跟随、腰带世界模型、独立包体与重力。四个进程日志均记录 PktLag 60、PktLoss 3，使用回环地址和独立测试档。
- 早期批次曾因内存、旁观端冷启动及初始弓回包占位中断或失败。检查工具保留初始弓并给腰带预留可同时放下的 3×2 空位，按阶段计时，旁观回执跟随角色实例。未改动背包容量、发放规则或正常玩家的库存布局。[最终检查范围与构建信息](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/network.json)记录实际进程、文件和测试边界。
- [背包组件](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/native_contacts.json)与[生命周期](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/native_lifecycle.json)各 210 条。两种体型各含默认、13 套上衣与炭灰毛衣，7 种背包。移动校正、瞬移复位、卸下、重绑和重力停稳均通过。组件检查是无界面独立用例，不能推断 210 条均实跑过网络。
- [容量和旧布局迁移](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/capacity_checks.txt)用合成数据通过 111 项。[装备与裁缝](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/tailor.txt)通过 1,881 项，包括访客工单扣料、评分、拒绝异常轨迹与旧票、满包保留、重复领取、品质和序列化。核实 13 套图纸、65 个分件配方和上轮登记的 128 个跨页资源，密陵守卫有 1 张总览及 5 张分件图。
- 专服跳过身体视觉预加载，继续使用原有角色装备与权威结算。穿戴只取当前体型、上衣对应的背带和包体。展示源由图标系统独立载入，保留仅有静态网格的老配方。监听主机按最近的已渲染视角评估远端背包休眠。210 个工况逐项累加的预载路径数从 600 降至 330，重力场和选中模型一致。该差值不能直接换算为显存或帧率。

## 模型和运行开销

[正式回读](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/final.json)覆盖 1,657 份网格、5,023 档。1,653 份来自现行套装、挂件和直接依赖，另补入 4 份密陵腿甲与炭灰毛衣混搭模型。UE 5.8 逐包读取 Nanite、渲染顶点、材质及碰撞。各级几何用同散列的 UE 导出数据，新包重新读取并和隔离副本比对。116 份较上轮不同的手部资产与 [LOD6 回执](F:/FPSGAMEData/ArtProduction/Characters/BareSkinV10_20261226/ActionAudit/LOD6/published.json)一致，保留更新。

| 分类 | 数量 | 处理 |
| --- | ---: | --- |
| 骨骼网格 | 1,459 | 保持非 Nanite。1,441 份为 3 档，1 份为 4 档。17 份保留单档，包括 14 份接触风险背带、共用脸部、弓手臂基底和马匹。 |
| 普通静态网格 | 194 | 86 份为 3 档，103 份为 4 档。保留单档的 5 份为 4 个展示源和 186 面木箭。拾取物使用独立物理体，背包可视挂件关闭碰撞。 |
| Nanite 静态网格 | 4 | 行军背包及登山包的静态源和展示件。保留现有开关，修复 5 份行军背包母材质的 Nanite 用途，冷启动确认全部槽支持。统计表列的是实际回退网格面数。 |

密陵守卫五件世界网格的近中远景合计，男为 131,631 / 79,862 / 46,317 面，女为 133,935 / 81,526 / 47,469 面，不含身体、武器、毛发或背包。13 套 × 男女 × 24 个第一人称配置的 624 组[袖子及手套绑定](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/rigs.json)都为三级，未重拍第一人称画面。

- 106 份背带补为三级，近景合计 1,393,026 面不变。中景 1,149,456 → 718,928 面，远景 1,149,456 → 315,630 面，分别减少 37.45% 和 72.54%。总量以请求级别超出原始档数时取末级计算，统计包含互斥版本。14 份试制远景的穿入比例或深度增加，保留原件。见[试制选择](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/decision.json)和[复测](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/contact.json)。
- 工装裤、靴子拾取件补为三级。男炭灰毛衣配密陵腿甲时，本人模型由 20,005 / 25,490 / 25,490 改为 20,005 / 9,401 / 4,701，世界模型由三档各 18,491 改为 18,491 / 8,689 / 4,345。近景位置、拓扑、UV、法线和权重一致。
- 关联 [461 个材质及实例](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/materials.csv)与 [979 张贴图](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/textures.csv)。6 张 8K 来源均已限制至 1K 或 2K。12 张禁止流送，其中 3 张 2K 为战术背心面料，其他为 1K。沿用原有防模糊处理。两份较重的单级背包展示源仍为 829,530 和 192,294 面，现已从穿戴请求中分离。

## 恢复与边界

1. [工序](../../Tools/GarmentLab/Wardrobe20261226/Carry/)中 close_manifest.py、close_read.py、close_cold.py 分别记录现行输入、原始读取和变更后复核。重导背带后先恢复腰封、蒙皮及受力补丁，再按 close_private.ps1、close_verify.py 和 close_contact.py 的顺序在隔离目录试制，使用新的散列清单。不得把旧的顶点补丁直接叠加到已减面版本。
2. [本批正式变更](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/applied.json)共 115 包，含 110 个模型、5 个母材质。文件内给出每一份的原始备份、原始和最终散列、物理位置与字节数。另见[原 151 份映射](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/chain151.json)和[106 条背包登记](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/BackpackFit/affected.json)。回退前仅匹配最终散列的包可取对应 Before 文件，登记也只还原匹配 replacement 的签名。遇到后续修改保留现场。
3. [打包清单](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Close27/cook.json)依据 UE 包依赖、源码、配置和服装表交叉筛选。DefaultGame.ini 的 WardrobeClose27 块排除 34 个整目录、110 份停用模型，编辑器源文件合计 3,235,216,509 字节。保留所有旧包和[目录清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Close27/archive.json)，未删除，实际释放 0 字节。恢复旧配方前同步解除对应目录的打包排除。混合目录、领主和有引用的资产均保留，未执行打包或新建 Y 盘快照。
4. FPSGAMEEditor Win64 Development 构建成功，联机实测 DLL 时间为 2026-12-27 16:28:59，修改单元无过期项。执行了无界面本机 UDP 多人检查和 UE 命令行检查。未运行交互式 UE、PIE、专用服、公网、GPU 帧耗采样或联网裁缝实操。名义层级、纹理大小和磁盘字节均不能直接代表实际帧耗。
