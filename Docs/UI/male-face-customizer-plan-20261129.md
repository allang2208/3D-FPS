# 男性角色五官组合与捏脸面板规划（`MaleFaceCustomizer20261129`）

## 目标与交付阶段

- **名称与入口**：`UColdSteelFaceCustomizerWidget`（男性角色捏脸面板）。入口：① F6「基本调参」→「角色外观」区新增横向按钮「自定义外观（捏脸）」；② 控制台命令 `fps.OpenFaceCustomizer`。
- **解决的操作需求**：在完全不修改男性身体网格 `SK_Jason_Base`、不破坏现有 189 件衣物 / 56 个背包 / 275 条第三人称动画 / 7 款头饰的前提下，让玩家自由组合真实 MetaHuman 拓扑提取的**脸型与五官组件（脸型、眼型、眉骨/眉型、鼻型、唇形）**、连续微调**脸型与五官比例滑条**、切换**发型 / 眉型 / 胡须 Groom** 与 **发色 / 瞳色 / 肤色**，并通过实时 3D 可旋转工作室即时预览，保存后同步至角色本体、存档与联机队友。
- **范围与保留项**：
  - 仅作用于男性角色 `jason`；保留原 `/Game/AsianMale_Jason/Mesh/Head/SKM_Jason_head` 零修改作为完整备份。
  - 新增非破坏性可变形头模 `/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/SKM_Jason_head_Customizable`（完全保留原 875 骨骼、RigLogic 后处理与 8 槽材质，仅追加经过零接缝硬门禁验证的 `UMorphTarget`）及独立复制/绑定的精选 Groom 资产库。
  - 保留原女性变体 `kaitlin` 及原有「切换女性角色」按钮。
- **交付阶段**：完整规划 + 资产制作与落盘 + C++ 运行时/存档/联机/UI 接入 + `FPSGAMEEditor` 编译；按全局规则默认不启动游戏实机测试，交由用户 PIE 实机体验。
- **对照基线**：[冷钢 UI 正式规则](ui-cold-steel-design-system.md)（`ColdSteelUIStyle`）、[面板工作流](../../UI-WORKFLOW.md)、`SM4PreviewSurface`（3D 旋转/缩放视口）、`FColdSteelPreviewScene` + `GunsmithPreviewLighting`（离屏 3D 工作室）。

---

## 信息结构与布局

结构：`全屏暗玻璃遮罩 → 主容器（左/中/右响应式三段） → 顶栏标题与关闭 + 中央 3D 人像工作室 + 右侧分类页签与组件/滑条区 + 底部固定操作栏`。

| 栏目 | 内容与优先级 | 宽屏位置（`>= 1280px`） | 窄窗/矮窗位置 | 固定或滚动 | 显示条件 |
|---|---|---|---|---|---|
| 顶栏 | 面板标题「男性外观定制」+ 当前摘要（脸型/发型）+ 右上关闭钮 | 顶部全宽 `52px` | 顶部全宽 `48px` | 固定 | 常显 |
| 中央 3D 工作室 | 实时头肩 3D 预览（`SceneCaptureComponent2D` + 3 点柔光棚拍），左键 360° 拖拽旋转、滚轮拉近面部特写、双击复位、光照预设切换（棚拍/日光/侧逆光） | 左侧 `54%` 宽 | 上半区或左侧 `46%` 宽 | 固定 | 常显 |
| 右侧分类页签 | 横排单行 6 页签：`预设` / `脸型` / `眉眼` / `鼻唇` / `毛发` / `色彩`（关闭换行） | 右栏顶部 `40px` | 右栏顶部 `38px`（横向均分） | 固定 | 常显 |
| 右侧内容区 | 各页签内按分区展示：组件卡片网格（2 列或 3 列等宽按钮，选中态银白+淡金角标）+ 双向连续滑条（`-100..+100`，`JetBrains Mono` 等宽实时数值 + 单项复位） | 右栏主体（`46%` 宽） | 右栏主体 | 纵向独立滚动 | 随当前页签切换 |
| 底部操作栏 | 等宽等高横排按钮：`随机组合`、`恢复默认`、`取消`、`确认保存`（银白强调） | 右栏底边 `52px` | 面板底边 `48px` | 固定不被挤出 | 常显 |

