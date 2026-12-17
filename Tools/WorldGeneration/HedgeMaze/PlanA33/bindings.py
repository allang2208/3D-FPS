from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))

# Read back only the colour chains and material slots under comparison.
r=json.loads((batch/"references.json").read_text())
output={}
saved=json.loads((batch/"materials.json").read_text())
for path,item in saved.items():
    m=must(path)
    master=m.get_base_material()
    node=ed.get_material_property_input_node(master,u.MaterialProperty.MP_BASE_COLOR)
    code=node.get_editor_property('code').replace('\r','')
    d={'parent':master.get_path_name(),'base':item['source'],'shader':hashlib.sha256(code.encode()).hexdigest()}
    if isinstance(m,u.MaterialInstanceConstant):
        old=r["maze"][m.get_name().split('Ossuary')[-1]]
        d["textures"]={}
        for key in ('BaseColorTex','ORMTex','NormalTex'):
            t=ed.get_material_instance_texture_parameter_value(m,key)
            d["textures"][key]=t.get_name()
            if key in old and old[key]!=t.get_name():raise RuntimeError("Texture "+key)
        tint=ed.get_material_instance_vector_parameter_value(m,"Tint")
        d['Tint']=[tint.r,tint.g,tint.b]
        d['roughness']=[ed.get_material_instance_scalar_parameter_value(m,k) for k in ['RoughnessMin','RoughnessMax']]
        if master.get_name()!='M_HM_A33_CourtStone':raise RuntimeError("Parent "+path)
    if (recipe/item["source"]).read_text(encoding='utf8').strip() not in code:raise RuntimeError("Source "+path)
    d["roles"]=[k for k,v in r['bindings'].items() if path in v]
    output[path]=d
    print('HM33 grade',m.get_name(),master.get_name(),len(d['roles']),d.get("textures",{}),flush=True)
receipt("readback",output)
