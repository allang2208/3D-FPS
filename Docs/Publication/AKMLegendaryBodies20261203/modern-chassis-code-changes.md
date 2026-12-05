# AKM 现代战术枪身（black_falcon_chassis）· 战术槽门控与导轨挂点 — 代码变更

日期 2026-12-04 · 仅 C++（`Source/FPSGAME`），未改 gunsmith.json、未改任何资产。

## 改动文件
| 文件 | 变更 |
| --- | --- |
| `Weapons/AKMBodyExterior.h` | `AKMBlackFalcon::TacticalUnlocked(Parts)`（body==black_falcon_chassis）；R5 导轨常量 `LowerRailFaceZ=.76`、`RightRailFaceX=.08-3.17`、`RightRailCenterZ=4.10`；`TacticalMeshFamily="M4"` |
| `Weapons/GunsmithSystem.cpp` | `RequiresAKMModernChassis()`；`Normalize` 无枪身时剥离 `tactical`/`tactical_secondary`（存档/旧物品/服务端 `Installed()` 统一生效）；`OptionLockReason` →「需先安装现代战术枪身」；`Select` 换下枪身时卸下两槽并提示「已换下现代战术枪身，并卸下战术挂件Ⅰ·xx、…。应用后保存」，AKM 预览同 M24 走 `Normalize` |
| `Weapons/TacticalDeviceComponent.cpp` | `AKMModernChassisMount()`；`Configure` 在 AKM 且 `AKMBlackFalcon::InstalledOn(Rifle)` 时改用 M4 DualFit 网格/材质与专用导轨挂点，不再套 `OppositeTacticalMount` |
| `Weapons/AKMRedRidge.cpp` | 无净改动（曾加的黑隼握把下移已撤回） |
| `FPSGAMECharacterProfile.cpp` | AKM 换枪身（`bAkmMountsChanged`）也重新配置战术件 |
| `UI/ColdSteelIconResources.cpp` | 图标预载：AKM+现代枪身时预载 M4 DualFit 路径 |

数值：`black_falcon_chassis` 的 recoil_mult/stability_mult/ads_percent/range_mult 由 `Calculate` 通用循环消费（R.RecoilMultiplier/StabilityMultiplier/ADSPercent/Range → `FPSGAMECharacterProfile` 的 Handling/ADSInDuration/EffectiveWeaponRangeCM），无需改码。
UI（M4GunsmithLayout 按钮禁用/红字/提示）全部读 `OptionLockReason`，自动一致；服务端/联机读 `Installed()`→`Normalize`，自动剥离；第三人称/远端由 `FPSPlayerBodyEquipment` 捕获 1P 部件网格+RelativeTransform 复制，自动跟随新挂点。

## 选用网格与挂点（WPN_root 美术系，cm；组件相对变换 = Rot,(Seat−Rot·Pad)×0.01,Scale 0.01）
- 网格：`/Game/Weapons/TacticalDevices20260913/DualFit20261008/M4/SM_{laser|flashlight|blessed_laser}_{1|2}`（主槽 _1、副槽 _2）。理由：M4 夹座内侧面为平面（x=2.2937，整面一致），AKM 夹座内侧随原厂护木倾斜 ≈0.1 cm/1.4 cm，不适合平导轨。材质改用 `M_M4_laser_Body_OpticalV2` / `HunyuanV3/M4/.../M_M4_flashlight_Body_MetalTail`。
- 夹座中心 Pad（M4 网格系）：laser (2.2937, 31.97367, 7.59994)，flashlight (2.2937, 31.90261, 7.60058)，blessed (2.2937, 31.24774, 7.59994)；副槽 _2 的 z +0.4。
- 主槽「tactical」→ 下导轨：Rot 行向量 X→(0,0,−1), Y→(0,1,0), Z→(1,0,0)（绕枪管 90°，无镜像）；Seat (0.08, 43.0, 0.758)。
  - 外形：laser y 38.76–47.30 / z −4.09–0.76；flashlight y 37.10–49.10；blessed y 39.64–48.13。
- 副槽「tactical_secondary」→ 右侧（−X）导轨：Rot X→(−1,0,0), Y→(0,1,0), Z→(0,0,−1)（绕枪管 180°）；Seat (−3.092, 42.0, 4.10)。
  - 外形：x −3.09…−7.94，z 2.76–5.82（laser）。
- 0.002 cm 接触间隙防共面闪烁。离线核对（R5 读回 108,511 三角 + SavedExport FBX）：6 种组合 0 交叉、间隙 0.002 cm；实测导轨齿面 z=0.76、x=−3.09。脚本/结果：`fit_check.py` / `fit-check.json`。

