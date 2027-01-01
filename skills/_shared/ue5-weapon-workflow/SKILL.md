---

name: ue5-weapon-workflow

description: 开发和维护 UE5 枪械与近战武器，包括双手剑、轻重攻击、连击、突刺、格挡、第一人称弓与可替换部件表（弓体／弓弦／箭台按槽名改造），以及新枪与手模接入、枪匠配件、ADS、机械部件、音效、武器数据与装备存档闭环。用于 FPSGAME 的武器标准工作流；手臂姿态与换弹精修转 ue5-fps-arms-animation。

---

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 以含 `FPSGAME.uproject` 的当前工程根为准，先读 `Docs/Production/README.md` 和 `WORKFLOW.md` 第 4.1 节。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**FPSGAME · 新增武器或修改武器特质、简介与浮窗**　先读[装备浮窗标准第 12 节](../../../Docs/UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情)。武器「特殊性质」只列非空蓝色 `special`，不凑条数，不列常规参数和改造槽位。字段分工见[武器说明与特殊性质](references/weapon-copy-and-traits.md)。

725 和通用 QR 配枪先读[折枪、独立低模、接座和联机扣弹](../../ue5-weapon-workflow/references/over-under-and-common-stock.md)。新型号沿用 Competition_R1 的共享主体，保留各枪自己的连接件。

### 导轨与战术挂件 · R3 一体式夹爪

- 新镜体替换、镜座重建、开镜挂点与观察端分级见[瞄具与镜座](references/cross-weapon-optics.md)。甩匣交接见[物理弹匣](references/dropped-magazines-and-4k-drum-pbr.md)，左轮合轮及弹壳声见[左轮机构](references/revolver-mechanical-binding.md)。

枪身换装、两款镭射、手电、单双挂迁移、前握把或联机落点，先读[导轨与战术挂件 R3](references/tactical-devices.md)，再按需要读[配件标准](references/attachment-standard.md)。保留受控枪身与现有动作时钟。

### 手枪换弹、双持和联机表现

- 接住旧匣的双手动作不再生成物理落匣。独立手允许同时换弹，以枪械实例、左右手和本次换弹记录释放。第一、第三人称共用记录，独立控制器运行时跳过通用单持掉匣。切枪后丢弃旧实例事件，晚加入只还原当前姿势。落匣只作本地表现，专服跳过物理与声音加载，弹药由服务端结算。
- 快速近战的接触探针和命中物品必须指向同一只手，同型号也按实例区分。客户端可预测接触表现，服务端按动作序号和目标去重。远端沿用原动作倍率，装配与开火消息乱序时只对同实例做有时限的重试。收尾与震动结束后停止额外镜头刷新。
- 每发读取当前槽位时用 ProfileView()，仅在确实需要独立历史数据时复制 Snapshot()。换弹开始时缓存当前弹匣，动作开始和结束时更新片段标志。以实际装备切换为失效边界。

处理此类功能时，参见 [模块化枪身、动态附件和背包图的衔接检查](references/modular-receiver-state.md)。

全枪械零显存物理残留弹匣（`WeaponMagazineDrop`）与跨 6 支步枪共享双 4K PBR 弹鼓（`DrumV2_MW19`）规范，参见 [全枪械物理残留弹匣与共享双 4K PBR 跨步枪弹鼓规范](references/dropped-magazines-and-4k-drum-pbr.md)。

弓的节拍/穿心箭、元素箭与箭雨准备、照明箭以及队友搭箭特效，读取 [弓系准备技能](../ue5-skill-magic-workflow/references/bow-prepared-skills.md)。

- **2026-10-27 优先规则**：浮窗、改造栏与数值交付统一写 `暴击率+10%`、`暴击伤害+10%`，不用中文百分比单位；按[百分比显示规则](../ue5-ui-umg-slate/references/percentage-display.md)执行，覆盖旧显示写法，保留实际公式。 原因：派生值需要从同一基础和乘区计算，复用已经缩放的结果会重复应用加成。



- 新增或修改武器／配件介绍，先读 [详情与介绍编写标准（2026-10-09）](references/attachment-detail-presentation.md)：只列直接属性；攻击分段、附加伤害拆分与派生值默认不列，总览也不保留，仅按用户明确要求例外；独立机制简述，外观不复述数值；区分改造台绿色特效、物品浮窗整行说明及武器背景介绍。 原因：同一个数值在不同区域重复或换口径展示会产生歧义，详情需要保留明确的数据来源。

