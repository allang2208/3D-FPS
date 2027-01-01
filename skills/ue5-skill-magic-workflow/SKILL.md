---

name: ue5-skill-magic-workflow

description: 开发和迁移 FPSGAME 的主动、被动技能与魔法，贯通技能数据、修炼存档、快捷栏、动作占用、施法手势和 Niagara 特效。火球 V3 是已获用户认可的左手施法基线；手臂蒙皮细节转手臂技能，面板细节转冷钢 UI 技能。

---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

技能树（习得、前置、存档迁移、施放拦截）、子专精（全 17 魔法 + 元素箭专精标准、`exclusiveGroup` 双核心互斥、冷钢图标、联机单调回蓝/回体与客机回涌脏标、三元单箭融合与火焰箭体积活火预算）及全魔法数值底线/文案标准/DSH 批处理合入护栏，读取 [技能树与子专精](references/skill-tree-and-specializations.md)；新增技能要同时登记 `Content/ColdSteelData/skill-tree.json` 与 `ColdSteelDevelopmentTools.cpp`。 为什么：「技能树与子专精」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

弓专属技能的搭箭、持续费用、元素 CD、标记及队友表现，读取 [弓系准备技能](references/bow-prepared-skills.md)。 为什么：「弓系准备技能」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

范围、连锁技能被栏杆或镂空障碍误挡时，读取[范围与连锁遮挡](references/area-skill-occlusion.md)。 为什么：「范围与连锁遮挡」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

