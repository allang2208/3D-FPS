# M4A1 双传说枪身系统、步枪快慢机、全系稳固后握换装与高倍镜稳镜柔化收尾发布（`M4LegendaryScopeGripCloseout20261214`）

本批公开在 `origin/main`（`c7f0b8320`）基础上完成 5 大枪械/配件/光学/表现模块交付、全对话联机/专用服/性能优化 10 项 P0 加固、4 处领域 SKILL 沉淀与 716 份 / 1,534.42 MB（1.50 GB）SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立隔离工作树发布，零夹带并行会话未发布改动）：

1. **M4A1 传说枪身系统「霜穹秘仪」（`M4FrostArcane_20261213`）**
   - 保留原厂 M4A1 骨架与操控接口，完成冰霜奥术 CNC 枪身重构（`SK_M4_FrostArcane_HK416`，4 级 LOD，10 材质槽，13 张流送贴图，Non-Nanite Rule D）与散热孔下沉连片蓝雾寒气（复用枪口烟雾 Niagara 向下飘散避开 ADS 准星视线）。
   - 被动属性：`后坐力-20%`、`物理攻击+5%`（贯通 `FirearmPhysicalAttackMultiplier` 至人物面板与伤害结算）、`物理穿透+15%`；服务端权威 10% 概率发射冰片抛体（`AM4FrostIceShardProjectile`，造成 300% 物理伤害 + 5 层寒冷，附带硬表面/敌方冰晶碎裂特效），并同步更新 M4/AKM 改枪与背包目录图标。
2. **M4A1 传说枪身系统「能量加速系统」（`M4EnergyAccelerator_20261213` V12）**
   - 基于 Meshy 已重拓扑 GLB 零减面原生精修拆分（`SK_M4_EnergyAccelerator_HK416` 4 级 LOD + 独立枪托、聚能弹夹、聚能加长弹夹、专属弧线均衡后握把与 3 款平顶延申片，均 3 级 LOD `[1.0, 0.08, 0.03]`、0 碰撞、Non-Nanite Rule F），并同步下调 M4A1 基础与水平后坐力（`recoil=76`、`horizontal_recoil_mult=0.55`）。
   - V12 平衡定型数值：`物理伤害+10%`、`暴击伤害+20%`、`子弹速度+100%`、`枪械稳定度+15%`、`后坐力-15%`，禁用枪口改造与通用弹夹、解锁专属聚能双弹夹；V 键切换半自动模式长按 1.5s 零瞄漂蓄力齐射（全弹伤害×40%、暴击伤害+50%、上限 80 层「聚能」每层+1.5% 满层+120%、左上角状态栏卡片与 50% 空枪容错单次 `0.45s` Timer）；配 3 段 48kHz 蓄力音效 + 替换开火音效 + 爆发特效 + `0.50s` 重型枪口上跳后自动换弹 + `2.0s` 五层电磁弹道残留。
3. **右下角开火模式徽章常态统一与步枪快慢机拨片动作/音效（`RifleFireSelector_20261214`）**
   - 在 `ColdSteelAmmoReadout.{h,cpp}` 拆出独立常态 `FireModeBadge` / `OffhandFireModeBadge` 与瞬态 `ModeBadge` 解耦，根治 20 Hz 同帧乒乓闪烁并统一 M4/手枪全自动扳机/半自动步枪格式。
   - 新增 `RifleFireSelectorNode.h` 轻量动画节点仅驱动 `thumb_01/02/03_r` 轻幅拨动（0° 扭腕），配合 29 Hz 棘轮微抖动与基于 CC0 1.0 真实 AR-15 棚录母带化的 48kHz 2D/3D 音效（`SW_Rifle_FireSelector_{Auto,Semi}[_3D]`）。