- 东方重剑的刃根、符文贴图、贴地阵法、护手释放与挂饰接口，读取 [东方重剑、符文与护手制作经验](references/eastern-sword-runes.md)；保留认可原图，按活动依赖归档旧版。




- 弓的箭种模型、R 轮盘、弹药袋、1.5 倍系数迁移及命中回收，读取 [弓箭种、数值与回收](references/bow-arrow-ammunition.md)。



## 执行约定

遵守用户全局规则：后台制作、不主动测试、不跨对话协调。涉及 UE 构建或资产操作时，按需读取[后台开发与接入规则](../ue5-auto-assistant/references/editor-open-development.md)；已读则复用。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。

## FPSGAME 性能开发约束（2026-09-23）



接入武器、配件、伤害面板或背包图标时，读取 [性能开发约束](../ue5-performance-packaging/references/fpsgame-performance-development.md) 的属性缓存、材质用途和图标部分。展示资源按配方异步准备，保留有界重试、缓存及目录图回退；静态附件材质不要错误继承骨骼用途。 原因：渲染宿主需要对应材质编译变体，缺少用途标记会回落到默认材质。



# UE5 武器标准工作流



## 统一模型生成入口（2026-09-13）



新制枪械或改造配件的参考图、三视图、5080 生成、候选选择、高低模及接口适配，先用 [通用模型生成工作流](../asset-model-workflow/SKILL.md)，再按本技能接续机械分件、枪匠、手模和游戏接入。按真实连接面装配，不以整体包围盒代替挂点。





本 FPS 项目于 2026-09-10 全面转向 UE5，当前本地宿主为 `D:/FPS3D/FPSGAME/FPSGAME.uproject`（已验证 UE 5.8.2）。Git 远端 `3D-FPS` 的 main 已以根目录 `FPSGAME.uproject` / `Source` 发布 UE5 当前源码；本地 Git 根目录就是 `D:/FPS3D/FPSGAME`，在这里开发；提交、推送及目标分支按本次用户授权和当前仓库状态决定；E 盘旧仓库与发布副本已归档，不再作为同步入口。默认新功能落在 UE 工程。用户明确要求维护旧原型时才使用 Godot 实现。此选择不改变其他项目的引擎。原因：工程归属决定实现入口，旧参考和历史发布记录不能替代当前项目及发布授权。



## 按任务读取

- M870 的泵动中断、ADS 保持、枪托近战权威、通用配件衔接及图标手臂剔除：[M870 泵动枪接入](references/m870-pump-integration.md)。按武器实例维护机械状态，区分离线权威检查与真实联机。



- 传说后缀「苍龙」V10（2026-10-07 用户确认特效合格、范围成功）：九次充能／30 秒、斩击类延伸到爪尖约 15.6 m、世界空间双爪、自定义深度自遮挡、裂空式爪痕、到期／死亡／切换的粒子消散、联机表现同步与服务端伤害复原等可复用做法，以及 V9／V10.1 废案归档：[苍龙现状与做法](references/azure-dragon-pending.md)。



- 传说「庄家」左轮附魔、德州七张取最佳五张概率与位掩码判牌、暴击同花顺兼容选牌、第五次有效命中结算，以及两排七张独立悬浮牌／入选轮廓火焰／英文火焰字效／CC0 高倍笑声：[附魔卷轴接入](references/enchantment-scrolls.md) 的「庄家」案例。



- 左轮更换枪体后机构轴错、弹巢旁残留、子弹入座偏孔或五发容量仍混入六发常量：[左轮机构与膛孔绑定](references/revolver-mechanical-binding.md)。手部握持转手臂技能；RSH 已改双动并获基础握姿认可，配件、五发装填与事务见 [左轮改造接入](references/revolver-accessory-integration.md)。



- 裂角护手改用剑身金属、切武器后独立机瞄悬浮：[护手金属与瞄具生命周期](references/cloven-metal-and-sight-lifecycle.md)。同源金属先适配 UV；附件先确认实际归属，再同步宿主可见性。



- 新增/改版任意武器的动作接入与缩减（枪械、双持手枪、剑、弓、法杖及工具）：[基础动作与作者姿态差量](../ue5-fps-arms-animation/references/weapon-animation-sharing.md)。同轨迹共享序列、相容握姿用差量、已有程序动作继续复用；动作重导入同时重制配置，不把复制 donor 后导出整套序列当作运行缩减完成。 原因：共享动作应复用已有基线及适配差异，复制完整分支会让后续修订失去同一来源。



