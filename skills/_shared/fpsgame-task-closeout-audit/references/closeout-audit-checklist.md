# FPSGAME 收尾自检参考要点（按需选用，不机械套用）

### 可破坏武器与联机资产回读

- 角色、武器受击体和状态栏的复制有各自的到达顺序。核对同一动作序号的早到、迟到、破坏、自然结束、死亡和旧包延迟命中。曾经的目标引用失效时应立即关掉旧查询碰撞。例见[负碑刑徒](../../ue5-monster-workflow/references/loadbearer-physics-and-channel.md)。
- 纯内容宿主缺少项目类时，限于读取无该类依赖的静态模型、材质与音频。带项目布料、物理类的骨骼体在能加载对应模块的无界面进程里读取。保存后重新启动读取进程，按包路径区分同名模型。比较挂点名称和数值坐标，排除 Python 对象显示字符串中的进程地址。
- 把 Nanite 开关、实际回退网格各档面数和屏占比、母材质 Nanite/实例化用途、简单碰撞与凸包数量分别记录。简单碰撞计数为 0 仍可能有独立凸包。动态改装或换色时检查最终覆盖材质。编译成功、模拟网络角色、真实多人会话和 GPU 采样分别记录。
- **多段骨骼怪普通身体命中回放**：无 `UFPSCombatHealthComponent` 的目标不会走通用胶囊回退；`FMonsterNetworkHitHistory` 除要害外必须按物理资产全部骨骼形状校验普通命中并拒绝死亡目标，见[钟尾棘蟒案例](../../../ue5-monster-workflow/references/belltail-serpent-longbody-drum.md)。
- **软体尸体重绑后的 LOD 门禁**：`M14SoftBodyDeath` 仅在 `GetNumLODs()>1` 注册冻结尸体预算；重绑脚本删过 LOD 的必须补生成并由新进程回读。UE Python `regenerate_lod` 放在函数内并及时释放资产包装，避免无头退出阶段崩溃。

> 本清单用于辅助智能体在收尾阶段快速定位高发盲区；请根据本段对话实际改动的领域（怪物 / 武器 / 装备 / 技能 / 地牢 / 村庄 / UI）挑选相关项检查，不相关的领域直接跳过。

---

## 1. 功能完整度与隐性遗漏
- **逐条核销对话需求**：核对用户本段对话中的每条要求与中途返工修正（数值、音效复用、改名、交互手感、特效细节），确认没有某一条只改了一半（例如主攻击改了音效复用但冲刺/技能分支漏改）。
- **跨系统注册与 Tag 分支**：
  - 新增子类或移除父类 Tag（如移除 `MinerZombie` 改加 `HammerMinerZombie`）时，全仓搜索旧 Tag 的 `ActorHasTag(...)` 与 `Cast<...>`，检查名称显示、韧性/防御核心表、图鉴/刷怪菜单、尸体/倒地接地、伤害类型/克制判定（如圣光亡灵）、共享音频白名单等是否全部覆盖。
  - 若有静态数据校验工具（如 `Tools/Monsters/check_monster_core_stats.py`、`Tools/UI/validate_modification_copy_standard.py`），必须运行并确认 `0` 违规（改造件三层分离、零术语漂移、零缺 `｜` 特殊效果、零弓/近战缺数值）；同时核查 `MonsterCoreStats.cpp` 等类型分发链中**具体派生子类（如 `AForestWolfMonster`）必须排在父类兜底（如 `AWolfMonster`）之前**，严禁子类属性被父类分支静默覆盖。
  - **UE 5.8 Python 材质构建与 Masked 骨骼植被材质暗坑**：调用 `MaterialEditingLibrary.connect_material_expressions` 时须显式断言返回值 `== True`（`VertexColor` RGB 输出引脚为空串 `""`，`Desaturation` 输入引脚为 `""`，误写 `"RGB"`/`"Input"` 会静默断线导致默认灰白棋盘格）；骨骼附着 Masked 植被材质严禁手写带 LWC/WPO 循环依赖的 Custom HLSL，应使用纯原生 UE 5.8 SM6 节点并无头确认 `0 warnings`。
- **预加载与打包目录**：
  - 新增怪物/武器/技能/召唤物路径是否纳入 `GatherAssetPaths`、`MonsterPreloadRegistry` 或对应子系统预载？召唤技能是否顺带预载了召唤物资产？
  - 新增 `/Game/...` 顶层目录是否已在 `Config/DefaultGame.ini` 的 `DirectoriesToAlwaysCook` 覆盖范围内？
