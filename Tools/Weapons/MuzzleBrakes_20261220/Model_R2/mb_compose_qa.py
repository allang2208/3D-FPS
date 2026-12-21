"""Compose Model R2 4K PBR QA Overview & UV/PBR Atlas Proof sheets using system Python OpenCV."""
import json, sys
from pathlib import Path
import cv2, numpy as np

dst, work, review = (Path(p).resolve() for p in sys.argv[1:4])
review.mkdir(parents=True, exist_ok=True)

shots = ['01_Duo_Hero', '02_M73B_Macro', '03_KRS42_Macro', '04_Top_Crown_Rear']
imgs = [cv2.imread(str(work / f'qa_{s}.png')) for s in shots]
grid = np.vstack([np.hstack([imgs[0], imgs[1]]), np.hstack([imgs[2], imgs[3]])])
cv2.rectangle(grid, (0, 0), (grid.shape[1], 56), (14, 17, 21), -1)
ms = json.loads((work / 'master_summary.json').read_text(encoding='utf-8'))
uvs = json.loads((work / 'uv_stats.json').read_text(encoding='utf-8'))
hdr = (f"M7-3B ({ms['M73B']['lod0_tris']} tris, UV {uvs['slot0']['util_pct']}%) & "
       f"KRS-42 ({ms['KRS42']['lod0_tris']} tris, UV {uvs['slot1']['util_pct']}%) | 4K PBR Model R2 Cycles QA")
cv2.putText(grid, hdr, (24, 38), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (235, 240, 246), 2, cv2.LINE_AA)
ov_path = review / 'MB_R2_00_PBR_Overview.png'
cv2.imwrite(str(ov_path), grid)

u0 = cv2.resize(cv2.imread(str(work / 'uv_slot0.png')), (1024, 1024))
u1 = cv2.resize(cv2.imread(str(work / 'uv_slot1.png')), (1024, 1024))
bc0 = cv2.resize(cv2.imread(str(dst / 'Textures/T_M73B_Brake_BaseColor_4K.png')), (1024, 1024))
bc1 = cv2.resize(cv2.imread(str(dst / 'Textures/T_KRS42_Comp_BaseColor_4K.png')), (1024, 1024))
nm0 = cv2.resize(cv2.imread(str(dst / 'Textures/T_M73B_Brake_NormalDX_4K.png')), (1024, 1024))
nm1 = cv2.resize(cv2.imread(str(dst / 'Textures/T_KRS42_Comp_NormalDX_4K.png')), (1024, 1024))
atlas = np.vstack([np.hstack([u0, bc0, nm0]), np.hstack([u1, bc1, nm1])])
at_path = review / 'MB_R2_01_UV_PBR_Atlas.png'
cv2.imwrite(str(at_path), atlas)
print(f'MB_QA_COMPOSE_DONE -> {ov_path} & {at_path}', flush=True)
