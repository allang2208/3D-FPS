from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8").replace("A35Stage","A35ReviewCurrent"))
if root.name!="A35ReviewCurrent":raise RuntimeError("Wrong review host")
src=src/"Closeup"
batch=batch/"Closeup"
out=out+"/Closeup"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
kit=json.loads((src/"kit.json").read_text())
folder=out+"/Meshes"
materials=out+"/Materials"
for d in [materials,folder]:lib.make_directory(d)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def package(obj):return obj.get_path_name().split('.')[0]
old=hm+'/PlanA35/Materials/M_HM_A35_HammeredMetal'
target=materials+'/M_HM_A35_EmberBasket'
forge=must(target) if lib.does_asset_exist(target) else lib.duplicate_asset(old,target)
forge.modify()
node=ed.get_material_property_input_node(forge,u.MaterialProperty.MP_BASE_COLOR)
node.modify()
code=ed.get_material_property_input_node(must(old),u.MaterialProperty.MP_BASE_COLOR).get_editor_property('code')
if '.49+.19*flake' not in code:raise RuntimeError("Unexpected ember bed")
code=code.replace('.49+.19*flake', '.14+.22*flake+.15*seam')
node.set_editor_property('code',code)
errors=ed.recompile_material(forge)
if errors:raise RuntimeError(str(errors))
save(forge)
mats={'HM35_Stone':must(hm+'/PlanA35/Materials/M_HM_A35_CutLimestone'),
      'HM35_Vault':must(hm+'/PlanA32/Materials/M_HM_A32_Pavilion')}
saved={};details={}
for key,stem in [('ossuary_pavilion','MoonPavilion'),('ossuary_crypt_brazier','CryptBrazier')]:
    mats['HM35_Forge']=forge if stem=='CryptBrazier' else must(old)
    name='SM_HM_A35_'+stem+('_Footed' if stem=='MoonPavilion' else '')
    clean(folder+"/"+name)
    sm=import_piece(name)
    sm.modify()
    ns=sm.get_editor_property('nanite_settings')
    if stem=='MoonPavilion':
        ns.enabled=True;ns.explicit_tangents=True
        ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles=1.
        ns.keep_percent_triangles=1.
        ns.trim_relative_error=0.
        sm.set_editor_property('nanite_settings',ns)
        sm.get_editor_property('body_setup').set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    else:
        ns.enabled=False
        sm.set_editor_property('nanite_settings',ns)
        sub.remove_collisions(sm)
        if stem=='CryptBrazier':sub.add_simple_collisions(sm,u.ScriptCollisionShapeType.BOX)
        for lod in (1,2):
            filename=src/'Meshes'/(name+'_LOD%d.fbx'%lod)
            if sub.import_lod(sm,lod,str(filename))!=lod:raise RuntimeError(str(filename))
        # LOD0 through normal first-person viewing distances. No silhouette card.
        sub.set_lod_screen_sizes(sm,[1.,.127,.054] if stem=='CryptBrazier' else [1.,.159,.069])
        if stem=='CourtCandelabrum':
            sm.set_editor_property("positive_bounds_extension",u.Vector(2,2,1))
            sm.set_editor_property("negative_bounds_extension",u.Vector(2,2,1))
    names=kit[name]['slots']
    bindings=[]
    for i,slot in enumerate(sm.get_editor_property('static_materials')):
        desc=str(slot.material_slot_name)
        match=[k for k in names if k.lower() in desc.lower()]
        if not match and len(names)==len(sm.get_editor_property('static_materials')):match=[names[i]]
        if not match:raise RuntimeError(name+' unknown slot '+desc)
        material=mats[match[0]]
        sm.set_material(i,material)
        bindings.append([i,desc,package(material)])
    save(sm)
    saved[key]=package(sm)
    details[key]=bindings
    print('HM35 saved',stem,bindings,flush=True)
receipt('meshes',saved)
receipt('slots',details)