4. **「稳固防滑后握」全系 12 支枪械换装银锋模型与旧件退役（`StableRearGripV2_20261214`）**
   - 以银锋高精战术握把为源（保留 `(J⁻¹)ᵀ` 解析法线、共享 4K PBR `MI_StableRearGrip_PBR` +0 MB 显存 + 独立哑光 `M_StableRearGrip_Hardware`、3 级 LOD `[1.0, 0.08, 0.03]`、0 碰撞、Non-Nanite Rule F）逐枪适配全系 12 支枪械；移除独立「银锋战术握把」改造项与旧稳固模型，在 `UGunsmithSystem::Normalize()` 无损迁移老档并更新 2 份通用图标。
5. **物理双渲染高倍镜方案 A 过阻尼稳镜 + 眼盒光学脉冲 + 3D 镜框 12-Tap 柔化（`ScopeADSPolish_20261214`）**
   - 修复物理 PiP 模式下 `ScopeConvergence` 按 `1/DisplayZoom` 收敛；引入不对称过阻尼 `ScopeSettledAxialCM` + `WPN_root` 76%–90% 轴向反向稳定（连发镜环屏幕尺寸脉动从 `+483.3%` 降至 `+8.4%`）；在 `M_PhysicalScopeLens` 接入眼盒月牙脉冲（中心 `r≤0.69` 全亮），在 `M_ScopePeripheralOptics` 接入真实内镜片孔径投影与 12-Tap 近焦镜环柔化（镜内 `r≤0.965` 零开销直通、零额外 RT、专服 0 开销、实时 CVar `fps.Scope.{RecoilStabilize,EyeboxRecoil,BezelSoftness}`）。
6. **全景收尾 P0 加固、4 处领域 SKILL 沉淀与 SHA-256 退役清理**
   - **10 项联机/专服/性能/资产 P0 修复**：`ColdSteelGenericLaunch.cpp` 先验蓄力再扣令牌与破隐；`M4FrostIceShardProjectile.cpp` 修复最大射程客机预测竞态与晚进幽灵碎裂并补 `CullDistance=5500` 与关体积雾/半透明受光；`M4EnergyAccelerator.cpp` 专服早退后握延申片并改 `NAME_None, RF_Transient` 防 Host 1P/3P 撞名；`M4EnergyAcceleratorComponent`/`M4FrostArcaneComponent`/角色 Tick 消除每帧组件扫描、补远端切枪音效 `bHaveMuzzle` 护栏并关瞬态点光体积雾/GI/反射；`ColdSteelIconResources.cpp` 补齐寒气贴图/Niagara 预载；无头重导 2 份过期 `ext_magazine` `.uasset` 图标。
   - **4 处领域 SKILL 沉淀**：
     - `skills/ue5-weapon-workflow/references/meshy-native-pbr-and-modular-reargrip-fitting.md`
     - `skills/ue5-weapon-workflow/references/scope-ads-recoil-stabilize-and-bezel-softness.md`
     - `skills/ue5-weapon-workflow/references/charge-discharge-and-fire-selector-contracts.md`
     - `skills/ue5-ui-umg-slate/references/hud-invalidation-caching.md`（常态 `FireModeBadge` 与瞬态 `ModeBadge` 解耦防 20 Hz 闪烁与缓存击穿）
   - **退役与临时文件归档**：`cleanup-summary.json` 记录本轮同盘移入 `trash/M4LegendaryScopeGripCloseout20261214/` 共 **716 份 / 1,534.42 MB**（D 盘 93 份 / 17.30 MB，F 盘 623 份 / 1,517.12 MB，`sha256_mismatches=0`，清理 24 个空目录）。

---

## 本机二进制资产、编译校验与恢复边界（不随公开源码推送）