- **美术资产目录与旧模退场卫生（[AssetDirectoryStandard.md](../../../../Docs/AssetDirectoryStandard.md)）**：
  - 本轮若用新模型替换了旧模型或导入了学习/参考样例：确认无正式资产引用 `/Game/_Reference/` 或 `/Game/_Staging/`，且未在正式目录并存残留历史试制高模；换路径替换的旧模型可用 `python Tools/AssetHygiene/asset_hygiene.py replace-check <旧路径> [--apply]` 校验后按当日日期备份至 `Y:/备份/FPSGAME_AssetClean_YYYYMMDD/` 并直接删除本地旧档（本地不留重复档）。
  - **暂停/废案资产禁留 `AlwaysCook` 目录**：凡中途暂停或被用户打回的试制版本（如 `PriestessGuardSet20261222` 初版 V2.1 `60` 份 `415.47 MiB` `.uasset`），收尾前必须确认零运行引用并立即移出 `DefaultGame.ini` AlwaysCook 覆盖目录（试制期优先落 `/Game/_Staging/` 永久 `NeverCook`），避免数百 MiB 废弃贴图与网格混入打包。

---

## 2. 联机与专用服排查要点（重点）
按 **Authority / Listen Client / DedicatedServer / Late-Join** 四个视角推演本轮改动的每条代码路径：

1. **权威边界与防状态污染**：
   - 伤害、扣资源、状态切换、召唤、掉帽/破盾、奖励结算是否全部严格在 `HasAuthority()`？
   - 临时战斗倍率（如重击伤害/蓄力加速）是否会污染基础属性并在被打断/弹反/死亡后残留？
2. **`OnRep` 顺序与晚加入（Late-Join / 相关性重入）**：
   - 父类 `OnRep` 先于子类 `OnRep` 到达时（如 `OnRep_State(Attack)` 先于 `OnRep_SwingCue` / `OnRep_ActionCue` / `OnRep_ArmedAttackSerial`），客户端能否无缝切到正确 Clip、还原当前 `ActiveAttackTime`，且不重复播放音效？
   - `BeginPlay()` 与组件 `BeginPlay()`（如 `USecurityHatComponent::BeginPlay()` 触发 `OnRep_Dropped()`）是否存在竞态？晚加入时已死亡、已掉帽、已切阶段、正在冲刺/破土/攻击的对象能否立即同步到正确视觉与移速？
   - 客户端动画时钟倍率（如 `TickCharge` vs `OnRep_ChargeState`、攻速缩放 `PlayRate`）是否双端一致？
3. **专用服（`NM_DedicatedServer` & `IsRunningDedicatedServer()`）隔离**：
   - 专用服是否跳过了纯视觉网格、材质、贴图、Audio、Niagara、Decal、动态碎屑 Actor、物理掉落装饰武器、本地灯光和 CameraShake 的加载与生成？
   - 需服务端保留的骨骼动画/胶囊/碰撞/头盔命中框是否未被误关（如服务端保留 `AlwaysTickPoseAndRefreshBones`）？
