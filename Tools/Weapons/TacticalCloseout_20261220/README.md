# 武器导轨、战术挂件与人体工学握把 · 2026-12-20 收尾审计

已完成本轮源码修复、编辑器目标编译和 5 份原厂枪身的远景 LOD 发布。联机结论来自源码、目录和资源检查。未启动交互 UE、单机游戏、PIE、独立服务器、多客户端、丢包模拟或 GPU 采样。AKM 原厂与传说改造暂停，火长矛仅保留 R24 设计稿，魔晶护盾未继续制作。

[逐包 CSV](资产明细.csv) · [完整读回](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/final-readback.json) · [挂件及握把路由](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/routes.json) · [编译回执](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/compile.json) · [发布与恢复清单](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/installed.json)

## 交付范围

- [战术挂件规范](../../../skills/_shared/ue5-weapon-workflow/references/tactical-devices.md) 和工程入口、个人维护源均更新。覆盖先选实际枪身、直接替换原底座、留出活动部件空间、握姿、发光轴、旧档、联机与性能。B 款切角字、红色 RL-01、赐福 BL-01、FL-01 手电沿用已有资产。此次没有重新评定外观或调整武器数值。
- M4A1 三款右侧单挂。HK416 原厂双挂，寂静猎手右侧、液压重锤底部单挂。191 散热鳞甲、A762 魔力紫水晶改底部单挂，另四款双挂。ASH-12 原厂及蚀日双侧，蔷薇线侧挂加前底挂。M16 三款保留底部单挂。18 个枪身共 26 个挂位。按代码中的包名和枢轴表逐项核对 78 个组合，复用 59 份静态网格，均有非重合 Emitter、AimGuide。这个数量不含低优先级供体、其他枪系或图标。
- 人体工学握把名称对应 16 款枪，四指 R2 表覆盖 30 个枪身，含 M16 三种独立顶座。原物品 ID 保持 angled_foregrip。M4 能量加速现役 R6 保留 R5 外观，实读 96,987 / 53,325 / 26,655 / 13,318 三角面，12 个材质槽。此轮未重烘焙。
- 依赖 12 份发布回执和当前装配目录，394 个包包括 353 份网格、28 张贴图及 13 个材质。包括旧版、供体和关联原厂枪身，不能把各包成本相加当作一帧的成本。未覆盖全项目无关武器与通用引擎资源。

## 联机修复与证据

| 路径 | 问题与处置 |
|---|---|
| [配件清单](../../../Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp) | 服务器可能只收到最终配装，创建顺序与客户端不同。对六枪系按资源、挂点和战术槽身份稳定排序，排除已卸握把。仅在清单变化时要求及时复制，避免静止切换手电时延迟。 |
| [挂件组件](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) | 卸件清空网格与材质。专服保留装配身份，关闭挂件表现 Tick 和出光原语。光点、光束、手电按种类创建，远端手电补死亡、工作台、翻越和攀爬门控。第一人称设备及光束、光点不加入光追场景，第三人称副本仍负责世界外观。 |
| [枪身切换](../../../Source/FPSGAME/FPSGAMECharacterProfile.cpp) | M16 与 HK416 保留同一握把 ID 切换枪身时强制重选顶座。M4 与 HK416 对照实际枪身处理重建，挂件或握把变化触发装备刷新。 |
| [存档和工单](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) | 单挂规则统一覆盖两款 HK416、191 散热鳞甲、A762 魔力紫水晶。主槽优先，副槽单装时迁移，保留旧副槽付费记录及调试标记。按枪身强制迁移已解锁挂件不重复计费。永久单挂的旧副槽归并主槽。 |
| [服务端工单（定向补丁）](../../../Docs/Publication/TacticalRelease_20261220/Integration/03-GunsmithSystem.patch) | 核对已有角色身份、影子档案、商人、组合归一化、项目锁、报价和变更行数的服务端复算路径，未改变游戏货币与伤害规则。 |
| [落点](../../../Source/FPSGAME/Characters/FPSPlayerBodyLaser.cpp) 和 [身体快照](../../../Source/FPSGAME/Characters/FPSPlayerBodyNetwork.cpp) | 沿实际枪身出光轴，本地命中仅用于表现。服务端按实例、布局、配件序号、范围和法线筛选落点。远端使用共享落点，独立裁剪光束，超过 0.6 秒失效。晚进和相关性重入依赖现有装备及身体状态复制。仍需真实多人确认先后顺序及丢包表现。 |

