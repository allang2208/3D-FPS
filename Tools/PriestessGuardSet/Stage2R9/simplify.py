"""Progressive Jason topology. Never touch a high-poly or an authored source file.
Cage return edges, normal splits, UV charts and the skin field constrain each collapse.
Outputs preserve the UE corner winding and per-section material names of the parents.
"""
from paths_pg import *
from loops import trim,omit
import ctypes as ct
import re,shutil,gzip,hashlib
from functools import lru_cache

api=ct.CDLL(str(WORK/'pg_reduce.dll')).pg_reduce
api.argtypes=[ct.c_int,ct.c_int]+[ct.c_void_p]*12
api.restype=ct.c_int
author=OUT/'Authored'
author.mkdir(parents=True,exist_ok=True)
binding=OUT/'Binding'
binding.mkdir(exist_ok=True)

# (fractions, L0 quadric error budget in cm, L0 skin redistribution limit).
# Fractions are goals. Protected features and geometric tolerances take priority.
def budget(n):
    if n=='Proxy':return (1.,1.,1.),0.,0.
    if 'BevorFaceplate' in n:return (.57,.35,.18),.054,.0
    if 'SkullDome' in n or 'BrowReinforce' in n:return (.496,.254,.116),.128,.0
    if 'DarkInterior' in n or 'Baffle' in n or 'EyeCup' in n:return (.22,.12,.075),.42,.0
    if 'Plume_' in n:return (.68,.34,.17),.168,.0
    if 'Shaft_' in n:return (.49,.18,.08),.115,.0
    if n.startswith('Cuirass_') and n.endswith(('Upper','Lower')):return (.478,.26,.125),.142,.02
    if n.startswith('Pauldron_Bowl_'):return (.495,.27,.145),.135,.025
    if n.startswith(('Pauldron','Elbow')) and not re.search('Roll|Trim|Band|Boss|Rivet',n):return (.57,.30,.15),.115,.025
    if n.startswith('Pend_'):return ((1.,.92,.7) if 'Glass' in n or 'Core' in n else (.78,.41,.24)),.072,.01
    if n.startswith('ChainLink_'):return (.73,.44,.27),.143,.01
    if 'Surcoat_Wing' in n:return (1.,.68,.43),.105,.19
    if 'MailleGroin' in n:return (1.,.53,.29),.065,.10
    if 'Aventail' in n or 'Maille' in n:return (.80,.52,.28),.1,.20
    if 'InnerSleeve' in n:return (.47,.295,.155),.21,.36
    if 'ArmingTrousers' in n:return (.38,.20,.095),.28,.36
    if 'LeatherGlove' in n:return (.664,.405,.226),.104,.188
    if '_Tile' in n:return (1.,.69,.42),.055,.17
    if 'Gasket' in n or 'Recess' in n or 'Boot_LeatherCore' in n:return (.34,.19,.103),.168,.16
    if n.startswith('Gauntlet_') and 'Cuff' not in n:return (.85,.48,.30),.078,.15
    if 'Knee_Wing' in n or 'Knee_Poleyn' in n:return (.65,.37,.21),.099,.04
    if n.startswith(('Greave_Front_','Greave_Rear_','Legs_Cuisse_')):return (.42,.235,.13),.158,.03
    if n.startswith('Sabaton_Lame'):return (.69,.399,.245),.117,.16
    if re.search('Rivet|Pivot|Boss|Studs|Chape|Keeper|Buckle',n):return (.67,.39,.23),.126,.14
    if re.search('Band|Roll|Trim|Lip|Strap|Ring|Cuff|Cord',n):return (.44,.22,.125),.141,.18
    return (.52,.28,.145),.153,.21

def load(k):
    src=(PREV if k.startswith('Helmet') else BODY)/'Authored'/(k+'.json.gz')
    return json.loads(gzip.decompress(src.read_bytes()))

def save(k,d):
    raw=json.dumps(d,separators=(',',':'),allow_nan=False).encode()
    (author/(k+'.json.gz')).write_bytes(gzip.compress(raw,compresslevel=4,mtime=0))

