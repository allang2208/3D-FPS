# PHANTOM-SL（幻影后握把）Model R1 生产工具链与全 12 枪适配说明

- **对应改造件**：`phantom_reargrip`（幻影后握把，方案 A · 7075-T6 五轴 CNC 镂空铝骨架 × 拱形哑光横向防滑纹 G10 侧护片 × 四角防丢 Torx 螺钉 + 30° 绯红阳极定位销 + 独立底座防丢尾盖）
- **覆盖范围**：全 12 支支持枪械（`M4A1`、`HK416`、`M16A2`、`M24` 骨架/碳纤维托专用、`AKM`、`A762`、`Saiga 12K`、`QBZ-191`、`PKM`、`LMG-201`、`M249`、`M4 Super90`），经 20 组实机/传说机匣组合 UE 5.8 D3D12 终验全通。
- **M24 传统托保护**：`/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_phantom_reargrip` 未改动（`m24_traditional_untouched: true`）。

## 脚本清单（`D:\FPS3D\FPSGAME\Tools\Weapons\PhantomRearGripV2_20261224\`）

| 阶段 | 脚本 | 作用 |
|---|---|---|
| Concept R1 / R2 | `phantom_grip_common.py` / `phantom_grip_common_r2.py` / `build_phantom_concept_r{1,2}.py` / `plates_phantom_concept_r{1,2}.py` | 生成获批 Concept R2 四张定稿展板与母本 |
| Model R1 高低模 | `build_phantom_model_r1_hilo.py` | 生成 `high=23,538 / low=7,478` tris 高低模母本（主骨架流形 `non_manifold=0`，4K UV0 利用率 `69.73%` / `13.74 px/mm` / `0` 重叠） |
| 4K PBR 烘焙 | `bake_phantom_model_r1_pbr.py` | Blender 5.1 Cycles Embree 4 烘焙全套 10 张 4K 档案贴图（含双侧世界空间直写激光军规铭文）与低模纯 4K 烘焙 QA 图 |
| 全 12 枪几何适配 | `fit_phantom_all12_blender.py` | 按各枪精确基座/护弓/倾斜面坐标与解析雅可比法线 `(J⁻¹)ᵀ` 批量拟合全 12 枪 UE 厘米 `.bin` 网格与拟合母本 `.blend` |
| 轮廓核验 & 图标 | `verify_fit_and_compose_icons.py` | 输出全 12 枪 YZ/XZ 轮廓校准图并刷新 1024 透明 & 1254 铆钉改枪图标 |
| UE 5.8 无头导入 | `import_phantom_all12_ue5.py` | 导入共享 4K PBR 包 `/Game/Weapons/PhantomRearGripV2_20261224/`（3 张 4K 贴图 + `M_PhantomSL_PBR` / `M_PhantomSL_Hardware` 原生 `WeaponWetness` SM6 材质），原位写回全 12 枪 Non-Nanite 零碰撞 4-LOD 静态网格并更新双图标 `Texture2D` |
| UE 5.8 D3D12 终验 | `qa_phantom_all12_d3d12.py` / `compose_phantom_d3d12_sheets.py` | 独立 UE 5.8 D3D12 实拍全 20 组枪械/传说机匣合装、7 组 3/4 微距与着色器指令门禁（`M_PhantomSL_PBR ps=211` / `M_PhantomSL_Hardware ps=195`） |

## 资产落盘与回滚位置

- **共享 UE 5.8 4K PBR 包**（已写入 `Config/DefaultGame.ini` AlwaysCook）：`/Game/Weapons/PhantomRearGripV2_20261224/{Textures,Materials}`
- **F 盘制作母本、4K 档案贴图与回执**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1\`
  - `PhantomSL_Production_HiLo_Master.blend` / `PhantomSL_All12_Fitted_Master.blend` / `Textures/T_PhantomSL_*_4K.png` / `Meshes/` / `ue_import_receipt.json`
- **F 盘不可变改前备份（SHA-256 清单，12 网格 + 4 图标）**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Backup_BeforeUpgrade\backup-manifest.json`
- **F 盘终验图**：`F:\FPSGAMEData\ArtReviews\Weapons\PhantomRearGripV2_20261224\Model_R1\`
  - `UV_01_PhantomSL_4K.png` / `Sheet1_PhantomSL_All12_{YZ,XZ}.png` / `Sheet1B_PhantomSL_Icon_Comparison.png` / `Sheet2A_D3D12_AR_Bullpup_M24.png` / `Sheet2B_D3D12_AK_LMG_Shotguns.png` / `Sheet2C_D3D12_34_Closeups.png`
- **C++ 联动**：`Source/FPSGAME/Weapons/M4EnergyAccelerator.cpp`（`ResolveRearGripExtensionPath` 新增 `phantom_reargrip` 返回 `nullptr`，取消旧外挂海狸尾延长件防穿模）
