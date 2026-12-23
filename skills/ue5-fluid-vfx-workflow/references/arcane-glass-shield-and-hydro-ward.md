# 液态玻璃×水下焦散×流幕护盾与清泉水盾（ArcaneGlassShield V3 / M_DN_Ward）

适用于 Boss/精英被动魔晶护盾（侵蚀骑士·Анна、侵蚀魔法师·Павел）与可移动攻击的水体护盾（溺亡修女·`ADrownedNunLord`）。依据 2026-12-23 `ArcaneGlassShield` V3 与清泉水盾实装及 D3D12 离屏实拍经验整理。

## 1. 零贴图三维无缝护盾着色器（`+0 MB VRAM`）

- **球面无缝与抗转向拖拽**：母材 `/Game/Monsters/MineZombies/SharedVFX/M_ArcaneGlassShield`（源码 `Tools/VFX/ArcaneGlassShield/arcane_glass_shield.ush`）与水盾母材 `/Game/Monsters/DrownedNun/Materials/M_DN_Ward`（源码 `Tools/VFX/ArcaneGlassShield/drowned_nun_ward_v2.ush`）以归一化局部三维方向 `LocalPoint = normalize(WorldPos - ObjectWorldPos)` 采样 Voronoi / 焦散 / 裂纹，并在组件上对护盾网格设置 `SetAbsolute(false, true, true)` 锁定世界朝向，避免 UV 接缝及怪物转向时把受击波纹与裂纹拖花。
- **V3 中心视野可读性保护窗（核心审片红线）**：护盾正对相机中心区域必须压低透明度（约 `0.32–0.44×` 基线、总透明度封顶 `0.56`），受击直棱晶折面与裂纹仅沿受击点局部与掠射 Fresnel 边缘高亮，保证玩家任何时候都能看清 Boss 起手轮廓与武器方向，绝不糊成发光实球。
- **落地融合与夜间曝光防护**：底部强制带 `DepthFade`（`18–20 cm`）消除贴地硬切线；自发光结合 `EyeAdaptationInverse` 钳位在 `[0.45, 1.75]`，防止地牢暗场/夜间自动曝光把透明膜拉成刺眼纯白。

## 2. 通用运行时组件（`UArcaneGlassShieldComponent`）与性能预算

- **1 Draw Call 椭球 + 40 槽池化 ISM 碎晶**：复用于侵蚀骑士（`108×108×134 cm`）与帕维尔（`98×98×128 cm`），零每帧 Spawn/Destroy；碎晶/水滴 ISM 母材（如 `M_BlueCrystalKnight_Crystal`、`M_DN_WardDroplet`）**必须显式开启 `used_with_instanced_static_meshes = True`**，网格（`SM_IceShard`、`BasicShapes/Sphere`）保持 Non-Nanite 并对所有视觉组件关闭 `bVisibleInRayTracing`、`bAffectDistanceFieldLighting`、`bReceivesDecals`，设剔除距 `4600–5600 cm`。
- **高频路径脏检与休眠**：`SetRelativeScale3D` 与所有非时间 MID 标量（`ShieldRatio` / `DamageRatio` / `BreakFlash` / `PhaseBoost` / `FadeAlpha`）必须缓存上次值并做 `>1e-3` 脏检查，避免 120 Hz 空刷 RenderThread；护盾失效、Boss 死亡或投降进入静止态时自动 `SetComponentTickEnabled(false)` 休眠。
- **专用服严格零开销**：`GatherAssetPaths`、`BeginPlay`、异步加载回调与全部多播 VFX/SFX 须同时守卫 `GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer()`；非敌对形态（如投降、溶解、协战友军）在溶解收集材质时需通过 `OwnsMeshComponent(Part)` 排除护盾网格，并在退场时调用 `ClearImmediately()`。

## 3. 联机定向破盾、受击合包与音频衰减

- **霰弹/连发受击合包**：服务端 `MulticastShieldHitFX`（Unreliable）按 `≥ 0.045 s` 节流合包（临破盾一击必发），并在客户端回调同步更新 `LastShieldHitLocalDir`。
- **破盾 Reliable 必带方向向量**：`MulticastShieldBreakFX(Origin, FVector_NetQuantizeNormal BreakDir)`（以及溺亡修女复制结构体 `FDNWardBurst::BreakDir`）**必须显式携带 `BreakDir`**；切忌只读未复制的 `LastShieldHitLocalDir`，否则丢包或晚到时远端客户端碎晶朝向退回默认 `(1,0,0)`。
- **复用音频 3D 衰减门禁**：复用的破盾/冰裂音（如 `S_CrystalResearcher_ResonancePulse`、`S_IceImpact`）经无头实测本身 `AttenuationSettings == null`，调用 `PlaySoundAtLocation` 必须显式传入 GC 持有的 `USoundAttenuation`（如 `GetSwordAttenuation()`），严禁裸播致联机全图 2D 爆音。

## 4. 水盾期攻移交互与放大扩散波边界（溺亡修女案例）

- **盾期保持移动与攻击**：开盾瞬间解除既有轻受击/推退僵直；盾期内通过 `IsWardActive()` 吸收非枪械伤害（复用 `MulticastWardContact` 传 `Absorbed=0` 驱动水纹与飞沫而不与 `TakeDamage` 调用方重复飘字），拦截轻受击与击退打断，仅保留硬眩晕/冰冻/石化控制。
- **翻倍水环联动同步**：将 `DNBalance::BurstRange` 由 `550 cm` 扩至 `1100 cm` 时，必须同步拉长 `BurstTravel` / `BurstFade`、加宽 11 m 半径地形探测、同步扩大 `UDNWaterSurface::CalcBounds`（`±(BurstRange + 35) cm`）与 `BurstWater->SetCullDistance(5600.f)`，并对程序化网格 `FDNKnot` 的 `int16` 坐标（`X*20`）做 `[-32760, 32760]` 钳位防止大半径溢出折返。
