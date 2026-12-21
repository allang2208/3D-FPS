# FL-01 战术枪灯（`flashlight`）Game R3 接入与恢复说明

## 1. 交付概览
- **正式 UE 资产根目录**：`/Game/Weapons/TacticalDevices20260913/FL01_R3`（经 `Content` 联接落盘 `F:\FPSGAMEData\Content\Weapons\TacticalDevices20260913\FL01_R3\`）
- **资产包总数**：**65 个 `.uasset`**（非破坏性新增目录，旧版 `flashlight` 及 `DirectFit20261219/*_FL` 资产全部原位保留）
  - 8 张 4K PBR 纹理：`Textures/T_FL01_{Housing_{BaseColor,NormalDX,ORM,ShellMask},Optics_{BaseColor,NormalDX,ORM,Emissive}}_4K`
  - 4 套 SM6 材质：`Materials/{M_FL01_Housing, M_FL01_Housing_Polymer715, M_FL01_Optics, M_FL01_Lens_AR}`
  - 49 个底座精配 3-LOD 静态网格体：`Meshes/SM_FL01_<Key>`（完整对齐 `RedLaserSeats.inl`，`LOD0 50,320 / LOD1 21,664 / LOD2 10,202` tris，含 `Emitter` / `AimGuide` 插槽）
  - 4 个 DirectFit 共享 3-LOD 静态网格体：`Direct/SM_FL01_Direct_{Std,A762EM_1,A762EM_2,ASH12Under}`（覆盖 M4A1 / HK416 / QBZ-191 / A762 / ASH-12 全部 23 个直装挂位，含 ASH-12 RoseLine 下挂 `-90°` 烘焙与 A762 EMRail `±3.4 mm` 偏移）
- **打包包含**：`Config/DefaultGame.ini` 已包含 `+DirectoriesToAlwaysCook=(Path="/Game/Weapons/TacticalDevices20260913")`，自动收录 `FL01_R3`。

## 2. C++ 改动清单（7 个文件，+80 / -32 行）
1. `Source/FPSGAME/Weapons/RailLockAssets.h`：新增 `PivotKey()` 保留 23 处精确枢轴查询；将 `Kind == "flashlight"` 路由至 `/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_{Std,A762EM_1,A762EM_2,ASH12Under}`（`RL`/`BL` 不变）。
2. `Source/FPSGAME/Weapons/RedLaserAssets.h`：新增 `FlashlightMeshPrefix()`、`DeviceMeshPrefix()`、`DevicePackage()`；将 `ForParts()` / `ForMesh()` 扩展至 `IsDevice(Kind)`，15 把底座精配枪械自动路由 `FL01_R3/Meshes/SM_FL01_*`。
3. `Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp`：DirectFit 枢轴查找改用 `DirectPivotName`；开启 `bUseAuthoredEmitterAxis`；旧 `HunyuanV3` 材质覆写仅限未匹配 `FittedLaser` 时触发；修正 SVCh 2 号槽枢轴判断为 `IsDevice(Kind)`。
4. `Source/FPSGAME/UI/ColdSteelIconResources.cpp`：背包动态图标与枪匠预览预加载扩展至 `IsDevice(Key)`。
5. `Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp`：持枪预加载扩展至 `IsDevice(*Kind)`。
6. `Source/FPSGAME/Development/RedLaserFinish.inl` & `Source/FPSGAME/UI/ColdSteelWeaponIconCatalogCommandlet.cpp`：新增 `-FinishFL01` 命令项，对全部 53 个静态网格体执行 3-LOD MikkTSpace 切线基重写与全精度 UV 锁存。

## 3. 构建与验收记录
- **编辑器编译**：`FPSGAMEEditor Win64 Development` — `BUILD_EXIT=0`
- **切线基收尾**：`-FinishFL01` — `FL01_COMPLETE 53`（全部 53/53 网格体 `normals=0`，零退化法线）
- **D3D12 SM6 实拍验收**（`F:\FPSGAMEData\ArtReviews\Weapons\Flashlight_20261220\Game_R3\`）：
  - 首轮抽检发现 4 个 DirectFit 共享网格体在导出时因 UE/Blender 坐标系 Y 轴镜像导致三角形绕序反转；已在 `export_direct_fbx.py` 修正为 `det=+1.0` 刚体旋转并增加外法线对齐度 `>=0.98` 硬门禁，重导重收尾后复拍全部 15 个主力步枪枪身（`failures=0`）。
  - 实拍覆盖 **19 把枪械 / 29 个枪身**（5 把主力步枪 15 枪身 + 14 把底座精配枪械含 5 把手枪与 DanWesson715 聚合物版、SVCh 2 号槽、ASH-12 RoseLine 下挂），PBR 质感、冰青光学环、AR 透射镜片、`FL-01` 铭牌与导轨贴合度均确认通过；仅 `ue_lmg201` 在无头命令项中触发既有 `FLMG201BeltDynamics::Apply()` 崩溃（与 `FL-01` 无关，其双槽网格 `SM_FL01_LMG201_{1,2}` 已通过 BVH 零穿模验证及 `-FinishFL01` 切线基收尾）。
  - `runtime_tested=false`（尚未在交互式 PIE / 联机实机中验收 1P/3P 实时光束与开关切换）。

## 4. 一键重导与回滚
- **重导命令**：
  ```powershell
  $batch='F:/FPSGAMEData/ArtProduction/Flashlight_20261220/Game_R3'
  $src='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2'
  & 'D:/FPS3D/FPSGAME/Tools/Weapons/Flashlight_20261220/Game_R3/stage.ps1' -Batch $batch -Source $src -Mode all
  & 'D:/FPS3D/FPSGAME/Tools/Weapons/Flashlight_20261220/Game_R3/publish.ps1' -Batch $batch -Source $src
  ```
- **一键回滚**：
  1. 用 `F:\FPSGAMEData\ArtProduction\Flashlight_20261220\Game_R3\Before\` 中的 7 份原文件（或反向应用 `Release/FL01_Game_R3.patch`）还原 C++；
  2. 重新编译 `FPSGAMEEditor` 即可切回旧版枪灯（原资产均未删除）；可选移除 `F:\FPSGAMEData\Content\Weapons\TacticalDevices20260913\FL01_R3\`。
