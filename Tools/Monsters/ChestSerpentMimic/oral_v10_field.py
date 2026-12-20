"""Continuous posterior oral wall in centimetres. Shared by Blender and the texture baker."""
import numpy as np

def smooth(a,b,x):
    f=np.clip((x-a)/(b-a),0,1)
    return f*f*(3-2*f)

def bell(t):
    return np.exp(-t*t)

def wall(x,z):
    # Broad, laterally offset esophageal inlet. No angular coordinate or central vertex.
    mid=151.8+.049*x+1.27*np.sin(.146*x+.61)+.38*np.sin(.32*x-.28)
    dz=z-mid
    width=3.15+.67*np.sin(.164*x-.34)+.29*np.cos(.36*x)
    left=smooth(-24,-13,x)
    right=1-smooth(10,21,x)
    opening=left*right
    core=opening*bell(dz/(width*.67+.28))
    recess=bell((x+1.75)/24)*bell(dz/7.55)
    # Asymmetric lips, each smoothly disappearing into the cheek. Each lateral
    # fold has its own direction, arc length and width. The centre stays quiet.
    upper=bell((dz-width-.47)/2.18)*bell((x+4.9)/18.5)
    lower=bell((dz+width+.34)/2.65)*bell((x-3.3)/16.7)
    ridges=0
    for xc,zc,length,thickness,skew,bow,relief in [
        (-24,157.1,10.9,1.64,-.43,.70,1.33),
        (-30,151.7,7.55,1.89,-.64,1.32,1.71),
        (-23,144.5,8.00,1.61,.46,1.26,1.28),
        ( 24,155.6,9.65,2.39,.48,.94,1.86),
        ( 30,149.5,7.1,1.83,.31,1.55,1.52),
        ( 20,144.4,9.1,1.56,-.38,-.6,1.38),
        (  2,161.2,13.8,1.44,.13,-.94,.86),
    ]:
        s=(x-xc)/length
        q=(z-zc-skew*(x-xc)-bow*np.sin(2.2*s+.15))/thickness
        ridges+=relief*bell(s)*bell(q)
    margin=smooth(31,41,abs(x))
    depth=3.2*recess+3.65*core
    base=-60.35+1.14*margin-1.75*smooth(6,16,abs(z-150))
    relief=1.68*upper+1.26*lower+ridges
    return base+depth-relief,core,recess,relief
