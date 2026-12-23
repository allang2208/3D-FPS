# AKM 火长矛枪身系统 R25 · 方案 C「锥锋火矛 (Vamplate Conical Thermal Lance)」制作与接入总录

- **游戏资产 ID（保持存档兼容）**：`ue_akm` / `body = "iron_sturgeon_red_ridge"`（显示名「火长矛枪身系统」，沿用 R20 数值与暴击火球、R21 红色开火光束）
- **升级目标**：彻底推翻 R23/R24 扁平长方砖块轮廓，按用户拍板的方案 C 三视图（与全游戏 12 款传说步枪零撞脸），以**圆弧光滑化 CNC 精雕**重构前护罩、六角重炮管与六栓圆环红铜熔炉红晶核心，配齐 **3 套 4K 全流程 PBR 贴图 + 4 级 Non-Nanite LOD + WeaponWetness 雨水自润湿**，并兼容原厂活体枪机/抛壳窗与全部 7 槽改造件。

## 1. 制作脚本与流程（按顺序执行可 100% 复现）
1. `build_firelance_r25_master.py`：Blender 5.1 圆弧光滑高精度建模（3 材质槽 × CONCAVE 4K UV 压榨打包；左置 64 段圆环六栓红铜熔炉红晶镜、右侧 100% 让位原厂 AKM 抛壳窗/钢枪机/拉机柄/保险杆、骑士锥锋多面棱切护手锥与真 3D 内凹红铜散热格栅、3.16 cm 平切六角重炮管、双槽红铜前环与红铜枪口冠）。
2. `bake_firelance_r25_4k_masks.py`：RTX 3080 Ti OptiX Cycles 烘焙 3 套 4096×4096 几何遮罩（`AO / CURV / MATID / POS / NRM`，共 15 张 16-bit/8-bit 源图）。
3. `compose_firelance_r25_4k_pbr.py`：合成 3 套 × 10 张 4K 全流程 PBR 源图（归档至 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\R25_VamplateLance\Textures_4K_Full\`）与 10 张 UE 5.8 运行时 4K 贴图（`BaseColor / NormalDX / ORM` + Set3 `Emissive`）。
4. `finalize_r25_master_pbr_and_qa.py`：从 `Exterior` 精确克隆共享 4K UV 生成 `OpticClear`（0 MB 额外显存）、绑定 4K 贴图保存母版 `AKM_FireLance_R25_Master.blend`、导出双 FBX 并渲染 Cycles AgX 4K 质检图。
5. `render_gunsmith_medallion_r25.py`：渲染透明正交 `SM_AKM_FireLance_R25_Exterior` 剪影并合成改枪台 `1254×1254` 传说红黑圆框徽章（`FramedFirearms`）及 `512×512` 裸图。
6. `import_firelance_r25_ue.py`：先对旧 R23 正式资产与图标做 SHA-256 备份并生成一键回退脚本 `restore_r23_firelance.ps1`，再无头导入 10 张 4K 贴图、构建 3 个 `WeaponWetness` SM6 PBR 材质、替换 `/R6/SM_AKM_RedRidge_Exterior` 与 `/R19/SM_AKM_RedRidge_OpticClear`（4 级 Non-Nanite LOD、零碰撞、精确 3 挂点、移除旧 `RR_VisualStockRoof`）及导入改枪台徽章 `.uasset`。
7. `audit_firelance_r25_cold_reload.py`：独立 `-NullRHI` 冷重载核验全部网格、LOD、挂点、材质、4K 贴图、UI 徽章与 `DefaultGame.ini` AlwaysCook。

## 2. 正式 UE 5.8 资产与 F 盘归档位置
- **UE 5.8 正式资产**：
  - `/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior`（4-LOD Non-Nanite，Raised Irons）
  - `/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear`（4-LOD Non-Nanite，Folded Irons，共享 4K UV）
  - `/Game/Weapons/AKMIronSturgeon/R25/Textures/T_FL_R25_*`（10 张 4096×4096 PBR 贴图）
  - `/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_{Carapace,VamplateBarrel,CopperRuby}`（含 `WeaponWetness` 与 `used_with_static_lighting=True`）
  - `/Game/ColdSteelData/AttachmentIcons20260913/{,FramedFirearms}/ue_akm_receiver_iron_sturgeon_red_ridge`
- **F 盘制作母版与 4K 全流程源图**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\R25_VamplateLance\`
- **F 盘改前 R23 SHA-256 备份与一键回退**：`F:\FPSGAMEData\ArtProduction\AKMIronSturgeon\R25_VamplateLance\Backup_BeforeR25\restore_r23_firelance.ps1`
- **F 盘审片图集**：`F:\FPSGAMEData\ArtReviews\AKMIronSturgeon\R25_VamplateLance_20261223\`

## 3. 编辑器关闭后的收尾编译与成品图标批命令
当 `UnrealEditor` / `LiveCodingConsole` 关闭后，执行以下两行即可完成 `FPSGAMEEditor` DLL 编译及含原生后托在内的最终背包成品图标刷新：
```powershell
& "E:\Program Files (x86)\UE_5.8\Engine\Build\BatchFiles\Build.bat" FPSGAMEEditor Win64 Development "D:\FPS3D\FPSGAME\FPSGAME.uproject" -WaitMutex -FromMsBuild
& "E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:\FPS3D\FPSGAME\FPSGAME.uproject" -run=ColdSteelWeaponIconCatalog "-BatchFile=D:\FPS3D\FPSGAME\Work\AKMFireLanceR25_20261223\d3d12_qa_batch.txt" -AllowCommandletRendering -d3d12 -NoSplash -NoSound -Unattended -NOP4
```