4. **多人视角与网络带宽卫生**：
   - 客户端本地视觉/视距/相机震动是否用 `IsLocalController()` 而非无条件 `GetFirstPlayerController()`？
   - 关键状态切换是否调用 `ForceNetUpdate()`？同时避免空载/停泊状态每帧无条件 `ForceNetUpdate()` 或高频刷脏复制结构体。
   - **客机工坊结算防 2s `TickUpload` 覆写**：客机发起的权威扣料/产菜/解锁/扣魂 RPC（如烹饪/磨粉），服务端修改档案后必须递进 `CampfireInventoryRevision++`、记入 `ServerSoulDebits`、走 `CommitWorkshopCheckpoint` 并立即 `bServerDirty + bForceOwnerMirror + TickShadowMirror(0.f) + ForceNetUpdate()`，避免客机周期上传把新产物覆写丢失。
   - **长时世界时钟工坊防 RPC 洪泛**：挂在 `FColdSteelProfile` 上随 `AFPSWeatherManager` 逐秒推进的进度字段（如 `FlourMillJob.ElapsedGameHours/LastClockGameHours`），必须在 `ColdSteelPlayerProfileSync::TickShadowMirror` 的 `WithoutFoodTime` 判脏快照中清零屏蔽，仅在状态跳变时刷脏并于服务端完成瞬间 `MarkGuestProfileDirty()`，且在 `SanitizeGuestProfile` 清洗越界值。
   - **武器专属复制组件防串号、多目标穿透与晚进幽灵特效**：核查武器 Buff/枪盾/主动模式组件的 `OnRep_State` 是否存在远端代理（`SimulatedProxy`）回退读取本地 `GameInstance` 单例或误触 `NotifyStatusTilesIfChanged` 污染队友/本地 HUD；带 0ms 预测的开关音是否以 `bLocalPredictedCuePlayed` 去双播、首包是否以 `bReceivedInitialState` 抑制历史/晚进幽灵音画；手持判定是否排除 `ActiveProductionTool()`；多目标穿透技能是否在 `ColdSteelGenericLaunch` 补齐 `Trajectory`（含 `+N` 穿透额度）并在 `ColdSteelPlayerHitValidation` LOS 忽略前置活体穿透目标；死亡清零是否走 `ApplyPlayerDeath()` 且不重刷 `ApplyColdSteelProfile()`。
   - **武器专属背包核心弹药防刷弹与旁路排查**：凡在权威服务端直接扣除客机背包特殊弹药/核心（非 `ammo_types.json` 弹药带）的武器，必须检查服务端是否递增 `++Next.CampfireInventoryRevision` 并立即 `NotifyWarehouseUpgradeCommitted()`（否则客机 2s `TickUpload` 会把已扣物品覆写刷回），同时核查是否被 `HasInfiniteReserveAmmo()` 误放行免费发射、客户端上行向量 RPC 是否做 `ContainsNaN()` 消毒，以及骨挂旋转子件是否设 `bUseAttachParentBound=false` + 晚进 3P 重建。
   - **复用 SoundWave `attenuation=null` 3D 防爆音**：凡复用近战/技能音频用于远端 3D `PlaySoundAtLocation`，必须核验原资产是否自带 `AttenuationSettings`，无则显式传入 GC 持有的 `Cached3DAttenuation`（`2400–2800 cm`）。
   - **专用服 `-NullRHI` 3P 原模隐槽重影、3P 长枪音轨静默 & 客机退役暂存件准入**：凡依赖 `GetResourceForRendering()` / `IsMaterialSectionShown()` 隐藏原模槽并挂载模块化子件的 3P 拷贝（含矿镐/斧/战锤及 M249/PKM/QJB-201 与步枪原厂枪口/后托/后握把/机瞄/脚架），必须在 `FPSPlayerBodyEquipment::CaptureWeapon` 结合子组件/逻辑态提供 `bDSPrimary` 无渲染数据兜底，否则专用服下远端客机出现双模重影；凡通过 `LongGunAudio::Resolve` 绑定的长枪/机枪必须同步登记于 `FPSPlayerBodyGunEffects.cpp` `FittedGunReports::Find()` 避免专服 3P 开火静默；击杀触发型武器组件（如 `UVexHeavySuppressorComponent`）须 fail-closed 校验档案/枪匠、排除 `ActiveProductionTool()` 并在主手空置时回退检查 `ActiveOffhandSlot()`；凡退役物品（如 `tool_shovel`）须在 `RemoveRetiredItems` 同步清理 `EnhancementItem` 且于 `SanitizeGuestProfile` 校验之前调用，并在 `SanitizeNetworkItem` 钳位缩减后的强化上限与剥离退役改造槽。
   - **复制服务端起点时钟乱序零值与晚进尸体静音**：核查所有 `ServerClock() - ReplicatedStartTime` 客端寿命/蓄力计算是否强守卫 `ReplicatedStartTime > 0.0` 并绑定时钟 `OnRep`，防止 `OnRep_Nodes()` 先到达时算出超大 `Age` 永久跳刷客机特效或首帧误爆预警光；核查怪物死亡是否复制 `ReplicatedDeathServerTime` 使晚进客机静默落稳尸姿，以及远端 3D 投射物/持续火带音效是否显式带 `Attenuation`（如 `ATT_FireMagic`）。
   - **专服关闭 Mesh Tick 的 Socket 脚底退化与专服 PIE 隔离**：凡在专用服停用 `GetMesh()` Tick 的角色/怪物，核查 `GetPawnViewLocation()` 与投射物/特效发射点是否守卫 `!IsDedicatedServer && GetNumComponentSpaceTransforms() > 0` 并提供解析 Actor 空间坐标兜底（防空骨骼缓存退回脚底导致视距失明或火球炸脚）；核查特效/动画/震屏/预载专服短路是否完整覆盖 `NM_DedicatedServer || IsRunningDedicatedServer() || GI->IsDedicatedServerInstance()`，且专服跳过纯视觉动画预载。
   - **新导入武器/左轮 SoundWave `FORCE_INLINE`、3P 左轮白名单与 1P 骨挂配件渲染隔离**：批量导入新武器动作/机械音后，核查全部 `USoundWave` 是否统一为 `FORCE_INLINE` 避免首播解码卡顿；单/双持新左轮或机枪机械音在 `GetCachedMechanicalSound` 与 `WeaponOwnershipPreloadSubsystem` 须短路专用服加载，且 3P 远端发声同步登记 `PistolBodyAudio::Find` / `FittedGunReports::Find`；新增武器模块化原厂件（如 `M870_FactoryFurniture` / `M870_FactoryTubeCap`）须在 `FPSPlayerBodyEquipment::CaptureWeapon` 补齐 `bDSPrimary` 无渲染兜底，并在 1P 侧匣/护木/弹仓/快装器子件显式关闭 `SetVisibleInRayTracing(false)` 与 `bAffectDistanceFieldLighting=false`。
   - **三弓 1P `Ads*` 专服/复制裁剪、3P `LetDown` 反向相位、快近被拒止停与 3P 弓副件隐藏阴影优化**：核查 `FPSPlayerBodyBow::CaptureBow()` 与专用服加载路径（`BowEquipment.cpp` / `WeaponOwnershipPreloadSubsystem.cpp`）是否已裁剪 9 条纯 1P `Ads*` 动画并跳过专服音频加载；核查 `FPSBodyBowMotion.h` 对新动作正向 `LetDown` 是否反演相位映射至原生 `Bow.Sparrow.Draw` 且按 `* LetDownPhase` 缩放远端外推速率；核查 `ColdSteelQuickCombatAuthority::ClientQuickCombatRejected` 是否同步取消 `UBowWeaponComponent` 与本地挥砍音，以及 3P 弓精细副件是否设 `LDMaxDrawDistance=5000 cm` 并随 `FirstPersonShadowOptEnabled()` 跳过本地隐藏阴影通道。
   - **野外双态据点组件 Tag 契约与专服贴花/碎石隔离**：检查 `AForestVillageRegion::Refresh*State()`（如 `RefreshSteamWorkshopState`）等双态流送切换函数：凡未带 `*.Solid` 标签的实体静态网格组件会被误清碰撞；新增庭院/路缘实体小摆件（`<140 cm`）须同时标记 `*.Solid`（保持 `BlockAll`）与 `*.SmallProp`（关闭 HWRT / MeshDF 并设剔除距 `~16000 cm`）；同时在 `NM_DedicatedServer || IsRunningDedicatedServer()` 下显式隐藏无碰撞永久 `UDecalComponent` 与碎石 `HISM`，避免专服保留纯视觉渲染组件。
   - **可碎护盾定向破盾、ISM 用途与休眠脏检**：核查 Reliable `MulticastShieldBreakFX` / 破盾复制结构体（如 `FDNWardBurst`）是否显式携带 `FVector_NetQuantizeNormal BreakDir`（严禁仅读未复制的 `LastShieldHitLocalDir` 致远端客机碎晶朝向退回 `(1,0,0)`）；碎晶/水滴池化 ISM 母材须显式启用 `used_with_instanced_static_meshes=True`；护盾组件 `SetRelativeScale3D` 与非时间 MID 标量须加脏检查（`>1e-3`）并在停盾/尸态自动休眠 Tick；复用 `attenuation=null` 的破盾/冰裂音须显式传 3D `USoundAttenuation`，并补齐 `IsRunningDedicatedServer()` 短路。
   - **精简传说宿主骨架双表注册、多枪身 Direct R3 3P 排序、原厂隐槽覆盖与 `UEditableTextBox` 样式生命周期**：凡新增精简传说宿主 `SkeletalMesh`（如 `SK_AKM_FireLance_Base`），必核查 `modular_outfits.json`（男女双表）与 `FPSBodyRifleStockContacts.h` 双处同步登记；新增多枪身 Direct R3 战术件须将武器 ID 纳入 `FPSPlayerBodyEquipment` `bFittedRail` 且确保原厂件（Body 0）隐槽捕获覆盖原厂骨架避免 3P 木托/握把重影；骨挂旋转子件必查 `bUseAttachParentBound=false`、三重专服短路（含 `GI->IsDedicatedServerInstance()`）与 `IsLocalController()` 相机遍历；凡触及 `UEditableTextBox::SetWidgetStyle` 必查入参为 `UPROPERTY(Transient)` 持久成员防 UE 5.8 悬空栈指针崩溃。
  - **狙击步枪专服 3P 非替换贴腮板防误隐、白名单后缀与快近战拒单完整回滚**：`FPSPlayerBodyEquipment::CaptureWeapon` 专服 `-NullRHI` 隐槽兜底须区分替换型后托与附加型贴腮板（如 M24 `m24_cheekrest` 也会置 `HasSkeletonStock()==true`，须用 `SniperSkeletonStock::UsesM24DirectStock()` 豁免防误隐 `M24_FactoryStock`），并补齐 `KVInhibitor_stock / SVCH_New_FactorySights / SVD_InterfaceSteel / Saiga12K_Stock*` 等非 `"FactoryStock"` 槽位；凡经 `LongGunAudio::Resolve` 解析的长枪须全量登记 `FittedGunReports::Find()`，向 `W.GunSounds` 加无后缀机械音路径须经 `LongGunAudio::Asset(...)` 补全 `.AssetName`；`ColdSteelQuickCombatAuthority::ClientQuickCombatRejected` 在取消 `UFPSQuickCombatComponent` 之外，若 `Pawn->GetWeaponState()==EAKMWeaponState::QuickCombat` 须同步触发 `InterruptActionsForPriority(false)` 并清零 `bMW19MeleeHitSwitched`，防止拒单后 1P 假挥击卡死开火。
  - **布娃娃客机防沉地、全局 `QueryOnly` 地面过滤与可攻击构筑物专服休眠**：核查怪物客户端 `OnRep_Motion` / `Present()` 在死亡或冻结尸态后绝不重置 `Mesh` 碰撞为 `QueryOnly`（防客机穿地）；地牢接地射线须用 `MonsterRagdollPhysics::TraceBlockingFloor()` 过滤全局 `QueryOnly` 后处理体积，薄壳花坛下补隐形 `BlockAll` 底板；可变时长飞扑需复制 `FlightSeconds`，晚进已死尸态（`Age >= Length`）直接落终帧；可攻击非 `APawn` 构筑物（如界碑）须检查近战/技能查询白名单、专服稳态停 Tick 休眠、客户端 MID/Niagara/PointLight 脏缓存及 `MistBeaconLight` 零体积散射与距离剔除；高速喷流 `DNW2` 缓存核查 `CustomSampleRateHz=60` 与 `frozen_A_eq_B==0`。
  - **装备槽持久 Buff 客机卸装 2s 竞态、复播弹道跨水与水花 Niagara 池防雷**：凡「切枪保留、卸下装备槽即清」的武器 Buff（如 `UA762AmethystComponent`），客机 `Configure()` 发现脱离装备槽须立即发可靠 RPC（如 `ServerClearStacksOnUnequip`）通知权威端清零，封堵 2s `TickUpload` 卸装再装白嫖窗口；客机复播弹道（`PlayWorldTracer`）须同步触发 `TryBulletCrossing` 补齐炮台跨水水花；多玩家本地相机统一遍历 `GetPlayerControllerIterator()` 找 `IsLocalController()`；水花/蒸汽 Niagara 池关闭 HWRT/MeshDF/GI/Decal 并补 `IsRunningDedicatedServer()`，复用音频以 CDO `UPROPERTY() TSoftObjectPtr` 保 Cook，修改 Niagara 后必须 `CompileRain(true)` 强编并用冷加载 `NiagaraSimCache` 验证全发射器计数。
  - **3P 外壳组件标签同步、非专服 3P 通用隐槽采集与复用模块化子件渲染旗标**：3P 装配挂装含动态材质驱动的传说外壳（如 `SM_AKM_BlackFalcon_Exterior`）必须同步写入组件标签（`AKM.BlackFalcon`）并在驱动组件中做 Tag + 网格路径双重兜底，否则 F6 第三人称及远端客户端特效静默失效；`FPSPlayerBodyEquipment::CaptureWeapon()` 不得将通用枪托/后握把/枪口隐槽收集锁死在 `if (bDSPrimary)` 内，非专服须同步按 `!Source->IsMaterialSectionShown(I, 0)` 采集以杜绝 Listen Host/晚进 3P 原厂件重影；复用已有静态子件（如 `RearGripStandardSRGI1::Configure`）须幂等重锁 `NoCollision / CastShadow=false / VisibleInRayTracing=false / AffectDistanceFieldLighting=false / AffectDynamicIndirectLighting=false / CullDistance=4500 cm`，且新增不透明武器母材须同时配齐 `WeaponWetness` 标量与 `WeaponSurfaceStandard.h` `SelfWetSource()` 注册，重导 `< 4 LOD` 骨骼枪身同步补齐 `DA_FactoryWeapon_LOD` 4 级 LOD。
  - **1P 武器瞬态 VFX 标签隔离、边缘复制阶位托底、预测冲锋 `OnRep` 竞态、骑乘动态解绑与全躯干暴击双路一致**：所有挂在 1P 武器外观上的动态 VFX `StaticMeshComponent` / `NiagaraComponent` 必须打 `WeaponTransientFX` 标签并设 `bUseAttachParentBound=false`（否则 Listen Server 下 `FPSPlayerBodyEquipment::CaptureWeapon` 会把冻结特效模型拷贝到 3P 队友身上）；边缘复制阶位组件（如 `UAKMFireLanceRotorComponent`）在 `SimulatedProxy` 上须以权威 `LocalState.Tier` 托底防过期 `PeakHoldUntil` 误衰减；自有客机预测冲锋须以 `PulseSerial` 保护 `LocalState.ChargeUntil` 不被旧 `OnRep` 覆盖并在服务端拒单时恢复 `LocalState = KineticState`；骑乘/步战双态主动技须实时读取 `IsSeatedOnMount()` 防中途下马残留错态；放行全躯干暴击的传说改造件（豁免 `bWeakpointCritOnly`）须同步覆盖 `FPSGAMECharacterFiring` 直击与 `FPSBallisticsComponent` 弹道（含 `ABoundCongregate` 触手分支）保证暴击音频与跳字一致。
  - **骨骼怪物原子状态时钟、专服骨骼受击刷新与冰冻击杀守卫**：怪物状态复制须打包为原子结构体（`State + Serial + StartServerTime`）杜绝拆包错序，并按 `ServerTime - StartServerTime` 处理晚进（尸体静默定格尾帧、过期技能禁补幽灵 VFX）；骨骼怪存活期须设 `HasAuthority() ? AlwaysTickPoseAndRefreshBones : OnlyTickPoseWhenRendered` 保证专服与离屏听房主头/胸弱点随击倒/升空动画同步更新（`GetPawnViewLocation`/`IsWeakpointHit` 守卫 `GetNumComponentSpaceTransforms() > 0`），死亡落定后双端冻结 Tick；冰冻/石化锁帧判定须加 `!IsMonsterDead()` 防受控致死后浮空卡死。
  - **地面 `world_mesh` 白名单、HUD 晚进独立 Actor 基线、连点回执映射与多端本地控制器**：① 凡在 `items.json` 为材料/消耗品新增 `world_mesh` 须同步核查 `ColdSteelPickupConsumable.cpp` `BuildConsumable()` 是否放行加载及专服无网格物理盒早退（防地面掉落退化为白方块）；② HUD 复制态观测器若依赖独立延迟到达 Actor（如 `AChapelShrine`），须维护独立基线标记（如 `bHasEnergyCrystalActor`）防晚进客机首次见 Actor 误弹幽灵提示，且 `NativeTick` 须缓存组件弱指针（如 `CachedToastDialogue`）消除每帧 `FindComponentByClass`；③ 客机连续发起配方解锁等有回执 RPC 时，待确认队列须用 `TMap<uint32, FName>`（如 `CookingSystem::PendingUnlockRecipes`）而非单序号变量防连点覆写漏弹；④ UI/供料判定（如 `ColdSteelWorkbenchTheme::IsInTownSupply`）严禁无条件读 `GetFirstPlayerController()`，须优先宿主 `GetOwningPlayer()` 或遍历 `IsLocalController()`。
  - **地牢红标事件预锁门闸、无信标多阶段事件共游同步与非契约怪清怪兜底**：① 过渡房红标事件（`IsHighRiskCrimsonEvent() && !IsMimicCaller()`）预锁须仅锁出口 `AMineCavernPortcullisGate`（排除 `IsEntryOnlyGate()` 与跨路门）、`HandleCrimsonEventResolved` 须守卫 `!LockedEncounterRooms.Contains(RoomCode)`、`UnlockRoomAfterEncounter` 须为尚未消耗的可重复红事件（如 `hedgeCursedBridge`）保留出口封门；② 无信标多阶段事件（如 `phantomTeaParty` / `invertedHourglass`）`HasPendingSubStageChoices()` 严禁门控 `!bBeaconSuppressed`，且 `UColdSteelDungeonEventDialogue::NativeTick` 在 `bShowingResult && !SubStageChoices.IsEmpty()` 下须同步响应队友结算/开战/切阶段与死亡自动关窗，`ApplyClientSubStageHint` 须同步驱动阶段视觉；③ 伏击清怪轮询须并用 `UFPSCombatHealthComponent::IsDead()` 覆盖非 `IMonsterAIContract` 怪物（如 `AHandBrainMonster`）防软锁。
   - 详见 [ue5-multiplayer-netcode](../../../ue5-multiplayer-netcode/SKILL.md) 已有 47 条工程铁律。

