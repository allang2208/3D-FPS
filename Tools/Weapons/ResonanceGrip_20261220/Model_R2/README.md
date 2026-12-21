# 人体工学握把 / 原共振二代（`angled_foregrip` · HRX-8M & HRX-8M-C）Model R2 4K PBR 制作与重建说明

> 遵循项目存储规则：`D:\FPS3D\FPSGAME\Tools\Weapons\ResonanceGrip_20261220\Model_R2\` 仅放脚本与说明；所有 Blender 源工程、FBX 与 4K 贴图均落盘 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Model_R2\`；审图落盘 `F:\FPSGAMEData\ArtReviews\Weapons\ResonanceGrip_20261220\Model_R2_4K\`。

## 1. 成品摘要
- **旗舰标准款 `HRX-8M`（`153.85 × 25.90 × 134.60 mm`）**：覆盖 12 份标准长导轨网格（`M4 / QBZ191 / HK416 / RSH12 / ASH12 / ASH12_G1 / ASH12_G2 / M16_R3_{0,1,2} / Super90 / M870`），`LOD0 7,624t / LOD1 3,506t / LOD2 1,906t`（较旧版 `112,466t` Meshy 减面 `-93.2%`），Blender `BVHTree` 四指手套（`0 / 11,713`）与裸手（`0 / 18,543`）零重叠。
- **紧凑前置 QD 款 `HRX-8M-C`（`129.57 × 25.90 × 134.60 mm`）**：覆盖 7 份俄系/机枪/霰弹短轨网格（`AKM / A762 / SVD+SVCh / M249 / PKM / LMG201 / Saiga12K`），`LOD0 7,632t / LOD1 3,510t / LOD2 1,908t`。保留 100% 原始无缩放 20.8° 握柄与四指穿孔窗口、零后置悬挑（零侵入 AKM/Saiga-12K/SVCh 弹匣），并将 100% 正圆形 QD 座整体前移至导轨鼻端（消除旧版 `0.835×` 椭圆压扁）。
- **单 Draw Call 4K PBR 图集**：双款共用唯一 4K 材质 `M_HRX8M_ErgonomicGrip`（`4096×4096`，有效区 `4096×3840` 利用率 `76.13% / 11.58 px/mm`，顶部保留 `256 px` `y ≥ 3840` 暗色阳极 CNC 带供各枪护木/皮轨适配器零额外 Draw Call 复贴）。
- **10 张全流程 4K 贴图**（`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Model_R2\Textures\`）：`BaseColor`、`NormalGL`、`NormalDX`、`ORM`、`AO`、`Roughness`、`Metallic`、`Height16`、`ShellMask`、`MaterialID`。

## 2. 一键重建管线
```powershell
$env:PYTHONPATH = 'F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py'
$BL   = 'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'
$TOOL = 'D:\FPS3D\FPSGAME\Tools\Weapons\ResonanceGrip_20261220\Model_R2'
$DST  = 'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Model_R2'
$WORK = 'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Model_R2'
$REV  = 'F:\FPSGAMEData\ArtReviews\Weapons\ResonanceGrip_20261220\Model_R2_4K'

& $BL --background --factory-startup --python "$TOOL\rg_high_low.py" -- $DST $WORK
python "$TOOL\rg_uv.py" $DST $WORK
& $BL --background --factory-startup --python "$TOOL\rg_tangents.py" -- $DST $WORK
python "$TOOL\rg_bake.py" $DST $WORK
& $BL --background --factory-startup --python "$TOOL\rg_master.py" -- $DST $WORK
& $BL --background --factory-startup --python "$TOOL\rg_render_qa.py" -- $DST $WORK
python "$TOOL\rg_compose_qa.py" $DST $WORK $REV
& $BL --background --factory-startup --python "$TOOL\rg_compact_master.py" -- $DST $WORK $REV
```
