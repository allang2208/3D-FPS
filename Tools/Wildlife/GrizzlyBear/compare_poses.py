"""On request, trace bind and animated poses under the R1 studio setup, without saving over a source."""
from pathlib import Path
import sys
import bpy
from mathutils import Matrix, Vector

dst,source,version = sys.argv[sys.argv.index('--')+1:][:3]
out=Path(dst)
out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parent))
import render_gaits as studio
studio.camera(fixed=True)
studio.studio()
s=studio.scene
s.cycles.samples=9

def still(tag):
    if '--donor-only' in sys.argv and not tag.startswith('Donor_'):
        return
    s.render.filepath=str(out/(tag+'.png'))
    bpy.ops.render.render(write_still=True)

a=studio.arm
a.data.pose_position='REST'
still(version+'_Bind')
a.data.pose_position='POSE'
for label,frames in (('Idle',[0]),('Walk',[18,19,24,49]),('Run',[4,16,26])):
    studio.set_action(label)
    for k in frames:
        s.frame_set(k)
        still(version+'_'+label+str(k))
if version=='R1':
    studio.bear.hide_render=True
    original=Path(source)/'Original'
    s.render.fps=24
    bpy.ops.import_scene.gltf(filepath=str(original/'grizzly-bear-rigged/grizzly-bear-rigged.glb'),merge_vertices=True)
    rig=next(x for x in s.objects if x.type=='ARMATURE' and x!=a)
    rig.data.pose_position='REST'
    bpy.context.view_layer.update()
    mesh=next(x for x in s.objects if x.type=='MESH' and x.find_armature()==rig)
    print("Imported mesh",mesh.name,mesh.dimensions[:],rig.scale[:],flush=True)
    rig.scale *= 239.74/max(mesh.dimensions)
    still('Donor_Bind')
    rig.data.pose_position='POSE'
    for track in rig.animation_data.nla_tracks:
        track.mute=True
    for name,k in [('walk',5),('run',1)]:
        action=next(x for x in bpy.data.actions if x.name.lower().startswith(name))
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        s.frame_set(k)
        still('Donor_'+name)
