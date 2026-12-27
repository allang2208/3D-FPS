"""Fit each R9 layer to Kaitlin's native rest skeleton before applying the player's pose."""
from common import *
import numpy as np
import gzip

at=PROJECT/'SourceAssets/ArcaneTemplarSet20261202'
def mesh(path):return json.loads(gzip.decompress(path.read_bytes()))
def unit(x):return x/np.maximum(1.e-9,np.linalg.norm(x,axis=-1,keepdims=True))
def smooth(x):
    a=np.clip(x,0.,1.)
    return a*a*(3.-2.*a)

target=mesh(at/'Cuirass/Authored/cuirass_Kaitlin_world.json.gz')['bones']
dest={b['name']:b for b in target}

def adapt(data,part):
    bones=data['bones']
    src={b['name']:b for b in bones}
    xyz=np.asarray(data['positions'])
    tri=np.asarray(data['triangles'])
    n=np.asarray(data['normals'])
    if part=='Helmet_Socket':
        # Keep the faceplate rigid in head space. Taper the flexible neck curtain toward the collar.
        z=xyz[:,0]
        neck=smooth((-z-3.)/12.)
        p=xyz*np.stack([.976+.035*neck,.986+.024*neck,.975+.035*neck],axis=1)
        p[:,1]-=.45
        data['attachment_frame']={k:v for k,v in dest['head'].items() if k!='name'}
    else:
        # Basis vectors are stored by row. Remap all native correctives, including the finger chains.
        rot=np.zeros((len(xyz),3,3))
        shift=np.zeros_like(xyz)
        mapped=[]
        transforms={}
        for b in bones:
            if b['name'] not in dest:continue
            t=dest[b['name']]
            m=np.asarray(b['axes']).T@np.asarray(t['axes'])
            transforms[b['index']]=(m,t['position']-np.array(b['position'])@m,t['index'])
        for i,row in enumerate(data['weights']):
            links=[]
            for j,w in row:
                m,q,k=transforms[j]
                rot[i]+=w*m
                shift[i]+=w*q
                links.append([k,w])
            mapped.append(links)
        p=np.einsum('vi,vij->vj',xyz,rot)+shift
        n=unit(np.einsum('tvi,tvij->tvj',n,rot[tri]))
        data['weights']=mapped
        if part in ('Cuirass','Legs','LegsStandard'):
            # One continuous waist remap for the belt, skirt, proxy and both trouser options.
            x,y,z=xyz.T
            anchors=['pelvis','spine_01','spine_02','spine_03','spine_04','spine_05','neck_01','head']
            old=np.array([src[k]['position'] for k in anchors])
            new=np.array([dest[k]['position'] for k in anchors])
            envelope=smooth((z-60)/24)*(1.-smooth((abs(x)-15)/6))
            for name,start,count in data['regions']:
                if name.startswith(('Arm_','Pauldron','Elbow','Vambrace')):
                    envelope[start:start+count]=0.
            hip=1.-smooth((z-92)/17)
            chest=smooth((z-108)/15)*(1.-smooth((z-134)/11))
            profile=np.stack([x*(.955+.068*hip),y*(.958+.06*hip)+chest*1.45*smooth(y/10)+
                       np.interp(z,old[:,2],new[:,1]-old[:,1]),np.interp(z,old[:,2],new[:,2]-old[:,2])+z],axis=1)
            p+=(profile-p)*envelope[:,None]
        if part=='Boots':
            p[:,2]-=p[:,2].min()*(1.-smooth((xyz[:,2]-5)/14))
        # Carry the differential of the fitted surface into the baked corner normals.
        def basis(q):
            a,b,c=q[tri].transpose(1,0,2)
            e=unit(b-a)
            z=unit(np.cross(e,c-a))
            return np.stack([e,np.cross(z,e),z],axis=1)
        m=basis(xyz).transpose(0,2,1)@basis(p)
        fitted=np.asarray(data['normals'])@m
        good=np.linalg.norm(fitted,axis=2)>.5
        n[good]=unit(fitted[good])
    data.update(bones=target,positions=p.round(6).tolist(),normals=n.round(7).tolist(),
                source=data['source'].replace('Jason','Kaitlin')+'_PlayerR1')
    return data

out=OUT/'Kaitlin'
out.mkdir(parents=True,exist_ok=True)
for part in ('Cuirass','Legs','LegsStandard','Gauntlets','Boots','Helmet_Socket'):
    for lod in ('','_LOD1','_LOD2'):
        file=part+lod+'.json.gz'
        d=adapt(mesh(SRC/'Stage2R9/Authored'/file),part)
        (out/file).write_bytes(gzip.compress(json.dumps(d,separators=(',',':')).encode(),compresslevel=4,mtime=0))
    print('Authored',part,flush=True)
recipe=read(at/'at_robe_collision_kaitlin.json')
recipe.update(method='PriestessGuard_Kaitlin_PlayerR1',cloth_profile=read(SRC/'Stage2R9/Drape/pg_robe_collision_jason.json')['cloth_profile'])
write(out/'pg_robe_collision_kaitlin.json',recipe)
