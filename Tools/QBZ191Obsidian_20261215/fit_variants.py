import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V3'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V3'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

bpy.ops.wm.read_factory_settings(use_empty=True)
T=Matrix(json.loads((wk/'base_pose.json').read_text())['T'])
res={}
def report(ob,base):
 M=T.inverted()@ob.matrix_world
 p=np.array([tuple(M@v.co) for v in ob.data.vertices])
 d=np.stack([922+1502*p[:,1],342.4-1502*(p[:,2]-.060775),1502*(p[:,0]-.000688)],axis=1)
 tag=ob.name.split(' • ')[-1]
 print(tag,len(p),np.r_[d.min(0),d.max(0)].round(1),flush=True)
 res[tag]={'bounds':np.r_[d.min(0),d.max(0)].round(3).tolist(),'native':base,'matrix':[list(r) for r in M]}
 obs.add(ob)
obs=set()
with bpy.data.libraries.load(str(wk/'native.blend'),link=False) as (a,b):b.objects=[k for k in a.objects if k.startswith('FIT') and 'Rail' not in k]
for ob in b.objects:
 bpy.context.collection.objects.link(ob)
bpy.context.view_layer.update()
for ob in b.objects:report(ob,'native')
for key in ['vertical','prism','holographic','prism_scope_2x','panoramic_red_dot','canted']:
 prev=set(bpy.context.scene.objects)
 bpy.ops.import_scene.fbx(filepath=str(root/'SourceAssets/QBZ191Attachments20260913/Sources'/(key+'.fbx')),use_anim=False,use_image_search=False)
 parts=[ob for ob in bpy.context.scene.objects if ob not in prev and ob.type=='MESH']
 mats=[]
 for ob in parts:
  ob.data.transform(ob.matrix_world)
  ob.parent=None;ob.matrix_world=Matrix.Identity(4)
  ob.data.materials.clear()
 bpy.ops.object.select_all(action='DESELECT')
 for ob in parts:ob.select_set(True)
 bpy.context.view_layer.objects.active=parts[0]
 if len(parts)>1:bpy.ops.object.join()
 ob=bpy.context.object;ob.name='FIT • '+key
 fore=key in ['vertical','prism','canted']
 a=Matrix.Translation((.000688,-.295,.040546) if fore else (.000688,(-.06 if key=='prism_scope_2x' else -.08),.096473))
 ob.matrix_world=T@a@Matrix.Rotation(-math.pi/2,4,'Z')
 bpy.context.view_layer.update()
 report(ob,'fore' if fore else 'optic')
(wk/'mounts.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding="utf-8")
bpy.data.libraries.write(str(wk/'addons.blend'),set(o for o in obs if not o.name.startswith(('FIT • SM_','FIT • QBZ_'))),fake_user=True,compress=True)
