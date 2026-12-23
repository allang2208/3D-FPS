# 技能树与子专精（2026-11-15）

用户于 2026-11-15 要求把技能面板升级为技能树并接入游戏，后续再慢慢调整内容和数值。规划与界面合同见 [技能树接入规划](../../../Docs/UI/skill-tree-plan-20261115.md)，设计稿在 `Work/SkillTreeMockup20261115/`。

## 数据

- `Content/ColdSteelData/skill-tree.json` 是唯一来源：分组、系别行、每个技能的列/行/前置，以及专精节点。由 `Work/SkillTreeMockup20261115/export_tree_json.js` 从设计稿导出；前置等级可用同目录 `balance.py` 按「同阶门槛 ≈ 同等击杀修炼量」重算（中级 40 / 高级 150 / 终极 400 次）。
- 新增技能要进树：在 json 的 `skills` 下加条目（branch、lane、column、requires）。不在树里的技能（环绕飞剑、水晶照明等武器技能）始终可用。 原因：技能树控制登记技能的习得条件，未入树的武器能力仍沿用自身可用性规则。
- 专精节点的 `effect.stat` 是 C++ 读取的数值键；`implemented:false` 的节点只显示，不能投点。新机制做好后把它改成 true。 原因：显示节点不代表运行机制已经存在，提前允许投点会消耗资源却没有实际效果。

## 存档与判定

- `FColdSteelProfile::SkillTreeVersion / LearnedSkills / SkillSpecs`。不要用 Level 0 表示未习得：`Skills` 里的等级始终 ≥1，大量公式依赖这一点。 原因：同一个数值在不同区域重复或换口径展示会产生歧义，详情需要保留明确的数据来源。
- 迁移 `ColdSteelSkillTree::Migrate`：旧存档全部技能视为已习得；全新角色只开放无前置的根基与各系起点。
- `MasteryProgress(Id)` 对未习得的树技能返回 Level 0，所以现有 `MasteryProgress(...).Level<1` 判定（客户端与服务器权威）自动表示「未习得」。步枪、手枪、暴击、闪避、巧手的进度读取也走它，未习得时被动加成为 0。
- `ColdSteelSkills::AddExperience` 不给未习得技能加修炼经验。
- 施放拦截：快捷栏 `CanBindQuickSkill`、服务器 `ExecuteCastRequest` 阶段 0、快速进战（客户端与 `ServerQuickCombat`）、上挑 `CommitSwordUppercutRelease`。新增主动技能如果绕过快捷栏，要自己加 `IsSkillLearned` 判定。
- 联机：习得与投点在客机本地 `CommitState`，随档案上传；主机 `SanitizeGuestProfile` 调 `ColdSteelSkillTree::Sanitize` 剔除前置不满足的习得记录和超额专精点。`ColdSteelProfileMerge::Progression` 合并 `LearnedSkills` 取并集；专精点不合并（重置会降低），以上传为准。

## 专精数值接入点

- 火球：`FireballStats(AtLevel, bApplySpecs)` 是唯一权威位置（主机模型或服务器影子档）。半径、射程、下坠开始时间 `DropDelay`、引燃灼烧 `SpecBurnStacks`；灼烧在 `ApplyFireballExplosion` 追加 `AddBurn`。
- 下坠开始时间要同时改飞行与预览：`AFPSFireballProjectile::Tick` 的解析位置和 `FPSMagicPreview::SamplePath`（新参数默认 0，冰锥共用）。 原因：轨迹预览与投射物需要相同下坠起点，否则瞄准提示将偏离实际飞行路径。
- 元素箭：`ElementalArrowStats` 调 `FireballStats(-1,false)`，火焰元素按 `inherit.scale`（0.5）继承火球的爆破与灼烧专精；冰、雷爆发半径不受火球专精影响。自身专精：火焰倍率、寒冷、眩晕、`ElementalArrowManaCost`（射出、准备、持续检查三处共用）、拉弓耗蓝在 `TickRuntime`。
- NPC 档案没有专精，`SpecStat` 返回 0。

