from rebuild import *
import ast
q=Q/sys.argv[1];q.mkdir()
base=T/'ASH12_Oden_Game_20261218';s=base/'SupportR2';g=oden/'Game_R1';i=oden/'Support_R2/Input'
files=[W/'DesertEagleArt20261216/V9_Retarget_Base_A/Target.json',g/'rigs.json',*(p for p in i.glob('*.json') if p.name!='fits.json'),*(p for p in (g/'Tracks').glob('*/*.npz') if p.stem=='idle' or p.stem.startswith('ref_'))]
for p in files:
 dst=q/(p.relative_to(g) if p.is_relative_to(g) else p.name);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst);assert sha(p)==sha(dst)
def src(p,*names):
 files.append(p);code=p.read_text('utf8')
 return '\n'.join(ast.get_source_segment(code,n) for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name in names)+'\n' if names else code
m=src(T/'ASH12_Oden_GMod_20261218/motion.py')
body="""from pathlib import Path
import sys, json, numpy as np, hashlib
from scipy.spatial.transform import Rotation
R=Rotation
m=sys.modules[__name__]
ROOT=OUT=W=Path(__file__).parent
PROBE=json.loads((W/'rigs.json').read_text())
meta=json.loads((W/'Target.json').read_text())
"""+m[m.index('bones = meta'):m.index('# True UE5')]+m[m.index('_bind_closed ='):m.index('F_v9 =')]+m[m.index('def unit('):m.index('def quat(')]+m[m.index('def chain_ids'):m.index('def hinge_z')]
a=src(base/'support_fit.py');b=src(base/'common.py');c=src(s/'study.py');d=src(s/'write_contacts.py')
body+=a[a.index('FINGERS='):a.index('rest_i=')]+a[a.index('def change('):a.index('def fit(')]+b[b.index('R_CONV='):b.index('def mat4_to_trs')]+b[b.index('def load_skel_ref'):b.index('def solve_arm_ik_bl')]+c[c.index('variants='):c.index('def triangles')]+src(s/'corridor.py','readpeel','opened')+"target=W/'ASH12SupportContacts.inl'\n"+d[d.index('def floats'):]
assert not re.search(r'[DEFY]:[/\\]',body,re.I)
(q/'contacts.py').write_text(body,'utf8')
write(q.name+'/inputs.json',{str(p):sha(p) for p in files})
subprocess.run([sys.executable,'-I','-B',str(q/'contacts.py')],cwd=q,check=True)
result={p.name:dict(accepted=sha(p),rebuild=sha(q/p.name),same=p.read_text('utf8')==(q/p.name).read_text('utf8')) for p in [C/'Weapons/ASH12SupportContacts.inl',i/'fits.json']};print(result);write(q.name+'/products.json',result)
