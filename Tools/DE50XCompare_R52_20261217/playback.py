"""First-person read-only MDL playback for visual comparison only. All buffers live in RAM."""
from reference import *
from PIL import ImageFilter
import math
sys.path.insert(0,str(work.parent/'DE50XReview_R51_20261217'/'py'))
import moderngl as gl
def boneinfo(b):
    bones=parts(b,156,216)
    names=[rel(b,p) for p in bones]
    inverse=np.broadcast_to(np.eye(4),(len(bones),4,4)).copy()
    for j,p in enumerate(bones):inverse[j,:3]=np.frombuffer(b,'<f4',12,p+96).reshape(3,4)
    return names,inverse
def material(k):
    v=get(k).decode('utf8','replace').lower().replace(chr(92),'/')
    def texture(tag):
        m=re.search(r'\$'+tag+r'["\s]+([^"\s]+)',v)
        if m is None:return
        tex='materials/'+m[1].strip() +'.vtf'
        if tex not in db and tex not in vpk:return
        b=get(tex);w,h=U(b,16),U(b,18);fmt=I(b,52)
        if fmt in (13,14,15):
            n=((w+3)//4)*((h+3)//4)*(8 if fmt==13 else 16)
            if I(b,8)>=3:
                tabs=[I(b,x+4) for x in range(80,80+8*I(b,68),8) if b[x:x+3]==b'0\x00\x00']
                if tabs:
                    entry=tabs[0]
                    for j in range(1,b[56]):
                        entry+=max(1,(w>>j)//4)*max(1,(h>>j)//4)*(8 if fmt==13 else 16)
                    img=b[entry:entry+n]
                else:img=b[-n:]
            else:img=b[-n:]
            return Image.frombytes('RGBA',(w,h),img,'bcn',({13:1,14:2,15:3}[fmt],))
        if fmt==0:return Image.frombytes('RGBA',(w,h),b[-4*w*h:])
        return None
    return texture('basetexture'),texture('bumpmap')
def buffers(model,names):
    b=get(model);v=get(model[:-4]+'.dx90.vtx');raw=get(model[:-4]+'.vvd')
    if not (I(raw,8)==I(v,16)==I(b,8)):raise ValueError('model package mismatch')
    if I(raw,48)!=0:raise ValueError('VVD fixup table requires an explicit LOD')
    bind,inv=boneinfo(b)
    mappings=np.array([names.index(k) if k in names else -1 for k in bind])
    parents=[I(b,x+4) for x in parts(b,156,216)]
    stride=48;n=I(raw,16);index=I(raw,56)
    def arr(dx,sz,fmt):return np.ndarray((n,sz),fmt,raw,index+dx,(stride,np.dtype(fmt).itemsize))
    weights=arr(0,3,'<f4').copy()
    indices=arr(12,3,'u1').copy().astype('i')
    count=arr(15,1,'u1')
    weights[np.arange(3)[None,:]>=count]=0
    indices[weights==0]=0
    if np.max(abs(weights.sum(1)-1))>.001:raise ValueError('weights')
    xyz=arr(16,3,'<f4');norm=arr(28,3,'<f4');uv=arr(40,2,'<f4')
    dirs=[S(b,I(b,p)).replace(chr(92),'/') for p in parts(b,212,4)]
    mats=[rel(b,p) for p in parts(b,204,64)]
    skin=np.frombuffer(b,'<u2',I(b,220),I(b,228))
    render=[]
    for j,(body,h) in enumerate(zip(parts(b,232,16),parts(v,28,8))):
        active=1 if model==key and j==0 else 0
        mode=h+I(v,h+4)+8*active
        lod=mode+I(v,mode+4)
        mdl=body+I(b,body+12)+active*148
        for l in range(I(v,lod)):
            mesh=lod+I(v,lod+4)+l*9;md=mdl+I(b,mdl+76)+l*116
            first=I(b,mdl+84)//48+I(b,md+12)
            tex=mats[skin[I(b,md)]]
            candidates=['materials/'+q.rstrip('/')+'/'+tex+'.vmt' for q in dirs]
            vmt=next(k for k in candidates if k in db or k in vpk)
            for gx in range(I(v,mesh)):
                g=mesh+I(v,mesh+4)+gx*25
                vert=np.ndarray((I(v,g),),'<u2',v,g+I(v,g+4)+4,(9,)).astype('i')
                strip=np.frombuffer(v,'<u2',I(v,g+8),g+I(v,g+12))
                for z in range(I(v,g+16)):
                    st=g+I(v,g+20)+z*27
                    if v[st+18]&1==0:raise ValueError('Not a triangle list')
                    ids=first+vert[strip[I(v,st+4):I(v,st+4)+I(v,st)]]
                    if ids.max()>=n:raise ValueError('Mesh range')
                    render.append((vmt,ids.astype('i')))
    # Unanimated attachment children inherit their parents' bind-space transforms.
    def palette(world):
        out=np.zeros((len(bind),4,4))
        for i,k in enumerate(mappings):
            if k>=0:out[i]=world[k]@inv[i]
            elif parents[i]>=0:out[i]=out[parents[i]]
            else:out[i]=np.eye(4)
        return out
    print(model,'vertices',n,'triangles',sum(len(i) for _,i in render)//3,'unlinked',[(bind[i],int((indices==i).sum())) for i in range(len(bind)) if mappings[i]<0 and i in indices])
    return np.column_stack([xyz,norm,uv,weights,indices]).astype('f'),render,palette
ASSETS=[key]+['models/zeron/att_vm_p25_pi_decho_'+suffix+'.mdl' for suffix in ('barrel_v0_lod0','grip_v0','trig_v0','mag_v0')]+['models/weapons/c_arms_hev.mdl']
if __name__=='__main__':
    at,n,script=source()
    for f in ASSETS:
        data,groups,fun=buffers(f,n)
        for k,ix in groups:
            q=data[ix]
            pos=(fun(at(0))[q[:,11:14].astype('i')]*q[:,8:11,None,None]).sum(1)
            loc=np.einsum('nij,nj->ni',pos[:,:3,:3],q[:,:3])+pos[:,:3,3]
            print(k,loc.min(0).round(2),loc.max(0).round(2),[im.size if im else None for im in material(k)])