## 界面与提示

- P 键与右侧「技能」入口打开全屏 `UColdSteelSkillTreeScreen`；抽屉技能页只保留给「配置快捷魔法」。
- 网格与连线是 game-dev 科技树算法的 C++ 移植 `ColdSteelSkillTreeLayout::Build`，绘制在 `SColdSteelSkillTreeCanvas`。改布局后用 `node Work/SkillTreeMockup20261115/grid_check.js` 离线检查交叉。
- 顶部提示 `UColdSteelProgressNotification` 改为 game-dev 格式：无底板；`bUpgrade` 提示为金色 28px 带辉光、绿色 18px 说明；普通 `PostNotice` 为银白 20px。习得、可以习得、专精点、专精解锁提示由 `QueueSkillTreeNotices` 从前后档案差异生成，迁移本身不发提示。
- 专精重置：F6 交互开发面板 · 基本调参「专精重置」卡；重置代价留待后续。

## 自绘踩坑（2026-11-15 用户反馈：卡片白底、选中链路图标消失）

- `FSlateDrawElement::MakeBox` 把传入的 Tint 当作圆角画刷的**填充色**，描边颜色则直接取画刷自身的 `OutlineSettings`（引擎 `DrawElementTypes.cpp` `MakeBoxInternal`）。传 `White` 就是白底；给“只描边”的画刷传金色 Tint，会把整张卡片填成金色并盖住同层图标。
- 规则：填充用画刷自己的颜色（`SColdSteelSkillTreeCanvas.cpp` 的 `Fill(Brush, Alpha)`）；每种描边颜色单独建一个透明填充的画刷，绘制时 Tint 传 `Transparent`；描边、选中框放在图标和文字之上的层。
- 全屏技能树打开时，按地图面板的做法隐藏 buff 栏（`UStatusEffectsHUDSubsystem::SetWorldMapOpen`）与任务追踪栏（`UColdSteelHUDWidget::SetWorldMapOpen`）。HUD 的顶部提示层在 Z60 全屏面板之下，所以技能树内自带一份 `UColdSteelProgressNotification`，打开期间折叠 HUD 那份。

## 快捷栏与法杖魔法轮盘（2026-11-16）

- 旧抽屉技能页退役（无入口，源码暂留）。快捷栏与轮盘都在技能树里配置：底部 13 格快捷栏条复用 `UColdSteelQuickSlot`，右栏「魔法轮盘」复用 `UColdSteelMagicWheel` 配置模式；存档字段与绑定规则不变。
- 嵌入的 UMG 控件按 UMG 单位（px / PixelScale）自排版，技能树根是像素级 `SDPIScaler(1/PixelScale)`，所以嵌入处要再套一层 `SDPIScaler(PixelScale)` 抵消。
- 技能树打开时 `StartQuickDrag` 不改抽屉、不抢焦点；`EndQuickDrag` 把焦点还给技能树；`DropMagicDrag` 在技能树打开时也接受。

- 自绘画布必须 `SetClipping(EWidgetClipping::ClipToBounds)`：平移/缩放后的内容按偏移绘制，不裁剪会在滚动时画到标题栏、图例和快捷栏上（2026-11-16 用户反馈）。 原因：平移后的绘制坐标可以超出控件区域，裁剪负责保护周边固定界面。

## 右栏版式（2026-11-17 用户反馈：太挤、要更宽、删掉规则长段）

