"""Measure the source thumb against the triangles of the actual weapon module, not the nearest low-poly corner."""
from library import *
from ingest import reader
import struct
from scipy.spatial import cKDTree
import trimesh
def samples(key):
    d=np.load(work/'Reference'/(key+'.npz'));names=d['names'].tolist()
    return {k:v for k,v in zip(names,d['pose'].swapaxes(0,1))}
def readmesh(tier):
    get,entries=reader();stem='models/kyo/att_vm_p55_pi_mike2011_'+tier+'_v0_lod0'
    b=get(stem+'.mdl');v=get(stem+'.dx90.vtx');raw=get(stem+'.vvd')
    I=lambda f,o:struct.unpack_from('<i',f,o)[0]
    def bn(i):p=I(b,160)+216*i;return b[p+I(b,p):b.index(b'\0',p+I(b,p))].decode()
    j=next(i for i in range(I(b,156)) if bn(i)=='j_mag1')
    T=np.eye(4);T[:3,:]=np.frombuffer(b,'<f4',12,I(b,160)+216*j+96).reshape(3,4)
    count=I(raw,16);start=I(raw,56)
    xyz=np.ndarray((count,3),'<f4',raw,start+16,(48,4))
    ids=np.ndarray((count,),'u1',raw,start+12,(48,))
    assert I(raw,48)==0 and I(b,8)==I(raw,8)==I(v,16)
    tris=[]
    for bi in range(I(b,232)):
        body=I(b,236)+16*bi;h=I(v,32)+bi*8
        mode=h+I(v,h+4);lod=mode+I(v,mode+4);mdl=body+I(b,body+12)
        for i in range(I(v,lod)):
            mesh=lod+I(v,lod+4)+i*9;md=mdl+I(b,mdl+76)+i*116
            first=I(b,mdl+84)//48+I(b,md+12)
            for gx in range(I(v,mesh)):
                g=mesh+I(v,mesh+4)+gx*25
                vert=np.ndarray((I(v,g),),'<u2',v,g+I(v,g+4)+4,(9,)).astype('i')
                strip=np.frombuffer(v,'<u2',I(v,g+8),g+I(v,g+12))
                for z in range(I(v,g+16)):
                    st=g+I(v,g+20)+z*27
                    if not v[st+18]&1:raise ValueError('Not a triangle list')
                    ix=first+vert[strip[I(v,st+4):I(v,st+4)+I(v,st)]]
                    f=ix.reshape(-1,3);tris.append(f[(ids[f]==j).all(1)])
    p=xform(xyz.astype('d'),T)*S
    return trimesh.Trimesh(p,np.vstack(tris),process=False)
def nearest(mesh,q):
    # The original surface is only used in memory.
    p,sep,idx=trimesh.proximity.closest_point(mesh,q)
    return p,sep
def measure():
    for key,tier in [('inspect_empty','mag'),('inspect_xmag_empty','xmag'),('inspect_xmaglrg_empty','xmaglrg')]:
        d=samples(key);src=readmesh(tier)
        A=inv(d['j_mag1']);pt=np.stack([(A@d['j_thumb_le_'+str(i)])[:,:3,3] for i in range(1,5)],1)
        closest,dist=nearest(src,pt[:,3])
        np.savez(work/'Reference'/(tier+'_readout.npz'),closest=closest,dist=dist,points=pt)
        print(tier,len(src.faces),dist[[280,290,300,305,310,320,335,344,349,353,356,360]].round(2),pt[320,3].round(2),closest[320].round(2))
if __name__=='__main__':measure()