- 新版改造图标默认使用已认可的金属方框、四角铆钉、内圆环及部件主体；原厂件不加禁止标识。制作、覆盖与接入见 [改造配件图标标准](references/attachment-icons.md)。 原因：图标显示取决于可见轮廓和容器比例，重复边框或留白会缩小有效识别区域。



- 长杖系列、免费六槽改造、主手法杖配副手枪、G 键照明、异步加载及水晶预览缺失：[长杖模块化制作](references/staff-modular-production.md)。真实部件配方与握点合同共用，世界透光和 UI 覆盖率分别处理。



- 普通／消音开火声、连射变体和仅改音色的响度处理，以及换弹机械 cue 序列、录制音预卷补偿、录音里风声／背景音的识别与处理：[枪械音效与消音分支](references/weapon-audio.md)。



- 枪托／握把快速近战的跨枪适配、腕臂和 recover 衔接：[快速近战接触与收势](../ue5-fps-arms-animation/references/quick-melee-contact-recovery.md)。保留命中时钟与技能合同，以各枪当前待机为归位目标。

- 双持手枪快速近战的状态仲裁、单次接触、改造件转枪和腕臂恢复：[双持快速近战](../ue5-fps-arms-animation/references/dual-pistol-quick-melee.md)；双手剑冲刺下砍及竖直冲击：[过顶下砍伸展](../ue5-fps-arms-animation/references/overhead-reach-wrist.md)。



- 近战武器拆分、可替换护手/握把/配重锤、剑身符文与长柄联动：[近战模块化与改造接口](references/modular-melee.md)。

- 原生符文漏色、明灭渐隐、语义色彩、限定改造与旧配置迁移：[剑身符文](references/rune-surfaces.md)。



- 自动连射中断、单持/双持切换、档案刷新和动作状态隔离：[武器状态刷新与输入归属](references/weapon-state-refresh.md)。



- 近战武器、双手剑、轻重攻击、三段连击、突刺和格挡：[近战标准](references/melee.md)。双手动作转手臂技能；未获满意的格挡不能作为成功母版。 原因：格挡动作认可与机制存在是不同事实，未获满意姿态不能成为新动作母版。



- 手枪接入、末发/空仓状态、小型配件或拔枪打断：[手枪标准](references/pistols.md)，从 M1911 案例沉淀，具体尺寸和时长按新枪重新测量。



- 衣物/手套装备的第一人称制作、贴合、袖口及独立换装：[第一人称手套与衣物标准工作流](../ue5-fps-arms-animation/references/first-person-equipment-workflow.md)。按认可的 V9 裸手制作原生骨架派生，复用动作；默认裸手、区域覆盖、装备数据与布料物理边界按该合同接入，测试仅在用户明确要求时执行。 原因：不同武器或角色的参考姿态并不相同，直接套用供体会改变实际接触与变形。



- 准心、散布、后坐力、枪口烟火、曳光、抛壳及表面命中/落血：[Gunplay 与 Niagara 验收](references/gunplay-vfx.md)。



- 新枪、模型/材质、枪匠或瞄具：[接入与装配](references/integration.md)。

- 新枪腰射摆位、批量构图、枪体过后或关键细节出框：[腰射批量标定与配置复用](references/hip-framing-calibration.md)。沿共同开发基准按语义区域与相机投影一次求候选，保存逐枪记录并复用；避免每枪反复试位置，ADS 独立标定。

- 配件图标制作、通用图复用、统一无彩色灰阶、方向统一、单件机瞄或全面图标审计：[改造配件图标标准](references/attachment-icons.md)。通用改造优先引用已有共享金属框图，不为新枪再单独生成；原厂件保留枪型身份。所有武器的分类、原装、改造与拆除图标默认统一灰白色，符文、宝石及发光也去色；保留真实模型、纹理起伏和透明孔洞，状态由界面边框或标记表达。后续直接沿用该规范及其灰阶助手，不再逐件选择配色。 原因：开放结构可能是模型有意保留的接口，自动补面会制造重叠或封死功能开口。

