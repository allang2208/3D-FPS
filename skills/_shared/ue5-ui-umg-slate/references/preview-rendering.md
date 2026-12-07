# 物品与枪械预览：贴图、色彩和透明合成

用于 UE 的 UMG／Slate 实时模型预览。资料读取和制作照常进行；仅在用户要求排查、预览或测试时执行对应检查，不因本参考追加实机验收。

## 将加载与显示质量分开

- 材质对象已赋值，不代表高清贴图 mip 已驻留，也不代表该材质使用的 shader 已就绪。分别定位资产引用、材质同步、贴图流送、网格 LOD、捕获与 UI 合成；不要只凭画面粗糙重做模型。
- `FPreviewScene::ConstructionValues::SetForceMipsResident(false)` 不保证最高贴图精度。离屏预览需要自己的可见资源请求；全局流送池大小不是“正在超预算”的证据，不能因此直接扩大整个游戏预算。
- 在当前网格和覆盖材质确定后收集纹理，装配／材质变化时更新，只为展示集合发起高清请求。使用限时续期或明确的所有权管理；关闭后释放本预览资源，避免永久锁住已卸下配件或清除其他使用者的强制驻留状态。
- UI 等待采用异步刷新，不在 Tick 中 `FlushRenderingCommands` 或阻塞等待全部流送。`HasPendingInitOrStreaming()` 可识别实际初始化／流送；`IsFullyStreamedIn()` 对未挂载的 optional mips 可能一直为 false，不能据此无限保持加载状态。 原因：高频显示路径会放大重复计算，按变化刷新才能保留同样内容而减少无效工作。

## 色彩和透明度是不同通道

- UE 5.8 的 `SCS_SceneColorHDR` 输出原始场景色，捕获路径会禁用后处理。只打开抗锯齿 ShowFlag，不能让这条路径自动获得最终色调映射或时序抗锯齿。
- 需要最终显示色时选择对应的 FinalColor／`SCS_FinalToneCurveHDR`，让 RT 格式、线性／sRGB 采样和 Slate 输出保持一致，避免重复 gamma 或直接截断高光。
- FinalColor 的 alpha 受全局后处理设置影响。若 UI 需要透明背景，可独立捕获覆盖率，使用相同几何、投影和分辨率进行合成；不要为一个面板擅自改变全项目 alpha 配置。 原因：视角和投影决定可见结构，方向未对齐的图无法作为同一对象的直接比较依据。
- 原始 SceneColorHDR 的 alpha 是反向覆盖率；合成时明确 `1 - A`。保留真实镂空与半透明镜片，不能用按黑色去底代替覆盖率。 原因：覆盖率表达透明结构，按黑色去底会误删真实深色表面并损坏半透明镜片。
- 间歇捕获可以选择空间抗锯齿与受限超采样，避免时序历史不连续。若选择 TAA／TSR，则同时管理持久渲染状态、连续预热以及切枪／投影变化后的历史重置；这些方法按目标质量和预算选用。

## 资源生命周期与不同枪型

- 显示尺寸使用 DPI 后的真实像素，避免以 Slate 逻辑尺寸生成过小 RT；颜色和覆盖率一起调整，设合理最长边和像素预算。
- 近景展示副本可使用 LOD0；不要为预览修改玩法网格的全局 LOD。仍需保留源骨架姿态、部件可见性、安装变换和各枪型实际材质。 原因：预览副本与玩法网格有不同 LOD 需求，局部展示不应改变全局运行成本。
- 复用组件切换网格时清理过期 OverrideMaterials，再同步来源材质；材质没变不反复 SetMaterial。动态材质实例参数变化仍需刷新其纹理集合。 原因：复用组件的材质覆盖可能来自旧网格，清理过期覆盖可恢复新来源；参数变化仍会影响需要保留的纹理引用。
- 打开、旋转、换件和资源流送期间提高刷新率，稳定后降频；失效来源及时从预览世界移除。关闭时释放所有捕获组件、RT、画刷及资源引用。

## FPSGAME 当前入口与证据边界

相对工程根 `D:/FPS3D/FPSGAME`：`Source/FPSGAME/UI/M4GunsmithPreview.cpp`、`M4GunsmithPreviewResources.cpp` 和 `M4GunsmithWidget.h`。强化／附魔的 `M4StandalonePreview.cpp` 共用实现；背包图标子系统是另一条捕获路径，不自动视为一起修改。 原因：工作台和背包使用不同捕获路径，共用部分实现不代表两个入口都在本次范围内。

2026-09-13 实现采用 FinalToneCurveHDR 颜色、无光照覆盖率、至多 2 倍采样／2048 最长边、展示纹理短期续载和活动／静止分档刷新。这些是本机案例参数，不是所有预览的固定标准。Editor／Game 必要构建已完成，未做实际画面与游戏验收，不能写成已验证的视觉范例。

