# 待办事项（未做清单）

## 沙鹰后置瞄具与制作源清理收尾（2026-12-30 暂停）

- [ ] **沙鹰后置瞄具画面待复核。** [导入回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleRearOptic_20261230/ue5_import_receipt.json)显示骨架未变。10:53 的[采集回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleRearOptic_20261230/d3d12_qa_receipt.json)列出 11 份骨骼网格、3 份静态网格、3 份材质实例及 12 个图名。[同批日志](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleRearOptic_20261230/step4_d3d12_qa_v3.log)提示渲染目标已释放，核对时输出目录为空。10:54 的[脚本](../Tools/Weapons/DesertEagleRearOptic_20261230/step4_capture_d3d12_qa_ue5.py)已加文件存在和大小检查。恢复时先找后续有效回执和原图，避免重做并行任务。若仍缺图，获准后排查渲染目标生命周期，按队列重采原厂、金弹、Ferro 各 4 个视角，核对裸枪、红点侧视、全息后斜视及 ADS 的安装、遮挡和对准。逐图确认新生成、可解码、内容有效后再更新对照板。暂不据此判定模型故障或回滚。
- [ ] **制作源下一批待定，AKM 暂不动。** 四批整合已收尾。下次用户要求继续时，先按[清理标准工作流](../skills/fpsgame-storage-cleanup/SKILL.md)刷新 D、F 盘占用和实际引用。AKM 只读跟踪，G18/X13 待确认最新制作及跨盘依赖。旧候选清单不授予清退权限。见[上轮成果与恢复入口](../Tools/AssetHygiene/SourceConsolidation/Round7.md)。

## 树篱迷宫主线与真结局剧情线 · 祭师守卫与黑暗大祭师（怪物）· 秘陵祭卫重铠（装备）（2026-12-22 暂停交接，下个会话继续）

> 完整世界观、三态因果、规则拍板与全链路代码入口见 [HedgeMaze_Story_And_TrueEnding_Quest_20261221.md](Dungeons/HedgeMaze_Story_And_TrueEnding_Quest_20261221.md)（2026-12-22 收尾终检已通过 `BUILD_EXIT=0` / `DLL_TIME 2026-12-22 21:13:54` / `OUR_STALE=0`）。

- [x] **树篱迷宫主线（Phase 1）+ 真结局支线（Item 1 & Phase 2）+ Phase 3C 女祭师圣洁青光友军助战 AI 与真结局秘宝库 + 过渡房锚点/大地图/圣泉水渠 + 药品设计图体系 + 「定神熏香油」3-LOD/7 步炼金/SAN 减伤/《炼金手记》卷四 + 「圣泉白鸢尾」V2 采集闭环**：全部已接入并通过 UE 5.8 `-NullRHI` 全量资产/Nanite/LOD/贴图审计、400 局求解器压测、D3D12 离屏实拍及联机/专服收尾排雷。
- [x] **装备开发 · 「秘陵祭卫重铠（`PriestessGuardSet20261222`）」Stage 1 高模精修母版 V3**：复用 `SK_Jason_Base`（342 骨男体），已完成 V3 概念定稿与三视图（[Concept_V3.jpg](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Concept_V3.jpg) · [Turnaround_V3.jpg](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Turnaround_V3.jpg)）以及 Blender 5.1 高模母版 V3（`3,394,534` 评估三角面 / `416` 对象 / 5 独立可拆组件 `01_Helmet_HP`..`05_Boots_HP`，[PriestessGuard_V3_HighPoly_Master.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/HighPolyV3/PriestessGuard_V3_HighPoly_Master.blend) · [9 机位 Cycles 审片板](F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/HighPolyV3/) · 参数化脚本 `Tools/PriestessGuardSet/HighPolyV3/`）；早期未过审的 V2.1 `60` 份 `.uasset`（`415.47 MiB`）已移出 AlwaysCook 目录归档至 `F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Archived_V21_UE5_UAssets/`。
- [ ] **【下个会话优先】装备开发 · 「秘陵祭卫重铠（`PriestessGuardSet20261222`）」Stage 2 游戏化管线与玩家套装接入**：确认 V3 高模形态（或局部精修）→ 分 5 件低模重拓扑 → Cycles 真高模→低模 4K PBR 烘焙（Normal/AO/Curvature/ORM，严分 `MSM_DEFAULT_LIT` 硬表面金属与 `MSM_CLOTH` 软织物）→ `Robust Weight Transfer 1.2.0` 342 骨精细绑权 → `Newton VBD` 垂褶 + UE 5.8 `Chaos Cloth` 罩袍 → 3 级 LOD → UE 5.8 入库与 D3D12 实拍 → 按 `ue5-armor-set-workflow` 补齐玩家穿戴 7 步（属性/强化、背包图标、浮窗、配方、裁剪剪影与图册收录）。
- [ ] **【下个会话】怪物开发 · Phase 3A 封闭密室精英怪「祭师守卫」**：在 `SK_Jason_Base` 上装配定稿「秘陵祭卫重铠」，补齐武器/60fps 战斗动作/AI/特效音效，替换 `Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp:1121` 封闭密室 `HM_LeafVortex_Vault` 中的 `AChainWatcherMonster` 占位测试怪。
- [ ] **【下个会话】怪物开发 · Phase 3B 树篱迷宫隐藏最终 Boss「黑暗大祭师」**：概念设计与三视图评审 → 3D 骨骼/4K PBR/LOD/死亡演出 → 60fps 战斗动作集 → 特效与 48kHz 音效 → 新建 `ADarkHighPriestBoss` 并在 `Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp:468`（`SpawnStageBossActorAuthority`）一行替换 `TrueEndingBossPlaceholder`（与 Phase 3C 友军女祭师破结界/助战/安息消散/真结局秘宝库无缝合流）。
- [ ] **树篱迷宫前序 2 个随机事件补齐正式选项与数值表**：`#15 thornWheelbarrow`（荆棘独轮车）与 `#16 gargoyleFountain`（石像鬼喷泉）——模型、Nanite/LOD、水体/喷泉与锚点均已验收，待用户提供设计表格后补齐正式选项、判定档位与奖励并同步 Excel。
- [ ] **树篱迷宫全链路实机 PIE 与联机试玩验收**（`runtime_tested=false`）：实机跑通「采白鸢尾 → 枯树石槽拿绿绳设计图 → 制药台 7 步炼制 → 饮用测 50% SAN+5 分钟 25% 减伤 → 带熏香保底进图 → 香钵和平女祭师 → 落叶堆密室联机增援/传送朝向 → T1 主石棺安葬 → 王庭态 C 友军女祭师破结界/助战/真结局秘宝库」。

## 武器 · QJB-201 轻机枪（`ue_lmg201`）V3–V7 配件实装与 Wave 2 动作审片（2026-12-22 更新）

- [x] **QJB-201（`LMG201Upgrade_V3_20261221` V4–V7）全枪外观、三角洲护木/散热罩/机瞄、后托/圆边后握把/长弹弹匣与 8 套 4K 全流程 PBR 精修**：已按 `QJB201_Concept_R1` 及《三角洲行动》实机模型完成整枪多轮精修——5 阶 PA66-GF30 模具电火花微晒纹 + 丝缎拉丝金属 PBR 引擎、折叠伸缩后托（UV `81.98%`，10 道真 3D 橡胶肩垫肋）、`R=7.8 mm` 圆边贴合 `20.47°` 倾角 20 式 4K 菱格后握把（UV `80.27%`）、1:1 弹药带 `57.12 mm` 长款瓶形弹 40 发曲面弹匣（UV `71.57%`）、**V7 三角洲纯 CNC CAD 30 窗穿孔散热罩 + 18 槽前倾握筋 + 双三角 Z 字鼻罩护木（低模减面 `-76%` 至 `14,896` 面、UV **`86.72%`**，严守 `Z=+11.50 mm` 前握把接口）**、**V5 三角洲开放顶部双薄护翼低 U 口照门 + `1.45 mm` 细壁圆环准星（对齐 `A_LMG201_aim` `Z=113.62 mm`）**、1000D 考杜拉弹药包、3D 螺旋弹簧双脚架与 75 发大弹鼓，完成 8×10=80 张 4K PBR 烘焙、17 槽 4-LOD（`288,467 tris`）与 6 辅件 4-LOD UE 5.8 入库、冷重启校验及 D3D12 改造兼容实拍（[说明与回退](Tools/Weapons/LMG201Upgrade_V3_20261221/README.md) · [R2 SHA-256 备份](F:/FPSGAMEData/ArtProduction/LMG201Upgrade_V3_20261221/Backup_R2_BeforeV3/)）。
- [x] **QJB-201 Wave 1 通用枪口补齐 + V7 双侧 5 槽 CNC 皮轨 + Direct R3 战术挂件入库编译与 D3D12 实拍验证**：已补齐全部 5 款 4K 通用枪口（`M7-3B` / `KRS-42` / `NT4-S` / `KESTREL-9K` / 传说级 `VEX-30M Heavy`，修正 `MuzzleMount.Z = 0.04650` 同轴贴肩）、在 V7 前鼻罩两侧加装无布尔双侧 5 槽 CNC 皮轨、锻造 4-LOD `SM_Direct_LMG201_0_1_{RL,BL}` 并复用 `SM_FL01_Direct_Std`（双槽 0 穿插接触间隙 `<= 0.00036 mm`，30 组挂件×前握把 0 穿插），完成 9 处 C++/JSON 接入（含 3P 专服同步键）、`FPSGAMEEditor` 编译（`BUILD_EXIT=0`）、冷启动核查、官方图标刷新与 UE 5.8 D3D12 6 组配装实拍（[Wave 1 说明](Tools/Weapons/LMG201TacticalAndMuzzles_20261222/README.md) · [D3D12 验收板](F:/FPSGAMEData/ArtReviews/Weapons/LMG201TacticalAndMuzzles_20261222/QA_Wave1_UE5_D3D12_Muzzles_Rails_DirectR3.png)）。
- [x] **QJB-201 Wave 2 R5 正式 UE 5.8 接入 + 其余全部 7 支大弹鼓长枪 R5 换弹覆盖（`LMG201_MW19_Game_20261222`）**：已完成 QJB-201 `SK_LMG201_Cover10` 11.35mm M27 密排弹链＋14 钢桥入库（17 槽 4-LOD）、`/Game/Weapons/LMG201_MW19_R5/`（29 条 60Hz 动画 + 4 前握把参考姿 + 48 条 48kHz Foley 音效 + `AlwaysCook`）、完整 C++ 接线与专服 3P 音轨隔离；同步将 R5 贴形托握（非空仓）与零扭腕击落（空仓）大弹鼓换弹覆盖至全部其余 7 支大弹鼓长枪（`AKM` 2 / `A762` 2 / `Saiga-12K` 全 6 握把 12 含 `R=9.68cm` 径向贴形 / `M4A1` 2 / `HK416` 2 / `QBZ-191` 2 / `M16A2` 全 18 套 36，共 **58 条**，AK 保留右手拉栓、AR/QBZ C2 拼接左手拍挂机，统一 `KnockoutDrum` `f24..f45` 零误差衔接；手枪 `ue_g18` 保留不动）；全部 **140 资产** 无头入库回读零错（`≤0.0328° / 0.00013 cm`）、`FPSGAMEEditor` 编译通过（`[761/761] BUILD_EXIT=0`）、UE 5.8 D3D12 24 帧实拍双板目检通过（[说明与回退](Tools/LMG201_MW19_Game_20261222/README.md) · [D3D12 板 1](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/Game_R1_QA/UE58_D3D12_QA_Plate1_QJB201_Wave2_R5.png) · [D3D12 板 2](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/Game_R1_QA/UE58_D3D12_QA_Plate2_All7Rifles_DrumR5.png) · [SHA-256 备份](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201_MW19_GMod_20261222/Game_R1/Before/)）。
- [x] **QJB-201 Wave 2 R5 PIE 实测 4 项专项精修（Game R1b）**：① 导出 V4 4K PBR 3-LOD `SM_LMG201_Mag40_R5`（Non-Nanite），根治 `reload` `-94.5 cm` 尾段瞬移并在 `M4DrumVisual.cpp` 补齐原厂 40 发与聚合物弹匣战术双匣 L-Swap（含透明弹窗满/余弹区分）及空仓击落衔接；② `FPSGunplayAnimInstance.cpp` 接入 `LMG201_MW19_R5`（`bMW19Rifle`/`bLoopAimClip`）并升级 `LongGunCalibration.inl` 为 60Hz `EFill::Native`，根治开火中腰射 ↔ ADS 闪动；③ `FPSGAMECharacterActionPose.cpp` 检视放行 `GripRouted` + `ResonanceWindows.inl` Route 1 补全 25 条 `A_LMG201_MW19_*` 离手/回握窗口（`bad_seated=0`），根治共振握把检视前后及接触前直指乱入；④ `charge_rack.py` 移植 MW19 AKM 完整 86 帧 60Hz 拉栓枪身+镜头+67ms 枪机回弹甩手序列并重烘 4 条拉栓动画。UE 5.8 无头入库回读零错（`≤0.0314° / 0.00007 cm`）、`FPSGAMEEditor` 编译 `BUILD_EXIT=0`、[D3D12 板 3](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/Game_R1_QA/UE58_D3D12_QA_Plate3_QJB201_4Fixes.png) 目检通过。
- [x] **QJB-201 Wave 2 R5 PIE 实测 3 项专项精修（Game R1c）**：① 根治装大弹鼓后瞬间消失（`convert_tracks.py` 锁紧 `reload_drum` / `reload_empty_drum` `f108..end` 消除 `-102.2 cm` 离屏瞬移 + `M4DrumVisual.cpp` 补齐 `LMG201LargeDrum` 1P 投影/`BoundsScale=5.0`）；② 根治普通与空仓大弹鼓换弹左上臂扭曲/跳变入镜（修复 `clavicle_l` 63.9° 跳变至 `0.60°/1.00°`、改为相机空间稳态肩锁与下外安全肘走廊，并同步刷新其余 7 支大弹鼓长枪 58 条动画）；③ 在 `SK_LMG201_Cover10` 右侧实雕真 3D 开口抛壳窗+亮钢往复 `WPN_bolt`（全行程 `-9.6 cm` 零穿透）+ `130 mm` 开放式拉机槽钢导杆 + 静姿零偏移 6 槽防滑 CNC 两段折叠拉机柄（17 槽 4-LOD），同步修复 `draw_first` `f75..f96` 幽灵手 `+22 cm` 跳变与 4 段拉栓单帧翻肘（指钩贴合旋钮 `0.004–0.006 mm`）。无头入库零错（`≤0.0328° / 0.00013 cm`）、`FPSGAMEEditor` 编译 `BUILD_EXIT=0`、[D3D12 板 4](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/Game_R1_QA/UE58_D3D12_QA_Plate4_QJB201_DrumArmHandle.png) 8 面板目检通过。
- [x] **QJB-201 大弹鼓原位升级替换为最新 `DrumV2_MW19` 并删除旧模型/贴图/材质（Game R1d）**：将 `/Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum` 原位替换为与全步枪统一的 `57,972` 面双 4K 烟熏玻璃余弹窗 `DrumV2_MW19`（Non-Nanite 4 LOD + 3 凸包碰撞、复用 `/Game/Weapons/M4A1_MW19_R8/DrumV2/` 共享材质 `+0.0 MB` 显存，弹匣井零缝、扳机护圈 `+11.72 mm`、抛壳窗净距 `+6.97 mm`、R5 手位误差 `0.06 mm`）；已删除旧 `M_LMG201_V3_LargeDrum`、`T_LMG201_V3_LargeDrum_{BaseColor,NormalDX,ORM}_4K` 与旧网模 `SM_D47_389c567d6d`（释放 `31.56 MB`，备份见 [`Before_DrumV2/`](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201_MW19_GMod_20261222/Game_R1/Before_DrumV2/)），冷重载校验与 [D3D12 板 5](F:/FPSGAMEData/ArtReviews/Weapons/LMG201_MW19_GMod_20261222/Game_R1_QA/UE58_D3D12_QA_Plate5_QJB201_DrumV2.png) 6 面板目检通过。
- [ ] **QJB-201 Wave 2 R5 及全 8 支大弹鼓长枪实机 PIE 试玩复核**（`runtime_tested=false`）：进游戏复测 QJB-201 本轮大弹鼓 `DrumV2_MW19` 换装与换弹表现、普通/空仓换鼓左上臂、右侧开口抛壳窗/钢枪机/6 槽折叠拉机柄及首次装备与各空仓拉栓。

