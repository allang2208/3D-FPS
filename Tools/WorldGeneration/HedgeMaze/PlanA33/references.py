from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
refdir=batch/"Inputs"
refdir.mkdir(exist_ok=True)
result={"town":{},"maze":{},"bindings":{},"textures":{}}
def dump(t):
    name=t.get_name()
    if name in result['textures']:return
    path=refdir/(name+".tga")
    task=u.AssetExportTask()
    task.object=t
    task.filename=str(path)
    task.automated=True
    task.prompt=False
    task.replace_identical=True
    task.selected=False
    if not path.exists() and not u.Exporter.run_asset_export_task(task):raise RuntimeError(name)
    result["textures"][name]={"path":t.get_path_name(),"srgb":t.get_editor_property("srgb"),"file":path.name}
def readmi(mi,params,vec,texkeys):
    d={'asset':mi.get_path_name(),'parent':mi.get_base_material().get_path_name()}
    for s in params.split():
        d[s]=ed.get_material_instance_scalar_parameter_value(mi,s)
    value=ed.get_material_instance_vector_parameter_value(mi,vec)
    d[vec]=[value.r,value.g,value.b]
    for key in texkeys.split():
        t=ed.get_material_instance_texture_parameter_value(mi,key)
        d[key]=t.get_name()
        dump(t)
    return d
for n in ['NormandyStone','StoneFooting','WeatheredFlagstone','WeatheredOak']:
    mi=must('/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Materials/MI_WH_'+n)
    result['town'][n]=readmi(mi,'Desaturate Dampness RoughnessMul RoughnessBias','StyleTint','B ARH')
    print('HM33 town',n,result['town'][n],flush=True)
tavern=must('/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_ChimneyStone')
ttex=[t for t in ed.get_used_textures(tavern) if 'BaseColor' in t.get_name() or 'RHAOM' in t.get_name()]
for t in ttex:dump(t)
result['tavern']=[t.get_name() for t in ttex]
for k in ["Sarcophagus","GateWall"]:
    mi=must(hm+"/Materials/MI_HM_T1_Ossuary"+k)
    result['maze'][k]=readmi(mi,'AlbedoMult RoughnessMin RoughnessMax','Tint','BaseColorTex ORMTex')
catalog=json.loads((root/"Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding='utf-8-sig'))
for k,path in catalog['meshes'].items():
    if k.startswith(('ossuary_','leaf_')) or k in ('cloister_font','stone_bench'):
        mesh=must(path)
        result["bindings"][k]=[v.material_interface.get_path_name().split('.')[0] if v.material_interface else None for v in mesh.get_editor_property('static_materials')]
for file,rel in [('autumn','PlanA28/Materials/M_HM_A28_DryLeaf'),('pavilion','PlanA32/Materials/M_HM_A32_Pavilion'),('votives','PlanA32/Materials/M_HM_A32_CourtVotives')]:
    mat=must(hm+"/"+rel)
    node=ed.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
    (refdir/(file+".ush")).write_text(node.get_editor_property("code"),encoding="utf8")
    for t in ed.get_used_textures(mat):
        if t.get_name().endswith(("BladeColor","BladeR","BankCH","BankNRA","Pavilion_D","Pavilion_MR")):dump(t)
receipt("references",result)
print("HM33 read",len(result['textures']),len(result['bindings']),"slots",flush=True)
