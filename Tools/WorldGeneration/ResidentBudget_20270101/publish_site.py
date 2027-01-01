from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
W=ROOT/'Work/ResidentBudget_20270101'
W.mkdir(exist_ok=True,parents=True)
sys.path.insert(0,str(ROOT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=True)
import unreal as u
u.load_module('StaticMeshEditor')
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
base='/Game/ForestPathStudy/VillageRegion/SulfurMine/Meshes/SM_SM_'
def prop(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def describe(o):
    body=prop(o,'body_setup')
    b=prop(prop(body,'agg_geom'),'box_elems',[])
    rows=[]
    for r in b:
        c=prop(r,'center');rot=prop(r,'rotation')
        rows.append([c.x,c.y,c.z,*[prop(r,k) for k in 'xyz'],rot.pitch,rot.yaw,rot.roll])
    m=[]
    for s in o.static_materials:
        mat=s.material_interface; parent=mat
        while prop(parent,'parent'):parent=parent.parent
        m.append([str(s.material_slot_name),mat.get_name() if mat else '', parent.get_name() if parent else '',str(prop(parent,'blend_mode'))])
    n=S.get_lod_count(o)
    return dict(boxes=rows,mats=m,collision=str(prop(body,'collision_trace_flag')),collision_lod=prop(o,'lod_for_collision'),
        verts=[S.get_number_verts(o,i) for i in range(n)],faces=[o.get_num_triangles(i) for i in range(n)],
        sections=[o.get_num_sections(i) for i in range(n)],screens=list(S.get_lod_screen_sizes(o)),bounds=str(o.get_bounds()))
def write(n,v):(W/n).write_text(json.dumps(v,indent=1,ensure_ascii=False),encoding='utf8')
def compact(boxes):
    # Rows [cx, cy, cz, dx, dy, dz, pitch, yaw, roll]. Only axis-aligned exterior
    # wall runs can merge. Never touch a stair, floor, sill, window gap, rail or roof.
    items=[(i,list(r)) for i,r in enumerate(boxes)]
    def wall(b):
        if any(abs(a)>.001 for a in b[6:]) or b[5]<10:return None
        if abs(abs(b[0])-336.)<.01 and 21.99<=b[3]<=30.:return 0
        if min(abs(abs(b[1])-v) for v in (376.,400.))<.01 and 21.99<=b[4]<=30.:return 1
        return None
    def span(b,i):
        return b[i]-b[i+3]*.5,b[i]+b[i+3]*.5
    def same(a,b,i):
        return abs(a[i]-b[i])<.002 and abs(a[i+3]-b[i+3])<.002
    def combine(a,b):
        thin=wall(a)
        if thin is None or thin!=wall(b) or abs(a[thin]-b[thin])>.001:return
        along=1-thin
        for main,other in [(along,2),(2,along)]:
            if not same(a,b,other):continue
            a0,a1=span(a,main);b0,b1=span(b,main)
            if max(a0,b0)>min(a1,b1)+.003:continue
            # Favour exact runs. Variations between flat infill and shallow
            # vertical timber are allowed only within 16 mm on either side.
            if abs(a[thin+3]-b[thin+3])>3.201:continue
            lo=min(a0,b0);hi=max(a1,b1)
            r=list(a)
            r[main]=(hi+lo)*.5;r[main+3]=hi-lo
            r[thin+3]=max(a[thin+3],b[thin+3])
            return r
    # Bound the total expansion against each original member, not just its neighbour.
    memberships={i:[i] for i in range(len(boxes))}
    for exact in [True,False]:
        while True:
            changed=False
            for i,(key,a) in enumerate(items):
                for j in range(i+1,len(items)):
                    other,b=items[j]
                    merged=combine(a,b)
                    if not merged:continue
                    ids=memberships[key]+memberships[other]
                    thickness=3+wall(merged)
                    extra=merged[thickness]-min(boxes[x][thickness] for x in ids)
                    if extra>(.001 if exact else 3.201):continue
                    memberships[key]=ids
                    items[i]=(key,merged)
                    items.pop(j)
                    changed=True;break
                if changed:break
            if not changed:break
    return [(k,b,memberships[k]) for k,b in items]

# Explicit remake from either the recorded donor or the live native LOD0
# source models. This is not an automatic retry or a queue continuation.
import os
contract=json.loads((HERE/'packages.json').read_bytes())
source={}
hashes={}
for key,row in contract.items():
    package=ROOT/(row['pkg'].replace('/Game/','Content/')+'.uasset')
    h=hashlib.sha256(package.read_bytes()).hexdigest()
    if h not in (row['source_hash'],row['published_hash']):raise RuntimeError('External revision '+key)
    hashes[key]=h
    source[key]=describe(u.load_asset(row['pkg']))
    if source[key]['mats']!=row['slots']:raise RuntimeError('Slot table changed '+key)
W=W/('rebuild-'+os.environ['FPSGAME_QUEUE_BATCH'])
W.mkdir(parents=True,exist_ok=False)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check(key):
    file=base.replace('/Game/','Content/')+key+'.uasset'
    if sha(ROOT/file)!=hashes[key]:raise RuntimeError('Changed input '+key)
    return ROOT/file
report={'version':'ResidentBudget R1','assets':{}}
staged={}
for k,old in source.items():
    check(k)
    o=u.load_asset(base+k)
    assert o and describe(o)['mats']==old['mats'],k
    if k=='WorkerShelter_V3' and hashes[k]==contract[k]['source_hash']:
        body=o.get_editor_property('body_setup')
        a=body.get_editor_property('agg_geom')
        rows=list(a.get_editor_property('box_elems'))
        assert len(rows)==len(old['boxes'])==171
        result=compact(old['boxes'])
        new=[]
        for key,b,ids in result:
            box=rows[key]
            if len(ids)>1:
                box.set_editor_property('center',u.Vector(*b[:3]))
                for axis,value in zip('xyz',b[3:6]):box.set_editor_property(axis,value)
            new.append(box)
        a.set_editor_property('box_elems',new)
        body.set_editor_property('agg_geom',a)
        report['wall_groups']=[ids for _,_,ids in result if len(ids)>1]
    if not u.ResidentSceneAuthoring.build_mine_detail(o):raise RuntimeError('Unable to assemble '+k)
    out=describe(o)
    print('RESIDENT_DETAIL',k,out['faces'],out['sections'],len(out['boxes']),flush=True)
    write('staging-'+k+'.json',out)
    assert out['mats']==old['mats'] and out['collision']==old['collision'] and out['collision_lod']==old['collision_lod']
    assert len(out['boxes'])==(132 if k=='WorkerShelter_V3' else len(old['boxes']))
    assert all(m>n>0 for m,n in zip(out['faces'],out['faces'][1:]))
    if k=='WorkGround_Terrain':
        assert len(out['faces'])==4 and out['faces'][0]<contract[k]['old_tris'][0]
    else:
        assert out['faces'][0]==old['faces'][0] and out['sections'][-1]<out['sections'][0]
    report['assets'][k]=out
    if out['faces']!=contract[k]['new_tris'] or out['sections']!=contract[k]['segments']:
        raise RuntimeError('This engine revision requires a new authoring pass: '+k)
    staged[k]=o
for k in staged:check(k)
for k,o in staged.items():
    f=check(k)
    if not u.EditorAssetLibrary.save_loaded_asset(o,False):raise RuntimeError('Could not save '+k)
    report['assets'][k]['sha256']=sha(f)
    write('saved.json',report)
