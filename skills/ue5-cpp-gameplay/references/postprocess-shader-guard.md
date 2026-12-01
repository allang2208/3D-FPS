# 全局后处理着色器就绪守卫（根治编译期黄色边框，2026-11-29）

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)。工程资产引用使用 `/Game/...`，制作脚本从工程根或已配置制作源拼接相对路径；交付时在同一功能条目登记制作源、正式包、发布回执与备份位置。

---

## 问题根因

UE 5.8 在任意 `MD_PostProcess` 材质以 `Weight > 0` 挂入 `APostProcessVolume`、`UPostProcessComponent` 或 `UCameraComponent::PostProcessSettings.WeightedBlendables` 而其对应 `ShaderMap` 尚未完成异步编译时，渲染线程会回退绘制 `/Engine/EngineMaterials/DefaultPostProcessMaterial`，表现为全屏四周黄褐色平铺边框。

## 强制接入规则

- **全局体积/组件自动守卫**：`UFPSPostProcessShaderGuardSubsystem`（`Source/FPSGAME/PostProcessShaderGuardSubsystem.{h,cpp}`，支持 CVar `fps.PostProcess.GuardPendingShaders` 默认 `1` 热切换）在 `IsGameWorld()` 且非 `NM_DedicatedServer` 下通过 `UWorld::OnBeginPostProcessSettings` 自动扫描场景内 `APostProcessVolume` / `UPostProcessComponent`：
  - 未就绪的 `MD_PostProcess` 暂时置权 `0` 并调用 `SubmitCompileJobs_GameThread(EShaderCompileJobPriority::High)` 非阻塞提升编译优先级；
  - 编译完成即恢复原权重，常态无待编项时 `IsTickable() == false` 零 Tick 开销；
  - 严格跳过 `SceneCapture` / 反射捕获，不干扰热成像瞄具或棚拍采集。
- **C++ 相机直挂后处理统一入口**：凡新增或修改向 `UCameraComponent` / 视图直接添加 `WeightedBlendables` 的玩法反馈（家具/容器描边、照明箭、NPC/商店高亮、城防聚焦、怪物致盲/恐惧视野、工作台高亮等），**禁止裸调 `AddOrUpdateBlendable`**，一律改为调用：
  - `UFPSPostProcessShaderGuardSubsystem::SetCameraBlendable(Camera, Material, Weight)`
  - `UFPSPostProcessShaderGuardSubsystem::RemoveCameraBlendable(Camera, Material)`
  - `UFPSPostProcessShaderGuardSubsystem::ClearCameraBlendables(Camera)`
  - `UFPSPostProcessShaderGuardSubsystem::IsMaterialReady(Material)`
- **专用服与编辑器地图边界**：守卫仅作用于运行时游戏世界（`IsGameWorld() && GetNetMode() != NM_DedicatedServer`），不修改/污染编辑器关卡内任何 `.umap` 资产。
