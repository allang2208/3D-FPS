"""Resolve option libraries, parent-relative geometry and actual surface targets in an isolated copy."""
from pathlib import Path
import json,sys,itertools,hashlib,math
root=Path('Content/ColdSteelData')
def read(name):return json.loads((root/(name+'.json')).read_bytes())
def req(v,msg):
    if not v:raise ValueError(msg)
def add(a,b):return [float(x+y) for x,y in zip(a,b,strict=True)]
def vector(d,k):return d.get(k,[0.,0.,0.])
def shifts(variants):
    out={}
    for grip,pommel,lanyard in itertools.product(*(variants[k]for k in ('grip','pommel','lanyard'))):
        gr=variants['grip'][grip];po=variants['pommel'][pommel];la=variants['lanyard'][lanyard]
        location=add(vector(po,'location_cm'),vector(gr,'pommel_offset_cm'))
        local=vector(la,'location_cm')
        if la.get('parent_slot')=='pommel':
            local=add(local,add(location,vector(po,'lanyard_offset_cm')))
        item=dict(pommel=location,anchor=None if la.get('hidden') else local)
        if la.get('guides_cm'):item['guide_count']=len(la['guides_cm'])
        out['/'.join([grip,pommel,lanyard])]=item
    return out
def mappings(v):
    rows={}
    for blade,part in v['blade_1'].items():
        for mark,rune in v['blade_2'].items():
            if mark=='factory':continue
            if 'mesh_by_blade'in rune:
                target=rune['mesh_by_blade'][blade]
            else:
                applied=[rune['surface_materials'][m]for m in part['material_slot_names']if m in rune['surface_materials']]
                req(len(applied)==1, (blade,mark,applied));target=applied[0]
            rows[blade+'/'+mark]=target.split('.')[0]
    return rows
def shields(v):
    out={}
    for boss,rim,grip,wood in itertools.product(*(v[k]for k in ('boss','rim','grip_strap','wood_material'))):
        base=v['rim'][rim].get('root_mesh_override',v['wood_body']['factory']['mesh'])
        out['/'.join([boss,rim,grip,wood])]=dict(base=base.split('.')[0],boss=v['boss'][boss]['mesh'].split('.')[0],rim=v['rim'][rim]['mesh'].split('.')[0],
            hand=v['grip_strap'][grip]['mesh'].split('.')[0],flight=v['grip_strap'][grip]['thrown_mesh'].split('.')[0],finish=v['wood_material'][wood]['surface_materials'])
    return out
def get(name,module):
    x=read(name+'-gunsmith');m=read(module+'-modules');v=m['slots']
    options={}
    for col in x['columns']:
        k=col['key'];lib=read(col['options_library'][:-5])if 'options_library'in col else {}
        common=lib.get('options',[]) or next((row['options']for row in lib.get('columns',[])if row['key']==k),[])
        options[k]={o['id']:o['name'] for o in common+col['options']}
        req(set(options[k])|{'factory'}==set(v[k]),k)
    for s,block in v.items():
        for k,t in block.items():
            req(vector(t,'rotation_deg')==[0,0,0]and t.get('scale',[1]*3)==[1]*3,(s,k))
    out=dict(options=options,catalog_total=sum(len(q)+1 for q in options.values()),combos=math.prod(len(q)+1 for q in options.values()))
    if name=='shield':out['states']=shields(v)
    else:
        out['runes']=mappings(v)
        out['stations']=shifts(v)
        out['arms']=m['arms_mesh'];out['bone_mount']=m['bone_mount']
        out['sweeps']={label:{i:r[i]for i in ('trace_base_cm','trace_tip_cm') if i in r}for label,r in v['blade_1'].items()}
    return out
for n,tag in [('kukri','OH01'),('tactical-hatchet','OH02'),('crystal-dagger','OH03'),('shield','SH01')]:
    result=get(n,'wooden-buckler'if tag=='SH01' else n)
    with Path(tag+'.json').open('x',encoding='utf8')as f:json.dump(result,f,ensure_ascii=False,indent=1,sort_keys=True)
