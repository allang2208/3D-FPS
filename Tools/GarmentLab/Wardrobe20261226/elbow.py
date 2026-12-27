"""Distinguish an open forearm seam from the ray origin leaving the elbow skin at high flexion."""
from arms import *
def edges(ref,hide,sides):
    b,a=unpack(key(ref),True)
    xyz=a['v']
    visible=~np.isin(slots(a),hide)
    t=a['t'][visible]
    # Reunite split UV and tangent vertices to 0.01 mm for counting geometric boundaries.
    p,remap=np.unique(np.rint(xyz*1000.),axis=0,return_inverse=True)
    tri=remap.ravel()[t]
    pairs=np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])
    pairs.sort(axis=1)
    pairs,freq=np.unique(pairs,axis=0,return_counts=True)
    boundary=pairs[freq==1]
    lines=p[boundary].mean(1)*.001
    result={}
    for s in sides:
        joint=np.array(next(q['tf'][:3]for q in b if q['name']=='lowerarm_'+s))
        d=np.linalg.norm(lines-joint,axis=1)
        result[s]=dict(nearest_open_edge_cm=round(float(d.min(initial=1000)),4),open_edges_in_10cm=int((d<=10.).sum()))
    return result
def main(ver):
    doc=read(batch/ver/'modular_outfits.json')
    out={}
    for sex in ['Jason','Kaitlin']:
        part=rigged(doc,sex)
        rows={}
        for src,v in part['profiles'].items():
            r=v['rig_profile']
            if r==sex:continue
            skinref=v.get('native_bare_skin') or v['base']
            hidden=sorted(set(v.get('base_hide_materials',[])+part['items']['ue_bandit_gloves']['covers']))
            code=r+'_'+key(skinref)+'_'+str(hidden)
            if code not in rows:
                rows[code]=dict(mesh=skinref,rig=r,hidden=hidden,results=edges(skinref,hidden,pg.sides(r)),drivers=[])
            rows[code]['drivers'].append(src)
        out[sex]=rows
        print(sex,len(rows),'skins',sum(len(v['drivers'])for v in rows.values()),'bindings')
        for row in rows.values():
            if any(z['open_edges_in_10cm']for z in row['results'].values()):print(row['rig'],row['results'])
    save(review/ver/'bandit_elbows.json',out)
if __name__=='__main__':main(sys.argv[1])