## 白崖深窟 · 蓝晶矿冢（2026-12-12 暂停）

- [ ] **蓝晶矿冢 `BlueCrystalMineTomb`** 暂停在无头版 V2 概念设计。保留晶化手脚、工装躯干、腰灯、整片软足与双触手，不使用矿工头部或头盔。待用户明确恢复后再进行建模、绑骨、喷吐与触手攻击及 UE 接入。尚未进入游戏。[主图](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalMineTomb/ConceptV2_20261212/BlueCrystalMineTomb_Hero_V2.png) · [三视图](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalMineTomb/ConceptV2_20261212/BlueCrystalMineTomb_3View_V2.png) · [攻击图](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalMineTomb/ConceptV2_20261212/BlueCrystalMineTomb_Attacks_V2.png)

## AKM 传说枪身 · 铁鲟·赤脊与玄隼（2026-12-03，待用户试玩）

- [ ] **玄隼 R4** 在游戏中确认裸护木与短前握把两种外观，重点看上脊向前收口、首个侧窗的弧形反光和下排槽的暗部。正式枪匠台已有同机位对照及原厂机瞄居中记录，外观接受度待用户确认。
- [ ] **铁鲟·赤脊** 试玩单发节奏、红色光束余辉和暴击击杀。核对不同火球配置下的爆炸伤害与范围，以及联机时的光束落点和击杀反馈。实装数值与恢复入口见[本批交付](Publication/AKMLegendaryBodies20261203/README.md)。

## 白崖采石场 · 岩壁洞窟地牢「白崖深窟」（2026-11-29，用户判定当前开发不合格，待重做）

- [ ] **现状**：R1/R2 版本模型观感与整体品质未达验收标准（用户于 2026-11-29 明确判定“地牢开发不合格”），暂搁当前地牢开发，优先确保采石场本体闭环与联机性能稳定。
- [ ] **后续重做要求**：
  - 重新评估洞窟岩壁入口与地下矿道/溶洞/晶矿裂隙/古矿脉圣殿的美术路线、体量、材质精度与空间叙事，避免生硬拼块与简陋手工结构感；
  - 入口与 `L_ForestQuarry` 白崖岩壁自然融合，交互/远征/联机传送闭环保持可用；
  - 每一主题区域先出高质量样板并通过用户目检拍板，再铺开多主题随机拼接与联机刷怪/掉落机制。
- [ ] **当前现场留档**：概念参考 `SourceAssets/QuarryCavernDungeon20261128/`、旧脚本 `Tools/WorldGeneration/QuarryCavern/`、改前采石场子关卡备份 `F:/FPSGAMEData/ArtProduction/QuarryCavern/R1/Before/L_ForestQuarry.umap`（保留以便后续重构复用或替换）。

## 双持尼泊尔弯刀：待机／走／跑／三连击／重击（2026-10-25～27，用户 10-27：这段开发均成功）

主手和同组副手都装弯刀时进入双持。作者源 `SourceAssets/DualKukriIdle20261025`，记录见 [双持弯刀](Weapons/dual-kukri-idle-20261025.md)。

