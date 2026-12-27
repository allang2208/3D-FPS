"""Scan actual paired neck, torso and garments on horizontal planes. Mark visible hand-off regions for inspection."""
from arms import *
def probe(ref,planes,offset,span):
    _,a=unpack(key(ref),True)
    x=a['v']-offset
    tri=a['t']
    valid=(x[:,2]>=planes[0]-4.)&(x[:,2]<=planes[-1]+4.)&(np.linalg.norm(x[:,:2],axis=1)<span+5.)
    tri=tri[valid[tri].any(axis=1)]
    data=cover(x,tri,planes,rays)
    data[data>span]=0.
    return data
def main(ver):
    inv=read(batch/ver/'inventory.json')
    m=read(batch/ver/'modular_outfits.json')
    p=read(batch/ver/'player_body.json')
    out={}
    for sex in inv['wear']:
        b=rigged(p,sex)
        q=rigged(m,sex)
        profile=q['profiles'][b['body_mesh']]
        offset=np.array([0.,0.,0.])
        planes=np.arange(139. if sex=='Jason' else 132.,155. if sex=='Jason' else 147.,.25)
        skin=profile['native_bare_skin']
        face=b['heads'][b['default_head']]['mesh']
        head=probe(face,planes,offset,13.)
        neck=probe(skin,planes,offset,13.)
        avatar=np.maximum(neck,head)
        out[sex]={}
        for g in inv['sets']:
            name=g['id']
            fit=outfit(q,b,sex,g)
            hat=b['head_equipment'][g['pieces'][0]]
            data={}
            for title in ('shirt','owner'):
                cloth=probe(fit[title],planes,offset,14.)
                active=(cloth>0)&(avatar>0)
                rows=[]
                for j,z in enumerate(planes):
                    inside=(avatar[j]-cloth[j])[active[j]]
                    exterior=cloth[j]>0
                    rows.append(dict(z_cm=z,rays=int(exterior.sum()),interface=int(active[j].sum()),
                        inward_over_2mm=int((inside>.2).sum()),p95_mm=round(float(np.percentile(inside,95)*10),2) if len(inside) else None))
                data[title]=dict(mesh=fit[title],planes=rows)
            data['face_visible']=not hat.get('hide_head_mesh')
            out[sex][name]=data
            st=[q for q in data['shirt']['planes'] if q['interface']>40]
            print(sex,name,'neck rings',len(st),'flag',sum(v['inward_over_2mm'] for v in st),'max p95',max((v['p95_mm'] for v in st),default=None))
    save(review/ver/'neck_sections.json',out)
if __name__=='__main__':main(sys.argv[1])