- **正式 UE 5.8 资产（F 盘 `Content`，`DefaultGame.ini` 100% Cook 覆盖，UE 5.8 `-NullRHI` 全量实测 26/26 模型、16/16 流送贴图、12/12 48kHz 音频均合规）**：
  - `/Game/Weapons/M4/FrostArcane_20261213/`（`SK_M4_FrostArcane_HK416` 4 LOD + VFX 3 静态网格 + 寒气 Niagara + 13 贴图）
  - `/Game/Weapons/M4/EnergyAccelerator_20261213/`（`SK_M4_EnergyAccelerator_HK416` 4 LOD + 7 配件 3 LOD + VFX 2 网格 + 8 条 48kHz 音效 + 3 张 4K PBR）
  - `/Game/Weapons/RifleFireSelectorAudio_20261214/`（4 条 48kHz CC0 1.0 AR-15 快慢机音效 + 衰减/并发资产）
  - `/Game/Weapons/StableRearGripV2_20261214/` 及全系其余 9 枪原位替换网格（全 12 枪均 3 LOD `[1.0, 0.08, 0.03]`、0 碰撞、共享 `MI_StableRearGrip_PBR` +0 MB 显存）
  - `/Game/Weapons/SharedPhysicalOptics20261030/{M_PhysicalScopeLens,M_PeakwatchVariableLens}`、`/Game/Weapons/ScopeOptics20260927/M_ScopePeripheralOptics`
  - `/Game/ColdSteelData/AttachmentIcons20260913/{,FramedFirearms/}{reargrip_stable_antislip_reargrip,ue_m4a1_magazine_m4a1_energy_accel_ext_magazine}`
- **保留的可编辑源、回退备份与清单（F/D 盘本机）**：
  - `F:/FPSGAMEData/ArtProduction/{M4FrostArcane_20261213,M4EnergyAccelerator_20261213,RifleFireSelector_20261214,StableRearGripReplace_20261214,ScopeADSPolish_20261214}/`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/{M4FrostArcane_20261213,M4EnergyAccelerator_20261213}/`
  - `F:/FPSGAMEData/ArtProduction/StorageLayout/M4LegendaryScopeGripCloseout20261214/cleanup-manifest.json`
  - `D:/FPS3D/FPSGAME/SourceAssets/RifleFireSelector_20261214/Masters/SW_Rifle_FireSelector_*.wav`（CC0 1.0 音频母带，按 `.gitignore` 不进公开源码库，溯源与许可已随仓提交）
- **编链校验与运行状态**：
  - 基础 5 大交付已写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-14 21:00:52`，`81,219,584 B`）；本轮收尾 10 份 P0 加固 `.cpp` 全部零错编译生成最新 `.obj`（`OUR_OBJ_STALE=0/10`，`21:27–21:34`；最终一步 DLL 链接暂受并行会话 `MonsterPreloadRegistry.cpp(286,411)` 阻塞，未越界改动）。
  - `runtime_tested=false`，未启动交互式 UE/PIE；NAS 版本待纳入备份。

---

## 与 `origin/main`（`c7f0b8320`）并行基座边界说明

为严格保证公开 `origin/main` 零夹带并行会话未发布改动（如 `FPSGAMECharacter` 多文件拆分、`ArtisanRefit` 改枪重构、`HK416SilentHunter`、`LanternHusk`、`HedgeMaze` 等），本提交在独立隔离工作树中仅提交 100% 纯属本阶段的新建文件、纯本轮修改文件及精确手术合入的共享文件片段；下列依赖本机未发布并行宿主结构的壳体挂点已登记精确 SHA-256 于 `Integration/host-integration-manifest.json`，待对应并行基座合入 `origin/main` 后零冲突合流：
- `FPSGAMECharacter.cpp`、`FPSGAMECharacter{ActionPose,Camera,Firing,Input,Profile,ReloadInput,Viewmodel}.cpp`
- `ColdSteelPlayerHitSettlement.cpp`、`FPSCombatHealthComponent.cpp`、`FPSPlayerBodyEquipment.cpp`
- `GunsmithSystem.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`
- `M4GunsmithLayout.cpp`、`M4GunsmithSelectedDetails.cpp`、`M4GunsmithArtisanUI.cpp`、`ArtisanRefitBench.cpp`、`ModificationPlans.cpp`
