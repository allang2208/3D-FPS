# HK416 传说枪身改造系统 · 寂静猎手消音一体化系统（HK416SilentHunter_20261214）

## 1. 功能定位与数值规格
基于原生 `SK_HK416_Manny`（方案 A：无损继承 `SK_HK416_Manny_Skeleton`、1P 手臂与原厂/改装配件接口），采用 Blender 5.1 纯解析 CAD 硬表面工艺与 4K PBR 贴图图集，高还原构建 HK416 专属传说级枪身改造 **`寂静猎手消音一体化系统`**：
- **槽位与 ID**：`ue_hk416` / `body` 槽 / `hk416_silent_hunter_system`（传说级 `EGunsmithModificationTier::Legendary`）
- **改造图纸**：`mod_plan_ue_hk416_body_hk416_silent_hunter_system`（`items.json`，`tier: legendary`）
- **锁定、无侧挂护木与消音机制**：装配后不可使用枪口改造与护木双侧战术外挂（`HK416SilentHunter::BlocksSlot` + `GunsmithSystem::Normalize`/`OptionLockReason`/`Select` 自动剥离并锁定 `muzzle`、`tactical`、`tactical_secondary` 三槽；改枪台/工匠台隐藏对应选项卡与 3D 标注点；`TacticalDeviceComponent` 强制清空侧挂激光/电筒及电池盒线缆，原厂 HK416 保持 100% 不受影响）；启用一体化消音器——1P/3P 消音枪声、消音枪口焰（`0.12×`）、怪物 AI 消音听觉衰减，并将 1P/3P 枪口发射点精准前移 `+14.526 cm` 至消音器前口（`Y = +520.00 mm`）；专用服经权威 `bHK416SilentHunterInstalled` 同步，无模型依赖。
- **传说后托无缝直连过渡（`SM_HK416_SH_LegendaryTacticalStock` V3 直连同轴版）**：为寂静猎手枪身专属定制 `可调式战术后托` 适配网格，完整去除原版 `SM_TacticalStock_HK416` 前端整套八角快锁衔接块与 4 个细颈转接件（含摇臂、转轴、红色锁扣与防滑齿共 25 件，零额外过渡块），直接将传说后托自带的 CNC 圆形锁紧螺母（`Front spanner castle nut`）与螺纹缓冲管沿枪身前移 **`+75.5 mm`**、垂直对齐 **`-1.08 mm`**，与 HK416 机匣尾环中心（`Z = 81.92 mm`）零偏心同轴直连（拉机柄保留 `7.95 mm` 安全余量、握把顶部保留 `24.9 mm` 余量、无任何穿模露边；面数降至 `114,428` tris，4 级 Non-Nanite LOD 继承 6 套原厂材质，原版 `SM_TacticalStock_HK416` 零改动；1P/3P/改枪台/工匠台/掉落物/图标与预加载全链路自动切换）。
- **战斗属性**：
  - 有效射程 `-25%`（`range_mult: 0.75`，`90 m → 67.5 m`）
  - 射速 `-15%`（`fire_interval_mult: 1.1764705882352942`，`800 → 680 RPM`）
  - 伤害 `+35%`（`physical_damage_mult: 1.35`，`30 → 40.5`）
  - 后坐力 `-25%`（`recoil_mult: 0.75`，`100 → 75`）
  - 稳定性 `+15%`（`stability_mult: 1.15`）