合成材质由 `Tools/AssetPipeline/build_gunsmith_preview_resolved.py` 恢复，依赖既有工作台的 `RT_PreviewDefault`；资产位于已有 cook 目录 `Content/UI/GunsmithWorkbench`。旧背景／环境恢复器不等于新版合成材质恢复器。案例说明见工程 `Docs/UI/gunsmith-preview-quality-20260913.md`。

2026-09-14 剑的展示接入：加工面板经 `M4MeleePreview.cpp` 创建独立静态模型，共用 `world_mesh` 资产、枪械双通道合成及流送；`ColdSteelMeleeIcon.cpp` 在现有图标队列中生成竖向剑图，`ColdSteelMeleePreview.h` 共用轴向与几何居中。枪械／剑的共享表面支持拖动旋转、滚轮缩放和双击复位；剑隐藏瞄准按钮，同一物品普通刷新保留角度。缓存键包含剑模型路径，OnReady 沿用现有背包、装备、仓库和浮窗订阅；面板观察角度不影响固定图标构图。`ColdSteelWeaponIconCatalog` 的 `-Definition=ue_rune_sword` 可仅制作剑目录图，命令行读取物品目录但不初始化玩家存档。制作与构建记录见 `Docs/UI/sword-preview-icons-plan-20260914.md`，不代表实机测试。

## 背包改装图与材质编译（2026-09-16）

- 枪械图标按实例已保存的配件组合实时生成；编辑器下任一参与材质编译失败，整张改装图会静默退回基础目录图，面板本身不报错。用户侧表现就是“只有部分枪的贴图反映改造”。
- 定位顺序：日志 `WeaponIcon: material compile failed …` 与 `WeaponIcon: render failed …; using catalog image` → 对应材质资产 → 修资产本身，不要先改图标管线或复制主题。该放弃任务的分支在 `#if WITH_EDITOR` 内；打包运行不会放弃，坏部件改用默认材质渲染。 原因：日志已区分材质编译与渲染回退，先修具体坏资产才能避免扩大管线改动。
- 已知缺陷类：材质里 clamp 已接 `MP_ROUGHNESS`，但 clamp 的输入引脚为空（作者脚本丢线）。这类材质往往同时用于游戏内视图模型，属于资产修复。
- 审计与修复入口：`Tools/UI/scan_weapon_material_clamps.py`、`Tools/UI/repair_weapon_roughness_clamps.py`；资产被运行中的编辑器独占时，用编辑器内最小脚本（仅 `get_material_expressions`／`connect_material_expressions`／`recompile_material`／`save_loaded_asset`）恢复接线，并用 Restart Manager 确认持有进程。
- 不要在交互编辑器的远程执行里调用 `unreal.MaterialEditingLibrary.get_material_property_input_node`：2026-09-16 实测会令 `UnrealEditor-MaterialEditor.dll` 访问违例崩溃编辑器。属性接线查询放到无界面 `UnrealEditor-Cmd -ExecutePythonScript` 进程中。 原因：该接口在历史交互宿主发生过崩溃，确需该诊断时独立后台进程可隔离未保存编辑状态。
- 案例与备份：`Docs/UI/backpack-icon-gunsmith-mods-20260916.md`、`Saved/BackpackIconModFix20260916/`。

## 目录图缺失：背包格子只剩名字（2026-09-23）

- 取图顺序是「动态图标就绪用实时图，等待或失败用 `Content/ColdSteelData/Icons/<definition>.png`」。**武器只要在 `UColdSteelWeaponIcons::Supports()` 名单里，这条兜底就绕过 `items.json` 的 `ue_icon`**；目录 PNG 不存在时格子退回只画物品名，浮窗显示缺图占位，界面本身不报错。
- 接入或新增武器要同时做三件事：进 `Supports()`、进 `ColdSteelWeaponIconCatalogCommandlet` 的默认定义列表、生成 `Icons/<definition>.png`；`items.json` 的 `icon`／`ue_icon` 指向同一路径，供其它按定义取图的界面使用。 原因：动态支持、目录生成和静态引用是不同消费者，需要使用同一正式图标路径。
- 定位顺序：`LogImageUtils: Error creating texture … could not be found`（目录图缺失）与 `WeaponIcon: render failed …; using catalog image`（动态失败）成对出现时，先查目录 PNG 是否存在，再查材质编译，不要先改图标管线。 原因：回退图片缺失与动态渲染失败是两条故障路径，配对日志可先确定具体输入。
- 定向渲染：`-run=ColdSteelWeaponIconCatalog -Definition=<id> -AllowCommandletRendering -NoTextureStreaming -RenderOffscreen`；给该进程关掉 MCP 自动启动，避免与已开的编辑器抢端口。看输出里的 `WeaponIconCatalog: wrote …` 与 `COMPLETE failures=0`。PKM 案例见工程 `SourceAssets/PKMLowpoly20260922/Icon36/README.md`。