**参考源**
- **视频**：Bilibili [BV19dUqBJECT](https://www.bilibili.com/video/BV19dUqBJECT/)《通用传家宝 绝命二重奏 全动作展示》，UP 主「破在没杰」（号主 @Phanjay），Apex 传家宝双刀。
  - 章节：握持姿势 0–40 s／切刀 40–73 s／近战 73–113 s／检视动作 113–163 s／换色 163–212 s。
- **用到的时间**（文件时间，和用户给的时间一致）：
  - 站立握持 2.0–4.15 s，读数帧 3.50 s（2.0–2.3 s 是拔刀收尾），用于待机和行走；
  - 奔跑 16.75–18.4 s，读数帧 17.50 s；
  - 起跑转刀 16.13–16.87 s（两把刀带残影整圈转）。
- **本地副本**（不入库）：`Saved/Reference/DualKukriBV19dUqBJECT20261025/`。
  - `ref_1080.mp4`：1080p30 avc，yt-dlp 格式 30080；
  - 元数据：`info.info.json`、`meta.txt`；
  - 逐帧：`idle_frames/`（1.9–4.4 s）、`run_frames/`（15.5–19.5 s），帧号 = 秒 × 30；
  - 读数网格与放大图：`sheets/`（站立 `grid_105_*`；奔跑以 `grid_run_TR.jpg`、`grid_run_B.jpg` 为准，`grid_run_525.jpg` 是 R1/R2 用过的低精度读数）。
  - 重新下载和抽帧：`SourceAssets/DualKukriIdle20261025/Reference/extract_idle.py`；奔跑帧的 ffmpeg 命令在 `Reference/track_run.py`。

- [x] 待机 `A_Kukri_DualIdle`（3.0 s 循环）：X 交叉握持，左拳是已认可右拳的镜像；R2 按真实网格把两刀间距拉到 ≥1.43 cm。用户 2026-10-26：待机可以。
- [x] 行走 `A_Kukri_DualWalk`（0.9 s）：待机握持上整套手臂刚性摆动，两刀间距恒为 1.5 cm。用户 2026-10-26：行走可以。
- [x] 第一人称运行时：
  - 第二把 `SM_Kukri` 挂在 `hand_l`；快捷装备会把第二把弯刀放进副手；进出双持时左臂单独淡化 0.25 s。
  - 双持时左手施法被挡，喝药和进食收刀。
  - 三条动作已导入，Game 与 Editor 目标构建成功。
- [x] **冲刺 `A_Kukri_DualRun` R4**：用户 2026-10-26 确认基本合格。右手反握、刀朝正前方（突刺语义），拳在右上角，前臂沿右缘竖直；左手正握、刀身向前，拳在左下、前臂从左侧进画。
- [x] **R5–R15**（2026-10-26～27，用户 10-27 确认这段双持开发均成功）：
  - 进出冲刺不再转刀：右刀跟着手臂 0.24 s 的淡化在拳里翻半圈到反握，离开时同样翻回。
  - 双持冲刺攻击伤害 = 两把刀的物理面板之和，再套冲刺攻击公式（`DashAttackStats`，客户端和服务端同一个函数）。惯性位移和单持走同一条路径（约 1 m），没有改。
  - 三连击第一下 `A_Kukri_DualAttack`：右刀按单持第一段横劈，劈完沉下；左刀随后按镜像从左向右劈，每把刀各自命中、各自顿帧。
  - R6 第二下 `A_Kukri_DualAttack2`：右刀按单持第二段左上→右下斜劈；左刀先从右刀上滑开、沉到下方，0.5 s 后按镜像右上→左下斜劈。
  - R7/R8 第三下 `A_Kukri_DualAttack3`：参考 84.20–85.33 s（#5「双刃断川·破军势」）。R8 按参考打击帧改成右拳从右侧打进、刀横着指向准星，左拳从下方升起、刀朝上指向同一点，两只手腕都在认可握姿附近（R7 两刀直指画面深处、手腕尺偏 43°）；放慢到基础攻速 0.38 s 刺中（R7 0.30 s），clip 2.05 s。R9 左手改成右手的镜像。R10 两把刀转到离正前方约 48°、向上斜指准星，前臂改为正对前方的直拳，两只手腕伸 −1.5°、尺偏 24°、扭转 17°；蓄力位沉到画面下角，沿刀身直线刺出，打击时刻镜头前推和命中按压加强（`DualThrustStrike`）。镜头曲线（刺中猛甩约 5°、视场冲开约 11°、翻滚抖动）按新节拍重映射，加强顿帧、冲击和 150 cm 击退，突进 1 m。两把刀各自命中。Editor、Game 已构建。`FPSMeleeMovementNetwork.cpp`（R7：服务端放行双持 `Thrust` 位移）发布时按 Integration 补丁处理。
  - R11 双持重击 `A_Kukri_DualHeavyCharge`／`A_Kukri_DualHeavyRelease`：参考 78.20–79.30 s（#3「X」）。蓄力时 X 握姿向两侧打开、两拳沿两侧抬起，手腕后扳把刀放到两肩后，两拳停在画面上缘两侧；R12 按用户意见改成左右手臂交叉的 X 斩：右手从右上劈到左下、左手从左上劈到右下，刀拖在拳后，两臂交叉时两刀在上方交叉成 X；左手按与右手的间距约束走得略低略深。R13 加了两条交叉的空间扰动带（`KukriDualRiftRibbons.h`）；R14 加大交叉幅度（右拳到最左下、左拳越过中线到右下），劈完双手和刀交叉着出到屏幕下方，在画外分开，再从下方抬回握姿。R15 空间扰动改为两条直线组成的 X；刀跟着拳转向前下方一起出画，0.167 s 起画面里没有手和刀；去掉顿挫（不叠单持重击快慢曲线、挥空不硬停、命中顿帧 ×1.2、关键姿势等速重排 + C2 样条、镜头五点平滑）。蓄力和出手镜头按参考配准。两把刀各自命中，不放剑气。蓄力、体力、伤害、服务端回执沿用原重击流程。
  - 还没处理：参考起跑是两把刀带残影的整圈转刀（16.13–16.87 s）；冲刺步频 0.667 s，参考约 0.5 s。
- [x] 完整性与联机复查（2026-10-27，见[记录](Weapons/dual-kukri-idle-20261025.md)）：修了双刀突刺击退联机无效、双持命中令牌消耗翻倍、双持重击训练重复计数、副手收起后左刀仍判定、第三人称远端动作时钟五处；未联机实测。共享宿主 `ColdSteelPlayerState.cpp`、`FPSMeleeMovementNetwork.cpp`、`FPSCharacterMovementComponent.h` 按 Integration 补丁发布。
- [ ] **R16 待用户实机确认**（2026-10-27）：双持待机两刀前倾、分开，按猎手刀身（长刀身）包络重拟合，间距 2.46 cm；双刀突刺左手低 3 cm、双持重击出手左手错开，长刀身下也不穿模；8 条双持动作已重新导入。第三人称双持套猎手刀身未检查。
- [x] **R17 双持拔刀**（2026-10-27～28，用户「合格了，工作结束了」）：`A_Kukri_DualEquip`，右手单持抛刀接刀，左手镜像、晚 0.067 s，两拳各往外 6 cm、接刀前后前后错开，自然进双持握姿；左刀飞行按 60 Hz 表驱动（`KukriDualEquipBlade.h`）。第三人称拔刀左手不抛。
- [ ] 双持下的上挑、冲刺攻击（双手跳劈）、F 刀把仍用单持动作，左手垂到画外；大旋风已接入双持判断但动作未核对；第三人称远端能看到左手弯刀，但双持动作仍套单持的第三人称动作；副手弯刀的耐久等结算未核对。
- [x] 已发布：提交 `859910f7` 推到 `origin/main`（2026-10-28）。共享宿主（`FPSGAMECharacter.cpp`、`FPSPotionUseComponent.cpp`、`ColdSteelProfileRuntime.cpp`、`ColdSteelPlayerState.cpp`、`FPSMeleeMovementNetwork.cpp`、`FPSCharacterMovementComponent.h`）按 `Docs/Publication/DualKukri20261028/Integration` 的 6 份补丁处理；改前备份与差异在 `Saved/TaskBackups/DualKukri-20261025-224430/`。`NOTE.md` 标明了 `ColdSteelProfileRuntime.cpp` 里另一会话的近战数值段，不属于本任务。

## 五款背包当前状态与整理（2026-10-23）

- [x] 行军包／登山包修复、重装远征包、简易斜挎包 GravityFitR3 与开拓者包接入已落盘；开拓者主背包 +3 行，夹层横 12 × 竖 6。
- [x] Editor/Game 构建、81 项容量迁移、30 套组件生命周期、14 阶段同机主客机检查完成。真实网络仅覆盖开拓者／重装远征，含延迟丢包和重连。
- [x] 已否定模板、旧发布器、旧概念及备份带散列归档；源码和配置按明确路径发布，技能维护源与项目引用同步。
- [ ] 实际奔跑画面、完整死亡流程、跨机打包和专用服仍待相应体验；本次整理不重复运行测试。

详见[发布与恢复边界](Publication/Backpacks20261023/README.md)。以下旧背包段落按历史阶段阅读。

## 尼泊尔弯刀重击（2026-10-24）

- [x] 按 BV1CeYUeSE7b 115.60–117.00 s（近战（跳跃）#12 ↙）逐帧拟合：蓄力 `A_Kukri_HeavyCharge`（右上抬刀、左手平衡，2.0 s，蓄力段拉伸到实际蓄力秒数）、出手 `A_Kukri_HeavyRelease`（右上→准星→下方正中，35/30 s）；镜头远景配准写成 `KukriHeavyRhythm::Charge*` 与 `KukriRhythm::Heavy*`，节奏 `HeavyTempo`，打击时刻 0.142 s，剑气 `KukriRiftRibbons::Heavy`。见 [弯刀重击](Weapons/kukri-20261020.md)。
- [x] 接入技能 `heavyStrike`（与双手剑同一规则：左键按住蓄力，轻点/未蓄满 = 普通连击；快捷栏蓄满自动出手），服务端蓄力计时、体力账与重击回执；资产后台 commandlet 导入成功。
- [x] Game、Editor 两个目标构建成功（编辑器关闭后构建）。
- [x] V2（用户：蓄力刀身朝后、刀把朝前，回砍更快更有冲击力）：蓄力改为抡锤式后扳（刀压在右肩后、只露刀把），出手从肩后直接回砍（松手到准星约 0.056 s），顿帧 ×3.0、到点冲击加大、剑气改窗；重导、Game/Editor 构建成功。见 [弯刀重击 V2](Weapons/kukri-20261020.md)。
- [ ] 用户实机测试（蓄力手感、轻点是否仍跟手、镜头幅度、顿帧、剑气；联机未测）。可调：`KukriHeavyRhythm`（TapSeconds、Tremble、Charge*）、`HeavyTempo`、`Strikes[4]`、`Swings[4]`、`Rifts[4]`。

## 尼泊尔弯刀上挑（2026-10-23）

- [x] 按 BV1CeYUeSE7b 106.20–107.30 s（近战（滑铲）#9 上撩）逐帧拟合右臂、关键帧左手平衡，`A_Kukri_Uppercut` 38/30 s；镜头远景配准写成 `KukriRhythm::Upper*`，节奏 `UpperTempo`（约 1.42 s），打击时刻 0.350 s、剑气、120 cm 突进。见 [弯刀上挑](Weapons/kukri-20261020.md)。
- [x] 接入技能 `swordUppercut`：快捷栏持弯刀时释放，出手扣费与冷却、服务端出手/命中/突进授权放宽到单手近战；commandlet 导入成功，Game/Editor 构建成功。
- [ ] 用户实机测试（手感、镜头幅度、顿帧、剑气、突进距离；联机未测）。可调：`UpperTempo`、`Strikes[3]`、`Swings[3]`、`Rifts[3]`、`KukriUppercut.cpp` 的 `LungeCM/LungeStart/LungeEnd`。
- [ ] 待用户决定：上挑沿用技能共用的强制击飞（`AttackMeta` 0x14）；锤握下上撩时刀身偏水平（参考是竖刀）。

## 尼泊尔弯刀第三段 V12：单手低位戳刺（2026-10-22）

- [x] 评估后新做替换：按 BV1CeYUeSE7b 1:34.77–1:35.97（近战(蹲) #5 戳）逐帧拟合单手戳刺，38/30 s；V8–V11 双手前刺归档 `trash/kukri-20261022-v12/`。
- [x] 镜头按参考远景逐帧配准写成 `KukriRhythm::Stab*`，前推 9 cm 代替冲刺位移；确认命中滚转 `HitRoll` 2.2；删除 `PhaseRate`／`ThrustCamera`。见 [弯刀 V12](Weapons/kukri-20261020.md)。
- [x] V12b：第三段太快，按真实秒量速度后加平滑分相时钟 `KukriRhythm::StabTempo`（翻刀、刺出、停顿、收回放慢，画外加快），整段 1.98 → 2.59 s；动作键未改，Game/Editor 构建成功。
- [x] V12c：第三段改成快慢对比（拉回定格 0.1 s → 0.074 s 加速刺出到点硬停 → 2 cm 过冲回弹）；到点那一刻挥空也硬停 0.035 s 并给镜头冲击；命中顿帧 0.15 s、视模前压、血雾/碎屑、破风声与闷响；不加击退。见 [弯刀 V12c](Weapons/kukri-20261020.md)。
- [x] V12d：快慢对比、打击时刻（刀扫过画面中心）、挥空停顿 0.025 s、延后命中提示、血雾与闷响推广到第一、二段；顿帧加重；Game/Editor 构建成功。
- [x] V12d 用户认可。
- [x] 挥砍剑气（空间扰动）：复用双手剑 `M_RuneRift` 折射材质，三段各一条作者轨迹弧形带（`author_kukri_rift.py` → `KukriRiftRibbons.h`），运行时动态网格，跟作者时钟展开、真实时间溶解漂出；Game/Editor 构建成功。
- [ ] 用户实机测试剑气的位置、强度与持续时间（参数 `KukriRhythm::Rifts`、`author_kukri_rift.py`）。
- [ ] 待用户决定：是否加参考里的真实冲刺位移（约 2 m；可复用双手剑突刺的 `ApplyMeleeLungeStep`，但联机授权 `AuthorizeMeleeMove` 目前只认双手剑，需要新增一种近战位移）。
- [ ] `D:\FPS3D\VaultCache\FabLibrary\` 已清空：重跑 `author_kukri_model.py` 或要预览带贴图时需重新下载 Fab「Kukri」原件。
- [x] 刀面白色马赛克：`SM_Kukri` 材质槽落回 `WorldGridMaterial`，已用 `repair_kukri_material.py` 赋回 `M_Kukri` 并保存；导入脚本的赋值改为 `set_material` + 读回。视模插槽警告刷屏已修，Game/Editor 构建成功。未实机确认。
- [ ] 未提交 Git。

## 尼泊尔弯刀三段连击 V11（2026-10-22，用户："先这样，基本可以"，暂停）

- [x] 三段之间加双手剑式攻击间隔：命中窗结束后才缓冲点击，回到架势再接下一段，0.85 s 内再点续段，超时从第一段重来。
- [x] 第二段按 BV1CeYUeSE7b 1:24.33–1:25.60（近战 #1）逐帧重做左上→右下斜劈，38/30 s，与第一段同长；专属镜头曲线 `Diag*`（×1.3），命中顿帧 ×1.2、冲击 ×1.15。
- [x] 第三段改为架势起手，保留 V10 前刺主体；`A_Kukri_Attack2/Attack3` 已导入，Game/Editor 构建成功。见 [弯刀 V11](Weapons/kukri-20261020.md)。
- [ ] 用户实机确认后再微调（均为参数，不需重做动画）：攻击间隔长短（`ComboResetSeconds`、`BufferOpen`、`attack_seconds`）；第二段蓄势时竖在左上方的刀身是否读成反手收刀；第二段镜头幅度 `CameraGain` 1.3 与俯仰 0.7。
- [ ] 未提交 Git；发布时按 [弯刀文档](Weapons/kukri-20261020.md) 收尾节的范围，只暂存本武器相关文件与行。


## 裸手 V9 推广（2026-10-17 起，分批交付）

用户认可 M4 样板后要求推广，并逐把排查扭曲和错误。详见 [V9 推广记录](Characters/bare-skin-v9-rollout-20261017.md)。

- [ ] 10-18 全部完成，待用户统一在游戏里检查。内容包括：111 份网格（视模、裸臂、腕部覆盖、露指皮肤）按正确动画数据重建矫正形状；全部网格写入过渡姿势矫正（`JC_Pose_*`）；动画恢复原文件后按数据模型一次性重写（前臂扭转、真正的坏关键帧、扭转分支）。HK416、G18、Pit Viper、SteelWarhammer 已从干净模板重新派生，重点看握点。Super90、M870 换成 V9 材质，RSH12 丢失的 UV0 已修。
- [ ] R3（10-19）待用户检查：
  - 手绕前臂超过人体极限的动作 46 → 0：多数撤掉骨头空转；战锤上挑、快速近战的左手改了转向，由用户确认。
  - 肘内扭转超过 90° 的动作侧 351 → 191。
  - 过渡矫正第二轮、第三轮已写入：各武器全部动画中最差那一帧多数在 15 个针孔以内（LMG201 70 → 12、QBZ191 7、A762 6）。镐在战锤检视里的一帧仍有 15 个，要给运行时驱动加上臂旋转特征才能分开。
  - Pit Viper ×3、Super90 视模的武器材质槽错位已恢复：握把荧光绿，以及枪栓和侧挂弹壳材质互换，源头是 10-14 的掌心修补。
- [ ] 仍有残留：肘部高速打转的动作（PKM 换弹、符文剑劈砍和旋风）保持原动画，肘内扭转仍大。
- [ ] R3c/R3d 复查（10-19，已全部写入，待用户检查）：
  - 转向改写的 bug 已修，左手只在真正跨过 180° 的几帧改动。涉及 M4 棱镜弹鼓换弹、ASH12 上膛、M16 拉柄等 49 个动画。
  - 手枪检视等 9 个动画：肘部修正不再把手推过 180°。
  - 受影响的组按最终动画重做过渡矫正（第四轮，70 份网格）。
  - 矫正组件只在本机控制或观战的角色上运行，专用服务器不运行，Editor 和 Game 已构建。
  - `SourceAssets/**/Before/*.uasset` 备份在 12:06–12:09 被外部清理删除，更早版本已无法从本机回退（10-20 更正：本批 `Before/Content/` 下仍有 136 份 10-18/10-19 各轮写入前的备份幸存）。认可版本已备份到 `D:/FPS3D/FPSGAME_Backups/BareSkinV9Baseline20261019/`。
- [x] 10-20 废案与中间产物已归档 `trash/bare-skin-v9-scratch-20261020/`（10,745 个文件、5.4 GB，带 sha256 清单）：回退版脚本与回执、一次性探针/实验、运行日志、已消费 payload 与被取代的片段数据。正式管线与基准数据保留在 `SourceAssets/BareSkinV9Rollout_20261017/`。

## 裸手 V9：M4 样板（2026-10-17，待用户体验）

只改 M4 视模：腕部和肘上两圈旧接缝抹平，法线统一；前臂截面和骨性起伏重塑；新 UV0 加自然写实贴图与 `M_M4SkinV9`；14 个肘、腕弯曲矫正形状，由 `FPSArmJointCorrectiveComponent` 驱动。读回核对通过，Editor 与 Game 均已构建，未运行游戏。详见 [V9 M4 样板](Characters/bare-skin-v9-m4-sample-20261017.md)。

- [ ] 用户在游戏里看 M4（不穿衣袖、不戴手套）：腕部和肘部是否还有线、皮肤质感、静脉与皱纹强度、待机和换弹时肘腕的形状。可用 `fps.Arms.JointCorrectives 0/1` 对比矫正开关。
- [ ] R2 左手针孔已修（拇指根静止折回、握枪指根折穿、伸肘折穿），待用户复看掌心和指根。换弹、冲刺、右手上膛等过渡姿势仍有少量翻面，如果看得见，要给这些姿势做带完整姿态特征（不只是四指角度）的矫正形状。
- [x] 认可后推广（10-17 – 10-18 已完成，见上一节）：新 UV0 与贴图迁移到各派生网格；共享父材质和 Super90／M870 专用材质换成 V9；按各原生骨架生成矫正形状；M4 穿衣袖时用的 `WristCoverage`、`BareArmsV7` 一并更新。

## 裸手表面 V8（2026-10-16，待用户体验）

母版、20 份 Authored、20 份 Editable Blend 和 124 份 UE 第一人称皮肤网格已修复：09-25 扇形补片的翻折（穿孔漏空）、掌心微小退化面，以及 ASH12／M16 等预变形姿态的错误法线。5 个共享皮肤父材质并入了 Super90 的纹理清理和腕部过渡。读回核对全部通过。详见 [V8 记录](Characters/bare-surface-v8-20261016.md)。

- [ ] 用户在游戏里确认手掌、拇指根部没有透洞，皮肤纹理和腕部过渡观感可以接受；本轮没有运行游戏或渲染。
- [x] 武器自有派生源已同步：37 份 FBX、70 个 Blend。Super90 两份 JointSurface 候选网格的掌心小孔也已补上。
- [x] M870 会话做左肘修整后出现的法线偏差已补齐：`SK_M870_V7` 47 处、`SK_M870_BareArmsV7` 53 处，回执在 `BareHandAudit20261016/InstalledM870/`。
- [ ] M870 快速装填已按默认方案完成，资产已保存、读回核对，并做了代码接入，详见 [M870 快速装填](Weapons/m870-speedloader-20261016.md)。待用户体验：推入节奏、导向件贴合、空仓泵动与音效同步，以及装了前握把后的回握。

## Super90 快速装填对准＋加速推入（2026-10-16 R27，待用户体验）

用户认为 R25 的“对准然后加速推入”更好。[R27](Weapons/super90-speedloader-r27-align-drive-20261016.md) 原样保留 R25 的对准段（对接后减速到约 0.12 倍停顿），重做推入段：连续单调加速到压实前，只在最后一帧制动，去掉 R25 推入末段的回落与软着陆。R26b 左手层按新时钟重新采样，脱离原声对齐保持。

- [ ] 用户体验 R27 推进节奏；本轮未运行游戏或渲染。

## Super90 快速装填推进解焊与甩开去僵（2026-10-16 R26，已被 R27 时钟替代）

用户反馈左手僵硬、机械感强，最僵为对接与推进、推到底后甩开；选定先做推进时钟 + 推进解焊，幅度“明显”。[R26](Weapons/super90-speedloader-r26-push-flick-20261016.md) 保留 R25 分界与总时长，去掉慢对准段中途 0.12 倍的近停（现 0.26–0.30 倍）；推进中手绕握钮轴有对接接住、蓄腕、发力回正与掌指收紧，压实后先剥离握钮、手腕领先，手指由近到远拖尾，并去掉甩开与回握/撤手之间的停顿。14 段动画与四份握把 Profile 已经编辑器桥保存，Game 目标构建成功；Editor 目标因编辑器正在运行尚未重建，PIE 在重建前仍用旧推进时钟。

- [x] 用户体验 R26a：变化不明显且音画不同步。原因是去停顿的重定时让回握／撤手大摆提前 3–5 帧，跑到脱离原声之前；R26b 已把重定时限制在脱离原声之前，大摆恢复安装版时序。
- [x] 导入 R26b：用户关闭 UE 后经后台 commandlet 保存 18 项，读回压缩数据与 R26b 一致；无 C++ 变化。
- [ ] 用户体验 R26b 的音画同步；本轮未运行游戏或渲染。
- [ ] 明显改观的方向待用户选：对接与前段对准在画框下方，只改手在握钮上的动作，画面最多变化约 3.5% 屏宽。可选方向：支撑臂节点让权（肩肘／前臂先行）、对接段进入画面、调整枪／装填管轨迹或镜头。
- [ ] 可选后续：普通回握落手与空仓撤手→按压段的连贯化，未在本轮范围内。

## 炼药台金色细线（2026-10-19，已修复，待用户复测）

倒配料/倒药水/蘸取时，斜穿坩埚与桌面的浅金色细线（约 1px）。**待机没有，只有操作时出现**（倒料/搅拌/装瓶三种都有，研磨与沙漏没有），且**跟着手上的工具走**。

- [x] **运行期确认线源**：工作视角执行 `showflag.SkeletalMeshes 0` 后线消失 → 属骨架蒙皮，排除静态网格、后处理、镭射、hover 描边、瓶盖提取管、模型接缝。
- [x] **根因**：`AlchemyWorldView.cpp` 的 `Torso` 固定在镜头后方 `Eye+(0,-13,-35)`，而各操作手腕目标离它 82–122 cm，臂展仅约 50 cm → `Solve()` 的够手距离 `Clamp` 每帧触发，肩膀被重新推导到台面附近（位移 32–72 cm），肩部蒙皮被拉成贯穿屏幕的细带。
- [x] **为何前三轮无效**：折叠修复只处理 `!ArmBones`，而肩部蒙皮在 `clavicle`/`upperarm` 上，不在折叠范围；其余三个修复是独立问题。手臂网格本身干净（最长边 p100=1.71 cm、零退化面），是形变问题不是建模问题。
- [x] **初版修复（线消失，但引入新问题）**：锚点取「双手中点 + 沿视线 20 cm」。方向算反了——`(ReachCenter-Eye)` 是背离镜头，再 `+20` 等于把躯干往场景深处推，四种操作锚点**全部落进坩埚内部**（水平距锅心 1.9–27.8 cm），肩膀埋进锅体。用户实测发现。
- [x] **更正版修复（当前保留）**：锚点从原位置**线性滑向工作手中点**，取第一个使工作手进入安全带（clamp 上限的 90%）的位置；**只约束真正握工具的手**（`Stir`/`Timer` 的左手停在闲置位，让它参与会导致约束无解）。滑动比例落在 0.62–0.78，保留原始构图。
- [x] **数值验证**（按最终代码逐行复算）：五种操作全部脱离锅体、`Clamp` 均不触发，工作手最远 42.8–43.8 cm（上限 49.8 cm）。
- [x] **清理完成**：删除空操作的折叠代码块、临时诊断代码（曾导致面板闪退）、多余 include。最终 diff 仅 **49 增 5 删**，只含锚点修复。
- [x] **编译完成**：Editor（obj 20:47:52 / DLL 20:49:41）与 Game（exe 20:51:58），均实际重编 `AlchemyWorldView.cpp`，`Result: Succeeded`。
- [ ] **待用户复测**：确认细线消失。
- [x] **联机复核**：`AAlchemyWorldView` 为 `SetReplicates(false)` 且仅由本地 UI 生成（`PrepareView()` 有防重入），专用服务器不构造该 Actor；改动不读写任何复制属性、不发 RPC；唯一间接依赖 `Visual->HandTool()` 读复制的 `State.Tool`，只用于选择本地表现分支。网络层无影响。两点观感遗留（操作结束时锚点跳变、复制延迟下首帧走待机分支）已记录，仅影响肩/上臂，手腕不受影响。

### 独立遗留：手臂不可见（本轮不处理）

第一人称手臂在炼药台工作视角中不显示，物品呈"漂浮移动"。与细线是**独立问题**，用户决定暂不处理。已排除的方向：加载链（`bReady`/`VisualReady`/`Mesh` 均为 1）、骨骼数（`RefBones=PoseNum=BST=101`）、剔除、断链。曾误判为"空间错配"——实际上 `SetActorTransform(Station->Body()->GetComponentTransform())` 使台面局部坐标即 Actor 空间，两者自洽，该结论已撤回。

详见 [锚点修复](Art/alchemy-gold-line-anchor-fix-20261019.md)。历史记录（均已被推翻或降级）：[第三轮复排](Art/alchemy-gold-line-third-audit-20261019.md)、[近裁剪面蒙皮细条](Art/alchemy-arms-near-plane-sliver-fix-20261018.md)、[RedRoot 瓶盖长提取管](Art/alchemy-cap-pipette-line-fix-20261018.md)、[枪械镭射未隐藏](Art/alchemy-laser-hide-fix-20261018.md)、[hover 排查](Art/alchemy-hover-outline-fix-20261017.md)、[接缝审计](Art/alchemy-prop-seam-audit-20261017.md)。

本轮分析脚本与截图归档在 仓库外临时目录（在仓库外，不影响提交）。未提交任何改动。

## 守寝者移动（2026-10-17，用户否定，待重做）

V18 仍被用户判定不合格。本轮停止动画迭代，保留当前接入状态作为排查断点，不能作为已认可动作复用。整理记录见 [守寝者收尾](Publication/NightWarden20261017/README.md)。

- [ ] 重新解决行走僵硬、鞠躬感，恢复肩背、锁骨、巨臂、骨盆与双腿的自然联动和重量感；不能只换动作或独立延迟手臂。
- [ ] 从源动作、原生重定向、体型适配、平台重采样/压缩到实际 AI 位移逐层定位；已有数值通过不代表视觉合格。
- [ ] 解决直行、转向、起停及速度变化时的脚底打滑，核对支撑/摆动相位、步幅与真实移动速度。
- [ ] 待用户再次授权继续制作后再推进；最终以用户游戏画面认可为准。已剔除衣物不重新接回。

## 地牢怪群卡顿与预览退出崩溃（2026-10-13，用户暂停优化）

本轮已落盘资源准备、有限实例预热、闲置预览回收、F6 战斗窗口与 AI/GPU 自动采样。最后的 DynamicWind 预览场景释放通知修订已完成 Editor 构建，未进行运行验证；不记为卡顿或崩溃已解决。收尾与证据见 [本轮发布记录](Publication/DungeonPerformance20261013/README.md)。

- [ ] 继续时先验证退出试玩、图鉴/物品图标重开与预览场景恢复；保留当前画质和插件。生命周期修订见 [崩溃记录](Performance/monster-attribution-and-preview-crash-20261013.txt)。
- [ ] 在用户打开 UE、尚未试玩时重新挂载 collector_version=2 自动采样；旧回调随崩溃/关闭失效。首批职员后记录 40 秒，确认 complete、原生 AI 标记与补充 JSON 齐全，接口错误不得再丢失主 trace。
- [ ] 同次区分行为树/索敌/群体警报、投影与同步/异步寻路、角色移动、动画评估、GPU Morph/SkinCache、渲染资源分配与等待；比较刷怪前、低帧、恢复段。最新恢复的迎宾第二波记录有 CPU 高耗时，不能延用旧 GPU 单因结论。
- [ ] 独立排查投手上层位置重复寻路失败；日志时序尚未证明它是首次持续低帧主因。
- [ ] 完整 GPU 预热（精英、投手、动态光追）、逐资源驻留/驱逐归因仍待完成；当前只覆盖有预算的同一职员身体光栅/蒙皮/形变，不增加隐藏整波替身。
- [ ] 在证据明确后处理等价重复工作，再评估 40–50 怪同屏的调度与性能。保留波次、攻击接触、索敌规则、模型/衣服及光追画质；本轮不继续实现或运行采样。

有效证据：Saved/DungeonEntryCaptures/20261013-141431-711385/recovered-analysis.json 与其 recovered-performance-report-receipt.json；原 trace 在首次职员出现时中断，不是完整刷怪追踪。22:22 的第二轮仅 armed，随退出崩溃终止。原始数据留本机。

## Super90 快速装填节奏（2026-10-12 R25，待用户体验）

用户确认当前动作没有问题，要求推进前 30% 慢速对准、后 70% 加速。[R25](Weapons/super90-speedloader-r25-align-drive-20261012.md) 保留完整动作轨迹，按实际枪身空间推进位置重分时间：基础倍率下慢速段约 0.231 秒、加速段约 0.154 秒，枪手、装填器、音效、镜头与一次补满共用源时钟。普通空仓 R2 与单独拉栓保持。Editor / Game 常规构建均完成并落盘。

- [ ] 用户体验慢速对准转加速推进的节奏；本轮不运行游戏或渲染。

## Super90 普通空仓抓握拉机柄（2026-10-10，待用户体验）

用户随后反馈拉栓太快、节奏奇怪。[R2 分段节奏](Weapons/super90-native-empty-pacing-r2-20261010.md) 保留原姿态和逐发装填速度，普通空仓末段按基础倍率由约 1.08 秒延长到 1.66 秒，抓柄、后拉和松手回握通过连续时钟衔接；中断续拉栓及音效同步更新。R25 的 Editor／Game 常规构建已包含该时钟；不记为用户认可。

[普通空仓拉柄修订](Weapons/super90-native-empty-grasped-bolt-20261010.md) 保留原逐发装填，在末段增加右手回握，再衔接原速 R24 左手抓柄、后拉、释放和恢复持枪；同步机械音效、提前结束装填的时钟映射及上膛完成。五份游戏资产与五套可编辑动作已保存，Editor / Game 必要构建成功。

- [ ] 用户体验普通空仓逐发装填后的拉柄衔接；本轮未运行游戏或渲染。

## Super90 移动右手统一待机（2026-10-10，待用户体验）

[移动握姿修订](Weapons/super90-locomotion-idle-right-grip-20261010.md) 按用户认可的待机右手，统一 walk / run 完整右链及四种前握把差量，保留移动枪身起伏。六份游戏资产和十套可编辑动作已保存；待机本身、快速近战及换弹动作保持。

- [ ] 用户体验站立与普通移动切换时的右手握姿；本轮未运行游戏或渲染。

## 魔法书（2026-10-12，开发与发布收尾）

V30 自然开合、16 面书页与方向修正、受击快速翻页后合书落掌／V3 拇指避让、空手同速近战、魔攻强化及服务器专注结算已实现。此前 V18/V19 和旧 recover 的开发待办由当前实现取代。检查、当前源码、必要资源与可恢复归档见 [收尾发布](Publication/Spellbook20261012/README.md)。源码／离线合同检查和构建不代表实际联机或视觉验收；本轮没有运行游戏。

## Super90 快速近战右腕臂（2026-10-10 R9，待用户体验）

[R9](Weapons/super90-quick-melee-right-arm-r9-20261010.md) 继续处理 R8 右前臂鼓起、腕部收窄和深肘褶：辅助骨回到肘—腕轴线的实际站位，只分配轴向转动，右肘表面局部平顺。保留右掌、手指、肩肘路线、枪路、左臂竖直收拢及动作时钟。近战序列、四份握把 Profile、两份 Super90 网格和五套可编辑动作已实际落盘。

- [ ] 用户体验右前臂轮廓、腕部过渡、肘部折痕与枪托间隙。本轮后台保存，没有运行游戏或新增渲染，不视为视觉验收通过。

## Super90 拉栓机匣后部穿模（2026-10-10 R24，待用户体验）

[R24](Weapons/super90-speedloader-r24-bolt-rear-stop-20261010.md) 按用户红圈定位到枪机后端：原额外后拉 24 mm 超出机匣空间，现缩至 5 mm 并同步左掌接触及松手回握位移。八段快速空仓／单独拉栓动画和四份握把 Profile 已实际保存；保留推进动作、原节奏、音效、相机和 R7 快速近战。

- [ ] 用户体验拉栓后止瞬间的机匣后部轮廓；本轮未运行游戏或新增渲染。

## Super90 快速近战左腕臂（2026-10-10 R7，待用户体验）

[R7](Weapons/super90-quick-melee-20261008.md) 按用户纠正的“左臂贴近身体竖直折叠，右手前送枪托”重做整枪和双臂，替换 R6 锁住旧横甩路径的理解。五种握把各自保留枪根相对握点和手指，近战专用曲线继续控制支撑层交接；时长、命中与玩法时钟保留。作者源、五种可编辑动作、近战序列及四份握把 Profile 均已落盘。本轮没有新增 C++，无需重复编译。

- [ ] 用户体验快速近战的左腕扭转、肘部轮廓及收势衔接；本轮未启动游戏或渲染，不以构建成功替代视觉认可。

## HK416 首枪顿卡（2026-10-10 用户判定都不合格，暂停）

症状：每局首次开火卡顿，其余时间流畅；M4A1 等未对比时误以为是 HK416 专属。

**排查结论（日志+代码双证，未实机确认）**：不是射速（0.075s 正常，G18 0.05s 更快），而是**首发懒初始化风暴**——枪口 Niagara 三套系统（`NS_FPS_MuzzleFlashV10`/`SmokeShotV15`/`SmokeStreamV15`）在首次 `SpawnEpicFX`/`SpawnSmokeImpulse`/`UpdateSmokeStream` 才 `SetAsset`+注册+Activate，编译与实例建压在第一枪；弹壳/曳光的 MeshComp+MID 同样首建。日志佐证：`2026-10-07 16:17:25` 编译 0.118s 恰在 HK416 装备后 ~8s（首次扣扳机），且该局 M4A1 只装备未开火——谁先开枪谁付一次性成本。

**已做改动（Editor 构建通过，未体验）**：`FPSWeaponFXComponent.cpp/.h` 新增 `PrewarmShotFX()` 于 `Initialize()` 预热三个 Niagara 池组件与弹壳/曳光首条目（Activate→DeactivateImmediate，无视觉）；`SpawnCasing` 网格/材质选择抽成 `ResolveCasingAsset` 复用；`UpdateSmokeStream` 加休眠早退。构建回执 `Saved/BuildEditor/build-20261008-004126.log`。

**参考源（排查链路）**：射击主路径 `FPSGAMECharacter.cpp` `FireShot`(~L2445)；特效懒建 `FPSWeaponFXComponent.cpp` `SpawnEpicFX`(:935)、`SpawnSmokeImpulse`(:996)、`UpdateSmokeStream`(:1044)、`Acquire`(:460)、`AcquireTracer`(:563)；运行日志 `Saved/Logs/FPSGAME.log` 的 `LogNiagara Compiling` 与 `FlushAsyncLoading` 时间线；同步加载探针 `fpssyncload [阈值ms]`（`FPSLoadHitchProbe.cpp`，输出至 `Saved/Profiling/LoadHitch/`）。

- [ ] 用户体验：装备 HK416 首枪是否还顿；若有残留，开 `fpssyncload 15` 再打一梭取证
- [ ] 若确认修复，再评估推广（其它枪共享同一组件，预热已自动生效）
- [ ] 遗留（非本卡顿根因）：`UGunsmithSystem::Installed()` 逐发全量 JSON 解析绕过 `ColdSteelItemData` 缓存；`Snapshot` 全链逐发重算；听觉通报逐发扇出——量级小，单列优化时再动

## 缚群衣物（2026-10-08 用户否定，暂停）

整体衣物仍不合格；V18、V19 均不作为成功模板。保留已接入身体、骨架、材质和攻击，仅用户重新要求时恢复制作。

- [ ] 重新解决衣物贴合、穿模、拉扯、尖刺和动态稳定性；从现有巫婆机制及解剖支撑适配，不继续盲调失败参数。
- [ ] 后续按用户授权范围处理外观／动作体验，不以编译和保存代替认可。

618 个废案与旧过程文件已带散列移入 `trash/bound-congregate-paused-20261008`。当前 V19 保存现场及仍需保留的混合输入见 [暂停与恢复记录](Monsters/bound-congregate-paused-publication-20261008.md)。

## Super90 快速装填（2026-10-10 R23 腕臂与拉栓避让）

当前 [R23](Weapons/super90-speedloader-r23-wrist-support-clearance-20261010.md) 按用户三张截图及“待机也有折痕”的补充修正左腕、肩肘支撑和掌心／拇指拉栓避让；支撑处理覆盖待机、ADS 与回握，裸臂左肘局部表面同步调整。八个空仓／拉栓动画、四份握把配置及两个 Super90 网格共 14 项已后台保存，Editor/Game 必要构建成功。完整推进、原速、原声、一次补满、60 ms 射击间隔及 R22 镜头参数保持。源画面与局部接触已按本轮排查范围检查，尚未运行游戏，待用户体验。

用户已确认 R14 快速装填动作没有问题。R15 接入参考原声后，用户要求左手推动再快速、利落；当前 [R16](Weapons/super90-speedloader-r16-snappy-push-20261009.md) 将完整推进 36 → 24 帧，并将最初松手衔接 5 → 3 帧。完整推动、松手、脱离和回握轨迹保留，原声沿用 R15。新节奏仍待用户体验。

随后用户明确“手臂没问题，主要是手部”。[R17](Weapons/super90-speedloader-r17-hand-hook-20261009.md) 保留 R16 手臂与腕部，只修拉栓时的食指／中指勾握、拇指张开及松指时序；8 个空仓／拉栓动画和四份握把配置已保存，未运行游戏测试。

用户随后否定 R18 的换弹理解，要求恢复上一版：原动作速度不变，只需更早掏出并消除阶段间停顿。当前已 [恢复 R17](Weapons/super90-restore-r17-20261009.md) 的完整动作及原音画时钟，14 个动画和四份握把配置已重新保存，常规 Editor/Game 编译完成。Super90 的 60 ms 基础射击间隔和最低下限独立保留。更早掏出与无等待衔接尚未另做新版本。

- [x] R14 完整推进获得用户认可；少量补弹和空仓补满共用完整行程。
- [x] R15 推进 48 → 36 帧，基础播放率下约 0.615 → 0.462 秒；同步弹药、道具、前握把和镜头时钟。
- [x] 从既有参考视频截取七段原声并保存，仅用于快速装填；普通逐发装填保持原有声音。
- [x] R16 推进约 0.462 → 0.308 秒，接触、握把、原声与镜头共用新时钟。
- [x] R17 拉栓五指旋转已制作并接入；手臂、腕部、完整推进及音画时钟保持 R16。
- [ ] 用户体验 R16 更快的左手推进与原声搭配。
- [ ] 用户体验 R17 拉栓手型及松柄回握。
- [ ] 以恢复后的 R17 为基线，保留各段原速与完整过程，仅提前掏出并消除阶段间等待；空仓保留拉栓。不要重新采用 R18 的跳段与整体压缩。
- [ ] 装填器配件图标定稿与刷新。

本次按用户追加要求制作 [R19 一次补满与上臂避让](Weapons/super90-speedloader-r19-full-fill-arm-20261009.md)：推动压实后一次补齐缺弹，取消快速装填的逐发打断分支；保持动作原速，微调左臂弯面并同步四种握把。14 个动画和四份握把配置已保存；现有工程常规 Editor／Game 构建均明确编译本次源码并成功，记录于 R19 `build_receipt.json`。实机体验仍由用户进行。

用户随后指出 R19 近身左臂仍穿帮，定位在推完后的松手／拉栓段。当前 [R20 臂根修正](Weapons/super90-speedloader-r20-shoulder-clearance-20261010.md) 按实际锁子甲几何与当前取景重做肩肘避让，保留手腕、五指、完整动作及速度；14 个动画和四份握把配置已后台保存。按本轮明确要求完成源画面及导入后定向检查，未启动游戏，仍待用户实机体验。

用户继续确认“现在动作对了”，要求减轻机械感并改成抓握拉栓。[R21](Weapons/super90-speedloader-r21-response-grasp-20261010.md) 保留 R20 动作与时长，增加武器发力后的短促回弹、右前臂稍迟跟随和较小屏幕反馈；拉机柄改为四指收拢、食中指承拉、拇指侧撑。原声和机械时点不变；本轮不自动渲染或测试，具体保存状态见 R21 接入记录。

用户随后要求屏幕抖动强度参考其他枪械。[R22](Weapons/super90-speedloader-r22-camera-strength-20261010.md) 保留 R21 动画，镜头对接、压实和拉栓响应采用 ASH-12／PKM 的实际强度及共用接触倍率；替换 R21 较小的相机附加层，参考背景轨迹保持。具体构建状态见 R22 记录，实机观感待用户测试。

随后核对微调接入时发现 R21 初次动画导入目录误写为 `Speedloader21261007`。现已修正并将 15 个 R21 动画重存到实际运行使用的 `Speedloader20261007`，四份握把配置也完成对应替换；19 项保存回执与原错误记录均保留，详见 R21 的正式资产路径修正。R22 镜头保持，未运行游戏测试。

装备栏整枪贴图已单独修复：旧紫红色目录图已用当前 UE 模型和材质重出 640×320 横向图，见 [装备栏贴图修复](Weapons/super90-inventory-icon-20261009.md)。它与装填器配件图标是不同项目。

R9/R10/R11、R13 曾被否定；保留历史输入，恢复应从已认可的 [R14](Weapons/super90-speedloader-r14-preserved-push-20261009.md) 或当前 R16 制作源开始。参考与历史问题见 [原暂停记录](Weapons/super90-speedloader-paused-20261008.md)；参考视频为一次空仓装填，非空仓声音复用其中共同机械阶段。

## 苍龙附魔：V10（2026-10-07 用户确认特效合格、判定延伸成功；后续几版待体验）

2026-10-07 整理发布：V9、V10.1 原创爪与未用材质共 113 份废案（19 个 UE 包）已带散列移入 `trash/azure-dragon-retired-20261007`，见 [V10 整理发布](Combat/enchant-azure-dragon-v10-publication-20261007.md)。以下为历史记录与待体验项。

用户体验 Coherent V9 后反馈“不是很合格”。2026-10-06 用户恢复开发并选定 V10 路线：能量条改 2D 屏幕 HUD 分层（百炼图生图出高清分层源，离线烘焙为 Empty／Full／Mask／Noise／Glyphs 五张贴图，UI 域加法材质 + 屏幕空间 Slate 层），龙爪放弃 Fab 手套底模改为 Blender 原创新四指龙爪（14 骨、顶点色分层灵体材质、0.6 秒抓掠动作）。V6 程序化近似、V7 原图浅浮雕、V9 实体尝试均不能当作已认可模板；V10 在制作／接入完成前同样不算合格。

- [x] **能量条 V10 接入**：`SourceAssets/AzureDragon20261004/HudV10` 烘焙与 `SAzureDragonEnergyHud`（`AzureDragonEnergyComponent`）完成，6 个 HUD 资产已保存（`HudV10/install-hud-receipt.json`）。
- [x] **龙爪 V10 接入**：`ClawV10` 产出 `SK_AzureDragonClawV10`（约 4.3 万三角形）、`A_AzureDragonClawRakeV10`（张爪前摇→波浪收指→压腕抓掠→随势收势）和灵体材质 `M_AzureDragonClawV10`，4 个资产已保存（`ClawV10/install-receipt.json`）；Game／Editor 构建通过。
- [ ] **用户确认最终效果**：编译、离线预览与资产保存不代表视觉或动作合格，最终由用户验收。

2026-10-06 用户首测 V10 反馈：龙爪显示为白膜（材质缺 `Used With Skeletal Mesh`，已补并重存）、位置移到身前 3 米、模型再放大一倍；均已改码、重存材质并完成 Game／Editor 构建。

同日二次反馈“特效应参考原素材、挥爪像出拳直来直去”，制作 V10.1：参考爪图提取脉络／烟雾贴图并重做灵体材质，新增四道爪痕拖尾，弧线抓掠轨迹 + 接触瞬间抓合动作。细节见 [V10 记录](Combat/enchant-azure-dragon-v10-20261006.md)。

- [ ] **V10.1 用户体验**：特效观感、弧线方向与幅度、爪痕亮度与长度、抓合时机均待用户实机确认。
- [ ] **V10.12 苍龙复查修复**：联机远距离命中起点、服务端苍龙伤害、远端蓄能；龙爪只在延伸攻击时出招、竖劈/上挑纵向、按挥砍方向选爪、重击蓄势与晚出手时钟、状态切换平滑；判定线目标预检与距离区间、停止函数提前返回。Game／Editor 构建通过，待用户体验（含联机）。
- [ ] **V10.15 苍龙所有消失途径接入粒子消散**：到期、死亡（加速约 1.8 s）、切换／收起武器、移除附魔统一消散，联机同步；取消动作、菜单／翻越／建造不再让龙爪瞬间消失。待用户体验。
- [ ] **V10.14 苍龙到期化为粒子随风消散**：爪体按风向前沿侵蚀（亮颗粒边缘），微粒在前沿处诞生后随风飘散（自身每爪 512、他人 256、60 m 外不生成，约 2.4 s 后隐藏），联机 bit6 同步。资产已保存，待用户体验。
- [ ] **V10.13 联机他人可见苍龙**：龙爪状态并入第三人称身体表现同步，远端用同一套表现代码重建（锚定该玩家、按深度遮挡、无镜头震动）。Game／Editor 构建通过，待联机体验。
- [ ] 符文剑技联机客户端仍整体禁用（既有限制）：开放后 V10.12 的客户端命中起点／服务端苍龙伤害／回执蓄能才会生效；改为客户端发起＋服务端裁决需单独立项。
- [x] 苍龙旧资产移入 trash（2026-10-07 用户要求，113 份含 19 个 UE 包，清单 `Docs/Publication/AzureDragon20261007/archive-manifest.json`）。
- [x] **V10.11 苍龙判定延伸到龙爪最远处**（用户确认成功）：激活期间斩击、重击、竖劈、上挑从自身沿原挥击轨迹延伸到约 15.6 m（俯仰限制 -3°～+10°、墙体遮挡保留），其余攻击仍 ×1.5；服务端上挑距离上限对苍龙剑放宽。Game／Editor 构建通过，待用户体验。
- [x] **V10.10 裂痕减半／外八字／模型细化／动作去僵硬／鳞片细节／抗锯齿**（用户 2026-10-07 确认特效合格）：裂痕总可见时长约 0.5 秒；指尖外张 20°；1 级细分（14.5k 三角形，护甲边半硬折痕、钩爪保持尖锐）；新增前臂扭转骨与 4 秒待机循环、挥爪过冲；材质三平面卵石鳞片凹凸、4 点前表面抗锯齿、内部辉光。资产已保存，Game／Editor 构建通过，待用户体验。
- [ ] **V10.9 报错文字／裂痕可见／掌心雕刻**：深度跟随网格退出深度预通道（天空提示文字与黑块的根因）；裂痕与手臂火焰改为半透明混合，裂痕加宽、停留更久、两套槽交替消散；掌底平面封口改为带掌垫、凹陷和掌纹的雕刻掌心。资产已保存，Game／Editor 构建通过，待用户体验。
- [ ] **V10.8 八字待机／手臂末端单团写实火焰／五指裂空式裂痕**：指尖内收 20° 呈八字；每只手臂末端一团写实青焰（Vol2 火焰序列帧）；五根钩爪各留一道双尖裂痕（改写自裂空 V4），停留 0.25 秒后 0.45 秒消散。资产已保存，Game／Editor 构建通过，待用户体验。
- [x] **V10.7 再拉开／朝前平行**：12 米、横向约 5.9 米已生效；轨迹残留青焰已被 V10.8 裂痕替换，爪身平行已改为八字。
- [ ] **V10.6 修漏空／间距／尺寸／深度关系**：网格焊接封口并统一法线，双面材质 + 双面深度只留最近面；剑、手臂和 3.5 米内物体挡在爪前；间距 +50%、尺寸 5 倍。待用户体验。
- [ ] **V10.5 世界空间／掌心向内／0.6 秒横扫**：爪改为世界空间跟随身体（眼位 + 偏航、带惯性），距离真实可见；待机掌心相对；所有攻击为身前水平横扫，利用剑的前摇与随势拉长到约 0.6 秒。待用户体验。
- [ ] **V10.4 大爪／冲击挥爪／手臂末端火焰／结构**：按屏幕比例放大成身前两只大爪；前摇后拉 + 加速出击 + 命中放大拉伸 + 甩腕 + 镜头冲击；火焰改到前臂溶解带；近不透明 + 视角主光 + 沟槽暗化。待用户体验。
- [ ] **V10.3 结构／淡出／青焰／前移**：单面 + 自定义深度只留最前表面 + 体积明暗解决结构看不清；后端完全淡出；五根钩爪附青色火焰卡片；龙爪前移到 8 米（世界尺寸不变）。待用户体验。
- [ ] **V10.2 换回原 Dragon Claw**：用户认为库中原 Fab 爪更好，已按 V9 定位重新绑定、套用 V10.1 同一动作与参考脉络材质（保留原法线图集），运行代码改指 `ClawFab`；资产保存与构建状态见 [V10 记录](Combat/enchant-azure-dragon-v10-20261006.md)，待用户体验。

保留的合同：左右两爪、交替攻击、显示尺寸为原两倍基础上再翻倍（按原 2.1 m 参考深度锁定世界尺寸）、身前 3 米待机、可见侧面的待机角度；九次成功攻击充满、激活 30 秒；实际范围延伸、物理翻倍与单独魔法结算维持现有代码；爪击仍采样剑已发布的最终动作时钟与旋风相位。V9 资产保留为恢复入口，运行代码已改指 V10 路径。

## RSH-12 当前状态（2026-10-06）

基础双手握姿与 ADS 同步已获用户认可，旧单动拨锤不恢复。后续前握把腕臂、共振检视连续性、双持退壳和改造件已制作接入；快拔握把、制退器、战术设备和原厂扳机图标的保存记录及恢复范围见 [RSH 发布与恢复](Weapons/rsh12-publication-20261006.md)。

- [ ] **用户体验后续修订**：本次整理不启动游戏或重新验收；后续动作、材质和配件效果由用户自行测试。下文保留恢复 715 时的历史过程，基础握姿认可不扩展到后续所有修订。

## RSH-12 恢复 715 原动作（2026-10-03）

用户否定上一版自制握持与动作，要求按 715 原动作制作，仅参考视频镜头抖动。原生 V7 手型、715 动作和逐发换弹已重新接入，三网格／三机械 profile 已保存，基础 DLL 后台构建成功；记录见 [恢复 715 原动作](Weapons/rsh12-native715-20261003.md)。旧双动稿的资产保存与构建成功不代表动作合格。

- [ ] **用户体验**：用户指出弹巢分离和逐发持弹失配后，已制作真实吊臂轴心和随手取弹／共同压入修订；最新资产保存状态见 [弹巢与持弹接触](Weapons/rsh12-cylinder-hand-contact-20261003.md)。715 主体动作、ADS 和开巢镜头抖动仍交由用户体验，不自动运行验收。
- 单持／双持／法杖副手保留逐发装填；按用户追加要求制作可选的五发快速装填器，接入与保存状态见 [五发快速装填器](Weapons/rsh12-speedloader-five-20261003.md)。双动设计继续保留，旧拇指拨锤待办不恢复。

## 随机地牢：主题路线与房间（2026-10-02 更新）

已完成焚化处理厅（含停尸房）、数据档案中心、解剖教学剧场、烟气净化站和货运仓库制作及正式接入；温室方案由剧场替换。对应独立样板、临时入口和专用安装器已退役。原设施房不是全部仍在无序池中：带推进闸门的货运房只在货运路线固定槽位生成。

- [x] **货运核心**：货运转运间 → 货运仓库 → 地下车站；转运间原出口关闭，通过清房闸门进入仓库。
- [x] **医疗核心**：排水间 → 隔离病区 → 解剖教学剧场；保留圆角木座席、调整照明和解剖台扫描血迹。
- [x] **处理核心**：破损支护室 → 焚化处理厅 → 净化站；保留两层焚化/停尸空间和净化设备。
- [x] **主题前后过渡**：每路前置 1–2 间 + 固定 3 间 + 后置 1–2 间；三路汇流到档案中心再到 Boss。含公共前段、档案与 Boss 为 18–25 间主要房间，连接件和可选宝箱侧室另计。
- [x] **错层与预算**：整组核心允许通过折返坡道换层；连接预算与作者固有步行距离分开，最终约束失败回到末分支候选继续有界搜索。
- [x] **全房清怪封门源码与构建**：所有配置怪物的非 Boss 战斗房进房落闸，存活和待生成槽位均清零后开门；档案出口仍要求任意完整路线与档案均清除。
- [ ] **最新封门实机体验**：基础 DLL 已构建，由用户测试新出征的封门、补怪、死亡重试和档案出口；本轮整理不自动运行验收。
- [ ] **可选场景细节**：剧场骨骼教具/挂图/标本罐，档案电话/办公椅/推车和散落资料；不阻塞当前主体使用。

当前入口、制作链、公开素材边界与归档见 [本轮收尾发布](Gameplay/dungeon-publication-20261002.md)。历史文档中的 30% 普通池候选概率不再描述当前固定主题槽位。

### 员工生活区主题（2026-10-02）

- [x] 按“生活宿舍区 → 员工更衣淋浴区 → 员工活动区”制作三间完整场景，保存三张独立样板和一张连贯主题样板；后台导入与保存完成，未运行游戏或测试。
- [ ] 用户体验和确认样板；之后确定新增生活主题的正式抽选方式，再完成生产接入与样板退役。现有三条主题路线保持原样。

控制台入口与制作记录见 [员工生活区主题样板](Gameplay/dungeon-staff-living-theme-subject-20261002.md)。

## 储物箱表面材质提升（计划已定，用户 2026-09-24 指示"后续再做"）

- [ ] 分阶段执行 `SourceAssets/WarehouseCrateTiers20260924/material_upgrade_plan_20260924.md`：
      P1 母材质 `M_Crate_Master` + 8 MIC 实例（路径不变）；P2 三通道 2K 贴图（Albedo/ORM/Normal，
      体素语言）；P3 档位识别参数表（T4 鎏金微发光、T5 宝石自发光）；P4 离线重编译读回 + 交付。
- [ ] 前置 P0：用户重开 PIE 确认第七轮骨骼 usage 标志修复生效后的截图作基线。

## 打包阻塞：矿镐骨架缺失导致 Cook 断言（2026-09-23 首次真 Cook 暴露；2026-10-22 已补骨架，待重跑 Cook）

- [x] **2026-10-22 已补出 `SK_Harvest_Pickaxe_Skeleton`**（22,813 字节，101 骨，SHA-256
      `D984F33722251A190689153F32B3CAF14E23F62D8033791EEE23CA7F0E0FEE7D`）。新进程读回确认：
      骨骼数与斧头骨架同为 101、骨骼名集合完全一致，`SK_Harvest_Pickaxe` 与五条 `A_Harvest_Pickaxe_*`
      全部解析到新包（修复前网格的骨架引用为 `None`），五条时长 1.6 / 0.8 / 0.32 / 0.68 / 0.44 s
      与 `authoring.json` 逐项吻合。
- [x] 确认可无损复用斧头骨架：Blender 离线比对两个视模 FBX 的**全部骨骼静置变换**，
      100 根共有骨骼、0 根单边、0 处变换或父级差异。所以只复制骨架，未重导网格或动画。
- [x] **只新增了这一个包**：目录内原有 16 个包 SHA-256 与修复前逐字节一致；C++、`.ini`、
      `production_tools.json` 与其它内容零改动。做法与回退见
      [矿镐视模骨架恢复](../SourceAssets/PickaxeSkeletonRestore20261022/README.md)。
- [x] **2026-10-22 已重跑 Cook 复验**（用户关闭 UE 后）。四类失败信号在修复后全部归零：
      `has a dependency on package`（ProductionTools）6 → **0**、
      `Animation Compression request for A_Harvest_Pickaxe` 9 → **0**、
      `Skeleton == nullptr` 9 → **0**、`Zero key hash compressed animation data` 5 → **0**、
      `Assertion failed: !Hash.IsZero` 2 → **0**。合计 25 条失败信号全部消失。
- [x] **Cook 产物直接证据**：`Saved/Cooked/.../GripMotion20260913/SK_Harvest_Pickaxe_Skeleton.uexp`
      已实际写出（10,871 字节），与斧头骨架载荷长度相同、逐字节只差末尾 16 字节的包 GUID／盐。
      这比"日志无报错"更强，证明该包真的被 Cook 处理并落盘。
- [ ] **整次 Cook 未跑完**：在 5420/16635 处内存耗尽退出
      （`Ran out of memory ... 页面文件太小`，Cook 峰值约 8.24 GB，本机提交上限 63.5 GB 且被
      Apex 与并行编译占用）。**这是环境内存限制，与本次资产改动无关，不能据此声称 Cook 通过。**
      需在内存空闲时重跑以取得 `ExitCode=0`。
- [ ] 另外 8 条 `Wolf/Textures` 缺失依赖与本修复无关：9/23 基线已有同样的 8 条。
- [ ] 进游戏看矿镐动作；注意当前 `tool_pickaxe` 实际使用 `RusticPickaxe20260919`，
      本批 `GripMotion20260913` 旧矿镐资产不在运行路径上，本次修的是打包阻塞而非游戏内表现。

历史：该包自 2026-09-13 首次导入起从未落盘（同一批 15 个包都没有 Skeleton），
2026-09-19 修斧头时只补了斧头那半边，见
[战锤/斧头替换记录](Weapons/battle-axe-replacement-20260919.md)。证据、复现入口与
「不要用摘 AlwaysCook 的方式绕过」的理由见
[PIE 与打包版的性能差距](Performance/pie-vs-packaged-gap-20260923.md) 第 6 节。

## DayNight 近期更新后卡顿（2026-09-21，已定位根因，修复待测量）

结论与全部实测数据见 [玩家建模后的常驻开销](Performance/hitch-player-body-20260921.md)。要点：

- [x] 换地图复现：`L_Dungeon_Prototype` 同样卡（63 帧 > 25 ms），**与天气/DayNight 无关**。用户 22:59 追加确认「加入玩家建模之后开始卡」，与实测一致。
- [x] 稳态形态：约每 50 帧（≈0.57 s）一次 45~55 ms 顿挫 + 170~670 ms 大停顿；顿挫帧 `FlushAsyncLoading` 0 → 407 ms、`AsyncLoadingTime` 0 → 231 ms，稳态本应完全不加载。
- [x] 根因一：玩家世界身体与装备**全部同步加载**（`InitializeBody()` 身体网格 + 60 条 clips；`RebuildWeapons()` 每个武器家族的网格/持枪动画/材质/配件/音频）。探针抓到 20 条慢加载，最大 305 ms（`SK_PKM_Manny`）。
- [x] 根因二：`UpdateWorldOwnerVisibility()` 在每次相机更新、`UpdateOwnerVisibility()` 每 0.2 s 对每个图元无条件 `SetOwnerNoSee/SetOnlyOwnerSee/SetCastShadow`，持续弄脏渲染状态（顿挫帧可见性实例数 513→1029 翻倍）。
- [x] 根因三：身体网格 `AlwaysTickPoseAndRefreshBones` 在第一人称隐藏时仍每帧刷骨骼。
- [x] 根因四：`ColdSteelInventoryWidget::LoadIcons()` 对缺失图标不记失败，每次刷新重试；日志 123 条 `Error creating texture … could not be found`（`ue_pkm.png` 等 3 个文件各 41 次）。
- [x] 已修改并**已链接**（编辑器关闭后构建通过）：新增 `FPSBodyEquipment::ApplyOwnerVisibilityFlags`（只在值变化时下发）、按视图切换骨骼刷新档位、`FailedIcons` 记忆失败导入。
- [x] 修复后实测（采集 E，同参数）：缺图标 warning **123 → 6**，该项已确认生效。
- [x] 隔离实验（决定性）：临时挪走 `Content/ColdSteelData/player_body.json`、世界身体功能彻底关闭后，顿挫**照样存在**（24 帧 >20 ms、最大 678 ms、约每 55 帧一次）。**所以主线顿挫不是玩家建模造成的**；已更正上一轮过宽的归因。配置文件已还原。
- [x] 玩家建模的账已量化：关掉后稳态中位 **11.407 ms**，开启后 **12.662~12.807 ms**，即世界身体固定成本约 **+1.0~1.4 ms/帧（~11%）**。这是用户感觉「加了建模变卡」的真实成分，尚未优化。
- [x] 慢加载清单更正：探针从未记录到 `SKM_Manny_PlayerSkin` 或任何 `Mannequins/Anims` 包；41 条慢加载**全是武器家族的世界副本**（`SK_PKM_Manny` 467 ms 等，来自 `CaptureEquipment`/`RebuildWeapons`），不是身体资产。
- [ ] **尚未解释的主线顿挫**：24~26 帧 >20 ms、最大 575~710 ms、约每 55 帧一次、**集中在进游戏头 ~11 秒后自行消失**（全部 7 次采集同一形状）。特征为游戏线程**等待**而非工作量：顿挫帧 GT 12.5 ms / RT 14.5 ms / GPU 13.1 ms，但 `GameThreadTime_CriticalPath` 47.6 ms，其中 `EventWait/WorldTickMisc` 35 ms，`Exclusive/RenderThread/EventWait` 670~700 ms。既不是建模、也不是同步加载。
- [ ] **下一步**：用 `-trace=gpu` 或现场 `stat unit`/`stat gpu`/`stat levels` 细分 RHI/渲染等待点（本轮未做）。
- [x] **异步预加载已实现并实测**（用户 2026-09-21 指定）：新增 `UFPSBodyAssetPreloader`（GameInstanceSubsystem），在第一个游戏世界出现、角色 `BeginPlay` 之前把身体配置、角色 CDO、存档物品、以及**从家族常量生成的 62 条路径**（`Tools/Performance/generate_preload_registry.py` → `FPSPreloadAssetRegistry.gen.h`）一次性 `RequestAsyncLoad`。
- [x] **实测结论：命名路径预加载对这批慢加载无效**。第一次只收到 69 条，慢加载清单与耗时**逐条相同**（`SK_PKM_Manny` 425/467 ms 等）。原因是慢加载全部来自 `/Game/Weapons/<家族>/` 的**编译期常量**（`PKMWeaponAssets::MeshPath` 等，`FPSGAMECharacter.cpp:337-420` 逐个家族懒加载），这些常量不在任何资产里、CDO 上也取不到。
- [x] **文件夹展开已实测为有害，默认关闭**：用资产注册表按目录横扫，`Content/Weapons` 有 **3383 个包**（含大量废弃设计稿）而实际只用约 131 条；展开后慢加载 **42 → 60**（`AsyncLoadHighPriority` 抢流送带宽饿住游戏线程），1200 条花了 19 秒。`fps.body.AsyncPreloadExpandFolders` 默认 0、优先级改回默认、上限收到 400。
- [x] **命名路径预加载实测有效**（同代码状态背靠背对照）：慢加载 **42 → 24 条**、总耗时 **2451 → 1065 ms**；`SK_PKM_Manny` 467 ms、`SK_A762_Manny` 148 ms、`SK_DW715_Manny` 88 ms、`A_A762_prism_sprint_exit` 108 ms、`S_AKM_Suppressed` 45 ms 全部变成缓存命中。说明机制对**能枚举到**的资产确实有效。
- [x] **修好生成器的真 bug**：字面量正则匹配到了 `Printf(TEXT("..."))` 内部，把 `TEXT("/Game/Weapons/QBZ191/%s/...")` 这类**模板当真实路径**写进注册表（这就是 `SK_QBZ191_Manny` 修完仍 186 ms 的原因）。已改为含 `%` 归入动态模板，并过滤字符串拼接残片（以 `/` 或 `_` 结尾）。
- [ ] **仍有 61 条 `Printf` 动态路径未覆盖**（各家族动画与音效，含 `S_AKM_ChargeRelease` 104 ms、`S_QBZ191_Suppressed_04` 95 ms）。正确做法是按家族提供权威清单、在 `ApplyInventoryWeapon()` 切换前异步请求，属后续独立工作。
- [ ] **环境不可比警告**：修正注册表后重测时源码树被并行工作流改动（PKM 家族退役、`PKMWeaponAssets.h` 删除、数十文件批量改写），该次采集出现 25 条 `/Game/__ExternalActors__/GameMaps/` 慢加载（1811 ms，World Partition 外部 Actor）与 3281 ms 极端帧，**不能用于评价本次改动**。PKM 退役后注册表重新生成会自动丢掉其路径。
- [x] **修好 4 处既有编译错误**（编辑器目标必然失败，此前独立目标未暴露）：`WitchRebuiltMonster.h` 的 `BuildDrape(USkeletalMesh* Mesh)` 参数遮蔽 `ACharacter::Mesh`（UHT 直接拒绝）、lambda 参数 `Role` 遮蔽 `AActor::Role`、局部 `Controller` 遮蔽成员且 `TObjectPtr` 推导失败、`WitchRebuiltAuthoring.cpp` 函数体内 `Mesh` 全解析到非静态成员（静态函数里非法）。修好后编辑器目标首次链接成功。
- [x] **采集硬件已核实：没有故障，是显示名被改**。日志里的 "GTX 750 Ti" 是假名——`DeviceId: 2208`（GA102）+ 专用显存 12084 MB + `nvidia-smi` 都指向 **RTX 3080 Ti（12288 MiB，驱动 596.21）**；`nvidia-smi` 显示 50°C / 37% 风扇 / 76.5W，`clocks_throttle_reasons = GPU Idle`，**无温度或功耗降频**。主机 i7-13700K + 31.7 GB RAM。项目里**没有** `sg.OverrideGPUBrand`，改名来自驱动/注册表层面的串流或模拟器工具。
- [x] **推论作废**：此前据 `LocalBudgetMB` 10.7 GB 推断「4 GB 卡上预算 10.7 GB 自相矛盾」——卡是 12 GB，预算合理。且顿挫帧 GPU 仅 13.1 ms 而 `GameThreadTime_CriticalPath` 47.6 ms，瓶颈在游戏线程等待，不在 GPU。
- [x] **「帧数降低」与周期性顿挫是两件事，已分开记录**。用户症状是**持续降帧**；此前采集全在 1280×720 而用户实际 2560×1440，故降帧在旧数据里显不出来。已按原生分辨率重测，分解帧预算（`Tools/Performance/frame_budget.py`）。
- [x] **`fps.body.WorldBody` 运行时开关已实现**（2026-09-22，用户要求现场测试用）。0 = 隐藏第三人称身体 + 世界武器副本 + 配件副本 + outfit；带 cvar 回调立即生效。修好了原先"读值早于 `-ExecCmds` 所以不生效"的问题；可见性会被 `InitializeBody` / `UpdateOwnerVisibility` / `UpdateWorldOwnerVisibility`(CalcCamera) 三处重设，已全部汇到 `ApplyWorldBodyVisibility()`。实现要点见 `Docs/Performance/hitch-player-body-20260921.md` 第 16 节。
- [ ] **待用户现场反馈**：`fps.body.WorldBody 0` 前后 `stat unit` 的 Game / Draw / GPU 三个数，以及帧数是否明显变化。这是判断降帧来源最直接的证据。
- [x] **本开关未做主动测试**（按用户全局规则）：仅确认 `FPSGAME Win64 Development` 编译 → `Result: Succeeded`。
- [ ] **~~GPU 不是瓶颈，降画质大概率无效~~（已作废，见下条）**：该结论建立在"720p/1440p 的 GPU 时间几乎相同"之上，而那两次采集其实都跑在 720p，所以相同是必然的。
- [ ] **~~玩家建模的降帧成本在噪声量级~~（部分作废）**：720p 那组对照（12.807→11.407）本身是干净 720p 数据，仍可参考；但"1440p 对照方向相反"那半条无效。
- [ ] **本机采集无法复现用户降帧（重要）**：720p 同构建连续两次运行得到 **35.56 ms（28 FPS）与 12.41 ms（80.6 FPS）**，相隔 2 分钟、参数相同，第一次是离群值。这套 `-game -RenderOffscreen` 采集本身有 ±3 倍不可复现波动；两次 1440p 采集还有 2800~2960 ms 极端帧（与并行工作流改动重叠）。**不能用这套数据解释用户症状。**
- [x] **严重更正：本套采集分辨率改不动**。`-ResX/-ResY`、`-windowed`、`r.SetRes`、改写 `GameUserSettings.ini` **四种方式全部失败**，采集恒为 1280×720（`systemresolution.resx="1280"`；`RenderTargetPool/PeakUsedMB` 2041 vs 2365 MB 证实未变）。**因此此前标称 2560×1440 的两行数据无效**，「GPU 不是瓶颈、降画质无效」的结论随之作废——1440p 下 GPU 是否是瓶颈**未测量**。
- [ ] **回归定位需要用户提供边界**：用户称「原来 100+，近期更新才降」。需要：上次确认 100+ 是哪天/哪个提交、哪张地图、分辨率画质、PIE 还是独立运行。缺此边界无法二分。
- [x] **弹道/曳光弹已排除为整场景降帧原因**：三个曳光弹材质（`M_BallisticTracerSoftV2`/`VisibleV12`/`VisibleV13`）**都是 `BLEND_Additive` + `MSM_Unlit`，混合模式未变**，且只在开火时存在实例，不影响空载帧率。
- [x] **`DefaultGame.ini` 改动已排除**：`d96558e` 只加了 `DirectoriesToAlwaysCook`（打包用），不影响运行时。
- [ ] **待查**：`Source/FPSGAME/Characters/`（玩家身体）在 git 里**未跟踪**，引入时间无法从提交记录判断，需用户确认是哪次更新加入的。
- [ ] **定位手段**：对候选提交 `git worktree` + 独立构建 + 同参数采集对照；因本套采集限制在 720p 且有 ±3 倍波动，**每个候选点需 2~3 次采集取中位**。
- [ ] **建议**：查清是谁把 GPU 名改成 750 Ti（可能影响项目按 GPU 名分支的设置与以后的诊断/驱动更新）。
- [ ] 缺陷：`fps.body.WorldBody` 诊断开关**实际不生效**（读值时机早于 `-ExecCmds` 的第 1 帧），留用前需改成在三处各自读值，否则会误判。
- [ ] 未验证：`AlwaysTickPose` 档位切换对第三人称切换瞬间姿态首帧的影响；全部数据来自 `-game -RenderOffscreen` 独立运行，**不是**用户的交互 PIE 现场。
- [ ] 内容缺口：`Content/ColdSteelData/Icons/ue_pkm.png`、`ue_dan_wesson715.png`、`ue_frost_crystal_sword.png` 三个文件不存在，需要补图或从物品定义里去掉引用。
- [x] 未采纳的做法：**没有**下调天气贴图、**没有**扩大纹理流送预算、**没有**隐藏警告。实测不支持这些动作（换地图照样卡；显存余量约 2.2 GB）。


本文件只记**已经明确、但本次没做**的事项，供后续会话接手。已完成的内容在各自的案例文档与工作流文档里，不在这里重复。最近的建筑系统开发见 [体素建造工作流](Building/voxel-build-workflow.md)、[垂直建造排查](Building/voxel-vertical-build-diagnosis-20260916.md)、[建筑系统验收](Building/voxel-build-audit-20260916.md)、[面板规划](UI/voxel-build-panel-plan-20260916.md)、[范围拾取与提示栏](UI/area-pickup-and-notice-bar-20260916.md)。

编号沿用 2026-09-16 建筑系统评审里的条目号，方便对上当时的讨论。

## 野外主游戏环节优化（2026-09-18 登记）

用户于 2026-09-18 指定四项野外主循环优化；每项的现状证据、目标、交付物与依赖见 [玩法开发案 · 第 12 节](Gameplay/gameplay-roadmap-20260918.md)。本表只登记事项与建议下一步。

| 编号 | 事项 | 现状 | 建议下一步 |
| --- | --- | --- | --- |
| O1 | **采集工具动作优化**（伐木 / 挖矿 / 铲土） | 斧、镐在 `production_tools.json` 已配骨骼视模与动作前缀；**铁铲没有视模与动作**，仍走程序挥动。三把工具共用同一命中节奏（0.68/0.24 s）；挖矿只有粉尘 + 实例移除，没有破碎过程 | 先给铁铲补第一人称视模与作者动画，再逐工具分开接触节奏；挖矿加可读的破碎表现 |
| O2 | **野外设施模型**：制作工作台、高炉、篝火、床铺 | **高炉本体已于 2026-09-23 完成并接入**（本地 Blender 精确建模，非 5080）：静态网格 `/Game/Props/BlastFurnace20260923/SM_BlastFurnace`，建造面板条目 `blast_furnace`「冶炼高炉」6×5×11 格，见 [高炉案例](Gameplay/blast-furnace-model-20260923.md)。**同日冶炼玩法已接**：E 交互开背包＋左侧冶炼面板、`smelting-recipes.json` 矿→锭配方（**燃料模型**：木材 20 秒/件、存料封顶 300 秒，有燃料才按真实时间推进，建造存档 VBX v6、v5 自动迁移；双列加粗进度条带脉冲与火星动效＋添加燃料按钮）、4 种锭物品＋占位图标，见 [冶炼面板规划](UI/smelting-panel-plan-20260923.md) 第 7.1 节。其余三项仍无世界本体：篝火/床铺可复用 `EasyBuildingSystem` 的 prefab、网格与 `PS_CampFire`/`SC_Campfire_Loop`；制作工作台无现成素材（现有「工作台」只是枪匠/强化 UI）。高炉可复用的坩埚特效 `NS_CauldronBlacksmith` 与 `NS_ForgeSparks` 尚未挂到炉子接口点上 | 制作工作台仍按 `asset-model-workflow` 做模型；高炉只差**特效挂点＋放置扣料＋锭的正式渲染图标**（模型、放置与熔炼玩法已就绪）；四个设施都要剥离 EBS 依赖后原生适配，并接上制作/熔炼/烹饪/存档点玩法 |
| O3 | **野外动物与森林怪物** | `Content/AnimalVarietyPack`（鹿、狐、猪、乌鸦、狼，146 动画）已在本机但未接玩法；`UQuadrupedAnimationSet` 四足模板与 `AWolfMonster` 已实现；森林怪物完全没有 | 先用四足模板接鹿/狐/猪/乌鸦（猎物逃跑、掠食者反击），再按 `ue5-monster-workflow` 做 1–2 种森林怪物 |
| O4 | **随机事件（野外）** | 事件时间轴 UI 已就绪（未来 5 日窗口 + 「入侵情报」占位行），但数据源只有天气，没有事件调度器 | 先做环境 + 遭遇 + 据点三类最小闭环；事件实例稳定 ID、预报/进行中/已结算三态、超时也结算；五日入侵留到阶段 4 |

建议顺序：O1 → O2 → O3 → O4（O4 的底座依赖玩法开发案第 6 节 S2，可与 O2/O3 并行）。

## 建筑系统

| 编号 | 事项 | 现状 | 为什么没做 / 需要什么 | 建议下一步 |
| --- | --- | --- | --- | --- |
| 6b | **梁单元聚合**（同材质、同轴的直线连续格合并成刚性段） | 已分析、**未实现**（活跃子图裁剪已做，见工作流第六遍） | 会改变失效语义：直墙/直柱内部接缝不再参与求解，整体更强、"墙从中段剥裂"的现有效果会减弱，需要一轮实机手感确认 | 第一步只对**无荷载、无损伤的垂直段**开启（CVar 控制）；你看一轮"墙变强多少、倒塌表现有没有变差"，再决定是否推广到水平段和全部 |
| 8 | **过载音画反馈** | 未做（过载已有面板预警行与提示栏播报，但无声无抖动） | 30 s 渐进损伤期间玩家容易忽略提示 | 加持续吱嘎循环音（音量/音高随 ratio），或轻微镜头/结构抖动；复用现有音效系统 |
| 11 | **建造开放地图配置化** | 未做（`UVoxelBuildComponent::TryInitializeWorld` 里硬编码 4 张地图） | 属于配置整理，不影响当前玩法 | 迁移到 DataAsset 或项目设置列表，保留现有 4 张为默认值 |
| 13 | **跨度契约复核** | 未做（体素重量降到 1/4 后，原"保证 2 m、约 3–4 m 失效"不再成立：探针实测木材自重 8.80 m / 站人 6.80 m，石材大理石 7.80 / 7.40 m） | 是否要恢复"墙不能随便悬挑"的手感属于产品决策 | 若要恢复：抬抗拉即可把跨度收回到 3–4 m；若接受现有"更结实"的手感：更新工作流文档的契约描述即可 |
| 14 | **残骸回收比例** | 未做（现在**100% 返还**：拆除进背包、残骸转方块、失败放置也返还） | 是否要有"倒塌损耗"属于经济决策 | 加一个回收率（例如 50%）只作用于"倒塌产生的残骸"，拆除仍全额返还 |
| 15 | **30 s 是否恒定** | 未做（现为 `t = clamp(30/ratio, 3, 30)`，越超载越快） | 若要"恒定 30 秒"，把 `fps.Building.OverloadMinSeconds` 也设成 30 即可 | 不需要改代码，只有你确认要改默认值时才动 CVar 默认 |
| 16 | **构件也消耗物品** | 未做（罗马柱、矮栏杆等构件放置**免料**，只有体素扣料） | 需要先给构件定义物品（图标/名称/堆叠） | 按 [非枪械物品工作流](../skills/ue5-item-asset-workflow/SKILL.md) 加 `prefab_roman_column` 等定义，再在 `PlacePrefab` 走与体素同一套扣料/退款 |
| 17 | **裂纹写实表现** | 未做（方案已给：材质参数化＋世界投影裂纹图集为主，少量 Decal 补重损格） | 需要美术出裂纹/剥落图集（法线＋粗糙度＋暗化），并决定损伤 3 档阈值 | 先出图集规格（尺寸、平铺、通道、命名），再做 0/40%/70% 三档原型 |
| 18 | **体素块专用图标** | 未做（现复用 `Icons/wood|stone|marble.png` 材质图） | 需要"方块造型"图标时才有意义 | 按图标流程补 3 张，替换 `items.json` 的 `ue_icon` |

## 已知边界（不是待办，但改相关系统时要记得）

- `bFailureDebris` 是运行时标记，不进存档：在失败残骸下落的 1–2 秒内存档退出，读档后那块残骸会按普通残骸处理（能砸伤建筑）。
- 活跃子图裁剪生效时，面板"最弱接缝"是**局部**读数；跨区比较要等每 5 s 的那次全量解算。可用 `fps.Building.SolveRegionHops 0` 强制全量。
- 过载损伤直接作用在**格**上（损伤满耐久掉块），不是"接缝断裂"；拆掉重建该格即可清零。
- 构件（prefab）不参与承重与倒塌，也不与体素焊合——这是当前范围。
- 建造存档槽按"档案+地图"生成（`Voxel20_<md5>.sav`），构建/清单工具见 `Tools/Building/`。

## 其它系统的待办（并行会话相关，仅登记不处理）

## 巫婆模型与动作（2026-09-21 暂停）

用户试玩后确认：普通“巫婆”多轮修订仍不满意，独立“巫婆·动作基础候选”的人体粗模表现没有问题。优先怀疑原生成模型的腿脚、长袍拓扑与蒙皮适配；这是后续排查方向，不等于已经隔离证明唯一根因。暂停继续叠加动作修补。

| 编号 | 事项 | 保留与下一步 |
| --- | --- | --- |
| W1 | 原巫婆脚部扭曲、接地与移动/攻击协调仍未达标 | 保留当前 V06 身体 + V07 攻击作为问题对照；恢复时先在已可用的完整人体与骨架上比较同一动作，再定位外观网格/蒙皮/衣物影响，不继续靠全身抬高或锁脚掩盖模型缺陷 |
| W2 | 在动作基础上重建巫婆外观 | 保留 `WitchFoundation20260920` 完整 Quinn、待机/慢走和 F6 入口；复用原头帽、上衣轮廓、法杖、毒瓶、PBR 与未切母版。人体、可见长袍、布料代理分别管理；下半身不要再拼接失配供体或复用已否定的重建裙 |
| W3 | 将举杖和投瓶迁入后续正式身体 | 候选当前只有待机与移动；攻击、受击、死亡和完整玩法尚未移入。保留现有释放合同（举杖 0.535714 s、投瓶 0.75 s），外观适配后由用户判断，不把人体粗模认可扩大成最终美术或战斗认可 |

整理、恢复路径与本机废案清单见 [巫婆暂停与发布记录](Monsters/witch-paused-publication-20260921.md)。两个 F6 入口保留，本次不继续模型或动画开发。

## 扩容弹匣 `ext_mag`（2026-09-18 第七轮之后）

用户实机反馈"191 与 M4 的弹匣建模错误、有错误截断"后，延长段改走**弧管重建**（按弹匣自身切线切一刀、沿自身弧度推进 6 段、首环复用切面顶点，接缝间隙 0），FBX、离线对位与 UE 安装都已完成（旧件备份 `/Game/_ExtMagSuperseded/*_round5`）。记录见 [扩容弹匣接入记录](Weapons/extmag-universal-20260918.md)，过程与回执在 `SourceAssets/ExtMagUniversal20260917/`（构建 `Reference/arc_tube_build.json`、安装 `install_extmag_arc_receipt.json`）。

| 编号 | 事项 | 现状 | 为什么没做 / 需要什么 | 建议下一步 |
| --- | --- | --- | --- | --- |
| X1 | **弧管版已装入 UE** | 已完成（22:16 MCP 直连：备份 round5 → delete → import(_arc.fbx) → set_material → save；读回尺寸与构建回执逐一吻合） | — | 无需后续动作；若要重装，用 `install_extmag_arc.py` 或同样的 MCP 序列 |
| X2 | **AKM 并入弧管重建** | 未做（AKM 仍是第三轮"逐截面切线 + smoothstep 渐入"，带内表面被拉伸） | 弧管重建脚本目前只接了 M4/QBZ；AKM 源件（焊在机匣壳内的松动弹匣）需要单独提取，且是弯件、切线拟合要单独校 | 在 `Scripts/build_extmag_arc_tube.py` 加 AKM 工程（源 `PhantomRearGripIntegration20260913/AKM/SK_AKM_MannyNative.fbx` 的 `AKM_FactoryMagazine_Preview`），弧弯角写进回执 |
| X3 | **延长段肋纹** | 未做（弧管段是干净管体，没有原厂肋纹；这是为"接缝不皱"做的取舍） | 要在弧管上生成肋环，需要把带体表面的肋剖面沿弧重采样 | 若实机觉得延长段太素，再按"切面带 + 肋剖面沿弧重采样"补肋，先出单枪对照再推广 |
| X4 | **三枪实机验收** | 未做（本轮只到"重建 → 导出 → 离线对位"，未进游戏） | 本仓库规则：观感与动作由用户实机判读 | 三枪各装一次 `ext_mag`：看井口缝线/露出长度、换弹时是否跟手、专属图标是否显示 |
## 近战武器（2026-09-16 暂停）

| 编号 | 事项 | 现状 | 为什么没做 / 需要什么 | 建议下一步 |
| --- | --- | --- | --- | --- |
| M1 | **冲刺举顶竖劈：手臂扭曲** | 已接入 `A_RuneSword_Overhead`（V52，2.60 s，Shift 奔跑中攻击触发），用户实测**手臂完全扭曲**，要求先停 | 举顶用 V45 的两骨 IK 把整组持握抬 0.26 m，`hold_shift.solve_arm` 用"当前方向到目标方向的最短旋转"重建上臂，**没有重跑前臂扭转分布与肩部滚转**——正是 V43/V44/V46 记录过的肘/腕剪切 | 抬升之后对左右臂各跑一次：`twist_distribution` 的前臂轴向梯度 + `shoulder_transport.solve_roll`（±95°）把肘缝归零，再按 V46 的包络在首末归零。姿态、时间表与命中窗都不动 |
| M2 | **举顶时前臂占满画面** | 未解决（V52 顶点 0.70–1.00 s 画面下半被前臂盖住） | 本机手心离眼约 0.35 m，参考视频（BV1hCJFzQEyR 1:30–1:32）那款游戏的手离镜头更远，所以它举顶时画面中心是空的 | 二选一：降低举顶高度（牺牲"举起来"的观感）或调整视模相机 FOV/位置（影响所有武器）。等 M1 修好后再定 |
| M3 | **命中窗 1.22–1.40 s 未经验证** | 已按 V52 时钟编译进 DLL | 动作本身被 M1 挡住，没人试过冲刺劈砍是否真的打中 | 修好 M1 后再实测一次；窗口取值依据见 `Docs/Weapons/runesword-overhead-20260916.md` 第七节 |
| M4 | **F 键检视 V47 待用户验证** | 已接入并写盘（V46 前臂扭转分布 + V47 转刀重建），用户尚未反馈 | 用户把注意力放在冲刺竖劈上 | 用户试过后如仍有偏差，按 `source-hand-animation-study.md` 的接触驱动方法继续；不要再回到"固定剑轨迹再让手让位" |

| M5 | **M4 快速近战 N，待用户实机反馈** | K 主体方向正确；L/M 腕臂修订被否定。N 从 K 重新制作整手绕后握把换向、肘位和前臂支撑，六套已在当前编辑器导入保存 | 按本次要求检查源姿态、模型预览与 UE RAW/COMPRESSED；腕轴折角由约 105° 降到接触约 18°、全程最大约 23.4°，尚未实机试用 | 当前入口：[N 版记录](Weapons/m4-quick-melee-refine-20260919n.md)；K/M 作者源和导入前 M 资源保留 |

废案位置：`trash/runesword-overhead-superseded-20260916/`（V49/V50/V51 共 31 个文件、450 MB，
逐文件散列见 `Docs/AssetArchives/runesword-overhead-superseded-20260916.json`）；
更早的原创转剑废案在 `trash/sword-twirl-v48-retired-20260916/`。
保留的失败对照：`ReviewV49/`、`ReviewV50/`、`ReviewV51/` 三张对照图。

- `items.json` 与 `ColdSteelStatusModel.h` 里并行会话的未提交改动（剑类武器、树生长、命中签名等）尚未发布；本仓库最后一次推送只包含建筑系统的 hunk，等他们各自提交即可。


## ASH-12 换弹、拉机柄与 ADS 手臂（2026-09-18 已导入，待实机判读）

参考视频（`Saved/Ash12ReloadRef/ref.mp4` 的 7.30–8.75 s）与旧实现**左右手分工相反**，已按参考重排，并经五轮实机反馈迭代：枪身绕枪管轴向射手左侧滚（换匣段 44–50°、拉栓帧 120 峰值 61.3°）、左手 IK 锁护木整段不动、右手走"握把 → 弹匣井拔/插 → 拉栓 → 回握把"、右手从右侧侧向够机匣的拉机柄。第二轮把普通换弹并入同一套机制（cue 29/76/95、枪机闭合、无拉栓），并按已验收的 WristNatural 方法重解 ADS 手臂。第三轮退回了上一版的 `place_part`、枪机同步和自编 `equip_charge`，只按参考视频 8.05–8.30 s 重做空仓换弹拉栓：右手掌面向下、从上方盖住真实手柄，手本身按机匣 Y 轴滚转 80°，指尖到几何 12.8 mm。实现、逐帧实测与**搁置点**见 `SourceAssets/ASH1220260917/README.md` 第 4b/4c/4d/4e 节。

已导出 7 段 FBX 并导入 UE（`reload` 2.100 s、`reload_empty` 2.700 s、`equip_charge` 0.633 s，音效时钟未变；正式动画保持 120 Hz、`BC_M4Viewmodel`，采样键数与原资产一致）。定稿数值：弹匣可见度帧 42–48 97.6%；手臂网格对枪体最深 19.8 mm（已认可基线同级）；空仓拉栓指尖到真实手柄几何 12.8 mm、到弹匣抓点约 10 mm；空仓换弹右臂 twist 已改为保留接受动作的相对 twist，不再重置辅助骨。ADS 右手穿模未解决，等实机截图定位。

| 编号 | 事项 | 现状 | 为什么没做 / 需要什么 | 建议下一步 |
| --- | --- | --- | --- | --- |
| A1 | **换弹实机验收（两条）** | 已接入、未进游戏 | 本仓库规则：动作由用户实机判读 | 分别试有弹换弹和打空换弹，看滚转幅度/时机、右手取匣与拉栓的手型、两条片段是否同一套分工、与声音是否合拍；再切枪看装备拉栓是否也抓真实手柄 |
| A2 | **手指开合时序** | 未做（换匣与拉栓各一段整体收拳，无逐帧开合） | 现在两处"握得住"了，但没有"松—握—松"的时序 | 按 `pose-contact.md` 的接触驱动方法给食指/拇指/四指分阶段开合；用 `probe_reload_visibility.py` 的指尖到抓点距离验收 |
| A3 | **战术换弹同构** | 已做并导入（cue 29/76/95，无拉栓段；`reload` 2.100 s） | 待实机对比两条换弹的分工、滚转与回握把 | 观察 `reload` 是否与 `reload_empty` 同一套观感，重点看入匣后右手回握把和枪身回正 |
| A4 | **实机静帧夹具** | 夹具已写好、目标已编，**跑不起来** | `-game -RenderOffscreen` 跑约 15 s 崩溃（`EXCEPTION_ACCESS_VIOLATION`，栈无项目模块；去掉本枪夹具同样崩），疑与并行会话 23:55–00:15 的 C++ 改动有关 | 等那些会话提交后再跑；命令见 `Docs/Weapons/ash12-integration-20260917.md`，Git Bash 下要 `MSYS_NO_PATHCONV=1` |
| A5 | **ADS 右手穿模实机判读** | 未解决；18 cm 离线渲染显示左下支撑臂楔形，复制不出实机右侧穿模 | 需要实机 ADS 截图或 UE 夹具抓图 | 先定位是左臂还是右臂，再决定肩/眼距/极向量；不要继续盲目加肩部偏移 |
| A6 | **拉机柄参考视频重做** | 已按参考视频改为掌面向下上盖抓法并导入（`hand_rot` 真正施加到手掌，80° 机匣 Y 滚转，指尖到几何 12.8 mm） | 待实机确认；手柄/枪机同步、`equip_charge` 仍是遗留项 | 换弹看手是否从上方盖住手柄；`equip_charge` 需要单独参考，不再自编 |
| A7 | **空仓换弹右手臂扭曲** | 已修并导入（`shift_arm` 保留上下臂相对 twist，不再把 twist 辅助骨重置为 rest；`hold_hand` 的 TURN/TWIST 前臂分摊不变） | 待实机确认右前臂不再拧 | 换弹看右前臂外/内侧蒙皮是否连续；若仍扭，检查 `hold_hand` 的 `TURN_SHARE`/`TWIST_SHARE` |

## GPU 草交互（2026-09-27 用户反馈未成功，暂停）

**视觉未达标，转待办，不继续调参或资产制作。** v13 仍几乎无变化；v14 是部分接入候选，不能写成“修复完成／只差确认”。细节与保留路径见 [暂停、归档与源码发布](WorldGeneration/grass-paused-publication-20260927.md)。

| 编号 | 未解决事项 | 当前证据与后续边界 |
| --- | --- | --- |
| G1 | 经过草地后明显、连续的低伏通道 | 用户多轮反馈不明显；v12 的 34 项数据／捕获断言不等于最终顶点形变通过。恢复开发时先隔离少量草片、实际材质与最终 WPO，再扩展密集场 |
| G2 | v14 原始尺寸参数尚未全部保存 | 已定位渲染包围盒含 WPO 扩展量、可能压小转角；约 18° 是公式估算，非实测且未证实唯一根因。12 项基础资产已保存，MI 参数制作中断，保留源码和完整修复前备份 |
| G3 | 恢复过程是否清楚自然 | 保留 v13 的保持 0.6 秒＋恢复 1.8 秒，站立保压；用户未认可效果，不再仅凭时间值宣称满足目标 |
| G4 | 高草场与主场景／丘陵完整往返 | 2026-09-26 独立检查曾在返回主场景失败，后续没有同条件完整复核；地图和门保留，另行判断，不混作草材质结果 |
| G5 | 爆炸范围与脚步反馈的剩余视觉确认 | 48 m 窗口外不保留草痕是现有设计边界；脚步粉尘／贴花修正保留，不能代替倒伏验收 |

仅用户重新要求开发时续接；仅明确要求测试／录制时启动夹具。有效源码、当前运行资产、失败对照与原始 GIF 保留；49 份明确废案已归档到 `trash/grass-paused-20260927/`，散列清单见发布记录。Content、插件、密集网格／材质导出和测试媒体只留合法本机，不进入公共 Git。

## 地牢区域提前准备续作状态（2026-10-19）

已继续完成有界区域准备与四项复核修正，本机 Editor/Game 构建成功；此前 10 月 13 日暂停记录是历史状态。最新入口：[发布与恢复](Publication/DungeonPerformance20261019/README.md)、[实现](Performance/area-spawn-preparation-20261019.md)、[联机复核](Performance/area-spawn-preparation-review-20261019.md)。

仍待处理：客户端每实例蒙皮/Morph 缓冲准备；特殊怪附属构造完整 GPU 预热；持续慢态的资源—父堆—WDDM 物理驻留关联；用户要求后的主客机分路、迟到、换图运行覆盖。约 392 MiB 的逻辑资源减少与旧 400 倍计算差异不是同一项已闭合结论。本轮发布没有运行游戏或测试，不恢复整波无预算隐藏池、统一降 Tick 或降画质方案。

## 丘陵村防、工坊与守备器械（2026-11-26 暂停）

已接入三层高城门、塔楼与城墙平台衔接、登墙石阶吸附、城门替换城墙、村庄专用施工镜头、修女城防科技链、工坊及工匠升级页、弩炮、投石机和热油锅。入侵传送门沿用丘陵夜袭系统。最新修复覆盖热油坡面判定、晚加入与平台拆除后的湿区同步、弩炮接管朝向和本地控制权切换后的手锅显示。正式 `FPSGAMEEditor` 编译成功。

- [ ] 房主和客机分别泼油，在陡坡两端核对火面、连续接触伤害、友军与自身灼烧、施放者命中提示。油仍在燃烧时拆掉平台，再让客机重连，核对撤销边界与剩余寿命。
- [ ] 两人同时购买同一级器械升级，核对一次升阶、实际付款人、双方余额、重连后等级与存档。操作器械中途断线，核对释放占位、恢复自动攻击及下一人接手机架朝向。
- [ ] 切换控制权时检查第一人称手锅和旁观者第三人称动作。在城楼及地面近处复看投石冲击波、贴地指示环和连片地火。
- [ ] 固定机位和分辨率比较单片与四片油。记录服务器地形查询和接触复核、客户端 Niagara／透明渲染耗时、帧时间 P95。每世界每帧 384 次地形探测和每客户端每秒 300 个火焰粒子是预算上限，实测数据待补。

[交付与恢复入口](Publication/VillageDefense20261126/README.md)。旧版村建已有 21 项真实 UDP 检查，未覆盖上述新版场景。
