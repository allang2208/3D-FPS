"""Author wall distance tiers and the full-height hidden portal on a private content root."""
from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
exec((recipe.parent/'PlanA20/lib.py').read_text(encoding='utf8'))
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
folder=out+'/Meshes'
materials=out+'/Materials'
for d in (folder,materials):lib.make_directory(d)
kit=json.loads((src/'kit.json').read_text(encoding='utf8'))
products={};entries={};finish={}
def record(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM53 SAVED',path,flush=True)
    return path
exec((recipe/'ranges.py').read_text(encoding='utf8'))
doc=json.loads((batch/'Before/Content/ColdSteelData/hedgemaze_catalog.json').read_bytes())
def derive(donor,path):
    clean(path)
    ob=must(path) if lib.does_asset_exist(path) else lib.duplicate_asset(donor,path)
    if not ob or ob==must(donor):raise RuntimeError('Copy failed '+path)
    ob.modify()
    return ob
def surface(key,name,edits,vertex=False):
    donor=doc['materials'][key]
    mat=derive(donor,materials+'/M_HM_A53_'+name)
    prop=u.MaterialProperty.MP_WORLD_POSITION_OFFSET if vertex else u.MaterialProperty.MP_BASE_COLOR
    def input_node(m):
        node=ed.get_material_property_input_node(m,prop)
        if vertex: # instance-space translation feeds a vector transform
            inputs=ed.get_inputs_for_material_expression(m,node)
            node=next(k for k in inputs if isinstance(k,u.MaterialExpressionCustom))
        return node
    dst=input_node(mat)
    code=input_node(must(donor)).get_editor_property('code')
    for before,after in edits:
        if before not in code:raise RuntimeError('Different source for '+key+': '+before)
        code=code.replace(before,after)
    dst.modify()
    dst.set_editor_property('code',code)
    errors=ed.recompile_material(mat)
    if errors:raise RuntimeError(str(errors))
    finish[key]=record(mat)
    return mat

# Leave the costly close-range height search at its original range. Retain
# the ordinary normal/albedo layer until the same breakpoint as the shoots.
normal=[('rangeCm>1350.','rangeCm>5200.'),('860.,1350.,rangeCm','4000.,5200.,rangeCm')]
receiver=surface('wall51_receiver','Canopy',normal+[
    ('960.,2450.,rangeCm','4000.,6600.,rangeCm'),
    ('4360.','9200.'),('3220.','7800.'),('limit-630.','limit-950.')])
joint=surface('wall_plane46','Returns',normal)
surface('wall_sprigs49','Spray',[('2390.,2940.,d','6600.,7400.,d')],True)
surface('wall_sprigs46','Crown',[('880.,1210.,d','6600.,7400.,d')],True)

# Closed mesh, fitted to the existing 260 x 330 cm stone liner. Retain the
# three original boxes and replace the two short top cores with one solid.
name=kit['name']
path=folder+'/'+name
clean(path)
sm=must(path) if lib.does_asset_exist(path) else import_piece(name)
sm.modify()
sub.remove_collisions(sm)
ns=sm.get_editor_property('nanite_settings')
ns.enabled=False
sm.set_editor_property('nanite_settings',ns)
sm.set_material(0,joint)
if not sm.get_editor_property('body_setup'):
    sub.add_simple_collisions(sm,u.ScriptingCollisionShapeType.BOX)
    sub.remove_collisions(sm)
body=sm.get_editor_property('body_setup')
body.modify()
agg=body.get_editor_property('agg_geom')
source_mesh=must(doc['meshes']['hidden_passage_hedge_surround_wall'])
original=source_mesh.get_editor_property('body_setup').get_editor_property('agg_geom')
boxes=list(original.get_editor_property('box_elems'))
if len(boxes)!=3:raise RuntimeError('Unexpected portal collider')
cap=u.KBoxElem()
cap.set_editor_property('center',u.Vector(80.,0.,800.))
for k,value in [('x',134.),('y',640.),('z',320.)]:cap.set_editor_property(k,value)
agg.set_editor_property('box_elems',boxes+[cap])
body.set_editor_property('agg_geom',agg)
body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
sm.set_editor_property('body_setup',body)
gs=u.GeometryScript_Collision
gs.set_simple_collision_of_static_mesh(gs.get_simple_collision_from_static_mesh(sm),sm,u.GeometryScriptSetSimpleCollisionOptions())
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
entries['wall_sentinel53']=record(sm)

# Duplicate the hand-built LOD sets, do not reduce them again or edit donor packages.
settings={}
for key,donor in doc['meshes'].items():
    if not family(key):continue
    kind,end=family(key)
    sm=derive(donor,folder+'/SM_HM_A53_'+donor.rsplit('_',1)[-1]+('_46' if key.startswith('wall_spray46_') else ''))
    n=sub.get_lod_count(sm)
    box=sm.get_bounding_box()
    half=(box.max-box.min)*.5
    radius=(half.x**2+half.y**2+half.z**2)**.5
    sizes=screens(radius,n)
    if not sub.set_lod_screen_sizes(sm,sizes):raise RuntimeError('LOD settings '+key)
    m=must(finish.get(kind,doc['materials'][kind]))
    for i in range(len(sm.get_editor_property('static_materials'))):sm.set_material(i,m)
    entries[key]=record(sm)
    settings[key]=dict(source=donor,radius=radius,screen=sizes,end=end)
receipt('settings',settings)
receipt('meshes',entries)
receipt('materials',finish)
receipt('packages',products)
print('HM53 COMPLETE',len(products),flush=True)
