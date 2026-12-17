"""Retain the V50 placement, rebind existing fixed ivy and apply coverage data to each straight wall."""
from pathlib import Path
import unreal as u
import random,math
from collections import defaultdict
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
path='/Game/GameMaps/Design/L_HedgeMaze_Subject'
relative='Content/GameMaps/Design/L_HedgeMaze_Subject.umap'
live=root/relative
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if live.resolve().parent!=(root/'Content/GameMaps/Design').resolve() or not live.resolve().is_relative_to(root.resolve()):
    raise RuntimeError('Not a private level')
last=sha(live)
if last!=sha(batch/'Before'/relative):raise RuntimeError('Existing private edit')
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split('.')[0]!=path:raise RuntimeError(path)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
# Store the same three bounded projections as FVineRuns::BindShade. The
# fixed garden has diagonal walls, so match by directed normal and plane.
by_label={a.get_actor_label():a for a in actors.get_all_level_actors()}
owner=by_label['HM42_Canopy']
walls=by_label['HM46_FixedHedges']
kit=json.loads((batch/'meshes.json').read_text())
mat=must(json.loads((batch/'materials.json').read_text())['wall51_receiver'])
sizes=json.loads((src/'origins.json').read_text())['styles']
def basis(t):
    yaw=math.radians(t.rotation.rotator().yaw)
    return complex(math.cos(yaw),math.sin(yaw))
def anchor(t):
    return complex(t.translation.x,t.translation.y)
vines=[]
owner.modify()
for c in owner.get_components_by_class(u.InstancedStaticMeshComponent):
    if not c.static_mesh:continue
    name=c.static_mesh.get_name()
    if not name.startswith('SM_HM_A50_Ivy'):continue
    style=int(name[-2:])
    size=sizes[style]
    c.modify()
    c.set_editor_property('static_mesh',must(kit['ivy50_'+str(style)]))
    c.set_editor_property('override_materials',[])
    for i in range(c.get_instance_count()):
        tr=c.get_instance_transform(i,True)
        vines.append((basis(tr),anchor(tr),tr.translation.z,size['width']*tr.scale3d.y,size['drop']*tr.scale3d.z,style))
if not vines:raise RuntimeError('Missing fixed canopy')
walls.modify()
segments=0;shaded=0
for c in walls.get_components_by_class(u.InstancedStaticMeshComponent):
    if not c.static_mesh:continue
    name=c.static_mesh.get_name()
    if not name.startswith('SM_HM_A49_Body'):continue
    column=int(name[-1])
    c.modify()
    c.set_num_custom_data_floats(15)
    for i in range(c.get_instance_count()):
        tr=c.get_instance_transform(i,True)
        n=basis(tr);origin=anchor(tr)
        h=tr.scale3d.z*960.
        w=tr.scale3d.y*(112. if column>=6 else 320.)
        top=tr.translation.z+h
        segments+=1;options=[]
        for direction,centre,zc,width,drop,style in vines:
            if abs(n-direction)>.0001:continue
            d=(centre-origin)*n.conjugate()
            if abs(d.real)>3.5:continue
            overlap=min(.5*w,d.imag+.5*width)-max(-.5*w,d.imag-.5*width)
            height=min(top,zc)-max(top-h,zc-drop)
            if overlap<=0. or height<=0.:continue
            options.append((overlap*height,[8.*w/width,.5+(-d.imag-(column+.5)*w)/width,h/drop,(zc-top)/drop,style+1]))
        if not options:continue
        shaded+=1
        for k,(_,params) in enumerate(sorted(options,key=lambda v:-v[0])[:3]):
            for idx,val in enumerate(params):
                if not c.set_custom_data_value(i,k*5+idx,float(val),False):
                    raise RuntimeError('Per-instance data failed on '+name)
    c.set_material(0,mat)
if not shaded:raise RuntimeError('No contact receivers')
if sha(live)!=last:raise RuntimeError('Concurrent save')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')
receipt('map',dict(path=path,sha256=sha(live),vines=len(vines),segments=segments,shaded=shaded))
print('HM51 saved fixed map',len(vines),segments,shaded,flush=True)
