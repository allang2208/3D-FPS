"""Compose Vertical Foregrips Duo (VGR-90S & SVF-4K) Model R2 4K PBR QA Overview & 2-Set 4K UV/PBR Atlas Proof."""
import json, sys
from pathlib import Path
import cv2, numpy as np

dst, work, review = (Path(p).resolve() for p in sys.argv[1:4])
review.mkdir(parents=True, exist_ok=True)
ms = json.loads((work / 'master_summary.json').read_text(encoding='utf-8'))
uvs = json.loads((work / 'uv_stats.json').read_text(encoding='utf-8'))

vm, sm = ms['vgr90s'], ms['svf4k']
vu, su = uvs['slot0'], uvs['slot1']

shots = [
    ('qa_01_Duo_Port.png',     '01  Game-Ready LOD0 Port Duo: VGR-90S (L) & SVF-4K (R) [4K PBR]'),
    ('qa_02_Duo_Stbd.png',     '02  Game-Ready LOD0 Starboard Duo: VGR-90S (L) & SVF-4K (R)'),
    ('qa_03_Mac_VGR_Port.png', '03  VGR-90S Macro: /// VGR-90S, QD Lever, Bronze Collar & 4K Waffle'),
    ('qa_04_Mac_VGR_Stbd.png', '04  VGR-90S Macro: MIL-STD-1913 / HD-7075, Star-Nut & 384t Waffle'),
    ('qa_05_Mac_SVF_Port.png', '05  SVF-4K Macro: /// SVF-4K, POLY-7075 & 4K Micro-Diamond Panel'),
    ('qa_06_Mac_SVF_Stbd.png', '06  SVF-4K Macro: MIL-STD-1913 / T25 3.5NM & Baked Torx T25 Stars'),
]
panels = []
for fn, lab in shots:
    im = cv2.imread(str(work / fn))
    cv2.rectangle(im, (0, 0), (im.shape[1], 44), (16, 20, 25), -1)
    cv2.putText(im, lab, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.74, (220, 232, 245), 2, cv2.LINE_AA)
    panels.append(im)

# Bottom full-width LOD Chain strip (native 2400x640, zero crop or stretch!)
lod_raw = cv2.imread(str(work / 'qa_07_LOD_Chains.png'))
W_grid = panels[0].shape[1] * 2
lod_strip = cv2.resize(lod_raw, (W_grid, int(round(lod_raw.shape[0] * W_grid / lod_raw.shape[1]))), interpolation=cv2.INTER_AREA)
cv2.rectangle(lod_strip, (0, 0), (W_grid, 44), (16, 20, 25), -1)
lod_lab = (f"07  Full 3-LOD Chains (Left -> Right): "
           f"VGR-90S [{vm['lod0_tris']}t / {vm['lod1_tris']}t / {vm['lod2_tris']}t]   |   "
           f"SVF-4K [{sm['lod0_tris']}t / {sm['lod1_tris']}t / {sm['lod2_tris']}t]")
cv2.putText(lod_strip, lod_lab, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (220, 232, 245), 2, cv2.LINE_AA)

header_bar = np.full((58, W_grid, 3), (12, 15, 19), dtype=np.uint8)
hdr = (f"Vertical Foregrips Duo Model R2 4K PBR QA  |  "
       f"VGR-90S: {vm['lod0_tris']}t ({vu['util_pct']}% UV, {vu['px_per_mm']} px/mm)  |  "
       f"SVF-4K: {sm['lod0_tris']}t ({su['util_pct']}% UV, {su['px_per_mm']} px/mm)")
cv2.putText(header_bar, hdr, (22, 39), cv2.FONT_HERSHEY_SIMPLEX, 0.84, (240, 246, 252), 2, cv2.LINE_AA)

grid = np.vstack([
    header_bar,
    np.hstack([panels[0], panels[1]]),
    np.hstack([panels[2], panels[3]]),
    np.hstack([panels[4], panels[5]]),
    lod_strip,
])
ov_path = review / 'VG_R2_00_PBR_Overview.png'
cv2.imwrite(str(ov_path), grid)

# 2x4 4K UV + BaseColor + NormalDX + ORM Atlas Proof (Row 0 = VGR-90S, Row 1 = SVF-4K)
def tile(im, title):
    t = cv2.resize(im, (768, 768), interpolation=cv2.INTER_AREA)
    cv2.rectangle(t, (0, 0), (768, 38), (14, 18, 23), -1)
    cv2.putText(t, title, (14, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (232, 240, 248), 2, cv2.LINE_AA)
    return t

rows = []
for slot_id, pref, tag in [
    (0, 'VGR90S_VerticalGrip', 'VGR-90S'),
    (1, 'SVF4K_TacticalGrip',  'SVF-4K'),
]:
    u_img = cv2.resize(cv2.imread(str(work / f'uv_slot{slot_id}.png')), (768, 768), interpolation=cv2.INTER_AREA)
    bc    = tile(cv2.imread(str(dst / f'Textures/T_{pref}_BaseColor_4K.png')), f'{tag} BaseColor_4K (sRGB)')
    nrm   = tile(cv2.imread(str(dst / f'Textures/T_{pref}_NormalDX_4K.png')),  f'{tag} NormalDX_4K (UE -Y)')
    orm   = tile(cv2.imread(str(dst / f'Textures/T_{pref}_ORM_4K.png')),       f'{tag} ORM_4K (R=AO G=Rgh B=Met)')
    rows.append(np.hstack([u_img, bc, nrm, orm]))

atlas = np.vstack(rows)
at_path = review / 'VG_R2_01_UV_PBR_Atlas.png'
cv2.imwrite(str(at_path), atlas)
print(f'VG_QA_COMPOSE_DONE -> {ov_path} & {at_path}', flush=True)
