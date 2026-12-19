from solve import *
a=oldclip('idle')
d=inv(a['actors'][0,0].astype('d'))@a['bones'][0].astype('d')
samples=[]
for i in [0.,.06,.105,.145,.18]:
 for ang in [0.,.55,1.,1.5]:
    for o in range(3):
        tmp=d.copy()
        for typ,offset in [('thumb',[-1.,-.32,.12]),('index',[0,.07,1.1]),('middle',[0,1.,-.24]),('ring',[0,1.,-.58]),('pinky',[0,1.,-.68])]:
            ids=chain(typ,'l')
            v=np.array(offset)
            if o==1 and typ!='thumb':v[0]=.35
            if o==2 and typ!='thumb':v[0]=-.35
            dx=v*i
            tmp[ids,:3,3]+=dx
            if typ not in ['thumb','index']:
                pivot=tmp[ids[0],:3,3];R=Rotation.from_euler('z',-ang,degrees=True).as_matrix()
                tmp[ids,:3,3]=(tmp[ids,:3,3]-pivot)@R.T+pivot
                tmp[ids,:3,:3]=R@tmp[ids,:3,:3]
        samples.append(tmp)
np.save(work/'rests.npy',deform(np.array(samples)))
