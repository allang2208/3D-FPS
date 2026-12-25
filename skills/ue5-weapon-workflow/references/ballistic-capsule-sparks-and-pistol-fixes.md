# 发光短胶囊弹道 V15.6、保色相 4 阶火花、手枪双持战术挂件与 Buff/快装联机契约

> 适用范围：枪械曳光弹道、硬表面撞击火花、双持左手手枪战术挂件、装备槽持久 Buff（切枪保留/卸下清零）以及不改原动画资产的非线性快装器时钟。

## 1. 发光短胶囊弹道 V15.6（无轨迹线条、ACES 方向黑体与零贴纸感收尾）
- **解析端帽拉伸网格（Non-Nanite 1 LOD）**：`SM_BallisticTracerCapsule`（`1,176` 面、`678` 顶、`0` 碰撞）通过 `TracerCapsuleWPO_V15.hlsl` 按 `UV.y = 0.5` 分界在 GPU 顶点阶段精准保持两端半球曲率（`CapStretch=1.12`），绝不自动减面破坏 `UV.y` 接缝；因使用 `BLEND_TRANSLUCENT`/`BLEND_ADDITIVE` + 自定义 WPO 严禁启用 Nanite，组件侧必须关闭阴影、HWRT、MeshDF、Decal 与导航。
- **比例与防拖线**：短胶囊长度由直径与纵横比驱动（步枪 `3.6:1`、手枪 `3.0:1`，正面轴向仅轻提 `1.45×`），不再用长圆柱轨迹线；命中后在 `0.045 s` 滞留期内执行前向缩尾（`LingerContract: 1.0 → 0.35`）使弹体吸收进受击面，根除静止悬浮贴纸感。
- **外层纯指数辉光与随弹点光**：`M_BallisticTracerCapsuleHaloV15` 长度须取等距偏置包壳 `HaloLength = VisibleLength + Diameter * (HaloScale - 1)` 防止纵轴拉长露边；随弹点光固定 2 槽、禁阴影、禁体积散射，位置锚定在 `LastVisibleLength * 0.48`（而非旧长线的 `0.35`）。
- **核心与光晕均启用 TSR 零残影**：`enable_responsive_aa=True` + `MaterialExpressionTemporalResponsivenessOutput(1.0)`。

## 2. 保色相 `M_ImpactSparkV2` 与硬表面 4 阶火花
- **共池保色相红线**：`M_ImpactSparkV2`（`BLEND_ADDITIVE / ISM / SM6`、`used_with_instanced_static_meshes=True`）由硬表面火花、A762 紫水晶结晶火花与格挡/冷钢火花共用，**严禁在外鞘对蓝/绿通道做乘法衰减**（否则紫色与冷蓝火花发橘偏色）；改用白热芯向 `ParticleColor` 纯色相过渡 + ACES 亮度外晕。
- **4 阶速度层次与防池饥饿**：不改动既有的 10 组 ISM 槽位起始偏移（仅扩容总粒子上限），Metal 拆分核心闪光 / `540–840 cm/s` 长跳弹条纹 / 反射喷射 / 下坠余烬 4 阶，Stone 使用饱和炽橙燧石；霰弹同帧多命中或高占用时自动节流；`ResolveSurface` 对通用 `StaticMeshComponent0` 追加 `UStaticMesh` 资产名 O(1) 缓存解析。
- **3P 与炮台本地相机遍历**：`bWorldGun`（3P 队友与智能炮台）在 `OnImpact` / `ApplyTracerTransform` 中通过 `GetPlayerControllerIterator()` 查找 `PC->IsLocalController()`，严禁写死 `GetPlayerController(World, 0)`；专服按 `NM_DedicatedServer || IsRunningDedicatedServer()` 双重早退。

## 3. 双持左手手枪战术挂件方向错转根治
- **根因**：`RedLaserSeats.inl` 仅收录 5 把手枪单持网格；左手双持/混持网格（`SK_Dual_*_l`、`Left/SK_*_Manny`、`Mixed20261218/SK_Dual_PitViper2011_l`）未命中时，旧版 `UTacticalDeviceComponent::Configure` 误回退到主手 `ActiveInventoryWeaponDefinition`，导致混持或主手持法杖/近战/沙鹰时左手挂件 **90° 错转 + 12–15 cm 脱轨**。
- **规范**：新增纯确定性 `DefinitionForTacticalFamily(Family, Player)`，对 5 款手枪族始终按自身 `Family` 解析回退定义（专服 `-NullRHI` 同结果）；`CopyLeftAttachments()` 配置完左手战术挂件后在 `HasActorBegunPlay()` 时调 `UFPSPlayerBodyComponent::RefreshEquipment()` 同步 3P 清单。

## 4. 装备槽持久 Buff「切枪保留 / 卸下即清」联机闭环
- **判定口径**：切到其他武器/工具时，只要目标武器实例仍在装备槽（`Owned->Place == 1`）且改造件仍在位，保留剩余时间与层数；一旦移出装备槽（背包/仓库/丢弃）或拆改部件，立即清零。
- **关闭客机 2 秒 `TickUpload` 竞态**：仅靠服务端 `Configure(ShadowModel)` 校验会在客机侧存在最长 2s 的上传延迟（客机卸下后 2s 内重新装回将白嫖保留层数）。客机本地 `Configure()` 检测到 `State.Stacks > 0 && !HasEquippedTrackedWeapon()` 时，必须立即发一条可靠 RPC（如 `ServerClearStacksOnUnequip(State.Instance)`，带 `Instance/Revision` 去重）由权威服务端即刻清零并 `ForceNetUpdate()`。

## 5. 不改原动画资产的非线性快装器节奏重定时（`Super90LoaderPushTiming.h`）
- 需要将快装器前半段对准弹仓口放慢、后半段推弹爆发加速，同时保持原 60 Hz 资产与总时长 100% 不变时，使用单调分段三次 Hermite 曲线 `PaceToSourceTime(PaceTime)`（在 `WarpEndFrame` 之后恒等 `1.00×`）及二分反函数 `SourceToPaceTime(SourceTime)`。
- **四端单时钟契约**：1P 动作采样、快装管子件、1P/3P 机械音效（`SourceToPaceTime`）与专服权威弹药提交（`ColdSteelSuper90Authority.cpp` 调 `PaceToSourceTime`）必须共用同一头文件函数，彻底消除联机客户端表现与服务端提交时点漂移。
- 背包图标若出现散弹/备匣穿帮，在 `ColdSteelWeaponIcons.cpp` 隐藏区段与 `Bounds` 顶点扫描两处同步过滤 `IsLooseShellMaterial`，防止隐藏后仍把透明散弹计入构图包围盒。
