from poses import *
def build():
    points=[];tri=[];materials=[];corners=[];weights=[];offset=0
    pts=np.asarray(basis['base'])
    slots=['M_N9_Manny_UpperArm','M_N9_Manny_Forearm','M_N9_Manny_Hand','M_N9_Crown','M_N9_Chassis','M_N9_Walnut','M_N9_Magazine','M_N9_ReserveMagazine']
    def add(v,t,uv,weight,material):
        nonlocal offset
        points.append(v);tri.append(t+offset);corners.append(uv);offset+=len(v)
        materials.append(material);weights.append(weight.astype('f'))
    w=np.zeros((len(pts),len(names)),'f');w[:,armidx]=wts
    which=np.array([0 if k.startswith(('clavicle','upperarm')) else 1 if k.startswith('lowerarm') else 2 for k in bones])
    add(pts,faces,F['uv'][F['tri']].reshape(-1,2),w,which[wts[faces].mean(1).argmax(1)])
    parts=json.loads((r2/'mesh.json').read_text())
    buffers=np.load(r2/'body.npz')
    for j,(tag,bone,atlas) in enumerate(parts):
        if 'StackB' in bone:bone='N9_RoundB'
        if 'StackA' in bone:bone='WPN_Bullet'
        buf=buffers[str(j)];v,t=np.unique(buf,axis=0,return_inverse=True)
        t=t.reshape(-1,3)
        verts=v[:,:3]@D[:3,:3]
        w=np.zeros((len(verts),len(names)),'f');w[:,idx[bone]]=1
        mat_id=7 if bone in ('N9_MagazineB','N9_FollowerB','N9_RoundB','N9_DisplayRound') else 3+atlas
        add(verts,t,buf[:,6:8],w,np.full(len(t),mat_id))
    maps=export/'Maps';maps.mkdir(exist_ok=True)
    for f in (approved.parent.parent/'R2/Model/Maps').glob('T_N9_*.png'):
        if f.stem.endswith(('BaseColor','NormalDX','ORM')):shutil.copy2(f,maps/f.name)
    np.savez(job/'Mesh.npz',co=np.vstack(points),faces=np.vstack(tri),uv=np.vstack(corners),weight=np.vstack(weights),material=np.concatenate(materials),slots=slots,arm_count=len(pts),raw=RAW,right=right)
    print('mesh',offset,sum(map(len,tri)))
if __name__=='__main__':build()
