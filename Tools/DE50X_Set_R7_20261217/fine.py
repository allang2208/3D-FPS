from refine import *
def equip():
    a=np.load(work/'equip3.npz')
    p=a['p'];m=a['m'];b=a['bones'];g=a['contact']
    # Rigid registration of the small patch at the onset of first draw.
    # The chain curves retain the source motion. The support guide supplies
    # the pressed soft-tissue limit at the outermost joint.
    pts=xform(p[:26],inv(m[:26,0]))
    f=spread(weight(['middle_02_r','middle_03_r']),5)
    weight_mask=np.clip(f*2.5,0,1)
    pad=pts[17].copy()
    for j in range(4,23):
        amount=smooth(5.,8.,j)*(1-smooth(15.,18.,j))
        pts[j]+=(pad-pts[j])*weight_mask[:,None]*amount
        p[j]=xform(pts[j],m[j,0])
    np.savez(work/'equip.npz',p=p,m=m,bones=b,contact=g)
if __name__=='__main__':equip()