共用流程读取仓库发布快照：[ue5-skill-magic-workflow](../_shared/ue5-skill-magic-workflow/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

- 雷暴领域当前法杖门槛、等级范围、室内落雷与密云作者见 [领域落雷与蓄力贯穿](references/electric-magic-migration.md) 顶部规则；覆盖旧的空手释放说明。 为什么：「领域落雷与蓄力贯穿」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 持法杖左键统一发射快捷键/轮盘积蓄魔法、右键纯归副手与预览归属防卡死，读取 [持法杖左键统一发射与轮盘防线](references/staff-cast-left-click-and-wheel.md)。 为什么：左键与快捷栏共享预览和实体占用状态，集中约定可避免跨入口抢占与空轮盘误挥杖。
- 2K 4 通道矢量法阵（`never_stream` / 径向分带随层辉光 / 3D 视差实测缩放 / 暴风雪台风眼悬挂定位与无头 D3D12 截帧）、UE 5.8 寒冰晶柱/粒子避坑（`DepthFade` `'Opacity'` 引脚、ISM 标志与无锁新建版本）、写实火焰体积云/热油同源火海/洁净 1P 龙息、终极雷狱 4K SDF 符文/顶口云眼衔接/流式显存与专用服短路，以及**魔法阵恒速防甩尾（严禁 `Time * varying`）、Substrate 贴花/加法预乘与动态 VFX 组件卫生/联机预测去重**，读取 [矢量法阵与写实寒冰 VFX 规范](references/arcane-circle-and-frost-vfx.md)。 为什么：贴图流送、引脚名错连、时变相乘甩尾、云底遮挡、单位半径误判与顶口虹膜环穿帮均会导致首帧发糊、法阵突发闪动、显存常驻膨胀、灰方块粒子或法阵/光柱穿帮。

## 上挑强制击飞

上挑（2026-10-15）：双手剑／双手锤共用 `ColdSteelSkillModel::ApplySkillWeaponHit`，伤害与削韧结算后对 `swordUppercut` 调用 `ReceiveForcedLaunch`。普通怪物直接可击飞；有韧性条的精英、领主和首领仅 `Broken` 阶段可击飞，当次破韧立即生效。不要在武器局部命中重复追加普通推退。说明同步技能数据与详情页；工程记录 `Docs/Skills/uppercut-forced-launch-20261015.md`，未实机测试。 为什么：伤害、破韧和强制击飞必须按同一结算顺序执行，避免追加重复推退。

## 魔法书专注与施法快照

- 法杖＋副手书的施法加速、减耗、受击扣魔及影子档案事务，读取[副手魔法书](../ue5-weapon-workflow/references/spellbook-focus-and-publication.md)。派生电系法术只应用一次专注；客户端反应与服务器扣魔通过轮次和累计记录衔接。 为什么：「副手魔法书」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 持续魔法联机

暴风雪自 2026-10-14 起是必须当前装备法杖的高级魔法；施法门槛、切杖退蓝及快捷槽提示读取 [暴风雪迁移](references/blizzard-migration.md) 顶部规则，覆盖历史“无需法杖”。 为什么：「暴风雪迁移」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

龙息、雷暴领域和暴风雪的施法编号、预测回执、异步表现、奖励档案及离场结算，读取 [持续魔法的联机状态与收尾](references/persistent-magic-network.md)。 为什么：「持续魔法的联机状态与收尾」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 已学技能后台准备

新增或替换技能资产时维护 `PlayerSkillAssets.cpp` 与 Gather/ExtraPaths；`TransitLoadingSubsystem` 在加载遮罩退出、场景可操作后推进 `FPlayerSkillPreparation`。保留已学战技、魔法顺序、引用去重、取消与新学技能追加；不把 Niagara、ShaderMap 或 PSO 就绪作为进场条件。为什么：当前 `TransitLoadingSubsystem.cpp` 的后台分支在没有 View 且地图加载结束后启动，旧“全部技能预载后释放输入”会重新引入进场卡住。

### 全已学技能的后台准备补全（2026-10-15）

用户进一步要求排查其他战技/魔法的首用加载。继续先放行场景，再按目录顺序准备已学战技、魔法；当前实现允许在后台逐资产进行非强制 Niagara 编译、PSO、隐藏预备实例、音效 Prime 和组件绑定，每帧一个新操作、等待有上限，绝不作为进入条件。玩家技能 BeginPlay 使用 PlayerSkillAssets::Defer 注册资源回调，由同一队列接入；新增/覆写软引用同时列入 Gather/ExtraPaths。新学技能自动追加，普通属性变化不复制全背包或重复预载。龙息复用自己的实际流体实例，战锤分帧预建实际撞击池；普通 Niagara 使用隐藏代表实例提前准备共享脚本/管线，不宣称每次施法的组件分配都消失。参见 Docs/Skills/learned-skill-background-audit-20261015.md 与 PlayerSkillRenderPreparation.*。该规则覆盖旧的“后台队列完全不做渲染准备”；进场非阻塞规则不变。 为什么：共享顺序队列避免重复预载，限额与超时防止可选渲染准备阻塞玩家进场。

### 冷资源的待提交编译不能当作已在编译（2026-10-15）

龙息用户实测持续“火焰准备中”，原因是 UE 5.8 的 `HasOutstandingCompilationRequests(true)` 包含 `NeedsRequestCompile()`；不能因此只执行 `PollForCompilationComplete(false)`，否则请求从未真正提交。技能后台准备改用 `PollForCompilationComplete(true)`，只提交待处理的非强制请求，并按帧轮询，不能改成运行时 `WaitForCompilationComplete` 或进场等待。适用于龙息拥有者实例和通用技能渲染准备；后台顺序、逐项超时与场景放行保持。直接证据及会话接入记录见工程 `Docs/Skills/dragon-first-cast-preparation-20261015.md` 顶部。本次不更改 R6 火焰外观。 为什么：异步资产和实际渲染准备是不同阶段，既要保持场景放行，也要让首次使用获得可用资源。

### 首次火焰必须包含实际绘制材质准备（2026-10-15 实测）

重新进入游戏的真实画面曾出现：Niagara/GPU 实例已就绪且扣蓝正常，但首次火焰仍缺失。龙息预热使用可参与渲染的组件，同时将 Strength 置零，使发光、密度和温度消光均不可见；按帧等待实际 MI/MID 对应的 ShaderMap、编译与 PSO 可用，再暂停隐藏驻留。不能只看系统实例，也不能拿未使用的基材 ShaderMap 当作实例材质状态。准备不得加入进场放行条件或同步等待。R6 外观与玩法保持；本轮验证源和截图见 `Docs/Skills/dragon-first-cast-regression-20261015.md`。 为什么：异步资产和实际渲染准备是不同阶段，既要保持场景放行，也要让首次使用获得可用资源。

- [坚冰铠甲表现与联机](references/ice-armor-presentation.md)：2026-10-18 本轮实现经验与恢复边界，按问题读取；不授权自动测试。 为什么：「坚冰铠甲表现与联机」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 地面魔法的范围合同

陨星准备卡住、范围预览拖动、斜坡判定、起手锁点及提前销毁结算，读取 [地面魔法的预览、范围与锁点](references/meteor-ground-contract.md)。 为什么：「地面魔法的预览、范围与锁点」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

装备近战体力／施法法力减耗、强化与聚能叠加，读取 [资源费用乘区与最低费用](../ue5-item-asset-workflow/references/resource-cost-multipliers.md)；同件加法、跨件乘法，最终保留正基础费用的 20%，执行与预览共用。 为什么：「资源费用乘区与最低费用」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

涉及武器附着火焰与迅捷电环时，读取 [武器附着火焰与迅捷电环](references/weapon-attached-buffs.md)。 为什么：「武器附着火焰与迅捷电环」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 连段武技与跳跃落地时钟

连斩分段、命中停帧、第三人称同步，以及跃击标准腾空与深落差衔接，读取 [武技动作与权威时钟](references/martial-action-clocks.md)。 为什么：「武技动作与权威时钟」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