## 所有改造预览共用柔光（2026-09-27）

- 715 镜面金属发黑的本次源码排查发现：旧三盏矩形柔光仅在两把剑的独立分支创建，其余武器虽有基础方向光／天光，却缺少大面积反射光源。先区分“无灯”和“未走增强布光”，不要据此重做枪身材质。 原因：镜面反射缺少大面积光源不等于枪身材质错误，先分清布光路径可避免错误重制。
- 统一入口为 `GunsmithPreviewLighting::Create/Update`：在 `InitializePreview` 为每个预览场景创建一次，挂到捕获相机并由 FPreviewScene 持有；不同武器入口共用。移除旧分支重复创建，保留原有剑曝光设定。
- 灯的位置和尺寸跟随可见装配的相机空间边界；枪侧视使用排除手臂且含附件的 framing bounds，其他模式使用可见组件 bounds。尺度与几何对应，不能随用户滚轮缩放改变亮度；距离／面积线性缩放时光通量按尺度平方调整，避免短手枪过曝或长枪过暗。
- 仅给颜色捕获提供光照。无光照的覆盖率捕获是透明合成的设计，不要误改；不额外创建 SceneCapture，不改变世界灯或武器 PBR。更新前比较参数，避免每帧无变化重设灯光。
- 这次读取了当前 18 个目录入口并完成公共路径接入与必要构建；这是代码覆盖证据，不是 18 件武器的画面验收。详见 `Docs/UI/gunsmith-preview-lighting-20260927.md`。

## 改造台满幅预览、右键平移与双画幅台面背景（2026-12-07）

- **禁止在生命周期中段清空 `PreviewSurface`**：`UM4GunsmithWidget::ReleasePreview(bool bReleaseSurface = false)` 在 `CloseStandalonePreview()` 切换独立武器预览时**只释放鼠标捕获与旧场景资源，不得调用 `PreviewSurface.Reset()`**，仅在 `NativeDestruct()` 传入 `true` 释放。否则 `TickCapture()` 的 `if (PreviewTarget && PreviewSurface)` 尺寸同步永久跳过，离屏目标锁死在初始 `1200×800 (1.5:1)`，在宽幅舞台中被 `SScaleBox::ScaleToFit` 居中缩成约 `50%` 窄条，放大长武器时左右两端即被硬切。
- **100% 满幅舞台与 4 边软渐晕**：中央 `Stage` 中直接以无 `Padding`、无 `ScaleToFit` 的 `SImage(&PreviewBrush)` 铺满整幅 `SOverlay::Slot()`，离屏 `PreviewTarget` 与 `PreviewCoverageTarget` 初始设为 `1600×760` 并在 `TickCapture()` 按 `PreviewSurface` 实测 DPI 像素 `1:1` 同步（长边封顶 `2048 px`、`>2 px` 滞回防抖）；四边柔和暗渐晕（上 `92 px` / 下 `72 px` / 左右 `64 px` + `8%` 暗膜）放在 **3D 武器层下方**，与冷钢暗框自然融合。
- **可选右键平移与非侵入式输入**：`SM4PreviewSurface` 扩展 `OnPan` 事件并在 `OnMouseButtonDown` 校验 `Button == RightMouseButton && Pan.IsBound()`，保证未绑定平移的复用界面（如强化台、捏脸台）右键不被误吞；缩放上限可扩至 `3.0×`，`EffectivePreviewPan()` 随缩放倍率收敛平移边界，切武器/双击/点「水平复位」自动清零 `PreviewPan`，默认 `1.0×` 居中取景保持与 `GunsmithLayoutAudit` 兼容。
- **双画幅无裁切工坊台面图基准**：在 `SScaleBox::ScaleToFill` 下同时兼容 `1.65:1`（1080p/1440p 全屏）与 `2.35:1`（宽屏/窗口化舞台）的数学最佳画幅为 **`2048×1080`（`1.896:1`）**（`1.65:1` 水平裁剪 `<6.5%`，`2.35:1` 垂直裁剪 `<9.5%`）；中央展垫须铺宽至近满幅、装饰道具收拢至极外侧边距，并叠加冷钢 `#15171B` 四边柔暗过渡。发布工具见 `Tools/UI/publish_wide_workbench_backdrops_20261207.py`。 原因：兼顾宽屏放大不截断与常规 16:9 画面不裁切核心道具。
