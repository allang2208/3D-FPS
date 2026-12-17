"""T6 only. Coordinates are X outward from the room, Y along wall and Z up in metres."""
import numpy as np
# Inside the upper envelope of the actual V11 branches. The inner 3.2 m
# keeps the whole raised V18 grille (4.693m) below both the core and foliage.
curve=[(0.,5.252),(.15,5.24),(.3,5.215),(.45,5.185),(.6,5.148),(.75,5.096),(.9,5.035),
       (1.05,4.977),(1.2,4.903),(1.35,4.833),(1.5,4.77),(1.6,4.742),
       (1.67,4.60),(1.76,4.458),(1.85,4.321),(1.96,4.168),(2.08,4.036),
       (2.22,3.934),(2.34,3.848),(2.48,3.747),(2.62,3.686),(2.75,3.668)]
breaks,levels=zip(*curve)
def arch(y):
    return np.interp(np.abs(y),breaks,levels)
def hull(x0,x1,top,width,offset=0.,step=.079,face_variation=0.):
    # One closed envelope with shared vertices on every return. The inner face
    # and the corridor face follow the same silhouette through the full depth.
    vs=[];fs=[];norms=[]
    half=sorted(set([q for q in breaks if q<width]+[width]))
    half=[a+(b-a)*j/math.ceil((b-a)/step) for a,b in zip(half,half[1:]) for j in range(math.ceil((b-a)/step))]+[width]
    yy=[-a for a in half[:0:-1]]+half
    def add(f,ax):
        fs.append(tuple(f));norms.append(ax)
    rows=[]
    n=1 if not face_variation else 30
    for i,y in enumerate(yy):
        lo=arch(y)+offset
        ring=[]
        for j in range(n+1):
            t=j/n
            z=lo+(top-lo)*t
            d=face_variation*(.42*math.sin(2.83*y+z)+.31*math.cos(4.81*z-.77*y)+.27*math.sin(i*17.78+j*10.8))
            # Recess the connection behind the bark and into the cheeks at each side.
            off=.124*max(0.,1.-(z-lo)/.34) if face_variation else 0.
            ring.append((len(vs),len(vs)+1))
            vs.extend([(x0+d+off,y,z),(x1-.64*d,y,z)])
        if rows:
            prev=rows[-1]
            for j in range(n):
                for k in range(2):
                    f=[prev[j][k],ring[j][k],ring[j+1][k],prev[j+1][k]]
                    add(f if k else f[::-1],0)
            for j in (0,n):
                f=[prev[j][0],prev[j][1],ring[j][1],ring[j][0]]
                add(f if j else f[::-1],2)
        if i==0 or i==len(yy)-1:
            for j in range(n):
                f=[ring[j][0],ring[j][1],ring[j+1][1],ring[j+1][0]]
                add(f if i==0 else f[::-1],1)
        rows.append(ring)
    return vs,fs,norms
