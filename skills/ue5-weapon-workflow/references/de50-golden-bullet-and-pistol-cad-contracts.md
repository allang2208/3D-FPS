# 沙漠之鹰「金色子弹 Golden bullet」、手枪专属枪口/客制化防滑纹、全枪雨湿与直插弹鼓工程契约

> 沉淀自 `2026-12-26 ~ 2026-12-28` 七项专项交付与收尾全景审计（`M4A1DrumAndBoltSlapFix` / `PistolExclusiveMuzzles` / `PistolGripSurfaces` / `DesertEagleGunsmith` / `WeaponWetnessCoverage` / `DesertEagleSovereignPyre` V3-Pro R9）。

---

## 1. 曲面向壁 `BVHTree` 嵌金倒角、同轴钟表紧固件与零失真程序化 CAD 减面

1. **严禁用手工直线圆管近似弯曲机匣镶边**：海狸尾、扳机护圈、防尘盖与弹匣井口等弯曲边界禁止用 `add_tube_along_polyline` 悬空圆管模拟（极易出现浮空缝、错位针尖与廉价感）。必须对实机基础下机匣网格构建 `BVHTree`，逐点射线采样真实壁面与法线，扫描 **实心埋入式 `45°` CNC 嵌金倒角条**（向基体钢壁内嵌 `≥ 1.8 mm`、外露高出 `+0.26~0.30 mm`、两端斜向收埋入壁），导出前以 `max_float_gap_mm == 0.0` 自动断言零浮空。
2. **机匣紧固件与贴槽控件零偏同轴**：全套分解销、扳机/挂机共轴销、后阻铁/击锤销与弹匣释键必须以原厂及同平台传说枪身实测凸台坐标为 `0.00 mm` 同轴锚点，并按左右双侧 `BVHTree` 实测壁厚齐平落位三阶 CNC 沉孔（倒角金圈 + 暗影沉槽 + 梅花/一字槽），防止跨枪对比出现重影或单侧浮钉。
3. **高密 CAD 零失真程序化减面范式（实测 `221,490 → 84,480` tris，`-61.9%`）**：
   - 先剔除严格埋入基体内部不可见的背面与内壁，再对大面积弧面机匣执行 `dissolve_limit(1.2°) + DECIMATE(0.58) + WeightedNormal`（避免纯 `Decimate` 在光滑曲面上切出三角硬折面）；
   - 预倒角车削件（螺钉/轴销/齿轮）严禁叠加全局二次 `BEVEL` 造成微狭条面数爆炸，按件径自适应设置圆周段数；
   - 立体巴黎钉纹（如双侧 `780` 颗真 3D 棱锥）下方改用低密解析弧面底座承载，保住 100% 3D 侧光轮廓同时减半多边形。

---

## 2. 手枪专属枪口、握把走向平行防滑纹与通用改枪系统接入

1. **宿主真值坐标实测优先**：制作任何手枪枪口或握把防滑纹前，先从现役 UE 5.8 骨架网格导出 `RefTruth/host_*.bin` 量测枪口端面、握把真实斜率（`rake angle`，如 DE50 为 `17.5°`）与螺钉凸台坐标。防滑纹外框严格锁定：**上下两边缘水平 `0.000°` 平行于枪管与弹匣底座，左右两边缘严格平行于握把真实走向**，UV0 随握把斜率等比展开避免斜纹锯齿。
2. **贴图落盘与湿态/渲染门禁**：UE 5.8 仅导入最终 3 张 4K 流式贴图（`BaseColor` `TC_DEFAULT sRGB=True`、`NormalDX` `TC_NORMALMAP sRGB=False`、`ORM` `TC_MASKS sRGB=False`），烘焙中间通道（`AO/Curvature/Height16/MaterialID/Metallic/NormalGL/Roughness`）收尾即归档 `trash/`；母材质内置原生 `WeaponWetness` 标量并注册 `WeaponSurfaceStandard.h` `SelfWetSource()`（`+0` 贴图采样器、保留传说动态 MID）；静态网格维持 Non-Nanite 4-LOD 与 `0` 碰撞，复用子件幂等锁死 `RT=false / DF=false / GI=false / Decals=false / CullDistance=4500 cm`。
3. **离线背包图标复用 Rig 零残留清理**：`UColdSteelWeaponIcons` 复用同一 `AFPSGAMECharacter* Rig` 批量出图时，切枪必须主动清理/卸载前一武器留下的专属导轨与动态组件（如 `ASH12Eclipse` 导轨、`M4EnergyAccelerator` / `X13Reserve` 残件），杜绝无关武器图标中漏出悬空异物（如 G18 + VEX-30M）。

---

## 3. 步枪直插大弹鼓零穿模与交接帧零差校准

- 直插式步枪弹匣井（M4A1 / HK416 / M16A2 / QBZ-191 等）重定向大弹鼓换弹动作时，严禁沿用 MW19 AK-47 前倾挂钩式 `rock-and-lock` 轨迹（`+4.73 cm` 前移 / `+29.09°` 俯仰）；须沿真实弹井轴线直拔直插，并将 `M4A1MW19Assets.h` / `AKMMW19Assets.h` 中的 `KnockoutDrumRelativeTransform` 在交接帧（`f45`）精确对齐至 `0.0000 mm`，同时检查 `M16A2/M4/HK416` 全部传说枪身外壳无穿模。

---

## 4. 目标侧联机印记组件、切枪连招延迟自动换弹与后台补满闭环

适用于「末发上印记 → 切副/主武器叠倍率 → 延时/结算引爆 → 后台自动补满且跳过换弹」类双持/单持传说机制（以 `UDesertEagleSovereignPyreComponent` 为参考）：

1. **清空 `ServerMarks` 前必须先快照受影响射手**：凡目标侧持有的 `ServerMarks` 在到期、目标死亡、手动换弹结算或 `EndPlay` 被清空前，必须先收集所有受影响射手指针再清空数组并调用 `NotifyAllShootersSummary(...)`；否则射手侧 `HudState`、枪身自发光与 `120 Hz` 活跃 Tick 将永久卡死泄漏。
2. **单持与双持同步门控空弹自动换弹**：存在末发连招窗口的武器，必须在单持（`FPSGAMECharacter`）与双持（`PistolDualWieldComponent`）**两处**同时对空弹自动换弹加「弹道飞行宽限 + 存在已嵌入活性印记」延迟守卫（保留玩家手动按 `R` 随时主动引爆并换弹），避免打出末发瞬间被系统强拉换弹打断切枪连招；结算后按当前有效最大弹容直接补满该武器实例（含切枪收起状态）。
3. **瞬态特效、音频与核心 MID 性能护栏**：
   - 生成的标记准星/粒子/光柱/冲击环 `StaticMeshComponent` / `InstancedStaticMeshComponent` / `PointLightComponent` 必须打 `WeaponTransientFX` 标签、`bUseAttachParentBound=false`、关闭 `HWRT/MeshDF/GI/Decals`、`CullDistance=4500 cm` 与三重专服静默（`NM_DedicatedServer || IsRunningDedicatedServer() || GI->IsDedicatedServerInstance()`）；
   - 远端 3D 复用 2D `SoundWave` 必传 GC 持有 `USoundAttenuation`，多玩家本地相机视角严禁写死 `GetPlayerCameraManager(0)`（须按本地 `IsLocalController()` 解析）；
   - 枪身发光核心 MID 须使用缓存弱指针 + `1e-3` 脏检 + `SetAimingState` 事件驱动 `AdsDim`（空闲态 `0 ms` Tick），远端代理 `OnRep_HudState` 同步广播 `OnChanged` 以刷新队友/观察视角外观。