- 模块剑厚度与宝石衔接、共用握柄白膜、选中后模型不变及专属效果范围：[模块剑接口与材质](references/modular-sword-materials.md)。
- 锻钢双手剑的剑身与护手衔接、配重、点按与长按分流、横扫折射和主客机结算，读取[锻钢双手剑的剑身、配重与横扫](references/forged-greatsword-blades-and-pommels.md)。

- 瞄具黑窗、镭射外壳碎光、新壳旧支架残留或热成像模型边界：[瞄具开窗、镭射发光与接口](references/attachment-fit-and-emission.md)。按材质遮罩、真实安装面和功能阶段分别处理。

- 制作或修改改造配件：[改造配件标准](references/attachment-standard.md)，覆盖生成修整、装配、展览、真实包握、换弹回握和游戏验收；2026-09-12 用户确认 VRE 成组抓握迁移成功；握把分支优先复用已接受手型并适配整手与腕臂，小阻手器按用户许可整体包握。配件数值口径、说明分工（描述禁写可推导数字、静态规格数字须注明权威来源、行名与措辞各处统一）与 ADS/握把数值快照见该文档「配件数值与说明分工」；改完跑 `Tools/Weapons/check_attachment_consistency.py` 做离线自检。 原因：可复用制作方法与可分发原始素材是不同权利范围，公开代码不能代替素材授权。

- 在原厂件基础上加长/改造的配件（扩容/加长弹匣、延长枪管、导气管等）：[加长件改造规则](references/extmag-lengthening.md)——按原件曲线坐标延续完整纹路，处理截面差异与 UV 对应；避开抓握区，不将旧弧管或直接复制焊接视为定稿。

- 调整武器基础数值（有效射程、射击间隔、伤害、弹速、弹匣）或比较 DPS：[武器基础与强化系数调参](references/weapon-formula-balancing.md)，改 `base` 即改面板/实战/提示，配件倍率只按目录相乘。

- 写或改武器的**详细介绍**（`items.json` 的 `desc`）与**特殊性质**（枪匠目录的 `traits`）：[武器说明文字与「特殊性质」段](references/weapon-copy-and-traits.md)。用户 2026-09-22/23 已定格式：`desc` ≤200 字、写来历/特征/用法、现实武器参考百科、虚构武器编背景、**不用"最/第几档"等排行词、不引用别的武器型号**；`traits` 放枪匠目录因此免迁移，`icon` 决定提示里的颜色。

- 跨枪型复用瞄具、枪口、安装座或统一枪钢：[跨枪型瞄具与材质](references/cross-weapon-optics.md)。

- 自研枪的写实金属／聚合物表面（共享母材质 `M_WeaponSurface`、HK416 干净档预设、UV1 磨损遮罩、自带淋湿）：[枪身与配件材质统一](references/weapon-finish.md) 的「自研枪表面标准 WS1」一节，详见工程 `Docs/Weapons/weapon-surface-standard-20260930.md`。写 UV 前先确认手臂材质占用的 UV 通道。

- 新枪、新改造件或跨枪复用的材质制作：[枪身与配件材质统一](references/weapon-finish.md)，每枪以自身当前主体为基准，覆盖配件金属区域并保留非金属与光学区域。

- 瞄具、倍率、镜内视野和开镜面板：[瞄具成像与验收](references/optic-presentation.md)，先定成像与可用视野，再制作模型。

- 手臂、抓握、甩弹匣、普通/空仓换弹、拉栓、装备、奔跑及拍击：[手臂动画技能](../ue5-fps-arms-animation/SKILL.md)。

- 继续当前 M4：[当前案例与证据](../ue5-fps-arms-animation/references/m4-baseline.md)。先核对实际加载路径，不能按文件夹的日期或 Final 名称选资产。 原因：文件名与版本标签不能证明正在使用的对象，制作需要对应实际引用的资源身份。

- 原生编译/运行或用户反馈“没有应用”：[UE 验证操作](../ue5-fps-arms-animation/references/validation.md)。纯文档更新只检查内容、链接及技能元数据，不启动游戏。

- 第一人称**弓**、以及不用 AnimBP 的相机空间武器（弓／采集工具／法杖同族）：部件表拆分（弓体／弓弦／弦上箭按槽名寻址）、

  `bow_part_<槽名>_*` 数据键与表现签名重载、程序化细杆占位口径、参考手／肘轨迹、阶段秒数与实际片段采样合同、

  5.8 headless 导入字段位置、厘米 FBX、官方弓体库存迁移与 C++ 编译陷阱：[第一人称弓与部件表](references/first-person-bow-parts.md)。

  手型／掌面／弦接触另读 [弓手型与弦接触](../ue5-fps-arms-animation/references/bow-hand-string-contact.md)；仅在用户要求检查时运行 `Tools/Bow/check_bow_consistency.py`。

