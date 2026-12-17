"""Author matte hedge-only descendants and closed transitions on a private content root."""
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
    print('HM52 SAVED',path,flush=True)
    return path
def matte(key,name,donor,edits):
    path=materials+'/M_HM_A52_'+name
    clean(path)
    parent=must(hm+'/'+donor)
    m=must(path) if lib.does_asset_exist(path) else lib.duplicate_asset(hm+'/'+donor,path)
    if not m or m==parent:raise RuntimeError(path)
    node=ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
    original=ed.get_material_property_input_node(parent,u.MaterialProperty.MP_BASE_COLOR)
    program=original.get_editor_property('code')
    for x,y in edits:
        if x not in program:raise RuntimeError('Unexpected input '+donor+' '+x)
        program=program.replace(x,y)
    m.modify();node.modify()
    node.set_editor_property('code',program)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    finish[key]=record(m)
    return m

# Keep the atlas, dew response, albedo, normals, world height and contact receivers.
# Break up the highlight across veins instead of flattening the leaf normals.
stone=[
    ('.715-.139*Wet','.799-.072*Wet'),('.255','.142'),
    ('clamp(.37+.45*arh.g+.068*(1.-blade)-Wet*(.128+.045*blade),.385,.882)',
     'clamp(.647+.235*arh.g+.034*(1.-blade)-Wet*(.057+.021*blade),.608,.915)'),
    ('OutSpec=.274+.055*blade;','OutSpec=.125+.035*blade;')]
matte('wall51_receiver','Canopy','PlanA51/Materials/M_HM_A51_IvyReceiver',stone)
# Sleeves share projection scale with the opaque hedge; use a separate shell program
# without per-instance fields for joints, end caps and the stepped stone door.
joint=matte('wall_plane46','Returns','PlanA46/Materials/M_HM_A46_ContinuousYew',stone+[
    ('return c*float3(.661,.924,.817)','return float3(.805,.87,.889)*c*float3(.661,.924,.817)'),
    ('return min(base,float3','return min(float3(.805,.87,.889)*base,float3')])
matte('wall_sprigs49','Spray','PlanA49/Materials/M_HM_A49_LivingLeaf',[
    ('lerp(.673-.104*openness,.776,stem)-Wet*.102','lerp(.804-.071*openness+.025*(1.-tint),.82,stem)-Wet*.065'),
    ('lerp(.151+.059*young,.16,stem)','lerp(.092+.026*young,.12,stem)')])
matte('ivy50_finish','Runner','PlanA51/Materials/M_HM_A51_ShadedIvy',[
    ('lerp(.704-.154*openness,.78,stem)-.104*Wet','lerp(.812-.102*openness+.021*(1.-tint),.818,stem)-.067*Wet'),
    ('lerp(.127+.078*young,.141,stem)','lerp(.096+.033*young,.117,stem)')])
matte('wall_sprigs46','Crown','PlanA46/Materials/M_HM_A46_LivingLeaf',[
    ('lerp(.602-.095*openness,.738,stem)-Wet*.116','lerp(.795-.077*openness+.021*(1.-tint),.81,stem)-Wet*.065'),
    ('lerp(.316,.203,stem)','lerp(.112,.12,stem)')])
matte('wall_climber52','Climber','PlanA22/Materials/M_HM_A22_Ivy',[
    ('lerp(.51+.31*detail.g,.78,woody)*(1.-rain*.28)','lerp(.697+.158*detail.g,.81,woody)*(1.-rain*.092)'),
    ('lerp(.19,.33,rain)','lerp(.115,.15,rain)')])
for key,desc in kit.items():
    name=desc['name']
    path=folder+'/'+name
    clean(path)
    sm=must(path) if lib.does_asset_exist(path) else import_piece(name)
    sm.modify()
    sub.remove_collisions(sm)
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=False
    sm.set_editor_property('nanite_settings',ns)
    if key=='wall_partition52':
        if sub.add_simple_collisions(sm,u.ScriptingCollisionShapeType.BOX)<0:raise RuntimeError('Gate partition collision')
    for i in range(len(sm.get_editor_property('static_materials'))):sm.set_material(i,joint)
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
    entries[key]=record(sm)
receipt('meshes',entries)
receipt('materials',finish)
receipt('packages',products)
print('HM52 COMPLETE',len(products),flush=True)
