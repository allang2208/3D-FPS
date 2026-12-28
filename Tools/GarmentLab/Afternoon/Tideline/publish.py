"""Write the interactive offline motion board and a self-contained recovery record."""
import json,hashlib,os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ['TIDE_REVIEW']);src=Path(os.environ['TIDE_SRC'])
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
html=(here/'deck.html').read_text('utf8')
for label,file in [('METRICS',root/'metrics.json'),('MARKERS',root/'markers.json'),('ORBIT',here/'orbit.js')]:
    html=html.replace('@@'+label+'@@',file.read_text('utf8'))
(root/'Tide_preview.html').write_text(html,'utf8')
d=json.loads((src/'provenance.json').read_bytes())
d.update(selected=None,imported=False,runtime_tested=False,preview='Tide_preview.html',compare='Tide_compare.mp4',
         skeleton='R15 Kaitlin',pose_units='cm, component +Y forward, +Z up',fps=60,
         timing='The video and fitted .npz controls use 144 frames. Do not concatenate the raw 30fps stage segments as the delivery motion.',
         stages=['MotionBricks FP16 inbetweens between original analytic targets','Nonlinear timing, wrist transport and native IK constraints','Eight-step 480 Hz candidate satchel approximation','Headless OpenGL PBR with source skin weights; no UE map, form swap, audio or spell VFX.'],
         resources={'day':'Garments/R15','head':'Heads/R14','game_idle':'Carry05','motion_design':'Tideline/R1'},
         hashes={str(file.relative_to(src)).replace(chr(92),'/'):digest(file)for folder in ('Inputs','Guides','Candidates')for file in sorted((src/folder).glob('*')) if file.is_file()})
for i,item in enumerate(d['candidates']):
    item['fitted_candidate']=item['name']+'.npz'
    item['preview_metrics']=json.loads((root/'metrics.json').read_bytes())[i]
for place in (src,root):(place/'provenance.json').write_text(json.dumps(d,indent=2,ensure_ascii=False),'utf8')
# Preserve the standardized selection deliverables beside the motion source as well.
for k in ('PREVIEW_Tide.gif','PREVIEW_Tide_sheet.png','Tide_preview.html','Tide_3d.js','Tide_compare.mp4','Tide_side.mp4'):
    shutil.copyfile(root/k,src/k)
for file in root.glob('Tide_v*.mp4'):shutil.copyfile(file,src/file.name)
print('Selection board',root/'Tide_preview.html')
