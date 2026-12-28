"""Continuous scale courses, independently articulated underarm return and tucked, tapered tassets."""
from needle import *
from scutes import belt_height
from scipy.ndimage import gaussian_filter1d

def ranks(hull,leaf):
    count=30
    hull.xy[:,0]=hull.xy[:,-1]=(hull.xy[:,0]+hull.xy[:,-1])*.5
    # All positions depend on the continuous course coordinate, including across the spine seam.
    def torso(col,y):
        t=y/9.8
        phi=tau*col/count
        phi+=.033*np.sin(2*phi+.18*y)-.021*np.sin(3*phi-.34*y)
        ca=np.cos(phi);side=np.sin(phi)
        front=np.maximum(ca,0.)
        back=np.maximum(-ca,0.)
        z0=126.8-4.17*back**2-.98*side
        x=14.36*side
        zEnd=belt_height(x)+.36
        z=z0+(zEnd-z0)*t
        z+=(1.36*side**2-.58*ca+.24*np.sin(4*phi+1.1))*np.sin(t*np.pi)
        z+=.112*np.sin(9*phi+.77*y)
        margin=.525+.244*front*np.exp(-((z-117.4)/3.82)**2)-.218*smooth((t-.72)*3.55)
        return hull.at(np.arctan2(side,ca),z,margin)
    # A flexible fabric foundation sits under the hinged rows. It follows the fitted shirt.
    s,y=np.meshgrid(np.linspace(-count/2,count/2,121),np.linspace(.04,9.64,35))
    liner,D=torso(s,y)
    liner-=D*.264
    surface('Cuirass_indigo',liner,basis.coat.wt(liner),'Ink')
    for row in range(9):
        for j in range(count):
            c=j-count/2+.5*(row%2)
            center,_=torso(np.array([c]),np.array([row]))
            x,y,z=center[0]
            # The sleeve owns the top of the armhole. Terminate the body course
            # underneath its inner edge rather than running through the entire arm.
            flex=abs(x)>12.49 and -7.67<y<5.28 and z>117.72
            label='Scale_axilla' if flex else 'Scale_ring_%02d'%row
            leaf(label,torso,row,c,99,(j*7+11*row)%16,'hinge' if flex else 'wrap')
    # One continuous lower ring begins behind the belt. Sweep up across the coat vent.
    def skirt(col,y):
        phi=tau*col/count
        opening=smooth((y-3.52)/4.5)
        phi+=np.tanh(phi/.18)*opening*(.151*np.exp(-((phi/.95)**2))+.052*np.sin(abs(phi)))
        ca=np.cos(phi);side=np.sin(phi)
        back=np.maximum(0,-ca)
        x=14.56*side
        z=belt_height(x)-.48-2.36*y
        z+=smooth(y/3.1)*(.78*np.cos(2*phi)+.47*np.sin(5*phi)+.42*back)
        z-=smooth(y/6.6)*(.83*np.sin(3*phi)+.68*side)
        margin=.342+.548*smooth((y-.5)/1.25)
        if 'hip_stand' in globals():margin+=hip_stand*smooth((y-.48)/1.88)
        return hull.at(np.arctan2(side,ca),z,margin)
    for row in range(3):
        for j in range(count):
            c=j-count/2+.5*(row%2)
            leaf('Scale_haunch_%02d'%row,skirt,row,c,99,(j*5+row*11)%16,'hip')
    for sign,side in [(-1,'r'),(1,'l')]:
        for row,num in enumerate([7,6,5,4,3],3):
            for j in range(num):
                c=sign*(j+(9-num)/2-.5)
                leaf('Scale_skirt_'+side,skirt,row,c,99,(j*7+3*row+sign)%16,'hip')
        p,w,N=M.all_layers['Sleeve_'+side]
        # Crown, anterior return, hinge lining and back: no rigid bridge across the armpit.
        # The medial plates are shorter, tucked above the elbow, with a smaller stand-off.
        origin=10 if sign>0 else 30
        segments=13
        def coords(col,y):
            a=tau*col/segments
            ca=np.cos(a)
            k=origin+sign*(40*col/segments+.25*np.sin(2*a+y*.4))
            medial=.5-.5*ca
            start=10.12+.64*sign-1.67*medial+.48*np.sin(2*a+.33)+2.16*smooth((medial-.656)/.34)
            end=21.17+.23*ca-.55*medial-.22*np.cos(a-.4)
            return start+(end-start)*y/6.83,k%40
        def cap(c,y):
            I,J=coords(c,y)
            q,W,D=pad('Sleeve_'+side,I,J,.185)
            return q,D
        for row in range(-2,6):
            for j in range(segments):
                c=j-6+(.5 if row%2 else 0)
                if row<0 and abs(c)<3.5:continue
                i,k=coords(c,row+.66)
                i=int(round(i));k=int(round(k))%40
                wt=mix(w[i,k],w[i+1,k],.39)
                leaf('Shell_mantle_'+side,cap,row,c,99,(5*j+7*row+sign)%16,
                     'hinge' if abs(c)>3.55 else 'shoulder',wt)
        # Cuff and binding use actual circumference rather than stretching a leather square.
        I,J=np.meshgrid(np.linspace(21.31,22.55,7),np.arange(41),indexing='ij')
        q,bind,D=pad('Sleeve_'+side,I,J,.13+.106*np.sin((I-21.31)*np.pi/1.24))
        width=np.cumsum(np.r_[0,np.linalg.norm(np.diff(q[3],axis=0),axis=1)])
        uv=np.stack([np.broadcast_to(width/16,I.shape),(I-21.31)*.06],axis=2)
        sheet(q,bind,uv,grid(*I.shape),5,'Arm_binding')
        for b in (1,-2):
            thin_tube('Sleeve_welt',q[b]+D[b]*.038,.049,bind[b],'Brass' if b==1 else 'Leather',5)
            if b==1:stitch('Bind_thread',q[b+1]+D[b+1]*.05,bind[b+1],.028,'Book',.47)
