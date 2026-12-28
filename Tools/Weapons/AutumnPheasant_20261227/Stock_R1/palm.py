"""Sculpt the 725 rear in the project's normalized game-art coordinates."""
from pathlib import Path
import sys,bpy,math,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import pi,sin,cos,sqrt
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'Modern_R2'),str(HERE.parent/'Modern_R1')]
from paths725 import *
from craft import sx,shape,bolt
def spline(rows,div=7):
    v=np.array(rows,dtype=float)
    slopes=np.gradient(v[:,1:],v[:,0],axis=0)
    for i in range(len(rows)-1):
        a,b=v[i],v[i+1];d=b[0]-a[0]
        for t in np.arange(div)/div:
            u=1-t
            yield (a[0]+t*d,*((1+2*t)*u*u*a[1:]+t*u*u*d*slopes[i]+(1+2*u)*t*t*b[1:]-t*t*u*d*slopes[i+1]))
    yield rows[-1]

def tail(bare):
    label='Grip only' if bare else 'Integral heel seat'
    sx.group('20 • '+label)
    # Close the entire grip back with a continuously curved, rolled cross-section.
    rows=[(-30.5,261.4,264.7,3.),(-29.6,258.7,268.6,7.4),(-28.1,256,272.25,10.1),
      (-25.,252.4,276.85,11.52),(-22,252.3,279.1,11.74),(-20,258.0,279.4,11.74),
      (-17,266.35,278.65,12.31),(-14,266,276.99,13.16),(-8,261.48,272.7,14.98),
      (0,255.35,267.,15.82),(9,248.6,260.55,16.23),(16,241.8,255.16,16.58),
      (22,232.45,250.24,16.96),(26,222.4,246.83,17.21),(30,214.64,243.57,17.44),
      (34,209.5,240.25,17.52),(39,205.13,237.25,17.47),(43,203.42,234.98,17.07)]
    rows+=([(46,203.05,232.4,15.82),(49,202.65,228.26,13.43),(51,202.83,223.66,11.25),(52.5,203.38,217.28,8.47),(53.6,204.16,211.33,5.07),(53.97,205.1,207.8,2.1)] if bare else
        [(48,203.05,235.45,16.52),(52,203.1,235.6,15.31),(55,205.2,235.56,13.93),(57.6,209.16,235.6,11.1),(59.9,214.8,234.15,7.2),(60.92,220,231.63,4.9),(61.31,223.7,229.05,2.63),(61.4,225.8,227.2,.55)])
    def surface(row,a):
        z,left,right,w=row
        return ((left+right)*.5+(right-left)*.5*sx.sp(cos(a),.685),w*sx.sp(sin(a),.71),z)
    shell=shape('Sculpted grip back',list(spline(rows)),surface,sx.steel,'socket',92)
    bpy.context.view_layer.update()
    tree=BVHTree.FromObject(shell,bpy.context.evaluated_depsgraph_get())
    donor=bpy.data.objects['725 • Walnut palm / common carrier']
    wood=BVHTree.FromPolygons([donor.matrix_world@v.co for v in donor.data.vertices],[p.vertices[:] for p in donor.data.polygons])
    def height(x,z,source=tree):
        hit=source.ray_cast(Vector((x,.0+60,z))*.001,Vector((0,-1,0)))[0]
        return hit.y*1000 if hit is not None else 0.
    def pos(x,z,s,h):
        return (x,s*(max(height(x,z),height(x,z,wood))+h),z)
    # Closed Bezier escutcheon: front sweep, rounded toe and a taper into the palm.
    outline=[]
    for arc in [[(210.2,39.7),(210.1,44.8),(214.5,47.05),(219.45,46.95)],
        [(219.45,46.95),(226.0,46.84),(228.7,40.15),(231.2,35.7)],
        [(231.2,35.7),(233.7,31.25),(240.1,25.4),(239.65,24.6)],
        [(239.65,24.6),(239.2,23.8),(231.8,27.2),(226.25,28.78)],
        [(226.25,28.78),(219.59,30.68),(210.33,32.82),(210.2,39.7)]]:
        a,b,c,d=[Vector(v) for v in arc]
        for k in range(18):
            t=k/18;u=1-t
            outline.append(a*u**3+3*b*u*u*t+3*c*u*t*t+d*t**3)
    n=len(outline);centre=Vector((219.9,38.45))
    for s in [-1,1]:
        def field(row,a):
            q,d=row
            p=centre+(outline[round(a*n/(2*pi))%n]-centre)*q
            return pos(p.x,p.y,s,d)
        def skin(name,rows,mat):
            return shape(name,rows,field,mat,'socket',n)
        skin('Rolled escutcheon',[(.995,-.73),(1.,.022),(.991,.15),(.974,.21),(.925,.26),(.89,.155),(.86,-.06)],sx.onxy)
        skin('Champagne outline',[(.959,.165),(.954,.26),(.942,.285),(.923,.285),(.917,.22)],sx.champagne)
        skin('Recessed satin leaf',[(.915,-.09),(.922,.18),(.904,.298),(.875,.36)]+[(q,.366+.097*(1-q)) for q in np.linspace(.84,.017,29)],sx.ti)
        # Small wheel with a blind, profiled drive on a conformal gasket.
        x,z=centre;r=4.55
        y=height(x,z)+.46
        before=set(sx.coll.objects)
        bolt(x,y,z,r,s,.35)
        for o in set(sx.coll.objects)-before:
            for v in o.data.vertices:
                vx,vy,vz=v.co*1000
                v.co.y+=s*(height(vx,vz)+.46-y)*.001
            o.data.update()
        for shift,rad,mat in [(0,.53,sx.onxy),(.1,.245,sx.champagne)]:
            track=[]
            for z in np.linspace(-18.,24.45,77):
                x=260.-.732*z-.6+shift
                track.append(pos(x,z,s,.18 if not shift else .605))
            sx.wire('Continuous back trim',track,rad,mat,'socket')
        # Replace the exposed angular end of the legacy insert with a short rolled lip.
        sx.wire('Palm foot edge',[pos(x,z,s,.15) for x,z in [(255,-24.4),(257,-25.5),(259,-26.23),(261,-26.64),(263,-26.83),(265,-26.56),(267,-26.13),(269,-25.72),(271,-24.63),(272,-23.65)]],.28,sx.champagne,'socket')
    return list(sx.coll.objects)