- **专属传说 G 键技能「猎手」与「现身」（联机权威同步 + 1P/3P 拟态晶体隐身 + 快捷栏储层与 5s CD + 橙光动态状态联动）**：
  - **击杀储层（最多 3 次，不自动进隐）**：持握寂静猎手击杀任意敌方目标可储存 **`+1` 次发动次数（上限 `3` 次）**，彻底避免持续全自动开火时刚入隐即被下一发子弹打破；击杀储层与当前枪械实例绑定——切至副手/近战/法杖/消耗品再切回同一把寂静猎手完整保留已储次数，切换不同寂静猎手或拆除此枪身改造则清零；死亡清空。
  - **主动按 `G` 进入「猎手」（`10 s` 隐身 + 进入即计 `5 s` 冷却）**：遵循符文长剑 `runeBlades` 专属 G 槽全套架构（`AFPSGAMECharacter::RuneBladesPressed()` + `ColdSteelFireballHUD` / `ColdSteelQuickSlot` 固定 G 槽 + `Skills/silent_hunter_stealth_cold_steel.png` `1254×1254` Cold Steel 拉丝银金属框专属图标），支持客户端 0ms 本地预测 + Reliable `ServerTriggerHunterStealth` RPC 与拒绝回滚：
    - 快捷栏 G 槽严格遵循冷钢 UI 规范 §4/§10 与消耗品快捷栏样式：顶部居中 `12px Bold Noto Sans SC` 显示单数字 **`0`（红字 `#FF8193` + 变暗）** / **`1`~`3`（绿字 `#68D5AD` + 全亮）**，右下角 `12px HUDGoldLight` 金字 `G`；切至符文长剑/星髓/法杖或普通武器时 G 槽自动热切换或收起；
    - 消耗 `1` 次储层立即进入 **`10 s`「猎手」**（1P/3P 拟态晶体果冻折射隐身 `M_HK416_SilentHunter_Cloak` 覆盖手臂/武器/捏脸/Chaos Cloth 并隐藏 Groom 与阴影、AI 丢失索敌视野、移速 `+20%`、左上角显示 **「猎手」** 状态格），同时**立即开始 `5 s` 冷却**（由顶部固定 65% 黑色 `SColdSteelCooldownMask` + 居中 `12px Bold` 倒计时 + `1.5px` 金框呈现，冷却期不双重压暗图标；处于猎手隐身中不可再次进入，5s CD 走完后若仍在隐身则居中显示 2 字 `隐身` 并保持金框与不可重入；切枪不重置冷却，同步接入 `ReduceAllAbilityCooldowns` 与无冷却模式）；角色状态栏详情浮窗（`ColdSteelStatusTooltipData`）同步展示「现身」物攻/魔攻/暴伤与「猎手」移速明细，游戏菜单 `G` 键说明统一为「当前武器特殊功能」；
    - 已彻底移除原「狩猎中止」状态与左上角图标。
  - **破隐爆发「现身」（`5 s`，重复获得刷新持续时间）**：隐身期间发起任意攻击/开火/近战挥击/弓箭/法术发射立刻打破隐身（先破隐再算伤与暴击），获得 **`5 s`「现身」**（物理与魔法攻击力 `+50%`、暴击伤害 `+25%`，再次破隐重复获得时刷新持续时间至满 `5 s`，重新进入隐身不清空残余「现身」时长；左上角显示 **「现身」**），且**不重置**已在运行的 `5 s` 冷却。
  - **枪身橙色脉冲光效区分**：**隐身中** `HunterGlowState=0.0` 消隐防暴露；**无可用次数或处于 5s 冷却中** `HunterGlowState=0.24` 暗化为无泛光深琥珀余烬；**持有次数 ≥ 1 且冷却就绪（可按 G 发动）** `HunterGlowState=1.65` 加强炽烈橙金脉冲（兼容 1P ADS `44%` 防晃眼与开火/储层脉冲冲波）；改枪台/图标/掉落物维持中性基准 `1.0`。

## 2. 3D 构造、DLC 亮面清漆材质与 V7 叠加脉冲光带特效规格
- **自定义 CAD 硬表面（9 件水密硬表面装甲 + 4 组无厚度叠加脉冲光效载片，合计 `16,328` tris，其中脉冲载片仅 `600` tris，`degen=0`，24 射线 `BVHTree` 顶点 AO 仅烘焙于硬表面 `ao_min=0.28 / ao_mean=0.6245`）**：
  1. **去除全部实心光带实体模型**：彻底删除消音器、护木、上机匣与弹匣井原有的实心灯管外壁、背板与封盖，并在消音器-护木接缝与护木中后 V 缝补齐暗黑哑光机械内衬结构隔板（杜绝空缝漏天）；所有 10 处 CNC 黑槽内换装 3 层无厚度纯叠加光效载片（内凹等离子核心层 `G=1.00` + 柔和体光晕层 `G=0.40` + 1P 掠射纵深鳍片层 `G=0.56`），顶点色 `R` 通道按枪身纵向坐标（`Y=-48..+312 mm`）编码全局相位 `0→1`，全枪无缝连贯。
  2. **DLC 亮面清漆与分体锻造碳装甲**：完整保留 V6.1 锥形潜行一体消音器、超跑清漆锻造碳纤维与微拉丝 DLC 钛灰护木、亮银不锈钢锁栓/微六角螺钉、左侧钻石切面上机匣及分体式弹匣井锻碳前颊甲 + 连续前包裹扩口裙边 + 纯布尔后斜槽甲板。