## 前握把结论（按 parent 要求已撤回下移，2026-12-04 23:43）
- 黑隼枪身沿用原 `AKMRedRidge::FitForegrip` 行为（对黑隼不改握把位置）：握把顶面 z 2.9–3.6 藏入新下导轨/护木，左手仍对准原厂握位。曾实现的「顶面落到 z=0.76」下移已从 `AKMRedRidge.cpp` 删除。
- 原位外露核查（R5 读回 + 握把源 FBX；5 向射线奇偶判内外，`grip_overshoot.py` / `grip-overshoot.json`）。导轨带 z 0.76–1.32、超出导轨侧面 |x−0.08|>1.05 且位于外壳之外的部分：

| 握把 | 侧向超出（导轨带） | 离外壳最大距离 | 位置 |
| --- | --- | --- | --- |
| vertical_foregrip | 0.60 cm（左右两侧） | 0.42 cm | y 28.2–31.8，z 0.88–1.27 |
| canted_foregrip | 0.60 cm（左右两侧） | 0.42 cm | y 28.2–31.8，z 0.76–1.27 |
| prism_handstop | 0 | — | 导轨带内无外露 |
| angled_foregrip | 0.66 cm（左右两侧） | 0.54 cm | y 23.47–35.75，z 0.76–1.32 |
| tactical_vertical_foregrip | 0.40 cm（左右两侧） | 0.47 cm | y 27.63–32.37，z 0.76–1.24 |

- 另：angled_foregrip 顶部后段 y 23.47–26.98 超出下导轨后端（y 27），该段在 z 0.76–2.9 有外壳外几何，最大 1.47 cm；prism 在 z 1.32–2.07 有少量外壳外顶点（≤0.21 cm），vertical/tactical_vertical 至 z ≈2.1（≤0.47 cm）。
- 设备与握把纵向间隙不变：握把 y≤35.75，主槽设备 y≥37.10。
## 镭射
- 发光口取设备网格 Emitter 插座（随新旋转），AimGuide−Emitter 仍为 +Y（枪管向）；AKM 仍用瞄具轴 `WeaponForwardAxis`（`bUseAuthoredEmitterAxis=false`），两路方向一致。
- 新发光口：下导轨 laser (0.28, 47.40, −2.25)、flashlight (0.28, 49.20, −1.64)、blessed (0.28, 48.13, −2.25)；右导轨 laser (−6.10, 46.40, 4.30)、flashlight (−5.49, 48.20, 4.30)。
- 腰射/ADS 归零、`ActiveLaserSlot`、祝福镭射（长枪走 `FittedMeshPath(M4,blessed_laser)`）、3P `FPSPlayerBodyLaser` 落点复制、远端 `ConfigureWorld`：逻辑未改，沿用新挂点。

## 构建
- r1：`Work/AKMModernChassis20261204/build-editor-r1.log` — 本次改动文件 AKMRedRidge/ColdSteelIconResources/GunsmithSystem/TacticalDeviceComponent/FPSGAMECharacterProfile 均编译通过；整体 Failed，错误全部在他人进行中的文件（NewPlayerTutorialSubsystem.h、TemperateHillsWorld.cpp、ProductionHarvestSubsystem.cpp），未触碰。
- r2（23:40，等他人构建结束后）：`Work/AKMModernChassis20261204/build-editor-r2.log` — **Result: Succeeded**（FPSGAMEEditor Win64 Development，Build.bat；当时无 GUI 编辑器在运行）。

## 未测试
未运行 PIE/游戏/编辑器：改造台锁定与提示、换枪身卸件、旧档剥离、两槽挂点与夹座目视、镭射/手电光束与归零、3P/联机观感、图标渲染、握把下移后的左手手型均由用户验证。

- r3（撤回握把下移后，23:44）：`Work/AKMModernChassis20261204/build-editor-r3.log` — **Result: Succeeded**。

---

## R5.6 前握把贴轨 + 左手整臂适配（2026-12-05）

遵循 `ue5-fps-arms-animation`（`saiga12k-grip-and-return.md` / `grip-arm-refinement.md` / `vertical-grip-family.md`）：**不改动任何原已认可 AKM 握把网格、动画序列或 `DA_{vertical,canted,prism,angled}` 私有配置**（磁盘时间戳维持 2026-10-01），仅新增现代战术枪身专属资产并在 `AKMBlackFalcon::InstalledOn` 时路由。

