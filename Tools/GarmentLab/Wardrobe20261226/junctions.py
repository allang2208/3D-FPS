"""Joint cross-sections of actual fitted world assemblies in the reference pose. Retain raw hits."""
from arms import *
import functools
@functools.lru_cache(12)
def asset(ref,lod):
    bones,levels=unpack(key(ref))
    return levels[min(lod,len(levels)-1)]
def selected(doc,pb,g,sex):
    b=rigged(pb,sex);x=rigged(doc,sex);it=x['items']
    hat,s,p,h,f=g['pieces']
    profile=x['profiles'][b['body_mesh']]
    q=outfit(x,b,sex,g)
    inner=it[s].get('underlayer_meshes',{})
    skin=it[h].get('skin_meshes',{}).get(sex)or profile.get('native_bare_skin')or profile['base']
    q['skin']=inner.get(skin,skin)
    for k in ['pants','boots']:q[k]=inner.get(q[k],q[k])
    if it[h].get('glove_in_base')and not profile.get('separate_gloves'):q['gloves']=None
    hidden=set(profile.get('base_hide_materials',[]))
    for name in [s,p,h,f]:
        t=it[name];hidden.update(t.get('rig_world_covers',{}).get(sex,t.get('world_covers',t.get('covers',profile.get('shirt_covers',[])if name==s else []))))
    return q,sorted(hidden)
def sweep(refs,level,hide,axis,origin,minz,maxz,thresh):
    z=unit(axis)
    x=unit(np.cross(z,np.eye(3)[np.argmin(abs(z))]))
    axes=np.stack((x,np.cross(z,x),z),axis=1)
    h=np.linspace(minz,maxz,32)
    fields={}
    for role,ref in refs.items():
        if not ref:continue
        a=asset(ref,level)
        v=a['v'];t=a['t']
        if role=='skin':t=t[~np.isin(slots(a),hide)]
        local=(v-origin)@axes
        valid=(local[:,2]<maxz+7.)&(local[:,2]>minz-7.)&(np.sum(local[:,:2]**2,axis=1)<(thresh+7.)**2)
        tri=t[valid[t].any(1)]
        rays0=cover(local,tri,h,rays)
        fields[role]=(rays0>.025)&(rays0<thresh)
    visible=sum(fields.values())
    missed=(visible==0)
    return dict(missed=int(missed.sum()),max_ring_missed=int(missed.sum(1).max()),rings=[[round(float(q),2),int(m)] for q,m in zip(h,missed.sum(1))if m],skin_only=int(((visible==1)&fields.get('skin',False)).sum()),overlap=int((visible>=2).sum()),rays=visible.size)
def main(ver):
    mo=read(batch/ver/'modular_outfits.json')
    body=read(batch/ver/'player_body.json')
    out={}
    for sex in ('Jason','Kaitlin'):
        b=rigged(body,sex);bones,a=unpack(key(b['body_mesh']),True)
        j={r['name']:np.array(r['tf'][:3])for r in bones}
        out[sex]={}
        for g in read(batch/ver/'inventory.json')['sets']:
            q,hide=selected(mo,body,g,sex)
            name=g['id'];d={}
            for level in range(3):
                arms={k:q[k] for k in ['shirt','gloves','skin']}
                legs={k:q[k] for k in ['pants','boots','skin']}
                waist={k:q[k] for k in ['shirt','pants','skin']}
                middle=j['pelvis']
                first=5. if sex=='Jason' else 2.5
                data=dict(waist=sweep(waist,level,hide,np.array([0.,0.,1.]),middle,first,first+12.,25.))
                for side in ('l','r'):
                    w,e,a,k,f=[j[bone+'_'+side] for bone in ['hand','lowerarm','upperarm','calf','foot']]
                    data['wrist_'+side]=sweep(arms,level,hide,e-w,w,-.15,6.,10.5)
                    data['elbow_'+side]=sweep(arms,level,hide,e-w,e,-7.,.05,12.)
                    data['ankle_'+side]=sweep(legs,level,hide,k-f,f,2.,20.,13.)
                    data['knee_'+side]=sweep(legs,level,hide,k-f,k,-6.,5.,14.)
                d[str(level)]=data
            out[sex][name]=d
            save(review/ver/'junctions.json',out)
            print(sex,name,[{k:r['missed'] for k,r in z.items()if r['missed']}for z in d.values()],flush=True)
if __name__=='__main__':main(sys.argv[1])