- 伐木斧、矿镐的双手装备、低伤害自卫、采集范围与旧存档迁移：[采集工具战斗接入](references/harvesting-tools.md)。同文档含 2026-09-24 的四栏数值改造口径（握把／握柄／改件／主部件，采集与自卫分开结算，真实时钟与作者秒换算）；改 `tool-gunsmith.json` 后跑 `Tools/Production/check_tool_modification_consistency.py` 做离线自检，口径与枪械的 `check_attachment_consistency.py` 同源。

- 砍树木材占 1×2、掉落全程只用短原木 `SM_PoplarLog_Solid_A`、图标按枪械剪影居中离线栅格化：[木材掉落与图标](references/harvest-wood-drop.md)。不要用场景捕获导出当图标交付。 原因：木材图标沿现有离线剪影路径读取，场景捕获不是该物品的正式图源。

- 新增或修改**附魔卷轴**（前缀/后缀、类别限制键、效果数值、战斗消费点、提示栏与掉落）：[附魔卷轴设计与接入](references/enchantment-scrolls.md)。四处数据缺一不可；读附魔字段一律判空，战斗侧在档案刷新时缓存参数、不在开火循环里读 JSON。 原因：高频显示路径会放大重复计算，按变化刷新才能保留同样内容而减少无效工作。

- 整理废案、更新 Git 或用户授权推送：[清理与发布](references/publication.md)。



## 执行主线



**项目默认手模（用户于 2026-09-25 更新）**：所有新枪、新武器及新增动画，统一以用户认可的当前 V7 裸手、裸臂为开发和默认显示基准。采用 `SourceAssets/ModularOutfit20260925/BarePalmV7/` 的母版及对应原生骨架派生资产；保留手型、腕臂线条、皮肤材质与既有接触，按本枪绑定制作动作。基础视模直接保存裸手；手套、衣袖通过装备外观适配并复用动画。原版战术手套仅保留为可装备恢复版本。此规则替代 2026-09-10 的默认手套条款，具体见 [认可的裸手基准](../ue5-fps-arms-animation/references/accepted-bare-hands.md)。 原因：用户认可的是具体母版和观感，换成另一版本会改变已有接触或外观基线。



1. 读取宿主 AGENTS、当前文件、资产引用和用户选择。当前宿主已有独立 Git；按精确路径检查并暂存，逐块修改共享源码，不回退并行工作。新增候选用独立目录和资产名。 原因：共享工作树可能包含其他任务改动，发布范围需要对应本次实际拥有的文件与差异。

2. 查看现有游戏中的枪和动作，再检查源模型。记录型号、手模、骨架、活动部件、材质和许可；区分网格外观、动作轨道、运行时姿态层及游戏状态问题。

3. 按授权完成候选修改、导出、导入、保存和正式引用接入；输入、视听回归仅在用户要求时执行。原因：制作和运行验收是不同阶段，单独选型或预览也不自动授权正式替换。

4. 模型、手、贴图、动作和声音分别记录来源许可。已有资产合法复用与允许公开分发源包是两回事；沿用原许可证文件，不能把 HK416 动画的许可套给 Infima 手模或音频。 原因：可复用制作方法与可分发原始素材是不同权利范围，公开代码不能代替素材授权。

5. 保持武器层级与挂点：枪体主根驱动整体，弹匣、扳机、枪机、拉机柄及枪机释放件各有明确的机械身份。禁止用静态网格居中/逐件缩放流程破坏蒙皮视模。 原因：机械部件与手部动作需要对应实际武器状态，移植表现时不能替换原有机械事件顺序。

6. 动画姿态、播放时长、机械事件、音效与补弹业务共用明确的时间映射。更换动画不改变弹药结算、拥有权、输入打断或移动合同。普通弹匣与弹鼓分别识别、分别验证。

7. 交付可编辑源、导出/导入入口、实际保存和必要构建状态；游戏预览与运行证据只按用户要求取得。原因：编译或资产存在不能证明运行表现，但交付不应自动启动新进程验收。

