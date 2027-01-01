---
name: ue5-fps-arms-animation
description: 制作、迁移和修正 UE5 第一人称手臂动画及手部装备外观（皮肤、衣袖、手套材质与袖口），包括自然手指抓握、双手近战挥砍/重击/突刺/格挡、单手工具挥击、甩弹匣、取弹插入、普通与空仓换弹、拉栓、装备、检视、换握和奔跑；用 MAT、Control Rig、Blender 及实际音画检查修复扭曲、穿模、抖动与接触不同步。
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**换弹拼接与回握。** 使用[弹鼓拍击、回握及跨枪残件](references/drum-contact-and-rebind.md)，分别处理骨骼拼接、整体时间映射、握把接管和镜头继承。更换源片后重新核对回握窗口。

[手部重导入、腕肘形变与低级 UV](references/arms-reimport-and-correctives.md)

**检视抛接与枪身替换。** 区分右手单枪、左手单枪和双持实际使用的网格及有弹、空仓动作。共用骨架时，动画可正常播放但展示件可能已随旧枪壳被移除。沿[检视零件的绑定规则](../ue5-weapon-workflow/references/receiver-contact-and-replay.md#换枪身时保留检视零件)恢复原厂随动面。纯展示弹沿用现有轨道和音效，不触发射击、扣弹或额外复制。

[模块化枪身的空仓换弹接触与回握](references/modular-reload-contact.md) 记录 ASH-12 双传说制作中可复用的处理方式。

本轮导出的 [手枪与副手书](references/pistol-book-ads-and-reload.md) 记录原待机/V5 ADS、直接回握、双持消耗品及联机身份边界；共享维护仍以个人目录为准。 为什么：个人目录不随工程仓库传输，明确依赖可避免换机后入口失效。

共用流程读取仓库发布快照：[ue5-fps-arms-animation](../_shared/ue5-fps-arms-animation/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

第三人称动作恢复、共用身体配置修改及动画发布，另读 [共享配置写入与发布](../../Docs/Workflow/player-body-config-publication.md)，保留其他动作入口并区分本地接入、Git 推送与用户认可。 为什么：该文件由多个动作与装备共用，按字段写入才能保留其他未提交内容。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

枪械换弹屏幕反馈的当前实现和逐枪覆盖见[换弹镜头标准 RC1](../../Docs/Weapons/reload-camera-standard-20261013.md)。 为什么：「换弹镜头标准 RC1」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

双持甩弹匣／开弹巢的运行时分段节奏、音效提前量和独立弹壳交接见[双持换弹发力节奏 R1](../../Docs/Weapons/dual-reload-power-tempo-20261013.md)。 为什么：「双持换弹发力节奏 R1」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 魔法书衔接

- 魔法书侧握到悬浮阅读、开合或落掌回握，及重复翻转/腕臂扭曲：[魔法书开合衔接](references/spellbook-transitions.md)。区分握持、掌向与阅读终点；当前 V30 保留已合格的主体动作与 1.12 秒时长，细调手指错峰、肩肘弧线和回握接触，效果待用户体验。 为什么：「魔法书开合衔接」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## Super90 分段节奏与腕臂续修

- 用户认可动作而只要求慢对准／快推进，或修腕臂、拉栓穿模时，读取 [Super90 共用源时钟与局部修订](references/super90-shared-clock.md)。保留有效作者输入，区分历史废案、已保存资产和待用户体验的最新节奏。 为什么：「Super90 共用源时钟与局部修订」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 第三人称持剑握柄接触、旋风方向和版本恢复：[持剑接触与方向](references/third-person-sword-contact.md)。 为什么：「持剑接触与方向」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 双手剑转刀检视（L 键）的逆时针起手、掌心托剑与手背回握，以及两版动画按剑转角拼接、重剑节奏、长柄档案重烘：[双手近战与转刀](references/two-handed-melee.md)。按问题读取；历史版本与用户否定记录不作为当前实现。 为什么：「双手近战与转刀」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 冲刺屏幕幅度、全枪换弹镜头标准及双持甩匣／开巢节奏：[镜头反馈与双持发力](references/reload-camera-and-dual-tempo.md)。 为什么：「镜头反馈与双持发力」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M870 的 AKM 整手复用、UC 装备／装填继承与快速近战右肘修订：[M870 动作与抓握](references/m870-source-motion-and-grip.md)。保留本枪接触、真实蒙皮铰链及仍有效的旧版工具依赖。 为什么：「M870 动作与抓握」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- [第三人称双手锤左手施法](references/third-person-casting-arm.md)：2026-10-18 本轮实现经验与恢复边界，按问题读取；不授权自动测试。 为什么：「第三人称双手锤左手施法」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 持弓左手施法、进食与回握，以及双手食物的取消恢复：[弓动作交接](references/bow-hand-string-contact.md#第三人称-sparrow-与左手动作交接2026-10-18)；拇指与最终蒙皮问题：[进食抓握](references/food-and-drink-grasp.md)。 为什么：「弓动作交接」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- S12K 检视避让、空仓拇指回握与共振握把整臂跟随：[S12K 检视避让、空仓拇指回握与共振握把整臂跟随](references/saiga12k-grip-and-return.md)。按问题读取；历史检查不授权自动重测。 为什么：「S12K 检视避让、空仓拇指回握与共振握把整臂跟随」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 固定工位视角手臂 IK

- 工作视角里手看不见、同时有一条贯穿屏幕的 1px 细线，或要改 `AAlchemyWorldView`／`AForgeInteraction` 这类把相机与手臂一起搬进工位的视角：[工位视角手臂 IK 锚点](references/workbench-view-arm-anchor.md)。核心是"够手距离必须落在臂展内"，按该页的量取顺序先算距离再查渲染；`ArmBones` 含 clavicle 全部子骨，折叠非手臂骨救不了肩部拉伸。 为什么：「工位视角手臂 IK 锚点」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 衣袖与长袍漏空、原生绑定、下摆连续覆盖和布料同帧时序：[衣袖与长袍漏空、原生绑定、下摆连续覆盖和布料同帧时序](references/garment-continuity-and-cloth-timing.md)。按问题读取，历史证据不授权自动重测。 为什么：衣物必须延续当前骨架与穿戴组合，外观修改不能破坏已有接缝和动作。

- SVCH 快速近战整手错位、腕肘扭曲、压缩帧间甩臂与动作时钟：读取 [SVCH 握点与帧间修订](references/svch-grip-subframes.md)。保留 V9、实际握点和仍有效的旧版恢复输入。 为什么：「SVCH 握点与帧间修订」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 衣物接缝、长靴及距离档位的原生蒙皮读回，参考[连续长靴与渲染 LOD](../asset-model-workflow/references/continuous-boots-and-render-lods.md)；动画在无界面启动触发曲线迁移时，转[骨架曲线迁移](../ue5-debug-validation/references/uncooked-animation-curve-migration.md)。 为什么：不同几何与变形需求需要不同制作路线，统一套用面数或生成参数会损失有效细节。

## 副手刀镜像与衔接

- 把一只手的剪辑镜像到另一只手（缩放矩阵归一化、按绑定逐骨修正、刀身/指节误差验收）、副手抬臂时手肘翻转与上臂变细（肩根随剪辑、锁骨份额）、`FTransform` 乘法顺序，以及装备入场/换弹下沉弧线与原生支撑手接入：[副手刀镜像、手臂修正与衔接](references/offhand-blade-mirror-and-handoff.md)。 为什么：「副手刀镜像、手臂修正与衔接」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 左右各一把同时打（双持）：左臂按镜像右臂解、双刀动作错开编排与真实网格清隙、第二把刀的抛接飞行表：[双持弯刀镜像与双刀编排](references/dual-kukri-mirror-and-pairing.md)。 为什么：「双持弯刀镜像与双刀编排」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。
- 武器共用弯刀动作族但要有专属动作（如单手斧的抛接、第三段劈砍、冲刺就绪跑姿）：只换 clip 与呈现、用 static_assert 钉住原时钟；锤握够不到正下方、双斧交叉与穿模排查：[单手斧专属动作](references/hatchet-dedicated-actions.md)。 为什么：「单手斧专属动作」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 手枪第三人称源动作

左右单持镜像、双枪肩肘扭曲、长前握把撤手或插弹匣接触问题，读 [手枪第三人称源与接触](references/pistol-third-person-source.md)。先复用完整原生链，再按枪型适配。 为什么：「手枪第三人称源与接触」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 坐椅扶手、上床移腿、倒放下床和双人床镜像，读取 [坐卧动作、支撑与左右侧复用](references/furniture-rest-motion.md)。 为什么：「坐卧动作、支撑与左右侧复用」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 镇魂钟首击／上挑方向、双臂扭曲及冲刺抬锤下半身衔接，读取 [战锤成熟动作复用与冲刺步态](references/warhammer-native-reuse-and-sprint-gait.md)。保留完整原生轨道、真实位移与统一阶段时钟。 为什么：「战锤成熟动作复用与冲刺步态」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M24 肩根退镜、独立握把换握和拉栓微动复用：[保留接触的局部腕臂修订](references/m24-preserve-contact.md)。 为什么：「保留接触的局部腕臂修订」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 视频拟合双手横扫／突刺，尤其画外肘腕扭曲、蓄满到释放衔接：[视频拟合与突刺衔接](references/video-fit-thrust-handoff.md)。保留实际握点、角度连续性和活跃采样依赖。 为什么：「视频拟合与突刺衔接」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M24 骨架与碳纤维后托的快速近战、手指回握与差量分流：读取 [M24 骨架与碳纤维后托的快速近战、手指回握与差量分流](references/m24-stock-hand-continuity.md)。 为什么：「M24 骨架与碳纤维后托的快速近战、手指回握与差量分流」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

涉及混合主副手的斧头下劈与恢复时，读取 [混合主副手的斧头下劈与恢复](references/mixed-offhand-quick-combat.md)。 为什么：「混合主副手的斧头下劈与恢复」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- M249 侧插换弹的插匣肘部、取弹停顿和枪身静止，读取[侧插换弹与整枪随动](references/m249-reload-assembly-feedback.md)。保留接触与当前源时钟，公共 root 差量包含真实父级尺度。 为什么：「侧插换弹与整枪随动」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 玩家被击倒（后仰倒地—仰躺—站起）的第一人称相机、输入锁定与武器手臂：[玩家击倒 V1](../../Docs/Characters/player-knockdown-20261114.md)。双手剑为首个标准；其他武器沿用同一时钟 `PlayerKnockdownMotion` 和关键帧刚体组方法，测试键 Y。 为什么：「玩家击倒 V1」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

- 3P NPC 曲柄双手工具唯一刚性 `hand_r` 绑定、周期 C1 PCHIP 动力链挥动与实测家具休闲坐姿，见[3P NPC 曲柄工具与家具坐姿](references/npc-curved-tool-grip-and-furniture-sit.md)。 为什么：曲柄按直线估算与逐段归零缓动会导致握持滑移和动作僵硬，复用异高度坐姿会造成悬空或穿模。

- 第三人称双持去扭腰/去翻腕与寸劲爆发、动捕连段同骨架 NPC 复用、3P 真实剑气对齐及双刀第二击 `62.5 Hz` 联机采样与远端裁剪，见[第三人称双持近战与剑气同步](references/third-person-dual-melee-and-rifts.md)。 为什么：1P 固连剑气在 3P 会错位，且小于 `0.1 s` 的副手第二刀若漏掉高密采样窗会导致远端轨迹折角。

- 板甲护手甲片衔接与防悬空蒙皮（`128.4°` 空手待机扭转脱皮根治：法向夹角加权 kNN + 中面 KDTree 表面锁定蒙皮、Rodrigues 平行输运 + 供体背掌校验、双片铰接拇指根、刚性 `100% lowerarm_twist_01` 腕环与内翻密封领零漏空、手背单调外扩与绕序门禁），见[板甲护手甲片衔接、表面锁定蒙皮与腕口防漏标准](references/plate-gauntlet-articulation-and-skinning.md)。 为什么：活动指骨硬编码单骨刚体会在大角度自转/握拳下必然脱皮悬空，腕口跨骨混合蒙皮会导致旋前扭曲拉伸与持枪漏空。
- 传说枪身下导轨导致前握把下移时的非破坏左手整臂适配（零改动已认可原厂动画与 `DA_*`，用 `ArmHinge55` + `0.5–8.0 cm` 距离淡出窗生成 120 Hz 专属 `DA_BF_*`、按枪身安装态经 `WeaponGripProfileFor` 路由并在 `SetGunsmithHandstop` 懒加载，以及 UE 5.8 D3D12 离屏烘焙验帧），见[传说枪身导轨门控、贴轨握把拆分与非破坏整臂适配](../ue5-weapon-workflow/references/akm-modern-chassis-rail-and-grips.md)。 为什么：硬改原厂握姿会破坏原枪手型，无淡出窗会打断换弹与冲刺循环接触，无条件全量预载会拖慢未装枪身的切枪开销。
- 副手盾牌 1P/3P 换弹前绕左肩三段式有力后甩、换弹空左手左后甩衔接、换弹回手与常规切盾宽弧过冲阻尼定格（`EquipClipFraction` 时间扭曲 + 旁路指数平滑拖影 + 中途取消零跳变捕获 + 主手 `PistolRightWeight` 进度同步与枪柄零端点微偏 + 复用 `OffhandReloadPhase/Progress` 零增量 3P 同步），见[副手盾牌与统一近战格挡 · §6](../ue5-weapon-workflow/references/offhand-shield-and-universal-guard.md#6-模块化盾牌改造单面剔除盾技重平衡裹挟木工圆盾与换弹切盾非线性动作2026-12-0607)。 为什么：线性垂直收盾与指数平滑叠加会产生明显机械僵硬感，且固定速率回正会割裂主副手换弹收尾节拍。
- 步枪空仓闭栓拍击与星核掌拍替换高帧衔接（保留原抓握手指姿态仅做 `ShellFrame` 6-DOF 弹匣配准、240 Hz 极速 3.2f 鞭拍与 0.52 s 阻尼回正零跳变回待机、`hand_l` 掌心锚定 `0.0016 mm` 与 BVHTree 0 穿模 100 ms 掌拍、直连 `FirstPersonCamera` + `AKMViewmodel` 刚体 `GripPivot` 的 CoD 级零抵消枪震/屏震/FOV 抖动与 `-65 ms` 音频峰值对齐、HK416 寂静猎手活体 `BareSkinV9` 换臂 + `DA_*` 去扭转重烘，及 3P 双手步枪待机清隙与手套消失排查），见[步枪空仓拍击/星核替换高帧衔接、CoD 级直连枪震屏震与 3P 手臂手套排查](references/reload-palm-slap-and-coreswap-shake.md)。 为什么：手捏已合格手指会扭曲拇指，旧 `AddAdditiveOffset` 与 `Exp(-18*Dt)` 会相消 40–70% 抖动并掩盖真震感，而尾段不收敛会直接导致拍完跳回待机。
- 1P 投掷物 GMod `STUDIO_DELTA` 微抖解码、V9 裸手舒适腕角（`align_elbow_to_hand`）、单时钟 `FinalizeBoneTransform` 刚性 `hand_r → WPN_root` 握持锁及 COD 拔栓「卡肉力量感」（C1 单调 `0.20× → 2.20×` 曲线精准踩齐 `0.140s` 音峰 + 肌力微颤/牛顿反冲 + `5.5 mm` 拉环爬出 + 双段 CameraShake），见 [1P 投掷物 GMod `STUDIO_DELTA` 重定向、刚性握锁与 COD 拔栓卡肉力量感标准](references/throwables-gmod-retarget-and-pinpull-tactile.md)。 为什么：缺 `STUDIO_DELTA` 会丢失原版微抖，双时钟/未刚锁会导致换装与转镜下手雷漂浮，匀速拔栓无法做出 COD 开口销咬阻弹脱的力量感。
- 60 Hz 现代 GMod 泵动/前握把武器遇历史 68 骨 V7 短臂（`42.28 cm`）持续旋前扭腕时，直接嫁接已核准 `M4` 103 骨 Manny 整臂（`SK_M870_MW19_Manny`、`modular_outfits.json` 登记 `rig_profile: "M4"`、`R_CONV_T` 解析绑定与 `FGripPoseLayer` Manny 模式 `WPN_bolt` 锚点 + `PronationShare={1/3, 2/3}` + `CreaseRoll=20°`），见 [MW19 GMod 多武器移植与 Manny 换臂契约 · §1](../ue5-weapon-workflow/references/mw19-gmod-port-and-manny-arm-contracts.md#1-核准-103-骨-m4-manny-整臂嫁接替代短臂-ik-补丁)。 为什么：短臂几何余量不足时手修 IK 必然在冲刺与大角度前握把下复发折腕，整臂嫁接可一次性根治并免费复用 26/26 套衣袖与手套。
- 93 骨 `M4` Manny 弓视模左手握拳抓握、腕肘精修、厚长袖防黑块穿模与锁肩纯铰链快近（禁对闭拳 `M4_BareArmsV7` 强套 V9 张掌 SDF、改用原生 `grasp_native.json` + $C^2$ 1-DOF 肘外展 + `lowerarm_twist_02=0.48 / twist_01=0.94` 去 `172°` 钳位、`pelvis..spine_05` 跟踪双肩中点防 `SK_M4_FittedSleevesV1` 胸肩切镜与 $C^2$ `KeepSupportShoulderBelowView()` 防 `-13 cm` 阶跃闪动、以及 `V11d` 锁肩纯铰链肘鞭 9 帧屏外预对齐回正），见 [三弓 Apex Bocek R6 重定向与 93 骨 Manny 抓握精修 · §1/§2/§5](../ue5-weapon-workflow/references/bow-apex-bocek-retarget-and-factory-sights.md)。 为什么：闭拳硬跑张掌 SDF 会压扁食指并拉爆手部蒙皮，固定躯干拉弓必致厚长袖腋下拉伸切镜，纯铰链肘鞭可根除快近翻腕扭臂。
- M4 枪族（M4A1 / HK416 / M16A2 / QBZ-191）换弹左手穿模/脱手精修红线：**严禁重捏已合格的原始 GMod/MW19 握姿或扭转手腕**，必须保持原始手腕旋转 `Δrx=Δry=Δrz=0.000°` 零扭曲，仅在持匣窗按各弹匣几何做纯平移对齐与单指轻幅微调，并为 40 发扩容弹匣配置独立 `_ext` 换弹轨道及站立右甩物理隔离（`IgnoreActorWhenMoving(Owner, true) + bUseCCD + WakeRigidBody()`），见 [武器实心封补、沙鹰后置瞄具、G18 磷化精钢弹鼓、M4 零扭曲换弹与专服 3P 契约 · §4](../ue5-weapon-workflow/references/weapon-seal-rear-optic-drum-and-reload-contracts.md#4-m4-枪族换弹站立右甩物理隔离与零扭曲-gmod-原味贴合)。 为什么：自行重捏手势极易产生非自然腕部反折，而未做角色胶囊物理忽略会导致站立换弹弹匣原地撞空气墙垂落。

- 双骨臂 NPC 独立复制 3P 射箭动画、玩家 3P 待机→拉弓过渡解旋与无头 Commandlet 动画录帧（2027-01-01 沉淀）：① 将玩家 3P 弓箭动画独立复制到无 `lowerarm_twist` 的双骨臂 NPC（如帕金斯 `SK_Stablemaster_Body_R8`，零玩家资产交叉引用）时，须按角色贴图实测肘垫真实法向轴校准前臂自转（而非盲用 `-Y`）并以约 `62%/38%` 在前臂/手腕分摊残余扭转，连射收势锁于 `Release[0..45%]` 并平滑回接 `Draw@30%` 防间隙掉弓 `160°` 顿挫；② 玩家 3P 待机→拉弓衔接须补齐 `QuickNock / ChainNock / Nock / LoadedWalk / LoadedRun / Equip / Inspect` 映射并门控 `NativeBowWeight <= ZERO_ANIMWEIGHT_THRESH` 防跌入 1P `BowActive` 穿胸，用 `Draw@0.30` 作 Ready 态消除首段前趴、腕扭转差 `>125°` 走跨中性 `0°` 二次 De Casteljau 球插（杜绝 `175°` 反旋），并配每实例前臂连续时间解旋（`±138°`，离态归零保联机安全）；③ `-run=pythonscript -d3d12` 无头多帧实拍 GIF 须每帧触发一次渲染端更新以刷新 GPU 蒙皮矩阵，并设 `r.Shadow.Virtual.Enable 0` 规避 VSM `PageRequestFlags` 断言。 为什么：无前臂扭转骨的角色盲套玩家姿态会直接把肘垫拧转近 90°，而无头命令列不自动调用 `SendAllEndOfFrameUpdates` 会导致 GPU 蒙皮停在首帧。

## 本领域的收束

共用动作按双手各自的实例和源时钟检查。区分整臂转场与握点二次混合，分开记录原厂、改造枪身和双持供体。 具体做法见[分支核对方法](../fpsgame-storage-cleanup/references/branch-checks.md)。专项测试只按用户要求执行。