## LOD、材质与性能

手持网格全部 Nanite 关闭。依据[项目决策规则](../../../skills/_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md)，这些部件随骨移动、需要第一人称细节与第三人称分级，部分带透明镜片或手臂修形。保留传统 LOD。射线追踪资产支持标记已开，实际是否参与光追还取决于组件可见性。335 份静态网格都没有简单碰撞体，也未启用 CPU 访问，未发现空材质槽。碰撞数据仍可存在包内，不能据此声称物理开销为零。全部 28 张本批贴图为 4096×4096、可流送、未禁用 mip。FL-01 镜片为半透明。

| 这次新增远景层级的原厂枪身 | LOD0 | LOD1 | LOD2 | LOD3 | 修形数量 |
|---|---:|---:|---:|---:|---:|
| M4A1 | 60,409 | 25,975 | 12,986 | 6,493 | 81 |
| HK416 | 1,001,764 | 430,758 | 215,378 | 107,688 | 49 |
| QBZ-191 | 141,771 | 60,883 | 30,404 | 15,165 | 66 |
| ASH-12 | 78,318 | 33,676 | 16,838 | 8,418 | 64 |
| M16A2 | 72,857 | 31,327 | 15,663 | 7,831 | 72 |

- 5 份补齐后，18 份枪身均为四级。335 份静态网格中，186 份四级、145 份三级，旧 DualFit 的 HK416 与 QBZ191 手电各两份仅一级，已由 FL-01 替代，保留作供体。旧 Wrap R2 的 51 份独立夹板不再挂载，仍在宽泛 Cook 目录内，未擅自删除或更改打包边界。
- 近景不减面。原厂 HK416 仍约 100 万面，液压重锤、寂静猎手约 77 万和 72 万面，蚀日和蔷薇线均超 54 万面。远景 LOD 能降低三角面预算，无法推断近景、双手电动态阴影、多人同屏或材质耗时。五个包与新增策略相对原包增加约 123.60 MiB，换取远景和隐藏投影副本的低面层级。
- 第一次 LOD 制作时错误地在渲染副本调用骨骼查询，诊断报错。已修正脚本，另起隔离进程从源网格查骨架，从渲染数据读各级面数，核对原有骨架、修形名、材质及 LOD0 面数和顶点数，独立读回正常后才发布。原隔离普查按正式包哈希复制，首批只复制渲染依赖，原始 JSON 中空缺的骨架路径由正式包注册表和实际骨架包补全。五份写入对象另有完整依赖与独立读回。
- [制作后重新读回](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/confirmed.json) · [原始包标签](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/saved_tags.json) · [更新后包标签](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/after_tags.json)。首次制作回执的 levels 第三个值为当时错误的统计列，不代表骨架数量。以 confirmed.json 中的 bones 为准。

## 后续变化与保留

- 审计期间另有 7 个 S12K 包发生变化，已按新哈希独立读回当前 6 份灯和镭射及 1 份握把。均为四级，已合并入 CSV。新旧输入保留作版本对照，不覆盖并行修改。[S12K 读回](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/latest_read.jsonl)
- 只清退两个隔离宿主里与复制前 SHA-256 和正式内容同时一致的输入副本，共 1,182 份，文件字节合计 4,632,150,119。未计算物理磁盘可用量变化。差异版本、归档、复用源、共享缓存和旧版游戏包保留。[副本清退与补回路径](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/retirement.json)
- 不同版本下的源码和工程状态按 2026-12-20 本次编译时点记录。后续并行改动不在本次构建结论内。只宣称本批四份源码时间检查通过。

## 恢复与验证边界

[Before](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/Before/) 保存更新前的五个包、四个源码与技能文档，[Release](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/Release/) 保存更新副本、[补丁](F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220/Release/source.patch)、脚本及日志。恢复时对照 installed.json 的前后 SHA-256，仅恢复目标枪身，保留后续改动。共用策略资产位于 /Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD。后续重导入如果替换整个骨骼包，务必保留该策略，按 lod_ue.py 在独立副本只补缺少的层级，并通过 confirm_ue.py 读回。

FPSGAMEEditor Win64 Development 已构建成功，四份源文件与本批对象时间一致，未编独立游戏。重点实机场景为双槽只装副件后换单挂枪身、两名玩家按相反顺序装配加晚进入、贴墙与翻越时远端光束和灯、换枪身不换握把时的四指回握。
