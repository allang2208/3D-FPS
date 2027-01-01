"""Exercise only transient components. Never modify a package, CDO, profile or play world."""
from pathlib import Path
import unreal as u
import json,sys,traceback,math
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
folder=project/'Content/ColdSteelData'
dst=project/'Docs/Production/PistolChecks-R2-20270101/Interfaces.json'
if dst.exists():raise RuntimeError('existing report')
def read(p):return json.loads(p.read_bytes())
d=read(project/'Docs/Production/PistolChecks-R2-20270101/fixture.json')
retained=read(project/'Docs/Production/PistolChecks-R2-20270101/delta.json')['preserved']
if set(d['options']).intersection(x[0]for x in retained) or set(d['pairAudit']).intersection(x[0]for x in retained):raise RuntimeError('duplicate case')
def ensure(x,msg):
    if not x:raise ValueError(msg)
def pkg(a):return a.get_path_name().split('.')[0] if a else None
assets={}
def asset(path):
    path=path.split('.')[0]
    if path not in assets:assets[path]=u.load_asset(path)
    a=assets[path]
    ensure(pkg(a)==path,'unresolved '+path)
    return a
def newmesh(path):
    c=u.new_object(u.SkeletalMeshComponent)
    c.set_skeletal_mesh_asset(asset(path))
    ensure(pkg(c.get_skeletal_mesh_asset())==path and c.get_num_bones()>0,path)
    return c
def static(path,materials=None,names=None):
    m=asset(path)
    c=u.new_object(u.StaticMeshComponent)
    c.set_static_mesh(m)
    ensure(pkg(c.get_editor_property('static_mesh'))==pkg(m),path)
    slots=[str(v)for v in c.get_material_slot_names()]
    check=[x for x in names or [] if x not in slots]
    ensure(not check,'no slots '+str(check)+' on '+str(slots))
    mat=[]
    for n,ref in (materials or {}).items():
        ensure(n in slots,'no slot '+n+' on '+path)
        i=slots.index(n)
        old=c.get_material(i)
        c.set_material(i,asset(ref))
        ensure(pkg(c.get_material(i))==ref.split('.')[0],'material '+ref)
        c.set_material(i,old)
        ensure(pkg(c.get_material(i))==pkg(old),'material restore')
        mat.append(n)
    c.set_static_mesh(None)
    ensure(not c.get_editor_property('static_mesh'),'mesh did not detach')
    return dict(mesh=pkg(m),slots=slots,reverted=mat)
models={h:read(folder/(name+'-modules.json'))for h,name in {'KUK':'kukri','DAG':'crystal-dagger','AXE':'tactical-hatchet','SHD':'wooden-buckler'}.items()}
staff=read(folder/'staff-gunsmith.json')
results=dict(attachments={},pairs={},bodies={},clips={},bases={},errors={})
def protect(label,fn):
    try:return fn()
    except Exception:
        results['errors'][label]=traceback.format_exc()[-550:]
        return None
def partner(label,t):
    h,slot,key=label.split('/')
    m=t['installation']
    out=dict(cases=t['orderedCases'],testing=t['roles'],assembly=[])
    if h=='STF':
        col=next(c for c in staff['columns']if c['key']==slot)
        if col.get('factory_mesh'):out['restore']=static(col['factory_mesh'])
        out['assembly'].append(static(m['mesh']))
        return out
    x=models[h]
    if m.get('parent_slot'):ensure(m['parent_slot'] in x['slots'],label)
    if m.get('guides_cm'):
        ensure(len(m['guides_cm'])==len(m['inverse_masses']),'guide weights')
        ensure(all(math.isfinite(v)for pt in m['guides_cm'] for v in pt),'guide coords')
        out['guideCount']=len(m['guides_cm'])
    if m.get('hidden'):
        ensure(key=='no_lanyard'and slot=='lanyard',label)
        out['hidden']=True
        out['restore']=static(x['slots'][slot]['factory']['mesh'])
    elif m.get('surface_materials'):
        target=x['material_target_slot']if h=='SHD'else 'blade_1'
        for name,z in x['slots'][target].items():
            names=set(z.get('material_slot_names',[]))
            override={n:r for n,r in m['surface_materials'].items()if n in names}
            ensure(override,'surface target '+name)
            out['assembly'].append(static(z['mesh'],override))
    else:
        sources=m.get('mesh_by_blade',{'base':m.get('mesh')})
        if 'mesh_by_blade'in m:ensure(set(sources)==set(x['slots']['blade_1']),'blade set')
        for name,mesh in sources.items():
            out['assembly'].append(static(mesh,m.get('materials'),m.get('material_slot_names')))
    return out