- 右栏宽度用 `UColdSteelSkillTreeScreen::DetailWidth()`（视口宽 40%，480–760 px），不要再写死宽度；嵌入旧详情页时把 `Inner + 32` 传给 `ShowEmbeddedDetail`，页内 `PageWidth ≥ 480` 才用横排三列数值行。 原因：文字方向、宽度和字体覆盖决定可读性，窄列逐字换行会破坏信息层级。
- 嵌入详情只放数值。新加的玩法规则、公式、修炼规则段落用 `UColdSteelSkillPage::Note`（嵌入时返回 Collapsed 的 SBox）；只有规则段的小标题或卡片用 `if(!bEmbedded)` 跳过。Collapsed 子项在 SScrollBox / SVerticalBox 中连槽位 padding 一起不计入。
- 技能简介只在技能树头部显示一次（skills.json `description`），嵌入页不再重复。 原因：嵌入页面与树头展示的是同一简介，重复显示会占用空间而不提供新信息。
- 用 Python 改 CRLF 源文件时按二进制读写，或读写都指定 `newline=''`；默认通用换行会把整文件改成 LF。

## 联机同步（2026-11-17 检查）

- 习得与专精由客机本地决定，随档案上传，主机 `SanitizeGuestProfile`（`ColdSteelPlayerProfileAdmission.cpp`）→ `ColdSteelSkillTree::Sanitize` 清洗；主机施法入口（`ColdSteelPlayerSpellCast.cpp`）按影子档案 `IsSkillLearned` 判定。新增技能树相关的客机自有字段时，记得同时加进客机镜像合并处（`Multiplayer/ColdSteelPlayerProfileSync.cpp` 的 `OnRep_MirrorBlob` 里保留 `CurrentInventory` 字段的那一组），否则在途旧镜像会回滚它。
- 主机生效有延迟：客机改动后最多 2 秒开始上传，加上传输时间；这期间施放刚习得的魔法会被拒绝并退蓝。

## 发布与仓库边界（2026-11-19）

- 本批发布见 `Docs/Publication/SkillTree20261117/README.md`：11 个技能树专属源文件与 `skill-tree.json` 直接提交；共享宿主（`ColdSteelStatusModel.h`、`ColdSteelInventoryTypes.h`、`ColdSteelProfileRuntime.cpp`、快捷栏／提示／火球模型等）只出 HEAD 相对补丁。别把整份共享宿主当本批产物提交。 原因：并行会话在同一宿主里留有未发布的工作，整文件提交会连带他人内容。
- 切分工具：`Work/pubaudit/slice.py` + `skilltree_spec.py`（未命中默认 `theirs`，按关键字规则认领本批 hunk），产物在 `Work/pubaudit/out/*.patch`；核对 `.result` 里的关键声明是否留下。 原因：关键字规则漏认领会静默产出空补丁或丢掉接口声明。
- 本仓库工作树约 3.6 万索引项，`git log/show/diff-tree` 单次可能数十秒；批量重放用临时索引脚本（`skilltree_replay.py`：`read-tree origin/main` → 逐项 `update-index --cacheinfo` → `write-tree` → `commit-tree -p origin/main`），不要反复手工调用。 原因：重复慢速调用会持续超时。
- 本地 `main` 可能落后 `origin/main`，且工作树带大量未提交改动导致 `git merge --ff-only` 被拒；不要强推，也不要 stash 他人改动。用 `commit-tree -p origin/main` 生成重放提交后 `git push origin <sha>:main`。 原因：工作树是多会话共享状态，任何整树操作都会破坏他人未提交工作。

## 火冰 8 技 7 节点专精标准、冷钢图标与联机/性能护栏（2026-11-28/29）

火系 4 技（`fireball`、`fireTornado`、`meteor`、`dragonBreath`）与寒冰 4 技（`iceSpike`、`iceWall`、`blizzard`、`absoluteZero`）全部采用统一的 7 节点专精架构与联机/性能防线：

