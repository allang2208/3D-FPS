# 男女模块化捏脸、3D 冷钢定制工作台与采石/伐木场 6 名工人换头收尾归档（`FaceCustomizerCloseout20261201`）

本批公开 2026-11-29 至 2026-12-01 完成的男性与女性模块化捏脸系统（各 40 项 `MFC_*` 变形、20/21 套零插件依赖 Groom/Binding、各 16 套精选写实预设、双性独立存档与联机同步、全身 3P/1P/模块化服装肤色联动）、V3 极简冷钢 3D 实时捏脸工作台、以及采石场与伐木场 6 名员工写实 MetaHuman 头部替换的独立源码、可复用离线制作/验收脚本、正式沉淀 SKILL 与退役清理摘要。

> **验收状态**：男性 16 套预设、女性 16 套预设（含 v5 黄金比例轮廓/眼距/眼角精修与 v6 唇部精缩）、男女统一 3D 棚拍工作台、以及采石/伐木场 6 名工人 360° 领口微距均已完成无头 UE 5.8 D3D12 实拍审查并获用户认可「基本合格」；最新 `FPSGAMEEditor Win64 Development` 编链零错落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-01 18:36:12`，`63,069,184 B`，`BUILD_EXIT=0`，`CPP_STALE=0`）。

---

## 1. 公开交付范围

1. **男女双性模块化捏脸核心系统与 32 套预设目录**
   - `Source/FPSGAME/Characters/FPSFaceCustomizationTypes.h`、`FPSFaceCustomizationApply.{h,cpp}`：
     - 定义 `FFPSFaceCustomization`（40 项 `[-100,+100]` 整数变形滑条、发型/眉型/胡须或睫毛/发色/瞳色/肤色），预设表（16 男 + 16 女）解耦置于 `.cpp` 避免改表触发全工程千文件级联重编。
     - 标定 `M_hair_v4` 指数黑色素发色曲线（含冷银眉须 `Desat=0.85` 去黄）、男女分立虹膜色表（`FemaleEyeColors[8]` 校正 Kaitlin 蓝基眼球材质）、GPU `SkinCacheUsage=Enabled` + `RefreshBoneTransforms` + `MarkRenderDynamicDataDirty` 动态贴合。
   - `Source/FPSGAME/Characters/FPSModularOutfitComponent.{h,cpp}`、`FPSPlayerBodyComponent.h`、`FPSPlayerBodyTypes.h`、`FPSPlayerBodyAppearance.cpp`、`FPSPlayerBodyEquipment.cpp`、`FPSPlayerFirstPersonBody.cpp`：
     - 运行时热更新、头—身—3P 模块化服装（`SetFaceSkinTone`）—1P 下身全链路肤色同步、封闭头盔自动隐藏胡须防穿模、LOD0 形变保持与 `bUseAttachParentBound=true`。
   - `Source/FPSGAME/UI/ColdSteelInventoryTypes.h`、`ColdSteelStatusModel.h`、`ColdSteelProfileRuntime.cpp`、`ColdSteelProfileReadCommandlet.cpp`、`Multiplayer/ColdSteelPlayerState.h`、`ColdSteelPlayerProfileSync.cpp`、`ColdSteelCampfireRequests.cpp`、`ColdSteelInventoryRequests.cpp`：
     - 向下兼容的男女双槽位独立存档（`SavedMale*` / `SavedFemale*`）、联机档案上传/回写同步与内存回环序列化检查。
2. **V3 极简冷钢 3D 实时捏脸工作室 UI**
   - `Source/FPSGAME/UI/ColdSteelFaceCustomizerWidget.{h,cpp}`、`DevelopmentPanelWidget.h`、`DevelopmentTuningPanel.cpp`、`FPSGAMEPlayerController.{h,cpp}`、`Docs/UI/male-face-customizer-plan-20261129.md`：
     - 单通道 Lit `FColdSteelPreviewScene` + 360° 哑光深炭灰环形背景罩（消除双 Capture 破坏 UE 5.8 HairStrands）、`IsCompiling()/IsRenderStateDirty()` 毛发就绪门控、`UScaleBox(ScaleToFit)` 16 套竖构图肖像卡片、`FontDPI=72`、`SColdSteelCenterSlider` 零中点双向滑条、F6 按钮与 `fps.OpenFaceCustomizer` 控制台入口。
3. **采石场与伐木场 6 名工人写实头部无缝替换**
   - `Source/FPSGAME/WorldGeneration/FPSWorkerHeadAppearance.{h,cpp}`、`LumberMillWorkerActor.{h,cpp}`、`QuarryWorkerActor.{h,cpp}`：
     - 6 名工人分配不重复男性预设，`CopyPoseFromMesh` 对齐 `pelvis`（`0.000 mm` 偏差）、遮蔽 `SK_Smith_Body` Slot 5 `NeckSeam`、启用零玩家影响的专属衣领内收变形 `MFC_WorkerCollarTuck = 1.0`、专用服跳过、休息停 Tick 与光追 BLAS 剔除。
4. **配置与可复用离线制作/验收工具**
   - `Config/DefaultGame.ini`：登记 `/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129` 与 `FemaleFaceCustomizer20261130` 常驻 Cook。
   - `Content/ColdSteelData/player_body.json`：按字段精准更新 `heads.jason` 与 `body_variants.kaitlin.heads.kaitlin`（保留其他并行条目零污染）。
   - `Tools/MaleFaceCustomizer/`（12 份脚本）与 `Tools/FemaleFaceCustomizer/`（13 份脚本）：完整隔离宿主搭建、MetaHuman 预设提取、40 通道分区变形烘焙、领口内收烘焙、资产发布、D3D12 肖像渲染与无头导入链路。
5. **沉淀 SKILL 与退役清理摘要**
   - 新增正式技能 `skills/ue5-character-face-groom-workflow/SKILL.md`、`skills/_shared/ue5-character-face-groom-workflow/SKILL.md`、`skills/_shared/ue5-character-face-groom-workflow/references/code-assets-and-calibration.md`（同步落盘工作区外层自动发现入口 `D:/FPS3D/.agents/skills/ue5-character-face-groom-workflow/SKILL.md`）。
   - 新增 UI 专项参考 `skills/ue5-ui-umg-slate/references/face-customizer-3d-studio.md`，同步登记于 `skills/ue5-ui-umg-slate/SKILL.md` 与 `AGENTS.md`。
   - `cleanup-summary.json`：记录本次同盘归档至 `trash/FaceCustomizerCloseout-20261201/`（F 盘 605 份 / 477.79 MB + D 盘 43 份 / 15.21 MB = 共 `648` 份 / `493.00 MB`，逐文件 SHA-256 读回校验 `0` 错）。

---

## 2. 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产（男性 60 份 `.uasset` 于 `F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/`、女性 65 份 `.uasset` 于 `F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/`，全部 `MH_DEP=0`、`STALE=0`）遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 F 盘。
- 隔离宿主、改前备份、MorphData 与最终 32 张肖像原图保留于 `F:/FPSGAMEData/ArtProduction/{MaleFaceCustomizer20261129,FemaleFaceCustomizer20261130}/`；完整逐文件退役清单位于本机 `F:/FPSGAMEData/ArtProduction/StorageLayout/FaceCustomizerCloseout-20261201/cleanup-manifest.json`；NAS 备份待归档。
