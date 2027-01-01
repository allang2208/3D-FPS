"""Cross-check against authoritative assets outside the clean production processes."""
from stage16 import *
from fbx14 import extract,compare
from mesh16 import mesh
import numpy as np
def graph(p):
    h=hashlib.sha256()
    for k0,(t,x)in sorted(extract(p).items()):h.update(str(k0).encode());h.update(t);h.update(x)
    return h.hexdigest()
def geometry(ref,p):
    x,m=mesh(ref);y,n=mesh(p);require(set(x)==set(y)and m==n,(p,m,n))
    errors={};h=hashlib.sha256()
    for k0 in sorted(x):
        a=x[k0];b=y[k0];require(a.shape==b.shape and np.isfinite(b).all(),(p,k0,a.shape,b.shape))
        if 'Tangents'in k0 or 'Binormals'in k0 or k0.endswith('/Normals'):
            e=float(np.max(np.abs(a-b)));require(e<=2e-6,(p,k0,e));errors[k0]=e
        elif k0=='/Edges':
            # Polygon connectivity is checked independently. Edge-list serialization can be permuted.
            idx=y['/PolygonVertexIndex'].reshape(-1,3).copy();idx[:,2]=-idx[:,2]-1
            def edges(s):return np.sort(np.stack([idx.ravel()[s],np.roll(idx,-1,axis=1).ravel()[s]],axis=-1),axis=1)
            def norm(t):return t[np.lexsort((t[:,1],t[:,0]))]
            require(np.array_equal(norm(edges(a)),norm(edges(b))),(p,'edges'))
        else:
            require(np.array_equal(a,b),(p,k0,int(np.sum(a!=b))))
        if 'Tangent'not in k0 and 'Binormal'not in k0 and k0!='/Edges'and not k0.endswith('/Normals'):h.update(b.tobytes())
    return dict(verts=len(y['/Vertices'])//3,faces=len(y['/PolygonVertexIndex'])//3,slots=n,geometry=h.hexdigest(),vector_error=errors)
def compare_ak(g,base,originals):
    prod=base/'Products';r=load(prod/'firelance_v4_rail_report.json')
    scores={}
    for section,folder in [('V4',R/'FBX'),('V5',V5/'FBX')]:
        for f in sorted((prod/section).glob('SM_AKM_RedRidge*.fbx')):
            ref=folder/f.name
            require(originals[rel(ref)]['sha256']==sha(ref),ref)
            row=geometry(ref,f);err=row.pop('vector_error');scores[f.name]=row
            print(f.name,row['faces'],max(err.values()),flush=True)
    require(len(scores)==10 and all(r[k]['rail_tris']==728 for k in ('exterior','optic_clear')),g)
    require(r['rail_spec_ue_cm']['slot_ys']==[41.2,42.2,43.2,44.2,45.2],r)
    for key in ('exterior','optic_clear'):
        row=r[key];require(row['final_tris']==row['orig_tris']+728 and row['uv_channels']==1 and len(row['slots'])==2,key)
        require(row['orig_tris']==load(R/'v4_bake_export_report.json')[key]['tris'],key)
    return dict(models=scores,spec=r['rail_spec_ue_cm'],uv_box=r['uv_box'],max_direction_delta_limit=2e-6)
def compare_m16(g,base,orig):
    prod=base/'Products';doc=load(prod/'authored.json');historical=load(SP/'authored.json')
    require(doc['complete']and len(doc['editable_sources'])==6 and len(doc['clips'])==18 and len(doc['inputs'])==12,g)
    require(set(doc['clips'])==set(historical['clips']),g)
    out={}
    for n,row in doc['clips'].items():
        ref=historical['clips'][n]
        require({**row,'file':ref['file']}==ref,(n,row))
        p=Path(row['file']);target=Path(ref['file'])
        require(p.is_relative_to(prod)and target.is_relative_to(SP)and sha(target)==orig[rel(target)]['sha256'],p)
        delta=compare(target,p)
        require(not delta['changed']and delta['per_curve']==[row['samples']]and row['sample_rate']==120,(n,delta))
        out[n]=dict(**delta,digest=graph(p))
    for n,rec in doc['inputs'].items():
        q=Path(rec['path']);require(q.is_relative_to(base)and sha(q)==rec['sha256'],n)
    # Refresh the exact set of sprint pairs from the current shared profile recipe.
    pairs=load(base/rel(ASM/'manifest.json'))['profiles'];reg=load(SP/'import-receipt.json')
    mapped={}
    for row in pairs:
        if row['weapon']!='ue_m16a2':continue
        f=row['family'];saved_row=reg['profiles'][f]
        approved=saved_row['refreshed'];use=[]
        for p in row['pairs']:
            if p['role']not in ('sprint_enter','sprint_loop','sprint_exit'):continue
            kind=p['role'].split('_')[1].title()
            pair=dict(role=p['role'],base=doc['clips']['Base/'+kind]['asset'],authored=doc['clips'][f.title()+'/'+kind]['asset'])
            require(pair in approved and p['base'].split('.')[0]==pair['base']and p['authored'].split('.')[0]==pair['authored'],(f,p,pair))
            use.append(pair)
        require(len(use)==3 and sha(UE/(row['asset'][6:]+'.uasset'))==saved_row['sha256'],f)
        mapped[f]=use
    require(len(mapped)==5,'profile routing')
    print(len(out),'FBX',sum(v['samples']for v in out.values()),len(mapped),'profiles')
    return dict(clips=out,pairs=mapped)
def run(g,label):
    base=WORK/g/label;orig=baseline(g);meta=load(base/'inputs.json');r=record(g)
    require(meta==load(plan(g)/rel(profile(g)))and sha(base/'produce16.py')==sha(HERE/'produce16.py'),'input mapping')
    seen=load(base/'reads.json')
    require(not seen['denied']and {n.lower()for n in meta['files']}<=set(seen['seen']),'read set')
    require(not any('beforepackages' in s or 'backup_pretacticalrail' in s for s in seen['seen']),'snapshot')
    for n,v in meta['files'].items():require(sha(base/n)==v['sha'],n)
    log=(base/'production.log').read_text(encoding='utf8',errors='replace')
    require('GENERATION_COMPLETE'in log and not re.search('Traceback|Error:|failed to load|missing file',log,re.I),g)
    result=(compare_ak if g=='C-06'else compare_m16)(g,base,orig)
    if label=='Released':require(load(r/'Trial.json')==result,'unstable')
    dump(r/(label+'.json'),result)
    dump(r/(label+'-reads.json'),dict(when=now(),manifest=meta,native=load(base/'native.json'),observed=seen))
    dump(r/(label+'-files.json'),{k:{**ident(p),'sha256':sha(p)}for k,p in table(base).items()})
    print(now(),g,label,'pass',flush=True)
if __name__=='__main__':run(*sys.argv[1:3])
