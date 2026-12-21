# Universal Suppressors & Legendary VEX-30M Heavy — Model R2 (4K PBR Production)

## Asset Roles
1. **`NT4-S`** (`suppressor` / `true` — 消音器, replaces legacy `suppressor`): `191.0 × Ø41.0 mm`, parkerized welded ordnance steel tube, 5 laser weld ribs, 6-prong flash crown, 24 mm hex QD mount & stainless gate.
2. **`KESTREL-9K`** (`tactical_suppressor` — 战术消音器, replaces legacy `tactical_suppressor`): `190.2 × Ø37.6 mm`, high-poly 3D helical diamond diagonal-knurl baked into 4K NormalDX/AO/BaseColor/Roughness, gunmetal armor bands, scalloped QD collar & bright steel spring latch.
3. **`VEX-30M Heavy`** (NEW Legendary Universal Suppressor **「重型 VEX 消音器」**; keeps legacy `multi_caliber_suppressor` untouched!): `204.0 × Ø43.2 mm`, heavy Ti-6Al-4V octagonal core, interlocking DLC slotted armor shroud + TiN axial rails, forward side thermal bleed vents exposing burnt-titanium inner diffuser, 12-port Flow-Through open muzzle with burnt-titanium vortex fins, champagne-TiN 6-hole HUB ring & 12-facet lock nut.

## Production Source Locations (F: Drive)
- **High-Poly CAD**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\Suppressors_High.blend`
- **3-LOD 4K PBR Master**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\Suppressors_Master.blend`
- **14-Weapon Fitted Library & Manifest**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\Suppressors_Fitted.blend` & `Suppressors_manifest.json`
- **4K PBR Textures (30 files, 10 maps × 3 suppressors)**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\Textures\`
- **3-LOD FBX Exports (30 meshes × 3 LODs = 90 FBX)**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\FBX\`
- **Cycles 4K PBR QA Plates**: `F:\FPSGAMEData\ArtReviews\Weapons\Suppressors_20261220\Model_R2_4K\`

## Pipeline Scripts (`Tools/Weapons/Suppressors_20261220/Model_R2/`)
- `sup_high_low.py` → `sup_uv.py` → `sup_tangents.py` → `sup_bake.py` → `sup_master.py` → `sup_fitted.py` → `sup_render_qa.py` + `sup_compose_qa.py`
