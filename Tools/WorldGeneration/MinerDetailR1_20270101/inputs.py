from pathlib import Path
import json,sys,os,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u
W=ROOT/'Work/MinerDetailR1_20270101'
W.mkdir(parents=True,exist_ok=True)
D=json.loads((HERE/'donors.json').read_bytes())
LIB=u.MaterialEditingLibrary
def name(o):return o.get_path_name() if o else ''
def prop(o,p,default=None):
    try:return o.get_editor_property(p)
    except Exception:return default
def load(p):
    o=u.load_asset(p)
    if not o:raise RuntimeError('Missing '+p)
    return o
def save_json(f,doc):
    (W/f).write_text(json.dumps(doc,ensure_ascii=False,indent=1),encoding='utf8')

ret={}
for k in ['Body','Face','Artisan','Smith','Carpenter']:
    sk=load(D[k])
    info=ret[k]={'mats':{},'skeleton':name(sk.skeleton),'morphs':len(prop(sk,'morph_targets',[])),'cloth':len(prop(sk,'mesh_clothing_assets',[]))}
    for i,m in enumerate(sk.materials):
        obj=m.material_interface
        entry=info['mats'][str(i)]=dict(slot=str(m.material_slot_name),mat=name(obj))
        if k not in ('Body','Face') or not obj or i>6:continue
        chain=[]
        while prop(obj,'parent'):
            row={'object':name(obj),'tex':{}}
            for r in prop(obj,'texture_parameter_values',[]):
                row['tex'][str(r.parameter_info.name)]=name(r.parameter_value)
            chain.append(row)
            obj=obj.parent
        entry.update(chain=chain,master=name(obj))
        if not chain:continue
        entry['used']={str(n):name(LIB.get_material_instance_texture_parameter_value(m.material_interface,n)) for n in LIB.get_texture_parameter_names(obj)}
        entry['default']=[name(v) for v in LIB.get_used_textures(obj)]
for k in D:
    if k.startswith('T_'):
        o=load(D[k])
        ret[k]=dict(size=[o.blueprint_get_size_x(),o.blueprint_get_size_y()],limit=prop(o,'max_texture_size'),bias=prop(o,'lod_bias'),sRGB=o.srgb,comp=str(o.compression_settings),mips=str(o.mip_gen_settings))
save_json('inputs.json',ret)
