# M7-3B & KRS-42 — Model R2 (4K PBR Production & 14-Weapon Muzzle Fitting)

## Asset Locations
- **Editable CAD Source (High-Poly)**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\MuzzleBrakes_High.blend`
- **PBR 3-LOD Master**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\MuzzleBrakes_Master.blend`
- **Fitted 14-Weapon Blend & Manifest**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\MuzzleBrakes_Fitted.blend` & `MuzzleBrakes_manifest.json`
- **4K PBR Textures (20 files, 10 maps × 2 brakes)**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\Textures\`
  - `T_M73B_Brake_{BaseColor,NormalGL,NormalDX,ORM,AO,Roughness,Metallic,Height16,MaterialID,ShellMask}_4K.png`
  - `T_KRS42_Comp_{BaseColor,NormalGL,NormalDX,ORM,AO,Roughness,Metallic,Height16,MaterialID,ShellMask}_4K.png`
- **3-LOD FBX Exports (20 meshes × 3 LODs = 60 FBX)**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\FBX\`
- **Cycles 4K PBR QA Reviews**: `F:\FPSGAMEData\ArtReviews\Weapons\MuzzleBrakes_20261220\Model_R2_4K\`

## Specs & Quality Metrics
- **M7-3B (`brake` — 枪口制退器)**:
  - Canonical Envelope: `78.0 × 32.56 × 30.48 mm` (`1 draw call`, 1 material `M_M73B_Brake`)
  - Triangles: `LOD0 = 7,040` / `LOD1 = 2,956` / `LOD2 = 1,548`
  - UV0 (`4096×3840` + `256px` reserved nitrided adapter strip): `66.70%` fill, `16.98 px/mm` (`~27 px/mm` on hero stencil bevels)
- **KRS-42 (`titanium_brake` — 竞赛制退器)**:
  - Canonical Envelope: `74.5 × 36.84 × 32.00 mm` (`1 draw call`, 1 material `M_KRS42_Comp`)
  - Triangles: `LOD0 = 7,672` / `LOD1 = 3,222` / `LOD2 = 1,686`
  - UV0 (`4096×3840` + `256px` reserved satin-titanium adapter strip): `64.23%` fill, `16.49 px/mm` (`~27 px/mm` on hero titanium bevel)
- **10 Fitted Families Covering All 14 Target Weapons**: `Rifle` (`M4A1/M16A2/A762/SVD/SVCh`), `AKM`, `QBZ191`, `HK416`, `ASH12`, `M24`, `S12K`, `M1911`, `G18`, `PitViper2011` (all verified outward winding `aligned >= 0.98`, exact `Muzzle` & `AimGuide` sockets).

## Rebuild Pipeline
1. `mb_high_low.py` (Blender 5.1) — High/Low CAD + cut-stencil decals
2. `mb_uv.py` (Python) — Multi-set 4K UV + reserved adapter strip
3. `mb_tangents.py` (Blender 5.1) — MikkTSpace tangent basis
4. `mb_bake.py` (Python + Embree + Numba) — 4K PBR baking + 20-spp AO + burnt-titanium heat gradient
5. `mb_master.py` (Blender 5.1) — 3-LOD Master assembly
6. `mb_fitted.py` (Blender 5.1) — 20 weapon-fitted 3-LOD FBXs + bespoke barrel collars
7. `mb_render_qa.py` + `mb_compose_qa.py` — Cycles CPU 4K PBR QA & UV atlas proofs
