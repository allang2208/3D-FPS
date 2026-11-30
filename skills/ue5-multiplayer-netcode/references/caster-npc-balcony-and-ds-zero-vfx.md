# 施法防御 NPC、投射物平滑与专用服零视觉预载规范

本参考沉淀自 `MagicShopWitchHutPlanA_20261130`（精灵大法师 2F 阳台防卫、学徒/法师营救与女巫小屋研究员联机加固），适用于所有具备远程法术、双态切换（俘虏/驻守）或独立投射物的联机 NPC。

## 1. 专用服（DS）纯玩法零视觉预载 + 双重 DS 判定

- **零视觉/音频资产预载**：施法防御 NPC（如 `AVillageElfMage::RequestDefenseAssets`）在 `GetNetMode() == NM_DedicatedServer` 时直接置 `bDefenseAssetsReady = true; return;`，禁止在专用服加载 Niagara、StaticMesh、法杖挂件、动画剪辑与音效。
- **独立 DS 与 PIE DS 双重兼容**：权威法术实体（如 `AFPSFireTornado`）判定跳过视觉资产检查时，**不能只调 `IsRunningDedicatedServer()`**（在编辑器多开 PIE Dedicated Server 下该函数为 `false`）；必须同时检查 `GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || GI->IsDedicatedServerInstance()`（见 `AFPSFireTornado::IsDedicatedServerHost()`）。
- **投射物 DS 守卫**：投射物 `PrepareAutonomous`、`LaunchFromHover`、`UpdateFlightFX`、`UpdateOrbVisuals` 必须加 `GetNetMode() != NM_DedicatedServer`，跳过 `UThermalTargetSubsystem::RegisterFire`、Niagara 激活与点光更新。
- **DS 首帧防重入**：外观加载函数（如 `AWitchHutResearcher::ApplyAppearanceAndAnims`）在 `NM_DedicatedServer` 返回前须将 `bAppearanceApplied = true`，防止 `Tick()` 每帧重复进入。

## 2. 远端客机投射物平滑与即时状态刷包

- **网络包间隔帧防归零抖动**：由 `ReplicateMovement` 驱动的客机投射物（如 `AFPSFireballProjectile`）在两次网络快照之间的渲染帧 `CurPos == ClientPrevPos`。严禁无条件执行 `Velocity = (CurPos - PrevPos) / Delta` 与 `SetActorRotation(Velocity.Rotation())`（否则 2/3 帧旋转归零、尾焰速度断崖）。正确做法：仅当 `StepDelta.SizeSquared() > 1e-4f` 时刷新 `Velocity`、`UpdateFlightFX(ClientPrevPos)` 与 `ClientPrevPos`，间隔帧仍平滑累加 `User.FlightAge`。
- **关键状态跃迁立即刷包**：权威端修改发射/引爆/模式字段（`LaunchFromHover`、`Explode`、`SetCaptiveMode`）后立即调用 `if (HasAuthority()) ForceNetUpdate();`，消除低频网络更新带来的 0.1–0.5 s 同步滞后。

## 3. 视野剔除半径、模式 `OnRep` 与 JIP 兜底

- **网络剔除半径大于警戒扫描半径**：远程防卫 NPC 的 `SetNetCullDistanceSquared` 须显著大于其告警/索敌半径（例：`AVillageElfMage` 设 `240 m` 覆盖 `160 m` 破城扫描），避免远端客机收不到施法与移动状态。
- **双态标志必带 `OnRep`**：凡涉及标签、免伤、组件碰撞或视觉显隐的模式布尔（如 `bCaptive`），须使用 `UPROPERTY(ReplicatedUsing=OnRep_Captive)` 而非裸 `Replicated`，以兜底生成后调用 `SetCaptiveMode` 或乱序到达场景。
- **JIP 客机多播 RPC 资产兜底**：`NetMulticast` 音效/粒子 RPC（如 `MulticastPlaySpellCastSfx`、`MulticastSpawnArmorSpark`）在 `ResolveObject()` 返回空时须触发 `RequestDefenseAssets()` 并以单资产 `LoadObject` 兜底，防止晚加入客机首发射静音/漏火花。
- **居民细节防卫保态与远端预热**：`UVillageResidentDetail` 在魔法师阳台防卫期间保持外观不卸载，并在 ListenServer 对 36 m 内远端玩家触发细节预热；外观卸载回调须同步重置缓存 MID（`RescueFade.ResetMIDs()`）。