- **7 节点专精结构与冷钢图标规范**：
  - `skill-tree.json:specializations.<id>` 统一为「3 条 2 阶分支（一阶 `3×1`、二阶 `2×2` 或 `3×2`）+ 1 枚核心 `1×3`（需已投 `≥10` 点且任一二阶 `≥1`）」，总计约 `25–27` 点对照满级 Lv20 `20` 点形成取舍。未实装节点保持 `implemented:false`；实装后逐键校验 JSON↔C++ 参数名再改为 `true`。
  - 专精图标落盘 `Content/ColdSteelData/Skills/Specs/<id>.png`（`256×256`，2×2 留白原图裁剪合冷钢暗钢框，核心节点用淡金内框）；保留 `SourceAssets/{FireSpecs,IceSpecs}20261128/Icons/{Raw/*.png, make_*_spec_icons.py}` 为唯一可编辑源，不在 `SourceAssets/*/Icons/` 留重复输出副本。
  - C++ 模型层统一通过 `SpecRank`、`SpecStat`、`NodeParam` 读取 `skill-tree.json`，避免硬编码数值覆盖配置；提供 `Stats(AtLevel, bApplySpecs = true)` 双口径接口供 `ColdSteelSkillTreeDetail.cpp` 渲染 7 行基础/专精对照表。
- **战斗回蓝、减冷却与高频路径铁律（2026-11-29 联机/性能审计沉淀）**：
  - **禁止战斗结算直接修改 `P.Mana +=`**：`ColdSteelPlayerProfileSync.cpp` 客机部分档案合并会覆盖直接写入的魔力；一切专精回蓝（火球/冰锥/暴风雪/绝对零度/冰墙等击杀或脆裂回涌）必须走 `RestoreMagicCrystalResources(Pawn, 0.f, Amount)`，通过 `MagicCrystalManaRestored` 单调回执与 `ClientMagicCrystalMana` 即时 RPC 同步。
  - **禁止战斗命中/击杀路径调用 `CommitState()`**：`CommitState` 会触发游戏线程约 `100 KB` 同步写盘微卡顿；专精减 CD / 回蓝奖励一律使用 `StageTraining()` 走延迟战斗存盘队列。
  - **网络时间戳同源**：复制到客机供 `NetworkAge()` 驱动动画/坍缩/延寿同步的 `NetStartedAt` / `NetStateAt` 必须统一使用 `GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds()`，禁止与本地 `GetWorld()->GetTimeSeconds()` 混用。
  - **服务端待施放防锁死**：新增蓄力/前置阶段法术接入 `ColdSteelPlayerState` `PendingCastSkill` 时，必须同时配置服务端超时兜底与卸杖 `CancelPendingNetworkCast()` 清理分支；投射物蓄力参数（如冰锥合枪 `LanceChargeAge`）须在服务端二次钳制校验。
  - **新增专精状态与音效去重**：状态同步登记 `status_effects.json`、`CombatStatusFormula.*`、`FPSStatusReplicationComponent.*`、`FPSPlayerDodge.cpp`、`StatusEffectIconPainter.cpp` 与 `PurgeTransient()`；延寿刷新仅在剩余时长由 `≤0` 跃迁为正时触发开启音效，避免旁观者重复播音；晚入场客户端按阶段跳过已过期的首段闪光并保留对应二段闪光。
  - **零资产膨胀与渲染脏标缓存**：专精机制优先复用现役高清 Niagara / ShockRing / 材质参数（如冰锥 4 阶合枪、绝对零度 `CollapseShockRing` 二段坍缩）；每帧驱动法阵或附属网格前缓存上次 `(Location, Radius, Scale)`，未变化时跳过 `SetWorldLocationAndRotation / SetWorldScale3D` 避免多余 RenderState 脏标。

## 全 16 魔法 + 元素箭专精闭环、双核心互斥与联机/三元融合铁律（2026-11-29/30）

补齐雷系 4 技（`lightningStrike`、`stormDomain`、`thunderLance`、`thunderJudgment`）、圣光（`holyLight`）、护甲/增益 3 技（`flameArmor`、`iceArmor`、`lightningHaste`）及弓术元素箭（`elementalArrow` 9 节点）后，全项目 16/16 魔法 + 元素箭专精 100% 闭环；以下约束为后续新增武技/魔法专精与联机同步通用标准：

