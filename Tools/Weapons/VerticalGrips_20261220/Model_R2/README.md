# Vertical Foregrips Duo (`VGR-90S` & `SVF-4K`) — Model R2 (4K PBR Game-Ready Asset Pipeline)

Reproducible Blender 5.1 + Embree/Numba 4K PBR authoring pipeline producing two independent 1-draw-call vertical foregrip assets matching legacy UE 5.8 hand-pose envelopes 1:1 (`VG_M4` & `TVG_M4`).

## Assets
- **Slot 0 — `VGR-90S`** (`vertical_foregrip` · 垂直握把): `36.00 × 32.76 × 103.30 mm` (`Z ∈ [-102.6, +0.7] mm`), Heavy Straight-Tube QD Mil-Spec Grip, 10 × 4K PBR textures (`T_VGR90S_VerticalGrip_*_4K.png`), 3 explicit LODs (`SM_VGR90S_LOD{0,1,2}.fbx`).
- **Slot 1 — `SVF-4K`** (`tactical_vertical_foregrip` · 战术垂直握把): `50.80 × 30.48 × 107.75 mm` (`Z ∈ [-103.4, +4.35] mm`), Pinched-Neck Quick-ADS Tactical Grip, 10 × 4K PBR textures (`T_SVF4K_TacticalGrip_*_4K.png`), 3 explicit LODs (`SM_SVF4K_LOD{0,1,2}.fbx`).

## Execution Order
```powershell
$BLENDER = 'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'
$DST     = 'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2'
$WORK    = 'D:\FPS3D\FPSGAME\Work\VerticalGrips_20261220\Model_R2'
$REV     = 'F:\FPSGAMEData\ArtReviews\Weapons\VerticalGrips_20261220\Model_R2_4K'
$TOOLS   = 'D:\FPS3D\FPSGAME\Tools\Weapons\VerticalGrips_20261220\Model_R2'
$env:PYTHONPATH = 'F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py'

& $BLENDER -b --factory-startup --python "$TOOLS\vg_high_low.py" -- $DST $WORK
python "$TOOLS\vg_uv.py" $DST $WORK
& $BLENDER -b --factory-startup --python "$TOOLS\vg_tangents.py" -- $DST $WORK
python "$TOOLS\vg_bake.py" $DST $WORK
& $BLENDER -b --factory-startup --python "$TOOLS\vg_master.py" -- $DST $WORK
& $BLENDER -b --factory-startup --python "$TOOLS\vg_render_qa.py" -- $DST $WORK
python "$TOOLS\vg_compose_qa.py" $DST $WORK $REV
```

## Outputs
- Source assets (`F:`): `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2\` (`VerticalGrips_High.blend`, `VerticalGrips_Master.blend`, `FBX/`, `Textures/`).
- Review plates (`F:`): `F:\FPSGAMEData\ArtReviews\Weapons\VerticalGrips_20261220\Model_R2_4K\` (`VG_R2_00_PBR_Overview.png`, `VG_R2_01_UV_PBR_Atlas.png`).
- Intermediates (`D:`): `D:\FPS3D\FPSGAME\Work\VerticalGrips_20261220\Model_R2\`.
