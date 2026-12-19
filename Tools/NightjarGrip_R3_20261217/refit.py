from opts import *
a=corrected('idle')
for zk in [0,.17,.33,.45]:
 for yk in [.0,.22,.44,.65]:
    b=a['bones'].copy()
    for name,h in [('index',zk),('middle',-.085),('ring',-.048),('pinky',-.03)]:
        for j in bone_set(name,'l'):
            b[0,j,:3,3]+=a['actors'][0,0,:3,:3]@np.array([.025,yk if name=='index' else .06,h])
    add('left%0.2f,%0.2f'%(zk,yk),dict(a,bones=b),0)
for k,label in [('inspect_empty','A'),('inspect_xmaglrg_empty','L')]:
 a=oldclip(k)
 for z in ['actors','bones']:a[z]=a[z].astype('d')
 for i,bias in enumerate([[0,-1,1],[0,-1.5,1],[0,-2.5,1],[.15,-1.2,.8],[-.5,-1.,1.6],[.2,-1.,1.8],[.2,-.6,1.3],[0,-1,1.5]]):
    for sl in [.21,.43,.64]:
        b=dict(a,bones=a['bones'].copy());thumb(b,k,(-1.28,-6.22,-5.24),bias,sl)
        add('thumb%s%d_%.2f'%(label,i,sl),b,320)
write()