- **六大页签内容**：
  1. **预设**：6 套一键整脸高颜值组合预设（原版 Jason、清秀少年、俊朗主力、立体混血、冷峻欧美、成熟硬汉）——点击立即联动填充脸型/五官/眉型/发型，玩家可在此基础上继续单独替换任意部位。
  2. **脸型**：脸型基底组件网格（7 款真实 MetaHuman 提取脸型）+ 脸型微调滑条（下颌宽窄、下巴长短、下巴尖圆、颧骨宽窄、颧骨高低、面颊丰瘦、额头宽窄）。
  3. **眉眼**：眼型组件网格（7 款真实 MetaHuman 眼眶/眼睑形态，眼球刚体平移不变形）+ 眼距/眼高/眼角倾斜/眉骨深浅滑条 + 眉型 Groom 切换（5 款）。
  4. **鼻唇**：鼻型组件网格（7 款真实 MetaHuman 鼻部形态）+ 鼻梁高低/鼻翼宽窄/鼻长滑条；唇形组件网格（7 款真实 MetaHuman 唇部形态，牙齿刚体跟随）+ 嘴宽/唇厚滑条。
  5. **毛发**：发型 Groom 卡片网格（9 款精选男发 + 光头）+ 胡须 Groom 卡片网格（6 款胡须 + 无胡须）。
  6. **色彩**：发色/眉色/胡色色板（8 色 + 明度微调）、瞳色色板（8 色：深黑棕/暖琥珀/浅榛棕/冷灰蓝/深海蓝/森林绿/冰银灰/暗金 + 瞳孔明度）、肤色明暗/冷暖微调（同步作用于头部与身体皮肤，保持颈部零色差）。

---

## 主题与资源

| 元素 | 复用主题／组件 | 字体角色与字号档 | 资源来源及加载位置 |
|---|---|---|---|
| 外壳／主面板 | `ColdSteelUI::HUDGlassTint` / `GlassTint` + 单层 `SBackgroundBlur(9, 21)` + `1px` `Border` + 顶缘微金线与四角短角线 | 不适用 | 复用 `ColdSteelUIStyle` |
| 标题／页签／按钮／数值 | `ColdSteelUI::TextPrimary` / `TextSecondary` / `HUDGoldLight` / `ButtonStyle` | 标题 `20px SemiBold`，分区 `14px SemiBold`，按钮与标签 `14px Regular`（单行禁换行），数值 `13px JetBrains Mono` | 工程内置 Noto Sans SC + JetBrains Mono |
| 3D 预览工作室 | `FColdSteelPreviewScene` + `SM4PreviewSurface` + 3 点柔光 `URectLightComponent` | 提示 `12px Regular` | 复用 `/Game/UI/GunsmithWorkbench/M_WeaponPreviewResolved` 与 `T_StudioEnvironment`；加载中显示「正在准备角色预览…」，失败降级提示并保留参数编辑 |
| 可定制头模与 Groom 库 | `USkeletalMesh` + `UMorphTarget` + `UGroomAsset` + `UGroomBindingAsset` | 不适用 | `/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/`（已加入 `DefaultGame.ini` 常驻 Cook） |

---

## 数据与动作

| 字段或操作 | 模型／业务入口 | 来源范围与过滤 | 单位／排序／公式 | 更新触发 | 确认、扣除与保存 |
|---|---|---|---|---|---|
| `FFPSFaceCustomization` | `FColdSteelProfile::PlayerFaceCustomization` + `FFPSBodyAppearance::Face` | 玩家个人档案（向下兼容旧档：全零/空名 = 原版 Jason） | 组件 ID（`uint8` 索引，0=原版）+ 14 项微调滑条（`int8` `-100..+100` 映射到 `-1.0..+1.0`）+ 发色/瞳色/肤色索引与微调 | `UColdSteelStatusModel::SetPlayerFaceCustomization` → `OnChanged` → `UFPSPlayerBodyComponent::RefreshAppearance` | 零资源消耗；点击「确认保存」立即原子落盘并触发联机同步 |
| 预览草稿 | 仅存在于 `UColdSteelFaceCustomizerWidget` 内存 | 实时驱动工作室 3D 头模 Morph/Groom/MID | 滑条拖拽即时生效（0ms） | 控件回调 | 点击「取消」或按 `Esc` 丢弃未保存草稿，不污染档案 |
| 运行时实体应用 | `UFPSPlayerBodyComponent::ApplyFaceCustomization` | 本机 3P 头模 + 联机远端观测头模 + 身体皮肤色调同步 | `HeadMesh->SetMorphTarget(...)` + Groom 动态替换 + Eye/Hair/Skin `UMaterialInstanceDynamic` | 头模加载完成后及 `OnRep_Appearance` | 随 `ReplicatedAppearance` 与 `ColdSteelPlayerProfileSync` 自动同步 |

