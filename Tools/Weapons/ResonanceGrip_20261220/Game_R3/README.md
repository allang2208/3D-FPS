# 人体工学握把 / 原共振二代（`angled_foregrip` · HRX-8M / HRX-8M-C）Game R3 全 16 枪（30 枪身）接入与回滚说明

> 所有正式资产均发布到新建非破坏目录 `/Game/Weapons/ResonanceGrip_20261220/`（物理路径 `F:\FPSGAMEData\Content\Weapons\ResonanceGrip_20261220\`）。全部旧版 `/Game/Weapons/ResonanceGrip20260913/FourFingerR2/*` 及 `/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_*_angled` `.uasset` **原位保留零删除**，支持瞬时无损回滚。

## 1. 正式资产清单（共 23 个 `.uasset` 包）
- **3 张 4K 贴图**（`/Game/Weapons/ResonanceGrip_20261220/Textures/`）：`T_HRX8M_ErgonomicGrip_BaseColor_4K`、`T_HRX8M_ErgonomicGrip_NormalDX_4K`、`T_HRX8M_ErgonomicGrip_ORM_4K`
- **1 套单槽 SM6 PBR 材质**（`/Game/Weapons/ResonanceGrip_20261220/Materials/`）：`M_HRX8M_ErgonomicGrip`
- **19 份显式 3-LOD Non-Nanite 静态网格**（`/Game/Weapons/ResonanceGrip_20261220/Meshes/`，屏占比 `[1.0, 0.068, 0.024]`，单材质槽 / 1 Draw Call）：
  - **12 份标准长款 `HRX-8M`（`153.85 mm`，后置正圆 QD）**：`SM_HRX8M_M4`、`SM_HRX8M_QBZ191`、`SM_HRX8M_HK416`、`SM_HRX8M_RSH12`、`SM_HRX8M_ASH12`、`SM_HRX8M_ASH12_G1`、`SM_HRX8M_ASH12_G2`、`SM_HRX8M_M16_R3_0`、`SM_HRX8M_M16_R3_1`、`SM_HRX8M_M16_R3_2`、`SM_HRX8M_Super90`、`SM_HRX8M_M870`
  - **7 份紧凑前置 QD 款 `HRX-8M-C`（`129.57 mm`，零弹匣侵入 & 全员 0 手套重叠）**：`SM_HRX8M_AKM`（Factory/RedRidge/BlackFalcon）、`SM_HRX8M_A762`（Factory/EMRail/Amethyst）、`SM_HRX8M_SVD`（SVD + SVCh 双手同验 0 重叠）、`SM_HRX8M_M249`、`SM_HRX8M_PKM`、`SM_HRX8M_LMG201`（下桥平滑下延 `-12 mm`）、`SM_HRX8M_Saiga12K`

## 2. C++ 与打包接入点
- `Source/FPSGAME/Weapons/ResonanceGripAssets.h`：集中声明根目录、单材质路径与 19 份网格键名。
- `Source/FPSGAME/Weapons/ResonanceData.inl`：更新全 30 枪身 `Stations[]` 的 `Package` 与 `Model`（自动同步 1P `ResonanceGrip::Seat()`、3P 联机快照、`FResonanceSupport` 四指穿孔手势识别、`ColdSteelIconResources.cpp`、`Saiga12KNetworkAudit.cpp` 与 `M870PresentationWireAudit.cpp`）。
- `Source/FPSGAME/Weapons/{M16DirectFit.h, ASH12DirectFit.h, AKMAttachmentVisual.h, QBZ191Attachments.h, M4AngledForegrip.cpp}` & `UI/ColdSteelIconResources.cpp`：统一初始加载与回退路径至 `/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_*`，消除切换/图标棚拍时冗余加载旧版 112k 面 Meshy 资源。
- `Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp`：修复 `M16A2` `else if` 跳过 `ResonanceGrip::MeshPath` 预加载的隐患。
- `Source/FPSGAME/Characters/FPSBodyAssetPreloader.cpp` & `Config/DefaultGame.ini`：登记 `/Game/Weapons/ResonanceGrip_20261220/` 预加载与 `DirectoriesToAlwaysCook`。
- `Source/FPSGAME/Development/RedLaserFinish.inl` & `UI/ColdSteelWeaponIconCatalogCommandlet.cpp`：新增 `-FinishResonanceGrip` 切线基锁紧入口。

## 3. 恢复与回滚方法
1. 归档补丁与回执位于 `F:\FPSGAMEData\ArtProduction\ResonanceGrip_20261220\Game_R3\Release\HRX8M_Game_R3.patch` 与 `..\published.json`。
2. 如需瞬时回滚至旧版 `FourFingerR2` + `M16_R3`：
   ```powershell
   git -C D:\FPS3D\FPSGAME apply -R "F:\FPSGAMEData\ArtProduction\ResonanceGrip_20261220\Game_R3\Release\HRX8M_Game_R3.patch"
   Remove-Item "D:\FPS3D\FPSGAME\Source\FPSGAME\Weapons\ResonanceGripAssets.h"
   # 可选移出 F:\FPSGAMEData\Content\Weapons\ResonanceGrip_20261220，旧版 FourFingerR2 / M16_R3 均原位完好
   ```
   随后增量编译 `FPSGAMEEditor` 即可恢复原状。