---

## 3. 性能与渲染合理优化要点
- **小件移动组件渲染隔离**（项目开启 `r.RayTracing=True` 与 `r.GenerateMeshDistanceFields=True`）：
  - 手持武器、头盔、提灯、碎屑/光环 ISM、物理掉落小件是否已设 `SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting = false`、`bReceivesDecals = false` 与合理 `CullDistance`（如 `4500~5000 cm`）？
- **骨骼动画预算**：
  - 普通怪物/NPC 是否启用 `bEnableUpdateRateOptimizations = true` 且非权威端设 `OnlyTickPoseWhenRendered`？（注意：带实时软体挂点如工头 760 cm XPBD 鞭根、1P 玩家本体、特殊精度依赖件可按需保留 `URO=false` 并说明原因。）
- **光源与阴影预算**：
  - 室内移动阴影灯 `≤ 4 盏/房`；非核心辅灯/角色头灯/手提灯禁阴影、禁体积雾散射（`VolumetricScatteringIntensity=0`），并设 `MaxDrawDistance` 与渐隐；多人队友手持灯（如远端手电）不开动态阴影。
- **高频路径与内存/GC 卫生**：
  - 热路径/Tick 中有无每帧 `NewObject`（如音频衰减应复用 `GetCachedSoundAttenuation`）、每帧同步 `LoadObject`、每帧全图 `TActorIterator<APawn>` 或 `FindComponentByClass`？
  - 新增贴图分辨率是否合理（角色/道具默认 1K–2K，不无故上 4K/8K）、`NeverStream=False`、压缩格式（`_BC` `TC_DEFAULT sRGB=True`，`_N` `TC_NORMALMAP sRGB=False`，`_ORM` `TC_MASKS sRGB=False`）是否正确？优先复用已有材质/贴图做到 `+0 MB VRAM`。
  - **高模非 Nanite 模块化武器/后托 1-LOD 陷阱、RefSkeleton 与 MID 脏缓存**：克隆或新建传说枪身外壳与专用后托/旋转子件须用 `-NullRHI` 核验 `num_lods >= 3..4`、冷启重载确认 `lod_screen_sizes` 非全 0 且活体克隆 `RefSkeleton` `bone_diffs == 0`（防 A-Pose 1P 手指拉爆入镜）；动态武器/护盾 MID 每帧标量写入须加脏检查（`>1e-3`）防腰射态 120 Hz 空刷 RenderThread。
  - **UE 5.8 Python 无头改 LOD / 贴图与配件母材质三项高发暗坑**：① `StaticMesh` 无 `auto_compute_lod_screen_size` Python 属性，严禁在 `try/except: pass` 内先写该属性再调 `set_lod_screen_sizes`；在 `-run=pythonscript` 命令列中 `unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)` 可能返回 `None`，需配合 `or unreal.new_object(unreal.StaticMeshEditorSubsystem)` 调用 `set_lods`（`StaticMeshReductionOptions.auto_compute_lod_screen_size=False`）与 `set_lod_screen_sizes`，并在独立新进程冷重载回读确认屏占比非零；② 在 `-ExecutePythonScript` 中若先加载引用某贴图的 `StaticMesh` 再保存该 `Texture2D`，异步贴图编译会占用句柄触发 Win32 `Error Code 32`，必须先 `AssetRegistry.wait_for_completion()` 并**先保存 `Texture2D` 再加载 `StaticMesh`**；贴图迭代重导严禁 `if does_asset_exist(): continue`；③ 新建武器/配件主材质必须显式写入 `used_with_static_lighting=True` 并核查附属高面件（如 228k 侧弹匣）是否补齐 3~4 级 LOD。
  - **Nanite 网格母材质 `used_with_nanite` 门禁**：任何启用了 `nanite=True` 的静态网格，其引用的根材质必须经无头脚本回读确认 `used_with_nanite == True`（用于 HISM 时同时确认 `used_with_instanced_static_meshes == True`），并在导入脚本中显式写入，避免打包或运行时静默退回默认灰材质。
  - **多材质槽 LOD 运行时覆写与重导入脚本一致性**：凡对多 LOD 水体或道具网格做运行时材质/雨天覆写（如 `SM_HM_SpringRill_Water` 调用 `SetMaterial` + `ClearwaterRain::Apply`），必须循环 `0 .. GetNumMaterials() - 1` 覆盖全槽，严禁写死槽 `0` 导致远距切 LOD1/LOD2 跳回静态无雨或默认灰格；收尾阶段若离线补修了 `.uasset` 的 LOD、`TC_EDITOR_ICON` 或 Nanite 标志，必须同步修改对应 `Tools/` 重导入脚本防止后续重导回退。
  - **瞄具/配件重导 1-LOD 退化、禁装退役残件清退与原生 `WeaponWetness` 湿态**：凡批量翻新或重导多宿主静态配件（如 PSO-1 5 枪、热成像禁用手枪后），收尾无头审核须同时核查：① 全部宿主网格冷启回读 `num_lods >= 3..4` 且 `screen_sizes` 非全 0（防重导脚本漏写 `or new_object(StaticMeshEditorSubsystem)` 静默退回 `1 LOD`）；② 禁装手枪或换代 R2 淘汰的无引用 `.uasset` 是否已 SHA-256 备份至 `Y:/备份/` 并移出 `AlwaysCook` 目录；③ 全部新建不透明干材质是否已内置原生 `WeaponWetness` 标量（`default=0.0`，零侵入 `DA_WeaponWetIndex`、`+0 MB VRAM`）以原生响应雨天光泽。
  - **Direct3D 高面摆件 Chaos 碰撞收敛、微细节贴图与天气 MPC 校验**：Colab Direct3D 高模摆件（`30k–90k` tris，静态不透明，启用 Nanite）非可行走主体严禁保留 `CTF_USE_COMPLEX_AS_SIMPLE`（会向 Chaos 注入数十万复杂三角面），须收敛为紧凑简单凸包（如 4-hull）+ `CTF_USE_DEFAULT`，`<5k` tris 微小件维持 Non-Nanite；UE5 Triplanar 微细节层叠加于多材质道具时须采用各向同性颗粒贴图（禁把方向性木纹跨材质投到金属件），母材显式开启 `used_with_static_lighting=True` 并核验天气雨湿指向真实 `/Game/Weather/Materials/MPC_FPS_Weather` 而非退化常量。
  - **原位枪械升级四项高频遗漏（SVD 4K 升级实测）**：① 重导 `SK_*` 骨骼武器时须核查 `lod_settings` 绑定真实路径 `/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD`（非 `/Game/Weapons/DA_FactoryWeapon_LOD`）且 LOD0 `use_high_precision_tangent_basis == True`；② 替换 `Content/ColdSteelData/Icons/<id>.png` 时同步检查并重导同目录 `<id>.uasset`（冷启回读前须先预热纹理防异步返回 `32×32`）；③ 带可隐藏原厂一体镜的枪械（如 SVD PSO-1）须核查 `FPSPlayerBodyEquipment::CaptureWeapon` 覆盖 `Scope` 隐槽（防专服 `-NullRHI` 双镜重影）；④ `WeaponOwnershipPreloadSubsystem` 须补齐专属瞄具桥/扩匣预载并对纯客户端物理落匣 `WeaponMagazineDrop::AppendPreloadPaths` 守卫 `!IsRunningDedicatedServer()`。
  - **UE 5.8 无头 3A 武器 VFX（SM6/HWRT/TSR/Niagara/补光）五项门禁**：① 静态网格武器 VFX 材质严禁在 `MaterialExpressionCustom` 内写 `Texture2DSample()`（防 HWRT ClosestHit 编译失败），须用原生 `TextureSampleParameter2D` 引脚馈入纯 ALU `Custom`；② 含 `TemporalResponsivenessOutput` 材质重建前必须先删依赖并 `delete_asset` 后新建（禁 `delete_all_material_expressions` 遗留重复输出变棋盘格）；③ Niagara CPU VM 无 `smoothstep()` 须用多项式 `smooth()`，多系统删建间穿插 `collect_garbage()` 防 `TNiagaraViewModelManager` 断言，并经 `NiagaraSimCache` 核验粒子上限（`≤120`）；④ 武器冲锋动态补光须遵循 `ELightUnits::Unitless`、`k=7.0`、`R=175–340 cm`、`InvExp=0.72–0.74`、`CastShadows=false`（1P 枪廓灯 `OwnerOnly`）；⑤ 附着武器 VFX 网格须为 Non-Nanite 零碰撞且关 HWRT/MeshDF/Decals。
  - **UE 5.8 骨骼怪 `USkeletalMeshLODSettings` 持久阈值与空 `PhysicsAsset` 实弹穿身门禁**：新导蒙皮骨骼怪（Non-Nanite D 类）仅跑 `regenerate_lod` 而不绑定 `USkeletalMeshLODSettings` 资产（如 `DA_Moth_LOD`）会导致冷重载后 `ScreenSize=0.000` 永远锁死 10 万+ 顶 LOD0，且 C++ 禁调 `PostEditChange()` 覆写 LOD；无头审计在 UE 5.5+ 须以 `GetLODNum()/GetLODInfo(i)/GetLODSettings()` 回读非零阈值，并核查 `UPhysicsAsset` 具备骨骼贴合的 `CTF_UseSimpleAsComplex` 受击体（非空体、薄翼 `≥ 11 cm`），以真实复杂 `ECC_Visibility` 实弹射线断言弱点与肢体命中无穿身；角色 BaseColor 贴图默认压 `MaxTextureSize=2048`（4K 母本留 F 盘），并配齐 `LDMaxDrawDistance` 对齐 `NetCullDistanceSquared`。
  - 详见 [fpsgame-performance-development.md](../../../ue5-performance-packaging/references/fpsgame-performance-development.md)。

---

## 4. 编链、无头验证与交付口径
- **仅编 `FPSGAMEEditor Win64 Development`**，确认 `BUILD_EXIT=0` 且本轮全部改动源码相对 `Binaries/Win64/UnrealEditor-FPSGAME.dll` 的 `STALE=0`（若期间存在并行会话编链冲突，须 touch 本轮新改头文件/源文件并复核无过期 UHT `*.gen.cpp` ABI 残留）。
- 写入 `.uasset` 或编译前先检测 `Get-Process UnrealEditor`，若编辑器打开则不强杀、如实汇报阻塞。
- 更新 `FPSGAME/Docs/Production/README.md` 对应功能条目。
- 交付报告遵循简洁规则，明确区分**静态代码审查 / 编译结果 / 无头资产校验**与**未执行的交互式运行验证（`runtime_tested=false`）**，给出 2~3 条高价值实机自测建议。