---

## 状态与输入

| 状态／触发 | 显示、隐藏或禁用 | 原因文案／反馈 | 选择、焦点、滚动与确认行为 |
|---|---|---|---|
| 当前为女性角色 `kaitlin` | F6 入口按钮禁用（或提示） | 「当前为女性角色，切换男性后可打开男性捏脸」 | 不强行切性别，保持原外观 |
| 角色死亡 / 加载中 / 骑乘过渡 | 入口按钮禁用 | 「当前状态不可打开外观定制」 | 防止中途重建组件冲突 |
| 资产加载中 | 预览区显示加载提示，右侧可先浏览 | 「正在加载头模与毛发资源…」 | 加载完毕自动刷新首帧 3D 预览 |
| 资产缺失/预览失败 | 预览区展示降级提示，不崩溃 | 「3D 预览暂不可用，仍可保存外观配置」 | 允许正常保存或关闭 |
| 打开／关闭 | 打开切 `UIOnly` 显示鼠标并隐藏 HUD 交互冲突；关闭恢复 `GameOnly` 与鼠标隐藏 | 无穿透攻击 | `Esc` 优先关闭捏脸面板（不直接弹主菜单），关闭时销毁 `FColdSteelPreviewScene` 与临时渲染目标 |

- **Construct / Destruct 责任**：`NativeConstruct` 创建预览场景与异步资源句柄；`NativeDestruct` 取消未完成异步加载、释放 `RenderTarget` / `PreviewScene` / `MID` 并解绑所有委托。

---

## 文件范围与交付

- **制作脚本（D 盘）**：`Tools/MaleFaceCustomizer/`（`setup_author_host.py`、`extract_presets.py`、`build_face_assets.py`、`publish_face_assets.py`、`render_qa.py`）。
- **制作宿主与回执（F 盘）**：`F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/`（含 `Before/` 改前配置快照与 `publish_receipt.json`）；审图归档 `F:/FPSGAMEData/ArtReviews/MaleFaceCustomizer20261129/`。
- **正式游戏资产（F 盘 Content，经 D 盘逻辑入口）**：`/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/`（`SKM_Jason_head_Customizable` + 精选 Groom/Binding + 可调色材质实例）。原 `/Game/AsianMale_Jason/Mesh/Head/SKM_Jason_head` **完全不动**作为安全备份。
- **源码修改（D 盘）**：
  - 新增 `Source/FPSGAME/Characters/FPSFaceCustomizationTypes.h`（结构与目录定义）
  - 新增 `Source/FPSGAME/Characters/FPSFaceCustomizationApply.h/.cpp`（运行时 Morph/Groom/Eye/Hair/Skin 统一应用器，供实体角色与 3D 预览工作室共用）
  - 新增 `Source/FPSGAME/UI/ColdSteelFaceCustomizerWidget.h/.cpp`（冷钢 3D 捏脸面板）
  - 修改 `FPSPlayerBodyTypes.h`、`FPSPlayerBodyComponent.h`、`FPSPlayerBodyAppearance.cpp`、`ColdSteelInventoryTypes.h`、`ColdSteelStatusModel.h`、`ColdSteelProfileRuntime.cpp`、`ColdSteelPlayerProfileSync.cpp`、`ColdSteelPlayerState.h`、`DevelopmentPanelWidget.h`、`DevelopmentTuningPanel.cpp`、`FPSGAMEPlayerController.h/.cpp`、`Config/DefaultGame.ini`、`Content/ColdSteelData/player_body.json`（经 `config_transaction.py` 字段事务写入）。
- **构建目标**：仅编译 `FPSGAMEEditor Win64 Development`（不构建独立 Game EXE）；未实机 PIE 测试，交由用户测试。
