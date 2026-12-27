"""Camera positions in Blender centimetres. Movement integrates the same unobstructed
in/out curve as the native stroke. All held poses after the clip return to Idle."""
import math
moves=[
    ('ram','Attack_AntlerRam',8,72,27),
    ('sweep','Attack_MeleeSweep',9,84,23),
    ('dive','Attack_Dive',10,78,37),
    ('gust','Attack_WingGust',11,216,33),
    ('song','Skill_Lullaby',12,120,86)]
def ease(t,a,b):
    v=min(1.,max(0.,(t-a)/(b-a)))
    return v*v*(3-2*v)
def travel(key,t):
    if key=='ram':return 73.6*ease(t,.36,.52)
    if key=='sweep':return 18*ease(t,.26,.39)+36.4*ease(t,.59,.79)
    if key=='dive':return 235.2*ease(t,.4,.73)
    return 0.
def camera_params(key,t,wide):
    # Fixed world cameras. The long shots show the full 840 / 1520 cm wave.
    offset=travel(key,t)
    if key=='ram':
        yaw,elev,dist,fov,x,z=(-56,13,432,28,41,18) if not wide else (-14,18,477,28,39,21)
    elif key=='sweep':
        yaw,elev,dist,fov,x,z=(-29,25,541,27,45,14) if not wide else (-61,49,618,26,64,22)
    elif key=='dive':
        yaw,elev,dist,fov,x,z=(-66,11,586,31,121,48) if not wide else (-31,19,643,31,115+.43*(offset-115),43)
    elif key=='gust':
        yaw,elev,dist,fov,x,z=(-50,17,524,24,28,27) if not wide else (-74,32,1190,38,410,5)
    else:
        yaw,elev,dist,fov,x,z=(-18,12,488,24,6,36) if not wide else (-76,27,1840,40,756,13)
    return yaw,elev,dist,fov,(x-offset,0,z)
def eye(key,t,wide):
    yaw,el,dist,_,(x,y,z)=camera_params(key,t,wide)
    a=math.radians(yaw)
    h=math.radians(el)
    r=dist*math.cos(h)
    return (x+r*math.cos(a),-y-r*math.sin(a),z+dist*math.sin(h)-31.9)
