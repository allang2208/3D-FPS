"""Compose Suppressors Model R2 4K PBR 6-Panel QA Overview & 3-Set 4K UV/PBR Atlas Proof."""
import json, sys
from pathlib import Path
import cv2, numpy as np

dst, work, review = (Path(p).resolve() for p in sys.argv[1:4])
review.mkdir(parents=True, exist_ok=True)

shots = [
    ('qa_01_Trio_Hero.png',       '01  Low-Poly LOD0 4K PBR Trio (NT4-S / KESTREL-9K / VEX-30M Heavy)'),
    ('qa_06_MuzzleFaces.png',     '02  Muzzle Crowns (6-Prong / 4-Vane Swirl / 12-Port Flow-Through)'),
    ('qa_02_NT4S_Macro.png',      '03  NT4-S (4K Baked Stencil + Weld Ribs + 6-Prong Crown)'),
    ('qa_03_KESTREL9K_Macro.png', '04  KESTREL-9K (4K Baked 3D Diamond Knurl + Stencil + QD Latch)'),
    ('qa_04_VEX30M_Front.png',    '05  VEX-30M Heavy (Legendary Flow-Through + Side Thermal Bleed)'),
    ('qa_05_VEX30M_Rear.png',     '06  VEX-30M Heavy (TiN HUB Collar + 45deg Ti Bevel Stencil)'),
]
panels = []
for fn, lab in shots:
    im = cv2.imread(str(work / fn))
    cv2.rectangle(im, (0, 0), (im.shape[1], 44), (16, 20, 25), -1)
    cv2.putText(im, lab, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.82, (220, 232, 245), 2, cv2.LINE_AA)
    panels.append(im)

grid = np.vstack([
    np.hstack([panels[0], panels[1]]),
    np.hstack([panels[2], panels[3]]),
    np.hstack([panels[4], panels[5]]),
])
cv2.rectangle(grid, (0, 0), (grid.shape[1], 56), (12, 15, 19), -1)
ms = json.loads((work / 'master_summary.json').read_text(encoding='utf-8'))
uvs = json.loads((work / 'uv_stats.json').read_text(encoding='utf-8'))
hdr = (f"Suppressors Model R2 4K PBR QA | "
       f"NT4-S ({ms['NT4S']['lod0_tris']}t, UV {uvs['slot0']['util_pct']}%) | "
       f"KESTREL-9K ({ms['KESTREL9K']['lod0_tris']}t, UV {uvs['slot1']['util_pct']}%) | "
       f"VEX-30M Heavy ({ms['VEX30M']['lod0_tris']}t, UV {uvs['slot2']['util_pct']}%)")
cv2.putText(grid, hdr, (22, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.92, (240, 246, 252), 2, cv2.LINE_AA)
ov_path = review / 'SUP_R2_00_PBR_Overview.png'
cv2.imwrite(str(ov_path), grid)

# 3-Set UV + BaseColor + NormalDX 4K Atlas Proof
rows = []
for idx, pref in enumerate(('NT4S_Suppressor', 'KESTREL9K_Suppressor', 'VEX30M_Heavy')):
    u = cv2.resize(cv2.imread(str(work / f'uv_slot{idx}.png')), (960, 960))
    bc = cv2.resize(cv2.imread(str(dst / f'Textures/T_{pref}_BaseColor_4K.png')), (960, 960))
    nm = cv2.resize(cv2.imread(str(dst / f'Textures/T_{pref}_NormalDX_4K.png')), (960, 960))
    rows.append(np.hstack([u, bc, nm]))
atlas = np.vstack(rows)
at_path = review / 'SUP_R2_01_UV_PBR_Atlas.png'
cv2.imwrite(str(at_path), atlas)
print(f'SUP_QA_COMPOSE_DONE -> {ov_path} & {at_path}', flush=True)
