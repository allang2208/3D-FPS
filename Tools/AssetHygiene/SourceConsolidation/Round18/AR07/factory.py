from rebuild import *
q=Q/sys.argv[1]/'Surface';q.mkdir(parents=True)
libs=list((D/'M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs').glob('*/*.blend'))
for p in libs:
 f=q.parent/p.relative_to(D);f.parent.mkdir(parents=True);shutil.copyfile(p,f);assert sha(p)==sha(f)
d=D/'ASH12Surface20260919'
src=d/'ASH12_Surface_Editable.blend'
author=d/'author_surface.py'
dst=d/'SK_ASH12_Surface.fbx'
shutil.copyfile(src,q/src.name)
s=author.read_text('utf8')
code="""import bpy
from pathlib import Path
O=Path(__file__).parent
bpy.ops.wm.open_mainfile(filepath=str(O/'ASH12_Surface_Editable.blend'),load_ui=False,use_scripts=False)
assert len(bpy.data.libraries)==2 and all(Path(bpy.path.abspath(b.filepath)).resolve().is_relative_to(O.parent) and not b.is_missing for b in bpy.data.libraries)
rig=bpy.data.objects['SK_M4_Infima']
gun=bpy.data.objects['ASH12_Export']
hands=bpy.data.objects['SK_Manny_Arms_Export']
"""+s[s.index('for obj in (gun,hands,rig):obj.hide_render=False'):s.index('bpy.ops.wm.save_as_mainfile')]
script=q/'surface.py';script.write_text(code,'utf8')
with (q/'run.log').open('w') as fd:subprocess.run([str(BL),'-b','--factory-startup','--disable-autoexec','-t','3','--python-exit-code','1','-P',str(script)],cwd=q,stdout=fd,stderr=subprocess.STDOUT,env={**os.environ,'TEMP':str(q),'TMP':str(q),'PYTHONDONTWRITEBYTECODE':'1'},check=True)
compare="""from io_scene_fbx.parse_fbx import parse
import json,sys,hashlib
from pathlib import Path
def data(p):
 out=[]
 def traverse(node):
  if node.id in [b'Vertices',b'PolygonVertexIndex',b'UV',b'UVIndex',b'Materials',b'Indexes',b'Weights',b'Normals',b'Tangents',b'Binormals',b'Transform',b'TransformLink']:
   for a in node.props:out.append([node.id.decode(),len(a),hashlib.sha256(bytes(a)).hexdigest()])
  for n in node.elems:traverse(n)
 traverse(parse(p)[0])
 return sorted(out)
a,b=map(data,sys.argv[-2:])
(Path(__file__).parent/'fbx.json').write_text(json.dumps(dict(accepted=a,rebuild=b,match=a==b and len(a)>0),indent=1))
"""
(q/'compare.py').write_text(compare,'utf8')
with (q/'read.log').open('w') as fd:subprocess.run([str(BL),'-b','--factory-startup','--disable-autoexec','-t','3','--python-exit-code','1','-P',str(q/'compare.py'),'--',str(dst),str(q/dst.name)],cwd=q,stdout=fd,stderr=subprocess.STDOUT,env={**os.environ,'TEMP':str(q),'TMP':str(q),'PYTHONDONTWRITEBYTECODE':'1'},check=True)
j=json.loads((q/'fbx.json').read_text());a,b=j['accepted'],j['rebuild']
print(j['match'],len(a),len(b),collections.Counter(x[0] for x in a if x not in b))
write(sys.argv[1]+'/sources.json',{str(p):sha(p) for p in (src,author,dst,script,q/dst.name,*libs)})