def control(obs,key,expr):
    for ob in obs:
        ob['APX2_rear']=key
        for prop in ('hide_render','hide_viewport'):
            d=ob.driver_add(prop).driver;d.type='SCRIPTED'
            v=d.variables.new();v.name='rear';v.type='SINGLE_PROP'
            v.targets[0].id=ctrl;v.targets[0].data_path='["Stock"]'
            d.expression=expr
if __name__=='__main__':
    bpy.ops.wm.open_mainfile(filepath=str(ART/'Modern_R3'/'725_X_Stock_R3.blend'),load_ui=False)
    sc=bpy.context.scene
    ctrl=sc.objects['00 • 725 | 配件切换']
    bpy.context.preferences.filepaths.save_version=0
    for ob in list(sc.objects):
        if ob.get('APX2_rear')=='all common' and not ob.name.startswith('725 • Walnut palm'):
            bpy.data.objects.remove(ob,do_unlink=True)
    sx.palette()
    control(tail(False),'fitted seat','rear == 0 or rear == 6')
    control(tail(True),OPTS[6],'rear != 6')
    ctrl.id_properties_ui('Stock').update(min=0,max=6,default=0,description='0 玄羽    1 骨架    2 轻型    3 高性能    4 伸缩    5 可调式    6 无托')
    ctrl['Stock']=6;ctrl.update_tag();sc.frame_set(sc.frame_current)
    sc['AP725_release']='Stock_R1  /  725 原厂后托栏'
    for doc in bpy.data.texts:
        if '换装说明' in doc.name:doc.write('\n6   无托 / 725_stockless\n')
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'725_Rears.blend'),compress=True)
    print('725: common and closed palm saved',flush=True)