- **UE 5.8 V7 纯叠加脉冲光带着色器、开火瞬时冲波与 ADS 压暗驱动**：
  - 骨架网格：`/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny`（Non-Nanite Class F，`SK_HK416_Manny_Skeleton`，16-bit 切线，全精度 UV，11 槽，手臂槽 `[4,5,6]`，4 级 LOD `DA_HK416_SilentHunter_LODSettings`：`1.0 / 0.18 / 0.08 / 0.03`、`100% / 50% / 22% / 10%`）；
  - 贴图与 8 套零报错 SM6 材质：3 张 `4096×4096` 硬表面流送贴图（`BC/ORM/N`）+ 1 张 **`1024×512` 3 通道线性脉冲特效图**（`T_HK416_SilentHunter_Emissive`，`TC_MASKS / sRGB=False`，`R`=软边光晕包络、`G`=炽热等离子内核、`B`=无缝可平铺流动等离子纹理，四边边界像素严格 `0.000` 零硬边，显存较 V6 下降 `16×`）；脉冲材质 `M_HK416_SilentHunter_Emissive` 为 **`BLEND_Additive` + `MSM_Unlit` + 双面不投阴影（`202 PS / 2 samplers`）**，由 GPU 纯常驻驱动 `2.8 s` 柔和呼吸底光 + `2.6 s` 全枪贯通彗星脉冲扫波 + 流动能量微扰 + `EyeAdaptationInverse` 昼夜亮度恒定 + **`HunterGlowState` 状态亮暗非线性联动**；新增拟态晶体同源隐身材质 `M_HK416_SilentHunter_Cloak`（`BLEND_Translucent` + `MSM_DefaultLit` + `SkeletalMesh/MorphTargets/Clothing`）；其余 6 套 `MSM_CLEAR_COAT` 全枪统一暗影 DLC 材质零报错保持不变。
  - **权威状态机与客户端特效驱动（`UHK416SilentHunterPulseComponent`）**：挂接于 `AFPSGAMECharacter`，服务端维护轻量同步结构 `FHK416SilentHunterState`（权威计时、击杀入隐、任意攻击/施法发射破隐触发 2s 现身与 10s CD，专用服零视觉/音效/材质开销），客户端驱动 1P/3P 拟态晶体隐身材质覆盖与还原、枪身 `HunterGlowState` 亮/暗切换、开火高速冲波 `ShotWavePos`/`ShotSurge` 与 1P ADS `44%` 防晃眼压暗。

## 3. 双盘存储索引（`WORKFLOW.md §4.1`）
- **UE 正式资产包（F 盘 `Content`）**：`/Game/Weapons/HK416/SilentHunter_20261214/`
- **可编辑主源、贴图、FBX 与验收回执（F 盘）**：`F:/FPSGAMEData/ArtProduction/HK416SilentHunter_20261214/`
  - Blender 母版：`Blend/HK416_SilentHunter_V7_Editable.blend` · `Blend/HK416_SH_LegendaryTacticalStock_Editable.blend`（历史保留 `V6` 母版）
  - 导出 FBX：`Exports/SK_HK416_SilentHunter_Manny.fbx` · `Exports/SM_HK416_SH_LegendaryTacticalStock.fbx`
  - PBR 与脉冲源图：`Textures/T_HK416_SilentHunter_{BC,ORM,N,Emissive}.png`
  - 回执：`texture_receipt.json`、`blender_build_receipt.json`、`sh_legendary_stock_receipt.json`、`ue_import_receipt.json`、`d3d12_qa_receipt.json`
- **视觉验收图板与动画（F 盘）**：`F:/FPSGAMEData/ArtReviews/HK416SilentHunter_20261214/`
  - `Sheet2_UE58_D3D12_QA.png`（UE 5.8 D3D12 8 视角实光 + 全息/垂直握把/镂空托/扩容匣兼容验收）
  - `Sheet3_UE58_D3D12_Vs_Reference.png`（UE 5.8 D3D12 侧/顶实拍 vs 设计图对照）
  - `Sheet4_UE58_D3D12_PulseVFX_Phases.png`（UE 5.8 D3D12 脉冲扫波 4 相位 + 开火瞬时冲波 + 1P ADS 44% 防晃眼对比板）
  - `Sheet5_UE58_D3D12_LegendaryStock_Seam.png`（UE 5.8 D3D12 传说后托无缝直连改造前后全枪 + 侧/3/4/顶微距验收板）
  - `Sheet6_UE58_D3D12_HunterStates_Cloak.png`（UE 5.8 D3D12 猎手就绪强化橙光 / 冷却或无次数暗化橙光 / 1P 与 3P 拟态晶体隐身四格对比板）
  - `Sheet7_HunterSkill_Icon_And_HUD_Preview.png`（Blender 5.1 Cycles Cold Steel 专属 G 键「猎手」图标 vs `rune_orb_blades` 同框对照与 4 态 48×48 HUD 快捷栏实效预览）
  - `HK416_SilentHunter_V7_PulseSweep_D3D12.gif`（UE 5.8 D3D12 12 帧实拍脉冲贯通扫波动态 GIF）
- **制作脚本（D 盘）**：`D:/FPS3D/FPSGAME/Tools/HK416SilentHunter_20261214/`
  - `step1a_generate_pbr_textures.py` · `step1b_build_silent_hunter_blender.py` · `step1c_author_silent_hunter_legendary_stock.py` · `step2_import_silent_hunter_ue.py` · `step3_register_json_catalogs.py` · `step4_render_gunsmith_icon.py` · `step5_qa_d3d12.py` · `step6_compose_hunter_skill_icon.py`
- **改枪台、背包与 G 键技能图标（D 盘）**：
  - G 键技能图标（`1254×1254` Cold Steel 银框）：`Content/ColdSteelData/Skills/silent_hunter_stealth_cold_steel.png`
  - 改枪台圆章（`1254×1254`）：`Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_hk416_receiver_hk416_silent_hunter_system.png`
  - 透明配件图（`512×512`）：`Content/ColdSteelData/AttachmentIcons20260913/ue_hk416_receiver_hk416_silent_hunter_system.png`
  - 背包目录图（`800×320`）：`Content/ColdSteelData/Icons/ue_hk416_hk416_silent_hunter_system.png`
