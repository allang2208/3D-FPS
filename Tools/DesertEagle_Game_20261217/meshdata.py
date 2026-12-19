from poses import *
def build():
    points=[];tri=[];materials=[];corners=[];weights=[];offset=0
    pts=np.asarray(basis['base'])
    slots=['M_DE50_Manny_UpperArm','M_DE50_Manny_Forearm','M_DE50_Manny_Hand','M_DE50_Gunmetal','M_DE50_Graphite','M_DE50_Magazine','M_DE50_ReserveMagazine']
    def add(v,t,uv,weight,material):
        nonlocal offset
        points.append(v);tri.append(t+offset);corners.append(uv);offset+=len(v)
        materials.append(material);weights.append(weight.astype('f'))
    w=np.zeros((len(pts),len(names)),'f');w[:,armidx]=wts
    which=np.array([0 if k.startswith(('clavicle','upperarm')) else 1 if k.startswith('lowerarm') else 2 for k in bones])
    add(pts,faces,F['uv'][F['tri']].reshape(-1,2),w,which[wts[faces].mean(1).argmax(1)])
    for piece in ['Display','Crown','Accent','Shell','Reserve']:
        x=section('Shell' if piece=='Reserve' else piece)
        v=x['co'].astype('d');t=x['vi'][x['tri']]
        material=np.full(len(t),3)
        main={'Display':'WPN_root','Crown':'WPN_Slide','Accent':'WPN_Hammer','Shell':'WPN_SOCKET_Magazine','Reserve':'DE_MagazineB'}[piece]
        groups=np.full(len(v),idx[main])
        if piece=='Display':
            v[catch['ids']]=catch['flat']
            groups[catch['ids']]=idx['WPN_SlideRelease'];groups[trigger['ids']]=idx['WPN_Trigger']
            material[x['mid']==0]=4
        if piece in ('Shell','Reserve'):
            v=xform(v,slot);material[:]=5 if piece=='Shell' else 6
        outp=xform(v,inv(pivot))
        add(outp,t,x['uv'][x['tri']].reshape(-1,2),np.eye(len(names),dtype='f')[groups],material)
    np.savez(job/'Mesh.npz',co=np.vstack(points),faces=np.vstack(tri),uv=np.vstack(corners),weight=np.vstack(weights),material=np.concatenate(materials),slots=slots,arm_count=len(pts),raw=RAW,right=right)
    print('mesh',offset,sum(map(len,tri)))
if __name__=='__main__':build()
