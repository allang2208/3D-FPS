# 45° Canted Foregrip (`canted_foregrip` · KAG-45M) — Model R2 (4K PBR Game-Ready Asset)

## Outputs (F: Official Production & Review Storage)
- **Master 3-LOD Blend**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2\KAG45M_Master.blend`
- **High-Poly Bake Source**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2\KAG45M_High.blend`
- **3-LOD FBX Exports**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2\FBX\SM_KAG45M_LOD{0,1,2}.fbx`
- **10 × 4K PBR Texture Suite**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2\Textures\T_KAG45M_CantedGrip_*_4K.png` (`BaseColor`, `NormalGL`, `NormalDX`, `ORM`, `AO`, `Roughness`, `Metallic`, `Height16`, `ShellMask`, `MaterialID`)
- **4K PBR & UV QA Plates**: `F:\FPSGAMEData\ArtReviews\Weapons\CantedGrip_20261220\Model_R2_4K\CG_R2_00_PBR_Overview.png` & `CG_R2_01_UV_PBR_Atlas.png`

## Rebuild Order (D: Scripts)
1. `cg_high_low.py` (Blender 5.1) -> High-poly & clean Low-poly LOD0 meshes
2. `cg_uv.py` (Python + scipy/cv2) -> 45-deg local-space + world-space 4K UV packing (`4096x3840` + `256px` adapter strip)
3. `cg_tangents.py` (Blender 5.1) -> Exact MikkTSpace tangent frames
4. `cg_bake.py` (Python + embreex/numba) -> 4K PBR 10-map ray-traced bake
5. `cg_master.py` (Blender 5.1) -> 3-LOD Master `.blend` & UE-ready FBXs
6. `cg_render_qa.py` (Blender 5.1) + `cg_compose_qa.py` (Python) -> 6-panel Cycles 4K PBR QA & UV/PBR Atlas