def reduce(k,d):
    p=np.array(d['positions'],np.float64)
    f=np.array(d['triangles'],np.int32)
    uv=np.array(d['uv'],np.float64)
    no=np.array(d['normals'],np.float64)
    mat=np.array(d['triangle_materials'],np.int32)
    jid=np.zeros((len(p),8),np.int32); val=np.zeros((len(p),8),np.float64)
    for i,lst in enumerate(d['weights']):
        for j,(bi,w) in enumerate(lst):jid[i,j]=bi;val[i,j]=w
    tex=np.array([key in ('Plate','HelmPlate','Mail','HelmMail','Wool','HelmPlume') for key in d['keys']],np.int32)
    sections=[*d['regions']]
    end=sum(count for _,_,count in sections)
    if k=='Cuirass':sections.append(['Proxy',end,len(p)-end])
    section=np.empty(len(p),np.int32)
    for i,(_,first,count) in enumerate(sections):section[first:first+count]=i
    fs=section[f[:,0]]
    order=np.argsort(fs,kind='stable')
    cut=np.searchsorted(fs[order],np.arange(len(sections)+1))
    stages=[[] for _ in range(3)]
    region_report=[]
    for i,(name,start,count) in enumerate(sections):
        ids=order[cut[i]:cut[i+1]]
        nf=len(ids)
        if not nf:continue
        t=np.ascontiguousarray(f[ids]-start,dtype='i')
        m=mat[ids]
        verts=p[start:start+count]
        locks=np.zeros(count,np.int32)
        # Preserve the entire slit periphery and the cut-through vent walls.
        if 'BevorFaceplate' in name:
            locks[np.unique(t[m==d['keys'].index('Iron')])]=1
        # At the tied waist and split edge, the visible and simulated layers stay registered.
        if name.startswith('Surcoat'):
            locks[(verts[:,2]>100.)|((np.abs(verts[:,0])<3.)&(verts[:,2]>85.))]=1
        if name.startswith('Gauntlets_LeatherGlove'):
            bone_names=d['bones']
            for j,w in enumerate(d['weights'][start:start+count]):
                if any(bone_names[b]['name'].startswith(('thumb_01','pinky_03')) and a>.45 for b,a in w):
                    locks[j]=1
        goals,cap,skin=budget(name)
        levels=np.array([[max(6,round(nf*q)),cap*factor,max(.00001,skin*blend),cos]
                         for q,factor,blend,cos in zip(goals,[1.,2.80,6.64],[1.,2.1,3.95],[.834,.625,.435])],np.float64)
        out=np.empty((3,nf,4),dtype=np.int32)
        sizes=np.zeros(3,dtype=np.int32)
        args=(verts,t,m,uv[ids],no[ids],jid[start:start+count],val[start:start+count],locks,tex,levels,out,sizes)
        if t.min()<0 or t.max()>=count or not all(q.flags.c_contiguous for q in args):
            raise RuntimeError('Need a contiguous component '+name)
        status=api(count,nf,*[x.ctypes.data for x in args])
        if status:raise RuntimeError((name,status))
        for l,total in enumerate(sizes):
            if omit(name,l):
                sizes[l]=0
                continue
            r=out[l,:total]
            regular=trim(name,verts,t,m,no[ids],uv[ids],l)
            if regular is not None and len(regular)<=total:
                r=regular
                sizes[l]=len(r)
            mapped=np.column_stack([ids[r[:,0]],ids[r[:,1:]//3]*3+r[:,1:]%3])
            stages[l].append(mapped.astype('i'))
        region_report.append(dict(piece=name,original=nf,levels=sizes.tolist()))
    payload={}
    for lod,group in enumerate(stages):
        rows=np.vstack(group)
        payload['wedges'+str(lod)]=rows
    np.savez_compressed(binding/(k+'_source_corners.npz'),**payload)
    store(RECEIPTS/(k+'-parts.json'),region_report)
    return payload,sections

def export(k,src,levels,sections):
    p=np.asarray(src['positions']);f=np.asarray(src['triangles'])
    no=np.array(src['normals']).reshape(-1,3)
    uv=np.array(src['uv']).reshape(-1,2)
    m=np.array(src['triangle_materials'])
    stats=[]
    for lod in range(3):
        rows=levels['wedges'+str(lod)]
        face=rows[:,0]
        wedges=rows[:,1:]
        v=f.ravel()[wedges]
        used,remap=np.unique(v.ravel(),return_inverse=True)
        tris=remap.reshape(-1,3)
        pieces=[]
        for name,a,n in sections:
            if name=='Proxy':continue
            begin,finish=np.searchsorted(used,[a,a+n])
            if finish>begin:pieces.append([name,int(begin),int(finish-begin)])
        data=dict(src,positions=p[used].tolist(),triangles=tris.tolist(),regions=pieces,
                  weights=[src['weights'][idx] for idx in used],uv=uv[wedges].tolist(),normals=no[wedges].tolist(),
                  triangle_materials=m[face].tolist(),source=src['source']+'_R9_LOD'+str(lod))
        hidden=int(np.sum(m[face]==src['keys'].index('Proxy'))) if 'Proxy' in src['keys'] else 0
        stats.append(dict(display=len(face)-hidden,proxy=hidden,vertices=len(used)))
        save(k+('_LOD'+str(lod) if lod else ''),data)
    counts=[v['display'] for v in stats]
    print(k,len(f)-stats[0]['proxy'],'->',counts,flush=True)
    return stats

report={}
for name in CATS:
    d=load(name)
    payload,sections=reduce(name,d)
    rec=export(name,d,payload,sections)
    report[name]=dict(source=len(d['triangles'])-rec[0]['proxy'],levels=rec,
        reference_bones=len(d['bones']),influences=len({b for row in d['weights'] for b,w in row if w>0}))
    # Apply the same contractions to the fitted socket coordinates and non-boot cuff.
    if name=='Helmet':export('Helmet_Socket',load('Helmet_Socket'),payload,sections)
    if name=='Legs':export('LegsStandard',load('LegsStandard'),payload,sections)
    store(RECEIPTS/'topology.json',report)
(OUT/'Drape').mkdir(exist_ok=True)
shutil.copy2(BODY/'Drape/pg_robe_collision_jason.json',OUT/'Drape/pg_robe_collision_jason.json')
print('Totals',sum(q['source'] for q in report.values()),[sum(q['levels'][i]['display'] for q in report.values()) for i in range(3)],flush=True)
