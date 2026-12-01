# 3D 实时捏脸工作室与肖像卡片 UI 规范（`ColdSteelFaceCustomizerWidget`）

适用场景：在冷钢 UI 中嵌入带 Groom 发丝的 3D 角色特写预览（`FColdSteelPreviewScene` + `USceneCaptureComponent2D`）、竖向人物预设卡片网格与零中点双向滑条。

## 1. 单通道 Lit 预览渲染（严禁双 Capture 扣底）

- **坑点**：UE 5.8 中若采用 `LitCapture + CoverageCapture`（第二台相机抓透明遮罩扣背景），`HairStrands` 几何与覆写覆盖缓冲冲突，会导致发丝发灰、闪烁、镂空边缘锯齿或整顶消失。
- **正确做法**：
  - 使用**单台 Lit `USceneCaptureComponent2D`** 渲染完整 3D 棚拍画面，背景改为角色周身 **360° 哑光深炭灰环形背景罩**（无缝无接缝，随相机水平转台始终覆盖视锥），彻底消除扣底需求。
  - 在工作室左侧/底部叠加极简冷钢半透明浮层与微弱暗角渐变，保持画面开阔聚焦人脸。

## 2. Groom 与材质编译完成门控（防灰头 / 无发初帧）

- 预览场景刚打开或切换性别/发型时，Groom 资产与头模着色器可能尚未完成异步编译。
- 在捕获/渲染前检查 `IsCompiling()` 与组件 `IsRenderStateDirty()`；未就绪期间保持实时更新并在就绪后强制刷新一次 `RefreshBoneTransforms()` + `MarkRenderDynamicDataDirty()`，避免界面冻结在秃头或灰模首帧。

## 3. 避免 30% Texture Pool 红色警戒横幅

- 预览 RenderTarget 与肖像卡片贴图严禁滥用 4K 分辨率或全部设为 `AlwaysResident`（`NeverStream = true`）占用流式显存池：
  - 3D 实时工作台 RenderTarget 按实际视口需要设置合理分辨率（不超采 4K），并在关闭界面时释放或降级捕获频率。
  - 预设肖像卡使用 `256×320` 或 `384×480` 竖构图常规流式贴图（`T_MFC_Preset_01..16`、`T_FFC_Preset_01..16`），防止开启捏脸面板后视口左上角弹出 `TEXTURE STREAMING POOL OVER BUDGET` 红字。

## 4. 竖向预设肖像卡片与字体规范

- **防拉伸**：所有竖构图人物肖像必须包在 `UScaleBox`（`EStretch::ScaleToFit` 或裁切容器）内，禁止直接用非等比 `SImage` 填满宽矩形槽位导致人脸横向拉扁。
- **字号基准**：Slate 内嵌自定义控件（含预设标签、分类页签、数值读数）统一遵循冷钢 `FontDPI = 72` 字号约定，确保与全工程 UMG/Slate 面板字号一致、短标签不竖排换行。

## 5. 零中点双向滑条（`SColdSteelCenterSlider`）

- 捏脸五官参数范围为对称 `[-100, +100]`（`0` 为底模中性值）：
  - 滑条轨道绘制中心 `0` 刻度线，高亮填充段从轨道中心向左右双向延展（而非传统从最左端起填），一眼可见相对基准的偏移方向与幅度。
  - 拖动时实时写入 `FFPSFaceCustomization` 触发低开销 Morph 更新；仅在松手/确认或显式保存时提交存档与网络同步，避免每帧刷 RPC。

## 6. 参考实现

- `Source/FPSGAME/UI/ColdSteelFaceCustomizerWidget.{h,cpp}`
- 设计规划：`Docs/UI/male-face-customizer-plan-20261129.md`
- 角色形变与 Groom 底层规范：[ue5-character-face-groom-workflow](../../_shared/ue5-character-face-groom-workflow/SKILL.md)