### 发现与几何修复
- 原 AKM `vertical / tactical_vertical / canted / prism` 网格顶部自带 3×108=324 三角形的「木护木转接导轨与双卡耳」（z 1.86–3.00/3.60）。若直接按 `bbox_max.z` 下移到 `LowerRailFaceZ=0.76`，会在黑隼皮卡汀尼下导轨下方悬空露出第二段导轨和双支腿。
- 新建 4 份去木护木转接座（精确连通分量删除 324 三角、保留剩余全部 UV/法线/材质并重建 3 级 LOD）且下移 `-1.10 cm` 直接贴合/夹紧下导轨（z 0.76）的专属网格（`/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_{vertical,tactical_vertical,canted,prism}`）；`angled`（`SM_ResonanceGrip`）无转接座且顶面平齐 z 2.90，复用原网格并在 `FitForegrip` 下移 `-2.14 cm` 贴齐 z 0.76（间隙 0.000088 cm）。
- 原厂裸护木（`base`/`drum`）在 UE 5.8 D3D12 实拍确认左手自然贴合下导轨，未改动。

### 左手整臂适配（4 份 120 Hz `UWeaponGripProfile`）
- 新增 `/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_{vertical,canted,prism,angled}`（各 13 条动作：idle/aim/fire/aim_fire/equip/reload/reload_empty/drum_reload/drum_reload_empty/sprint_enter/sprint_loop/sprint_exit/quick_combat），通过项目校准整臂铰链求解器 `ArmHinge55`（`GripLayer56` `layer_arm`）刚性携带 `hand_l` 与整条左臂链：
  - `DA_BF_vertical`（竖直与战术竖直共用）：`hand_delta = (0, 0, -1.95) cm`（下移 1.10 + 沿竖直握柄下滑 0.85 cm，清零导轨齿穿拇指）
  - `DA_BF_canted`：`hand_delta = (+0.707, -0.0005, -1.807) cm`（下移 1.10 + 沿 45° 握柄轴下滑 1.00 cm）
  - `DA_BF_prism`：`hand_delta = (0, 0, -2.22) cm`（清零导轨齿穿拇指，手掌仍稳固包覆阻手器）
  - `DA_BF_angled`：`hand_delta = (0, 0, -2.14) cm`（与握把下移量严格一致）
- 本枪距离淡出窗 `0.5–8.0 cm`（持握 ≤0.01 cm 权重 1.0；四类换弹弹匣/弹鼓/枪机段实测最小距离 ≥8.04 cm 权重精确 0.0；`sprint_loop` 100% 不变）。
- 52 条动作离线校验（`F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Grips/Receipts/profiles_authoring.json`）：肩位移 `0.0000 cm`、骨长误差 `0`、指骨相对矩阵误差 `0`、掌向漂移 `≤0.0182°`、四族 `idle` 导轨框穿模顶点全部 `0`。

### 本轮 C++ 改动文件
| 文件 | 变更 |
| --- | --- |
| `Weapons/AKMBodyExterior.h` | 新增 `AKMBlackFalcon::GripMeshPath`、`GripProfilePath`、`IsRailGripKey` |
| `Weapons/AKMAttachmentVisual.h` | `AKMAttachment::Configure` 在黑隼安装时将 `vertical / canted / prism` 路由至 `SM_AKM_BF_*` |
| `Weapons/M4HandstopVisual.cpp` | `tactical_vertical` 在 AKM + 黑隼安装时路由至 `SM_AKM_BF_tactical_vertical` |
| `Weapons/AKMRedRidge.cpp` | `FitForegrip` 支持黑隼枪身：跳过已预对位的 `SM_AKM_BF_*`，将共享平顶握把（`SM_ResonanceGrip`）顶面贴齐 `LowerRailFaceZ = 0.76` |
| `Weapons/SVDGripProfiles.cpp` | `InitializeWeaponGripFamily` 支持 `bf_*` 路径；`WeaponGripProfileFor` 在黑隼安装时返回 `bf_{angled,vertical,canted,prism}`（1P / 冲刺 / 快速近战 / 3P 复制统一生效） |
| `FPSGAMECharacterInitialization.cpp` | AKM 初始化时预加载 4 份 `bf_*` 握姿配置进 `WeaponGripProfiles` |
| `UI/ColdSteelIconResources.cpp` | 黑隼 AKM 武器图标预载对应 `SM_AKM_BF_*` 网格 |