- **原生 `exclusiveGroup` 双核心互斥引擎**：`FSpecNode::ExclusiveGroup` 贯通 `CanInvest`、`Validate`、`ReconcileSpecs`、`Sanitize` 与 `FSpec::TotalCost()`（同互斥组按最大点耗计一次，不重复计入总耗）；UI 在 `ColdSteelSkillTreeSources.cpp` 自动呈现「核心二选一 / 互斥锁头 / 虚灰连线」，并在 `ColdSteelSkillTreeDetail.cpp` 提供一键跳转对比互斥核心。
- **零联机带宽膨胀与隔离口径**：`FFireMagicCast`、`FIceArmorCast`、`FElectricMagicCast`、`FHolyLightCast`、`FLightningCast` 新增纯权威/本地专精字段统一使用**非 `UPROPERTY`**，不膨胀核心施法 RPC 结构；仅在独立小结构（如 `FStormDomainState` 锚定字段、`FFlameArmorBurst` 火花/爆燃点、`FIceArmorImpact::bShatterNova`）做最小增量复制。跨技能借用（如元素箭读火球、雷锤读闪电）、NPC 与审计调用必须传 `bApplySpecs = false`。
- **联机战斗回体、客机回涌脏标与到期同帧爆发防吞**：
  - **禁止战斗路径直接调 `RestoreCombatStamina`**：客机影子档不会下发且会被下次档案镜像覆盖；必须走单调账本 `RefundOathStamina(Amount)` + 可靠 Client RPC（如 `UFPSLightningHasteComponent::ClientStaminaRefund` → `ApplyOathRefundReceipt`）。
  - **客机回涌必须标脏且套权威作用域**：`Apply*Reflux` 经 `StageTraining()` 修改客机影子档冷却后，若 `bNetShadowProfile` 为真必须同步调用 `PS->MarkGuestProfileDirty()`，调用侧统一包 `ColdSteelAuthority::FScope Scope(M)`，避免下游回调解析错模型或客机档未落盘。
  - **到期/破盾同帧爆发防吞**：当 `End()` 内触发终末爆发（如 `UFPSIceArmorComponent::TriggerShatterNova()`）并紧接着置 `State.bActive = false` 时，客机 `OnRep_Impact()` 必须对 `bShatterNova` 放行 `Remaining() <= 0 || !State.bActive`，仅按 `Impact.CastSerial == State.Serial` 与时间窗守卫，防止客机丢失碎冰特效与音效。
- **元素箭三元单箭融合与火焰箭体积活火预算**：
  - 单箭融合保持 `100%` 箭矢物理伤 + 火/冰/雷各 `50%` 元素魔法伤，`UColdSteelInventoryReply` 必须显式携带 `bTriElementFused` 与三系独立冷却回执；3P 队友满拉预览通过 `UBowHeldMagicVisual::TriFused = 6` + 服务端 `IsBowDrawActive` 权威校验防伪造；`AElementalArrowBurst` 权威与客户端统一使用 `GetServerWorldTimeSeconds()`。
  - 火焰箭复用 `SM_HearthFlameVolume` 3D 体积活火（热浮力朝上 + 风场/位移/拉弓惯性 `CustomPrimitiveDataVector2(1)`）与飞行彗星尾焰 `NS_FireballTorchTrail`；**点光源仅在本地 1P 持箭生成**（飞行箭与远端 3P 队友零点光）、飞行态禁用次级 `FireCollarVolume` 减少 50% Raymarch 过绘、队友火星限距 `≤12 m`，火爆发点光采用 `k = 7.5` 自然柔光与零强自动熄隐。
- **新技能登记与控制免疫护栏**：新增主动技能同步登记 `ColdSteelDevelopmentTools.cpp` 的 `SkillCatalog()` / `DevelopmentSkillDefinition()`（防卡片与拖拽回退步枪精通）；双前置（直连 + `anyOf` 门）由 `ColdSteelSkillTreeLayout.cpp` 垂直错位防标签重叠；所有强晕/冻结类专精效果必须经 `!CombatControl::IsImmune(...)` 守卫。

## 全魔法数值底线、文案标准与 DSH 批处理合入护栏（2026-12-05）

