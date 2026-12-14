# 物理双渲染（PiP）高倍镜连发稳镜、眼盒光学脉冲与 3D 镜框近焦柔化规范

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，脚本从工程根或已配置的制作源根解析相对路径。

沉淀自 `ScopeADSPolish_20261214`（方案 A + 边缘柔化）。适用于 FPSGAME 全部物理双渲染（PiP）高倍光学瞄具（如 4× PSO-1、1–6× LPVO、6×/8× 狙击镜及热成像物理镜框）的连发 ADS 表现调校与材质维护。

---

## 1. 方案 A：过阻尼抵肩稳镜与 `ScopeConvergence` 修复
- **PiP 模式下禁用主相机 FOV 推算收敛**：物理双渲染高倍镜保持主相机 FOV 为 `1:1`，`EffectiveADSVerticalFOV()` 恒不缩小，若直接用其算 `ScopeConvergence` 会导致高倍镜横向/旋转收敛完全失效。必须改按实时显示倍率 `1 / DisplayZoom` 收敛至 `0.22–1.0`（见 `FPSGAMECharacterViewmodel.cpp`）。
- **过阻尼轴向抵肩替掉高频弹簧抽搐**：高倍镜 `7.0 cm` 极近出瞳距离对轴向位移呈非线性放大（前后抽动 5–6 cm 会使 3D 镜环屏幕直径跳变 `+480%`）。在开镜且装有物理高倍镜时：
  - 将轴向后坐替换为按倍率缩放的不对称过阻尼 `ScopeSettledAxialCM`（`1×: 9.5 mm → 6×–8×: 3.5 mm`，压入 `18/s`、回弹 `6.2/s`）；
  - 对 `AimFireAnimation` / `FireAnimation` 的 `WPN_root` 轴向动画冲量做 `76%–90%` 实时反向稳定；
  - **严格白名单排除**：跳过 M24 拉栓、全部换弹动画、腰射及铁瞄/红点/弓镜，零改动武器弹道与真实散布。
  - 实测基线：M4A1 `800 RPM · 6× LPVO` 轴向峰值 `5.98 → 0.54 cm`（`-91%`）、镜环屏幕直径脉动 `+483.3% → +8.4%`；AKM/A762 `600 RPM · 4× PSO-1` 峰峰值 `2.79 → 0.02 cm`（`-99.3%`）。

## 2. 镜内光学眼盒月牙脉冲（`M_PhysicalScopeLens` / `M_PeakwatchVariableLens`）
- 在 `FPSGAMECharacterFiring.cpp` → `ScopeOpticalPresentation.cpp` → `PhysicalScopeScene.inl` → `SourceAssets/SharedPhysicalOptics20261030/lens.hlsl` 写入 `EyeboxDynamics`：
  - `ScopeRecoilPulse` 封顶 `0.72` / 衰减 `9.5/s`，`ScopeEyeRecoil` 封顶 `0.058` / 衰减 `12.5/s`；
  - 将连发后坐冲击力转化为克制的塔科夫式眼盒边缘暗角月牙与微视差，**硬性保证中心 `r ≤ 0.69` 及全部 12 款分划 100% 全亮不遮挡**；
  - 严格排除电子矩形热成像 LCD 与弓镜。

## 3. 3D 镜框近焦 12-Tap 边缘柔化（`M_ScopePeripheralOptics`）
- **真实内镜片孔径零延迟直写**：在 `PhysicalScopeScene.inl` 每帧后置按真实内镜片半径/矩形（不含 `1.08` RT 扩展与外壳缩放）精确投影至屏幕空间并直写 `BezelAperture`。
- **镜内直通 + 近焦镜环 12-Tap 圆盘虚化**：`Tools/Weapons/ScopeOptics20260927/peripheral_optics.hlsl` 区分 `PhysicalMode=1`（圆形光学镜）、`PhysicalMode=2`（矩形热成像镜框）与 `PhysicalMode=0`（单相机性能模式）；镜内 `r ≤ 0.965` 零采样直通（目标与分划实测像素差 `0.297`，100% 锐利），仅对近焦 `7 cm` 3D 金属镜环与外围视野施加 12-Tap 圆盘柔化与镜缘高光压制。
- **零额外渲染目标与专服隔离**：全程复用既有后处理管线，零额外 `RenderTarget`/`SceneCapture`、零网络 RPC、专用服 0 开销；提供 3 组实时调参 CVar：`fps.Scope.RecoilStabilize`、`fps.Scope.EyeboxRecoil`、`fps.Scope.BezelSoftness`（均默认 `1.0`）。