### 构建与实拍验证
- 构建：`Work/AKMModernChassis20261204/build-editor-r5.log` — **Result: Succeeded**（`FPSGAMEEditor Win64 Development`）。
- UE 5.8 D3D12 离屏实拍（加载正式保存的 `SM_AKM_BF_*`、`DA_BF_*`、外壳及下/右战术件，6 组 × 3 视角共 18 张）：`F:/FPSGAMEData/ArtReviews/AKMBlackFalcon/R5_PhotoMatch/R5_6_GripsAndHands/ue5_grip_sheet_{1,2}.jpg`。
- 作者脚本：`SourceAssets/AKM/BlackFalconR5/Grips/{author_profiles.py,install_ue_assets.py}`、`SourceAssets/AKM/BlackFalconR5/Review/{ue_d3d12_grip_check.py,stitch_ue5_grip_check.py}`；安装回执与 SHA-256：`F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Grips/Receipts/ue_install.json`（NAS 待备份）。
- 仍未在 PIE/实机运行验证：枪匠台锁定/卸下提示、旧档剥离、开镜/换弹/冲刺/近战连续播放手感、灯/激光实机归零、3P/联机同步、武器图标渲染。

---

## R5.7 联机同步修复与性能优化收口（2026-12-05）

| 类别 | 文件 / 资产 | 变更 |
| --- | --- | --- |
| P0 联机激光排序 | `Characters/FPSPlayerBodyEquipment.cpp` | `Children.StableSort` 加入 `AKMSoviet::Matches(Source)`，统一本机与专用服/主机 `Weapon.Parts` 排序与 `MotionSchema` CRC32，修复远端看不到 AKM 现代枪身激光 |
| P0 卸载清 Mesh | `Weapons/TacticalDeviceComponent.cpp`、`AKMAttachmentVisual.h`、`M4GunsmithVisual.cpp`、`M4DrumVisual.cpp`、`SkeletonStockVisual.cpp`、`PhantomRearGripVisual.cpp` | AKM 卸载战术件、握把、枪口、瞄具/桥座/LPVO 环、弹鼓/扩容匣、枪托、后握把时同步清 `SetStaticMesh(nullptr)`，对齐 Saiga12K/M24 已装清单契约，根除 `MotionSchema` 错位与 3P 残影 |
| P1 门禁兜底 | `Weapons/TacticalDeviceComponent.cpp` | `SetGunsmithTactical` 的 `MountReady` 补加 `(!AKMSoviet::Matches(AKMViewmodel) \|\| AKMBlackFalcon::InstalledOn(AKMViewmodel))` |
| P1 图标预加载 | `UI/ColdSteelIconResources.cpp` | `SupportsSecondary` 分支补齐 `M_M4_laser_Body_OpticalV2` / `M_M4_flashlight_Body_MetalTail` 预加载；去重 `tactical_vertical` 重复 `Add` |
| 性能 · 枪身 4 级 LOD | `SourceAssets/AKM/BlackFalconR5/UEImport/ue_stage.py` → `SM_AKM_BlackFalcon_Exterior` | 隔离 Host 重新生成并原子发布（stage `206a4bb6`，SHA-256 `4ff11114...`）：LOD0 `109,647`（1.00，法线/切线/UV 零损失）、LOD1 `49,342`（0.35，−55%）、LOD2 `19,737`（0.14，−82%）、LOD3 `8,771`（0.05，−92%） |
| 性能 · 3P 子附件 RT/Lumen/DF | `Characters/FPSPlayerBodyWeaponAssembly.cpp` | 3P 子附件 `Part` 创建即关 `ReceivesDecals / AffectDynamicIndirectLighting / AffectDistanceFieldLighting`，并按 `!bHideWeaponFromLocalOwner` 初始化 `bVisibleInRayTracing`（F6 3P 仍由 `FPSPlayerBodyCamera.cpp:213` 自动开启） |
| 性能 · `DA_BF_*` 懒加载 | `FPSGAMECharacterInitialization.cpp`、`Weapons/M4HandstopVisual.cpp` | 移除 AKM 切枪无条件预载 4 份 `DA_BF_*`（2.66 MB），改为在 `SetGunsmithHandstop` 仅当 `AKMBlackFalcon::InstalledOn && !WeaponGripProfiles.IsEmpty()` 时按需加载当前 1 份（原厂/红脊 AKM 与图标/掉落物零开销） |
| 性能 · 远端手电阴影 | `Weapons/TacticalDeviceComponent.cpp` | `Light->SetCastShadows(!bWorldPresentation)`，本机手电保留动态阴影，远端队友 3P 手电免动态 VSM 阴影（对齐 `WorldStaffLight`） |
| 清单同步 | `Docs/Publication/AKMLegendaryBodies20261203/local-assets.json` | 更新至 stage `206a4bb6` 与全部 R5/R5.6/R5.7 正式资产 SHA-256 |

- 构建：`Work/AKMModernChassis20261204/build-editor-r57.log` — **Result: Succeeded**（`UnrealEditor-FPSGAME.dll` 时间戳 `2026-12-05 12:47:56`，晚于全部修改；4 份原厂 `DA_*.uasset` 时间戳仍为 `2026-10-01` 未动）。
