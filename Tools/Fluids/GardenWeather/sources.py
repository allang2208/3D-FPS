from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
doc=json.loads((project/'Content/ColdSteelData/hedgemaze_catalog.json').read_bytes())
slots={};groups={};assets={}
def read(k,mat):
    path=mat.get_path_name().split('.')[0]
    slots.setdefault(k,[]).append(path)
    if path in assets:return
    master=mat.get_base_material()
    key=master.get_name()
    assets[path]=key
    if key in groups:return
    fields={}
    for f in ('BASE_COLOR','ROUGHNESS','NORMAL','WORLD_POSITION_OFFSET','AO','SPECULAR','METALLIC','EMISSIVE_COLOR'):
        if f=='AO':f='AMBIENT_OCCLUSION'
        prop=getattr(mp,'MP_'+f)
        x=L.get_material_property_input_node(master,prop)
        if x:fields[f]=[x.get_name(),str(L.get_material_property_input_node_output_name(master,prop))]
    groups[key]=dict(fields=fields,master=master.get_path_name(),ts=textprop(master,'tangent_space_normal'),shading=textprop(master,'shading_model'))
    record(key,dict(groups[key],nodes=graph(master)))
for k,p in doc['materials'].items():
    if k not in ('lantern_lit','lantern_dead','mossy_boulder'):read(k,must(p))
for k,p in doc['meshes'].items():
    if not (k.startswith(('leaf_','garden_','floor_','ossuary','sundial','hidden_passage_portal','gate_','pilaster','vine_','rune_','cloister_','stone_','curb','spring_autumn','weathered_','wall49_leaf_0','ivy50_0','wall_crown46_0'))):continue
    m=must(p)
    for i in range(len(m.get_editor_property('static_materials'))):
        ma=m.get_material(i)
        if ma:read(k,ma)
    if k=='cloister_font':
        lod=u.GeometryScriptMeshReadLOD()
        lod.set_editor_property('lod_type',u.GeometryScriptLODType.SOURCE_MODEL)
        dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(m,u.new_object(u.DynamicMesh),u.GeometryScriptCopyMeshFromAssetOptions(),lod)
        dm,vs,_=u.GeometryScript_MeshQueries.get_all_vertex_positions(dm,False)
        vv=[tuple(round(a,2) for a in v.to_tuple()) for v in u.GeometryScript_List.convert_vector_list_to_array(vs)]
        from collections import Counter
        rings=Counter(z for x,y,z in vv).most_common(12)
        record('basin',[[z,n,[min(a),max(a)],[min(b),max(b)]] for z,n in rings for a,b in [list(zip(*[(x,y) for x,y,v in vv if v==z]))]])
for key in ('Stone','Drift'):read('CW'+key,must('/Game/Fluids/ClearwaterV2/M_CW2_'+key))
record('slots',slots);record('assets',assets);record('groups',groups)
print('GW SET',len(slots),len(groups))
