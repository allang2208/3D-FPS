"""Store purely visual ADS anchors in the R5 source file. No edits to the skeleton or actions."""
import sys,bpy,json
from pathlib import Path
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).parent))
from paths import DEST,WORK
doc=json.loads((WORK/'irons.json').read_text())
source=DEST/'P18_X13.blend'
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
def bone(n):return arm.matrix_world@arm.data.bones['WPN_'+n].matrix_local
origin=bone('root').translation;tip=bone('SOCKET_Muzzle').translation
x=(bone('Barrel').translation-tip).normalized()
z=(tip-origin-x*(tip-origin).dot(x)).normalized()
y=z.cross(x).normalized()
W=Matrix((x,y,z)).transposed().to_4x4();W.translation=origin
def model(p):
    a,b,d=p;return Vector((a-823.5,-d,300-b))*.000218
def center(label):
    pts=[v for item in doc['parts'] if item['name']==label for v in item['v']]
    return model((max(v[0] for v in pts),doc['center'],0))
arm.data.pose_position='REST';bpy.context.view_layer.update()
points={}
for role,key in [('Front','Front light pipe'),('Rear','Rear dot')]:
    mark=bpy.data.objects.new('P18_ADS_'+role,None)
    bpy.context.scene.collection.objects.link(mark)
    mark.empty_display_type='PLAIN_AXES';mark.empty_display_size=.001
    mark.parent=arm;mark.parent_type='BONE';mark.parent_bone='WPN_Slide'
    bpy.context.view_layer.update()
    p=center(key);world=W@p
    mark.matrix_world=Matrix.Translation(world);mark.hide_render=True;mark.hide_set(True)
    points[role]=dict(name=mark.name,model_m=list(p),blender_root_cm=list(100*(bone('root').inverted()@world)))
arm.data.pose_position='POSE';bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(source),compress=True)
(DEST/'Exchange/ADS.json').write_text(json.dumps(dict(model='G18 PULSE-18 R5',points=points,
    distance_cm=33,fov_vertical=55,mode='iron',hidden_module='06_Reflex',runtime_installed=False),indent=2))
