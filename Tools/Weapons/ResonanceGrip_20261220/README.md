# Ergonomic Resonance Foregrip (`angled_foregrip` · `HRX-8M`) — Concept R1

## Existing Asset Audit (`gunsmith.json` & `ResonancePose_20261220`)
- **Single attachment item & single base model**: `angled_foregrip` (currently named **「人体工学握把」**, formerly **「共振二代前握把」**; stats: `暴击伤害 +5% / 后坐力 -10% / 稳定性 +15% / 开镜耗时 +10%`).
- **Active scope**: **16 weapons / 30 weapon bodies** (17 `FourFingerR2` meshes + 3 `M16_R3` meshes = 20 mesh assets):
  - Standard-length group (`155.4 mm`, 8 weapons): `M4A1` (3), `HK416` (3), `QBZ-191` (3), `ASH-12` (3), `M16A2` (3), `RSh-12`, `Super 90`, `M870`.
  - Compact-length group (`129.8 mm`, legacy non-uniform `0.835×` lengthwise squash of the same base mesh, 8 weapons): `AKM` (3), `A762` (3), `SVD`, `SVCh`, `M249`, `PKM`, `LMG201` (`-12 mm` lowered bottom bar), `Saiga-12K`.
- **Legacy flaws**: 112k–121k-tri Meshy scan with wavy organic surfaces, melted fake fastener dimples, uniform matte-gray shader, non-uniformly squashed oval QD boss on compact guns, and zero grip texture or industrial markings.

## `HRX-8M` Upgraded Design & Exact 1:1 Four-Finger Compatibility
- **Exact canonical bounds**: `154.90 × 28.30 × 134.60 mm` (strictly nested inside legacy un-canted `155.36 × 29.27 × 134.94 mm`).
- **4-Finger `BVHTree` Clearance Audit**: `0 / 11,713` overlapping gloved-hand tris & `0 / 18,543` overlapping bare-hand tris (100% compatible with existing 30-body `FResonanceSupport` procedural 4-finger pose & release trajectories).
- **Key modules**:
  1. 155.4 mm Split MIL-STD-1913 Billet Picatinny Spine + Floating Satin Titanium Clamp Jaw + 2 Hardened DLC Recoil Cross-Lugs + 3 Stainless Torx T25 Bolts.
  2. Rear Cantilevered Thumb-Arch & 360° 4-Lug Stainless QD Sling Cup with 8-Notch Satin Ordnance Bronze Retaining Bezel.
  3. All-Quad Chamfered 7075-T6 Skeletonized Exo-Frame with CNC Lightening Channels & Flush Torx T15 Frame Pins.
  4. Dual Micro-Fluted Ordnance Bronze Harmonic Counter-Mass Damping Inserts (Upper Shoulder & Lower Bridge).
  5. 5-Tooth Machined Front Barricade-Stop Nose + Stepped Titanium Cheek Plates + Lower Index Steps.
  6. 20.8° Angled Matte Nylon-66 Ergonomic Grip Overmold + Recessed 3D Micro-Diamond Grip Panels + CNC Collar Straps + 7 Rear Palm Traction Ribs.
  7. Replaceable Beveled Dark-DLC Barricade Skid Pad + Custom Industrial Cut-Stencil Markings (`/// HRX-8M`, `EXO-7075`, `QD`, `MIL-STD-1913`, `T25 3.5NM`, `CF-PA66`).

## Paths
- **Editable Concept Source (F:)**: `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Concept_R1\HRX8M_concept.blend`
- **4 Studio Review Plates (F:)**: `F:\FPSGAMEData\ArtReviews\Weapons\ResonanceGrip_20261220\Concept_R1\ERG_0{1..4}_*.png`
- **Scripts (D:)**: `Tools/Weapons/ResonanceGrip_20261220/{build_concept.py, render_concept.py, compose_concept.py}`
