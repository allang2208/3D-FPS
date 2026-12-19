from samplemesh import *
for name in ['inspect_empty','inspect_xmag_empty','inspect_xmaglrg_empty']:
    a=corrected(name);j=np.arange(285,362)
    b=a['bones'][j].astype('d');m=a['actors'][j].astype('d')
    points=deform(inv(m[:,9])[:,None]@b)
    np.savez(work/(name+'_thumb.npz'),sample=j,p=points)
    tip=points[:,wts[:,index['thumb_03_l']]>.60].mean(1)
    print('tip local changes',name, norm(np.diff(tip[:31],axis=0)).round(2))