8. 数值与说明分开维护：卡片描述只写基本描述，可推导的增减数字一律由 `stats` 推导后显示在详情行旁（描述中的静态规格数字必须注明权威来源），`effects` 与 `stats` 同义同数且同 id 跨枪逐字一致；行名统一「开镜耗时」（旧 `瞄准耗时` 作废）、「普通换弹」（旧 `正常换弹` 作废）。改基础数值（射程、射击间隔等）时同步枪匠总览、详情行与物品提示三处显示；改完配件跑 `Tools/Weapons/check_attachment_consistency.py`，非零退出即失败。武器的详细介绍与特殊性质按 [说明文字与「特殊性质」段](references/weapon-copy-and-traits.md) 的格式生成；`desc` 是物品实例快照、改完必须经"构建 → 重启编辑器 → 进一次游玩"才会在旧存档显示，`traits` 放枪匠目录则直接生效。 原因：正在运行的进程可能持有用户状态，结束运行只能针对实际接入需要并保护已有内容。



## 标准的层次



上述是可复用方法；M4 的 2.1/2.7 秒、接触帧、480 Hz 烘焙和具体资产路径是当前案例参数。换枪时重新测量接触、局部轴、眼距和动作时长；保留用户选择的型号，不为方便动画擅自换成 HK416。



个人技能目录为维护源；本机 UE/Git 工程的 `skills/ue5-weapon-workflow`、`skills/ue5-fps-arms-animation` 保留同版镜像。更新时同步两者并检查散列，不在各副本分别演化不同标准。直接在 D 盘提交推送，遵守项目 AGENTS/WORKFLOW 的精确暂存规则；仅必要时临时隔离，不常驻额外仓库。



- 战术手电、镭射及光学杂点处理：[战术灯与镭射](references/tactical-devices.md)。



## 武器公式与DPS调参



调整基础攻击、强化成长或比较DPS时，读取 [武器公式与DPS调参](references/weapon-formula-balancing.md)。



## 数字弹药与生成枪体精修



- 弹药袋、弹种兼容组、切弹事务和射击穿透：[数字弹药袋与切换弹种](references/ammo-pouch-and-types.md)。

- 生成枪体的机瞄、漏面、接口、近景法线及分区涂层：[生成枪械近景精修](references/generated-rifle-refinement.md)。



## PKM 退役经验（2026-09-22）



