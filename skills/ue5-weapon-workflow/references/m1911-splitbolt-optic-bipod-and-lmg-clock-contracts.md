# M1911「智能子弹追踪系统」、无框微反抗拖影、6 枪统一脚架与机枪箱弹 C1 换弹时钟工程契约

> 沉淀自 `M1911SplitBoltAndWeaponsCloseout_20261228`（M1911 裂栓协议 SB2、SB2 无框蓝宝石微反、硬化锻碳防滑纹、垂直握把 90° `.45 ACP` 透弹、6 枪统一 QJB-201 展开脚架与 240 Hz 物理阻尼、三款机枪弹药箱 C1 换弹时钟及沙鹰金弹远端异步预热）。

---

## 1. 无框微型反射镜 V3 零拖影与准星尖端弹道归零

适用于 UE 5.8 TSR 管线下的自发光无框透明反射镜（如 `SM_SB2_MicroReflex_M1911` + `M_SB2_OpticReticle`）：

1. **彻底消除高速甩枪拖影与“低帧感”**：
   - 默认 `BLEND_Additive` + `MSM_Unlit` 透明准星落在 `BL_BeforeTranslucency` 时会被 TSR 历史帧混合拉出严重残影；必须在 `UMaterial` 中显式设置 **`translucency_pass = MTP_AFTER_MOTION_BLUR`**，跳过运动模糊与 TSR 历史混合。
   - 细准星线宽收窄后易出现亚像素闪烁，须在材质内结合 `ddx/ddy` 计算屏幕空间解析抗锯齿（`fwidth` 软边），而非依赖粗线或模糊贴图。
2. **箭头尖端弹道归零（单持 & 双持一致）**：
   - 对倒 V / 箭头形准星，弹道瞄准点必须严格对齐**箭头尖端**而非几何外接框中心；在 `PistolDualWieldAim.cpp` 与单持 ADS 求解中，识别专属微反网格并直接采用 `OpticSM->GetComponentTransform().TransformVectorNoScale(FVector::ForwardVector)` 驱动弹道方向，保证红点/箭头尖端即着弹点。

---

## 2. 命中触发式弧线追踪弹、专服弱点守卫与 Option-B 无枪口偏移

适用于「命中目标后按概率发射继承全套射击效果的弧线弱点追踪弹 + 前罩扩展允许续挂通用枪口」的传说枪身（参考 `M1911SplitBolt.cpp` / `FPSSplitBoltTrailSubsystem.cpp`）：

1. **权威命中后触发 + 防递归 + 真实障碍阻挡**：
   - 追踪弹必须在服务端命中结算（`ColdSteelPlayerHitSettlement`）验证有效命中后再掷骰触发（严禁开火瞬间或客机本地判定），新发追踪弹继承当前武器全量词缀/暴击/穿透并标记 `SplitBoltHoming.bEnabled = true` 禁止二次递归触发；弹道每帧按弧线向目标弱点纠偏，同时全程走标准阻挡射线检测，遇墙体/掩体正常被挡。
2. **专用服/离屏空骨缓存弱点防退化**：
   - `ResolveWeakpointWorldLocation()` 查询目标骨骼弱点前必须守卫 **`Mesh->GetNumComponentSpaceTransforms() > 0`**；专用服 `-NullRHI` 或未渲染帧骨骼变换为空时，改用胶囊体上半身解析高度兜底，严禁落回原点导致追踪弹集体扎向怪物脚底。
3. **Option-B 延长前罩原厂态 `+Offset` 同步三端**：
   - 传说枪身前罩拉长但支持外挂通用枪口件时（如 `OptionBMuzzleOffsetCM = +2.95 cm`），**未装任何枪口改造件（原厂态）**必须在 `M4MuzzleVisual.cpp`（1P 枪口）、`FPSWeaponFXComponent.cpp`（火光/烟雾/追踪起点）与 `FPSPlayerBodyGunEffects.cpp`（3P 联机火光）三处同步加偏移，避免火光与弹道起点缩入前罩内部。
4. **池化弧线蓝轨 ISM 性能收口**：
   - 追踪弹蓝轨 ISM 统一关闭 `bAffectDynamicIndirectLighting` / HWRT / MeshDF、设 `CullDistance = 9000 cm`，且 `Tick()` 中对 `Emission` 标量加脏检跳过重复写入。

---

## 3. 纯四边形对称环减面与透明弹匣垂直握把 90.0° 实弹堆叠

