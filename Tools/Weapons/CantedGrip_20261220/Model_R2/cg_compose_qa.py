"""Compose KAG-45M Model R2 4K PBR 6-Panel QA Overview & 4K UV/PBR Atlas Proof."""
import json, sys
from pathlib import Path
import cv2, numpy as np

dst, work, review = (Path(p).resolve() for p in sys.argv[1:4])
review.mkdir(parents=True, exist_ok=True)
ms = json.loads((work / 'master_summary.json').read_text(encoding='utf-8'))
uvs = json.loads((work / 'uv_stats.json').read_text(encoding='utf-8'))

shots = [
    ('qa_01_Hero_Port.png', '01  Game-Ready LOD0 Port Hero (4K PBR Single Draw Call)'),
    ('qa_02_Hero_Stbd.png', '02  Game-Ready LOD0 Starboard Hero (Two-Piece Clamp & T25 Bolts)'),
    ('qa_03_Mac_Clamp.png', '03  Macro: Baked MIL-STD-1913 / T25 3.5NM & Torx Star Sockets'),
    ('qa_04_Mac_Cheek.png', '04  Macro: Baked /// KAG-45M Plaque, 7075-T6 & 45D CANT Cheek'),
    ('qa_05_Mac_Knurl.png', '05  Macro: 4K Baked 3D Diamond Polymer (384-tri Low Sleeve) & Rings'),
    ('qa_06_LOD_Trio.png',  f"06  LOD Chain Proof: LOD0 ({ms['lod0_tris']}t) / LOD1 ({ms['lod1_tris']}t) / LOD2 ({ms['lod2_tris']}t)"),
]
panels = []
for fn, lab in shots:
    im = cv2.imread(str(work / fn))
    cv2.rectangle(im, (0, 0), (im.shape[1], 44), (16, 20, 25), -1)
    cv2.putText(im, lab, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (220, 232, 245), 2, cv2.LINE_AA)
    panels.append(im)

grid = np.vstack([
    np.hstack([panels[0], panels[1]]),
    np.hstack([panels[2], panels[3]]),
    np.hstack([panels[4], panels[5]]),
])
cv2.rectangle(grid, (0, 0), (grid.shape[1], 56), (12, 15, 19), -1)
sz = [round(v, 2) for v in ms['size_mm']]
hdr = (f"KAG-45M Canted Foregrip Model R2 4K PBR QA  |  "
       f"LOD0 {ms['lod0_tris']}t / LOD1 {ms['lod1_tris']}t / LOD2 {ms['lod2_tris']}t  |  "
       f"UV Fill {uvs['util_pct']}% ({uvs['px_per_mm']} px/mm)  |  Size {sz} mm")
cv2.putText(grid, hdr, (22, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.88, (240, 246, 252), 2, cv2.LINE_AA)
ov_path = review / 'CG_R2_00_PBR_Overview.png'
cv2.imwrite(str(ov_path), grid)

# 2x2 4K UV + BaseColor + NormalDX + ORM Atlas Proof
pref = 'KAG45M_CantedGrip'
def tile(im, title):
    t = cv2.resize(im, (1024, 1024))
    cv2.rectangle(t, (0, 0), (1024, 44), (14, 18, 23), -1)
    cv2.putText(t, title, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.80, (232, 240, 248), 2, cv2.LINE_AA)
    return t

u_img = cv2.resize(cv2.imread(str(work / 'uv_kag45m.png')), (1024, 1024))
bc    = tile(cv2.imread(str(dst / f'Textures/T_{pref}_BaseColor_4K.png')), 'T_KAG45M_CantedGrip_BaseColor_4K (sRGB)')
nrm   = tile(cv2.imread(str(dst / f'Textures/T_{pref}_NormalDX_4K.png')),  'T_KAG45M_CantedGrip_NormalDX_4K (UE DirectX -Y)')
orm   = tile(cv2.imread(str(dst / f'Textures/T_{pref}_ORM_4K.png')),       'T_KAG45M_CantedGrip_ORM_4K (R=AO G=Rough B=Metal)')

atlas = np.vstack([np.hstack([u_img, bc]), np.hstack([nrm, orm])])
at_path = review / 'CG_R2_01_UV_PBR_Atlas.png'
cv2.imwrite(str(at_path), atlas)
print(f'CG_QA_COMPOSE_DONE -> {ov_path} & {at_path}', flush=True)