早期 Meshy `PKM20260921` 分支已被用户判为废案；拆分、可见内面、材质与归因边界见 [生成枪械近景精修](references/generated-rifle-refinement.md#失败案例pkm-全系列已退役2026-09-22)。上述退役只覆盖该生成分支，不包括后续 `PKMLowpoly20260922`。继续用户低模模型的分件、材质、弹链与脚架部署时读 [PKM 低模重建](references/pkm-lowpoly-mechanics.md)；当前低模分支的制作与用户验收状态分别记录。A762 等既有成功案例保持其原适用范围。



## 环绕飞剑与施法连发



处理 G 键环绕飞剑、连续发射手势或蓝色碎裂时，读取 [环绕飞剑连发](references/rune-blade-burst.md)。



- 原厂后托／后握重叠、安装光学镜隐藏机瞄、跨枪接口及带属性原厂默认件：[原厂分区与配件衔接](references/factory-sections-and-fitted-parts.md)。 原因：不同表面有独立材质属性和功能，统一外观时仍需保留它们的物理身份。



- 手枪握把防滑纹、纵向覆片、弹匣边界或纹理拉伸：[手枪表面与部件分界](references/pistol-surface-and-optic-refinement.md)。按握把本体轮廓制作，裁切后保持物理 UV，专属与通用纹理沿相同覆盖域。



## 改造效果与结算范围



统一攻击速度、全部攻击伤害/击退、唐刀触发护手、脚架及法杖吊坠时，读取 [改造效果合同](references/attachment-effect-contracts.md)。目录解析、汇总、快照、权威命中、面板及制作入口须表达同一适用范围。

- Super90 的 UV／原生轴、挂载弹与独立弹药、冲刺通道和暂停装填的恢复边界：[Super90 原生导入经验](references/super90-native-integration.md)。

## 副手魔法书

- 魔法书属性、强化、浮窗、专注与联机打断，读取[副手魔法书：属性、专注与恢复](references/spellbook-focus-and-publication.md)。区分单件／总魔攻、瞬时动画／权威结算及活动源输入／废案。

## 霰弹枪弹药与联机收尾

- 伸缩后托/幻影握把表面、M16/ASH 瞄具座、SUPER90 枪口与加长弹仓组合及改造导航记忆，读取 [配件表面与霰弹枪组合](references/attachment-surface-and-shotgun-combinations.md)。保护有效恢复输入，区分视觉草稿与已应用玩法配方。

- SUPER90 弹药快照、权威装填回执、远端道具／枪口和轮盘缺图处理，读取 [霰弹枪权威与表现](references/shotgun-authority-and-presentation.md)。记录实际构建与尚未进行的联机体验，避免用保存或编译替代运行验收。

- 腰射／ADS 出光轴、联机光点一致及架枪确认交互，读取 [战术灯与镭射](references/tactical-devices.md) 的最新规则；枪声、火光、退壳与每手机械事件见 [武器音效](references/weapon-audio.md)。

- 木工成品评分、弓物理伤害与法杖魔攻通道：[工件品质契约](../ue5-cpp-gameplay/references/paid-workpiece-quality.md)。

- S12K 低模封闭、材质、前向弹鼓与专属后托：[S12K 低模封闭、材质、前向弹鼓与专属后托](references/saiga12k-production.md)。按问题读取；历史检查不授权自动重测。

- 长刀符文、赤霄双斩、逐风前进旋风与三色剑气：读取 [斩马刀改造](references/zhanmadao-legendary-blades.md)。保留独立攻击时钟、改造配方和仍有效的旧版制作输入。

- 枪械数值审计、优势条件化调参、改一个字段的连带检查（mag_delta、旧档硬编码基数、静态 stats）以及目录调校字段的实例快照与联机影子问题，读取 [枪械审计与联机／存档连带检查](references/firearm-balance-audit.md)。

- 共享 SVD 动作后换枪体、准星/枪口/弹匣接口与 KV 镜、狙击消音器：读取 [SVCH 换模与实际接口](references/svch-replacement-interfaces.md)。区分目录、数值和真实外观适配。

- 符文战锤、专属锤头、命中苏醒与双重重击，读取 [模块战锤与持续触发](references/runebound-modular-procs.md)；按攻击与目标分别去重，持续刻印通过复制状态恢复。

- 弓的装备加速、手动／快速／连续搭箭快照与远端阶段时钟，读取 [装备目录迁移与远端动作时钟](../ue5-save-load-replication/references/equipment-tuning-and-clocks.md)。

装备近战体力／施法法力减耗、强化与聚能叠加，读取 [资源费用乘区与最低费用](../ue5-item-asset-workflow/references/resource-cost-multipliers.md)；同件加法、跨件乘法，最终保留正基础费用的 20%，执行与预览共用。

- M24 的独立枪托/后握把、原厂分区、局部表面修订与恢复链：[M24 模块化与恢复](references/m24-modular-recovery.md)。

- 雷神之锤、贯雷留场召回、疾雷及多改造攻击入口：读取[雷神之锤、贯雷留场召回、疾雷及多改造攻击入口](references/thunder-hammer-lifecycle.md)。

- M24、PKM、LMG201 的支撑判定、镜头限位与展开／收架交接，读取 [共用脚架部署](references/shared-bipod-deployment.md)；保持显示约束与权威资格分离。

- 单手斧拆分、连续刃厚、原厂 PBR、图标留白与斧面符文：[单手斧模块与符文](references/hatchet-modules-and-runes.md)。

- 强化突刺替换、固定停帧、镜头至剑尖汇聚和配重被动：[强化突刺与剑气跟随](references/highland-thrust-follow.md)。第一／第三人称都使用当前可见剑尖，属性与服务器同算。

- M24 后托平滑拼接、瞄具导轨座、止鸣及消音声：读取 [M24 后托平滑拼接、瞄具导轨座、止鸣及消音声](references/sniper-stock-and-zhiming.md)。

涉及快速近战改造、伤害通道及检视声音时，读取 [快速近战改造、伤害通道及检视声音](references/quick-combat-variants.md)。

- M249 六槽改造、侧插供弹、脚架、瞄具瞳距和逐件材质，读取[M249 模块化接入](references/m249-modular-integration.md)。区分当前资产与已退役方案，手部精修转对应手臂参考。

- 武器放到工作台后散架、配件错位或展示未就绪，读取 [工作台冻结姿态](references/workbench-frozen-pose.md)。