- **全局数值与结算护栏**：
  - `ColdSteelSpellCrafting.h` 统一施法冷却与蓝耗最低 `20%` 基础值底线（含符文与专精减耗乘区 `ApplySpecManaDiscount`）；光环/领域类技能（圣辉领域、坚冰铠甲、焰甲、雷电迅捷、雷暴领域等）强制 `Cooldown >= Duration / 0.85` 占空比上限护栏。
  - 全技能调用 `ApplyHitWithToughnessScale` 施加叠加削韧时一律传**第 4 参数**（`AdditiveToughness`），避免误传第 3 参数覆盖倍率导致削韧失效；多弹片附伤（如焰甲触发）必须配单目标 ICD（如 `0.55 s`）；灼烧/感电/寒冷状态统一封顶 `12 层 / 15 s`（`CombatStatusFormula.cpp`）；目标/亡灵扫描通过 `UMonsterCombatComponent::GetVitals()` 兼容精英/领主/首领。
  - 光系中级魔法 `sanctuaryDomain` 位于圣光树 `Col 1`（仅前置 `holyLight Lv4` 即可直接免费习得，无导师/任务门禁），预留 `Col 2` 供高级光魔法；新增树技能并入存档迁移与 `ColdSteelSkillProgression.cpp` 版本递增。
- **技能文案标准化与 DSH 合入 L2 核查**：
  - 魔法简介（`skills.json`）、专精文案（`skill-tree.json`）、状态词条（`status_effects.json`）与 C++ UI 细则（`ColdSteelSkillPageLayout.cpp`）遵循 [魔法文案标准](../../../Docs/Skills/skill-copy-standard-20261205.md)，经 `Tools/DshDelegate/{extract,validate,apply}_magic_copy*.py` 抽取事实、L0 校验并安全合入。
  - DSH 补丁改写 C++ `FString::Printf` 文案模板后，必须逐条做 L2 实参语义核对（如将火球冷却底线由旧常数更新为 `T.MinimumCooldown * 0.2f` 对齐统一 `20%` 底线），禁止仅凭格式占位符数量通过即放行。

## 技能树秒开与画布性能红线（2026-12-23）

- **技能图标尺寸与共享缓存**：`Content/ColdSteelData/Skills/` 下的所有主技能与专精图标严格统一为 **`256×256` PNG**（严禁放入 `1254×1254` 原图导致主线程硬解阻塞）。一切运行期 PNG 图标加载必须走 `GameInstance` 级共享子系统 `UColdSteelDataIconCache`（`ColdSteelDataIconCache.h/.cpp`，专服返回空指针、负缓存防重试、HUD 初始化时分帧 `≤2张/≤2ms` 预热），严禁在独立 Widget 内自行循环调 `FImageUtils::ImportFileAsTexture2D` / `ImportBufferAsTexture2D`。
- **常驻复用与嵌入态禁加载**：`UColdSteelSkillTreeScreen` 随 HUD 生命周期常驻，关闭时走 `SetScreenOpen(false)`（`Collapsed` + 断订 `OnChanged` + 停 `TreeCanvas`/`SpecCanvas`/`Notices` Tick）而非销毁重建；检查技能树开启态必须使用 `IsSkillTreeOpen()` 而非判空 `SkillTreeScreen`。`UColdSteelSkillPage` 嵌入右栏前须先调 `SetEmbeddedMode()`，严禁在嵌入态加载旧列表图标。
- **画布快照缓存与视口裁剪**：`SColdSteelSkillTreeCanvas` 仅在 `SetLayout`/`SetSource`/`Refresh` 时通过 `RebuildSnapshot()` 计算卡片视图、连线状态与 AABB 边界，`OnPaint()` 严禁执行 `RequirementMet`/`FString::Printf` 等业务查询，且对屏外行/卡/连线做 AABB 裁剪、动画重绘限频 30 Hz；`ColdSteelTreePanel::Frame` 禁止在 `97%` 不透明 `GlassTint` 下叠加全屏 `SBackgroundBlur`。