def gun(label,t):
    h,slot,key=label.split('/')
    out=dict(cases=t['orderedCases'],mechanism=t['mechanism'],meshes=[])
    if t['mechanism']=='excluded':return out
    if slot=='trigger':return dict(cases=t['orderedCases'],statOnly=True)
    for p in t['resources']:
        a=asset(p)
        if isinstance(a,u.StaticMesh):out['meshes'].append(static(p))
    rigs={}
    for k,v in d['handContracts'].items():
        if v['host']!=h:continue
        for b,spec in v['variants'].items():
            if slot=='body'and b!=key:continue
            root=newmesh(spec['mesh'])
            bone=t.get('bone')or 'WPN_root'
            idx=root.get_bone_index(bone)
            ensure(idx>=0 and root.get_bone_index('WPN_SOCKET_Muzzle')>=0,k+' '+spec['mesh']+' '+bone)
            rigs[k+'/'+b]=idx
    ensure(rigs,label)
    out['hostBones']=rigs
    return out
def pair(cid,x):
    variants=[]
    for bR,bL in x['branchPairs']:
        arms=[]
        for tag in x['handContracts']:
            contract=d['handContracts'][tag]
            is_left=contract['mode']in ('pair_l','off','lone')
            v=contract['variants'][bL if is_left else bR]
            arms.append(newmesh(v['mesh']))
        ensure(len(arms)>0 and len(set(a.get_path_name()for a in arms))==len(arms),'instance')
        before=[pkg(a.get_skeletal_mesh_asset())for a in arms]
        if len(arms)==2:
            arms[1].set_skeletal_mesh_asset(None)
            ensure(pkg(arms[0].get_skeletal_mesh_asset())==before[0],'right overwritten')
            arms[1].set_skeletal_mesh_asset(asset(before[1]))
        ensure([pkg(a.get_skeletal_mesh_asset())for a in arms]==before,cid)
        variants.append([bR,bL,before])
    return variants
def base(tag,refs):
    out=[]
    for p in refs:
        a=asset(p)
        if isinstance(a,u.StaticMesh):out.append(static(p))
        else:out.append([pkg(a),a.get_class().get_name()])
    return out
for label,t in d['options'].items():
    fn=gun if label.startswith('HG')else partner
    results['attachments'][label]=protect(label,lambda:fn(label,t))
for label,x in d['pairAudit'].items():
    if x['branchPairs']:results['pairs'][label]=protect(label,lambda:pair(label,x))
for label,refs in {'TOR/BASE':['/Game/Weapons/WoodenTorch20261122/HearthWrapR7/SM_WrappedHearthTorch']+[p for p in d['pkgs']if '/WoodenTorch' in p],
    'BOOK/BASE':[p for p in d['pkgs'] if '/SpellbookEvildeer' in p],
    'SHD/BRACE':['/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_PistolBrace'+i for i in ('','Hit')]}.items():
    results['bases'][label]=protect(label,lambda:base(label,refs))
def clip(path):
    obj=asset(path)
    return dict(name=pkg(obj),duration=obj.get_play_length(),skeleton=pkg(obj.get_editor_property('skeleton')))
for key,path in read(folder/'player_body.json')['clips'].items():
    if key.startswith('DualPistol.'):results['clips'][key]=protect(key,lambda:clip(path))
dst.write_text(json.dumps(results,ensure_ascii=False),encoding='utf-8')
u.log('PI TRANSIENT INTERFACES '+str({k:len(v)for k,v in results.items()}))