1. **零重烘 4K 贴图的高保真结构件减面**：
   - 对液压阻尼筒、枪管凹槽、六瓣梅花螺钉与多段倒角等规整 CNC 结构，优先在三角化前做**纯四边形隔环对称消融**（严格锁定 UV0/UV1 接缝、锐边折痕与 4-价流形，如 64 段→32/24 段、4 环倒角→2 环），再配法线界定小幅 QEM 与 `WeightedNormal`（`keep_sharp=True`），可在零重烘贴图前提下实现 `35%–82%` 减面（如 SB2 枪身 `80,073 → 51,628` `-35.5%`、硬化锻碳防滑纹 `-82.2%` 至 `3,058` tris），并强制断言 `UVMap_Counter` 7 段掩码完整。
2. **透明弹匣实弹 90.0° 垂直握把零缝排布**：
   - 透明聚合物弹匣及裂栓侧窗内的 `.45 ACP` 实弹严禁沿世界水平轴摆放（与 `19.20°` 握把轴会产生明显斜错与缝隙）；必须令每发弹体轴线严格**垂直于握把/弹匣井轴线（`90.0°` 正交）**并按真实弹径零间隙堆叠，匹配 2K PBR 与 `CustomPrimitiveData[15]` 实时余弹隐显。

---

## 4. 跨 6 枪统一脚架、240 Hz 双自由度物理阻尼与专服 Cook 契约

适用于全机枪/狙击枪（QJB-201 / PKM / M249 / M24 / SVD / SVCh）统一脚架改造（参考 `UnifiedBipod201Assets.h` / `PKMBipodComponent.cpp` / `WeaponBipodDeploymentComponent.cpp`）：

1. **默认无脚架 + 统一展开态 + 240 Hz 过阻尼微颤**：
   - 全 6 枪出厂默认不带脚架，装备改造件后统一使用 `SM_LMG201_Bipod{Base,LegA,LegB}` 展开下垂姿态、统一 `+10% ADS` 被动与一致架枪收益，并按各枪骨骼坐标系推广 QJB-201 标准 `bipod_in`/`bipod_out` 60 Hz 动画与 240 Hz 固定子步双自由度弹簧阻尼（响应开火脉冲、落位回弹与移动微颤）。
2. **渲染隔离、三重专服守卫与 AlwaysCook 必检**：
   - 底座与双腿创建即设 `NoCollision`、`SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting=false`、`SetAffectDynamicIndirectLighting(false)`、`CullDistance=4500 cm`；
   - `TickComponent`/`AddShotImpulse`/`AddImpactImpulse`/`FireDeployCue` 全入口守卫三重专服判断（`NM_DedicatedServer || IsRunningDedicatedServer() || GI->IsDedicatedServerInstance()`），同时**在专服保留静态网格装配**确保 3P `CaptureWeapon` 仍将脚架同步给远端客机；
   - 通过 C++ 字符串动态引用的公共脚架目录（如 `/Game/Weapons/LMG201/Production20260927`）必须显式加入 `Config/DefaultGame.ini` `+DirectoriesToAlwaysCook`，防打包丢失。

---

## 5. 机枪弹药箱 C1 连续非线性换弹时钟与远端队友异步预热

1. **不改源动画的弹药箱换弹空档延展（`LMGBoxReloadTiming.h`）**：
   - 需要仅对重型弹药箱（布弹箱/钢箱/弹链箱）拉长「旧箱脱手→新箱提起」空档与换弹耗时惩罚而不影响同枪弹匣/弹鼓时，用 C1 连续单调分段时钟在 1P 动画、3P 动作、炮台音频与服务端 `ColdSteelMagazineAuthority.cpp` 四端同源驱动；专用服无 1P 剪辑时通过 `LMGBoxReloadTiming::SourceLength()` 回退真实源域秒数，确保客机与专服弹匣就绪帧零漂移。
2. **远端队友观战重特效/重音效传说枪异步预热**：
   - 具备多段引爆特效与 48 kHz/24-bit 史诗音效的传说武器（如沙鹰「金色子弹」），除持有者本地预载外，必须在远端复制回调（`OnRep_Mark` / `OnRep_HudState`）对非专服客户端触发 `UAssetManager::GetStreamableManager().RequestAsyncLoad()` 异步预热，彻底消除未持有该枪的队友首次观战引爆时的同步加载卡顿；同时在 `WeaponOwnershipPreloadSubsystem` / `WeaponSwitchStreaming` 对纯 VFX/音频预载路径守卫 `!IsRunningDedicatedServer()`。
