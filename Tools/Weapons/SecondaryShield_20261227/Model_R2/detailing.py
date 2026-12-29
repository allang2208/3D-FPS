"""SD-01, second machining pass. All distances in the original concept frame."""
import bpy,bmesh,math
from math import sin,cos,tau
from mathutils import Vector,Matrix

def octagon(dx,dy,c):
    a,b=dx/2,dy/2
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
def build(collections,mats,high):
    def solid(name,section,mat,loops,close=False,bevel=0.):
        n=len(loops[0]);v=sum(loops,[]);f=[]
        for k in range(len(loops) if close else len(loops)-1):
            a=k*n;b=(a+n)%len(v)
            for i in range(n):
                j=(i+1)%n
                f.append((a+i,a+j,b+j,b+i))
        if not close:f.extend([list(range(n))[::-1],list(range(len(v)-n,len(v)))])
        me=bpy.data.meshes.new(name)
        me.from_pydata(v,[],f);me.update()
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(me);bm.free()
        obj=bpy.data.objects.new(name,me)
        collections[section].objects.link(obj)
        if mat:me.materials.append(mats[mat])
        if bevel and (high or bevel>=.07):
            m=obj.modifiers.new('Edge break','BEVEL')
            m.width=bevel;m.segments=3 if high else 1;m.harden_normals=True
            w=obj.modifiers.new('Face normals','WEIGHTED_NORMAL');w.keep_sharp=True
        return obj

    def detail(name,sec,m,pt,U,V,N,profile,levels,close=False,bevel=0):
        pt,U,V,N=map(Vector,(pt,U,V,N))
        loops=[[tuple(pt+U*(u*sx+dy*v)+V*(v*sy)+N*z) for u,v in profile] for z,sx,sy,dy in levels]
        return solid(name,sec,m,loops,close,bevel)
    def strip(name,sec,m,pt,U,V,N,w,h,c,lo,hi,b=.045,shear=0.):
        return detail(name,sec,m,pt,U,V,N,octagon(w,h,c),[(lo,1,1,shear),(hi,1,1,shear)],False,b)
    def rim(name,sec,m,pt,U,V,N,profile,ku,kv,rise,breakage=.02):
        stages=[(-.057,1.,1.,0.),(rise*.57,1.,1.,0.),(rise,(1+ku)*.5,(1+kv)*.5,0.),
                (rise*.91,ku,kv,0.),(-.057,ku,kv,0.)]
        return detail(name,sec,m,pt,U,V,N,profile,stages,True,breakage)

    X=(1,0,0);Y=(0,1,0);Z=(0,0,1);C=20.45
    shell=next(o for o in collections[1].objects if o.name.startswith('Chassis |'))
    # Each opening is a blind recess. Cut both flanks in the chamfer's own frame.
    cutters=[]
    for s in (-1,1):
        N=(0,s,0)
        nv=(0,s*math.sqrt(.5),math.sqrt(.5))
        tv=(0,-s*math.sqrt(.5),math.sqrt(.5))
        for j in range(5):
            pt=(-20.7+3.06*j,s*12.525,31.175)
            cutters.append(strip('Cut',1,None,pt,X,tv,nv,1.48,3.82,.51,-.69,.39,0.,.35))
            strip('Vent bed',1,7,pt,X,tv,nv,1.46,3.8,.506,-.72,-.59,0.,.35)
            strip('Louvre land',1,13,pt,X,tv,nv,.67,3.31,.22,-.62,-.34,.065,.35)
        # Tapered shallow milled landing and metallic witness stripe at the rear.
        pt=(8.57,s*12.525,31.175)
        cutters.append(strip('Cut',1,None,pt,X,tv,nv,24.1,2.78,.82,-.40,.43,0.,.34))
        strip('Vent bed',1,8,pt,X,tv,nv,24.,2.76,.8,-.48,-.33,0.,.34)
        strip('Shoulder | satin insert',1,13,pt,X,tv,nv,23.51,2.19,.61,-.38,-.10,.087,.34)
        for j in range(3):
            xp=15.6+1.22*j
            strip('Datum etch',1,11 if j<2 else 12,(xp,s*12.525,31.175),X,tv,nv,.7,1.46,.12,-.115,-.067,.006,.34)
        # Real micro-bezels follow the asymmetrical polygon of each individual sapphire.
        win=[(-4.57,-2.04),(2.03,-2.04),(4.57,.77),(4.57,1.62),(4.13,2.04),(-2.28,2.04),(-4.57,-.76)]
        for x in (-12.55,-2.6,7.35):
            rim('Crystal ferrule',1,3,(x,14.762*s,23.02),X,Z,N,[(u*1.029,v*1.069) for u,v in win],.937,.859,.125)
        # Recessed charge contacts with a dark porcelain edge.
        rim('Signal guard',1,2,(10.65,14.77*s,16.81),X,Z,N,octagon(5.85,3.85,.68),.85,.807,.146)
        # A back-side serial plate is subtler than the user-facing model lettering.
        if s>0:
            strip('Service plate',1,2,(-5.03,14.77,16.81),X,Z,N,23.5,5.12,.91,-.04,.13,.076)
            for j in range(19):
                strip('Trace etch',1,10,(-14.7+j*.505,14.77,16.84),X,Z,N,.144+(j*19%5)*.057,2.44,.037,.118,.161,.004)
            for j in range(3):
                strip('Datum etch',1,3,(-.52+j*1.8,14.77,16.84),X,Z,N,1.25,2.29,.24,.116,.167,.004,.21)
            for j in range(3):
                strip('Trace etch',1,3,(9.02+j*1.61,14.77*s,16.81),X,Z,N,.94,2.26,.20,-.02,.046,.008)
        # Chamfered rear heat shield and a gasket on each cap flank.
        for x,yy,h in [(28.49,13.83,12.5),(-27.91,14.15,12.3)]:
            strip('Wiper seal',1,8,(x,s*yy,C),X,Z,N,.47,h,.16,-.34,.14,.06)
        # Double relief on the lower edges follows the transition toward the saddle.
        nt=(0,s*math.sqrt(.5),-math.sqrt(.5))
        vt=(0,s*math.sqrt(.5),math.sqrt(.5))
        for a in (-1,1):
            pt=(a*16.3,s*12.525,9.725)
            strip('Sill | graphite',1,2,pt,X,vt,nt,15.7,3.14,.88,-.10,.205,.113,.34*a)
            strip('Sill | honed edge',1,13,pt,X,vt,nt,14.55,1.36,.40,.185,.30,.057,.34*a)
            for i in range(3):
                strip('Datum etch',1,7,(a*(11.5+1.33*i),s*12.525,9.725),X,vt,nt,.6,1.03,.092,.294,.339,.006,.34*a)
    # One compound cutter keeps the original chassis and all its other pockets.
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.update()
    for o in cutters:o.select_set(True)
    bpy.context.view_layer.objects.active=cutters[0]
    bpy.ops.object.join()
    cutter=bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active=shell
    mod=shell.modifiers.new('Blind shoulder pockets','BOOLEAN')
    mod.solver='EXACT';mod.operation='DIFFERENCE';mod.object=cutter
    bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    # Narrow bevel around the optical mouth and four spanner index inserts.
    front=(-1,0,0)
    rim('Nose | relief edge',2,13,(-39.64,0,C),Y,Z,front,octagon(22.03,22.65,6.02),.957,.956,.154)
    for sign in (-1,1):
        for i in range(3):
            strip('Lens registration',2,10,(-39.64,1.36*(i-1),C+sign*11.98),Y,Z,front,
                  .51,.64 if i==1 else .38,.08,-.04,.046,.014)
    # Two concentric bright/dark turned lands and a line engraved into the retaining collar.
    n=112 if high else 48
    for i,(r,mt,x) in enumerate([(9.50,3,36.91),(8.81,2,40.026),(7.93,13,40.338)]):
        ring=[(r*cos(tau*j/n),r*sin(tau*j/n)) for j in range(n)]
        rim('Tail | turned fillet',4,mt,(x,0,C),Y,Z,X,ring,1.-.256/r,1.-.256/r,.116,.014)
    # A protective overmould at the pressure pad and raised stops at the two ends.
    rim('Control | nitrile lip',3,8,(8.71,0,35.14),X,Y,Z,octagon(20.43,12.64,1.86),.963,.946,.155,.044)
    for s in (-1,1):
        strip('Control | end stop',3,13,(8.71+s*10.52,0,34.81),X,Y,Z,.77,9.77,.31,-.15,.84,.174)
