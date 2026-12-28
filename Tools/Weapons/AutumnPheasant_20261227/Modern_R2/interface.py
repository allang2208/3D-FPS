import math,sys,bpy,bmesh
from math import sqrt,sin,cos,pi,radians
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from craft import sx,bolt,shape,soft
def wrist():
    sx.group('20   •   725 common grip')
    old=bpy.data.objects['01 • Circassian stock']
    grip=old.copy();grip.data=old.data.copy();sx.coll.objects.link(grip)
    grip.name='725 • Walnut palm / common carrier'
    b=bmesh.new();b.from_mesh(grip.data)
    bmesh.ops.bisect_plane(b,geom=list(b.verts)+list(b.edges)+list(b.faces),dist=1e-7,
        plane_co=(.260,0,0),plane_no=(1,0,.733),clear_outer=True)
    bmesh.ops.holes_fill(b,edges=[e for e in b.edges if e.is_boundary])
    b.to_mesh(grip.data);b.free();grip.data.update()
    # Swept tang styled around the unchanged factory palm. Keep this separate from each removable stock.
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    surf=BVHTree.FromObject(old,graph)
    sections=[]
    for i in range(53):
        z=-22.3+54.7*i/52;x=260-z*.733
        hit=surf.ray_cast(Vector((x,50,z))*.001,Vector((0,-1,0)))[0]
        w=(abs(hit.y)*1000 if hit is not None else 9.9)
        sections.append((z,x,w))
    def back(row,a):
        z,x,w=row;sz=(1.8+3*soft((z+21)/8)+2.8*soft((z-7)/20))
        return (x+sz*sx.sp(cos(a),.64), (w+.7)*sx.sp(sin(a),.84),z)
    shape('Rolled palm stop',sections,back,sx.steel,'socket',52)
    # Exchange the former exposed cut edge for a rounded, scalloped end piece.
    sx.loft('Palm foot',[(248,-15.6,4.3,1.3),(250,-17.8,7.5,2.25),(253,-20.5,10,3.52),(256,-23.1,11.25,4.1),(259,-25.1,11.9,4.73),(262,-25.45,12.45,5.26),(265,-25.05,12.46,5.41),(269,-23.86,12.25,5.41),(273,-22,11.5,5.42),(276,-20.45,10.15,5.27),(278,-19.2,8.25,4.63),(279.4,-18.91,6.03,3.74),(280,-18.47,3.21,2.26),(280.13,-18.5,1.23,.81)],sx.steel,.76,48,.26,'socket')
    for s in [-1,1]:
        sx.wire('Palm gold',[(255,10.94*s,-23.35),(258,11.85*s,-25.3),(261,12.37*s,-26.42),(264,12.56*s,-26.29),(267,12.44*s,-25.43),(270,12.01*s,-24.16),(273,11.51*s,-22.42),(275.4,10.55*s,-20.99)],.285,sx.champagne)
    for s in (-1,1):
        sx.wire('Tang trim',[(x-1.2,(w+.62)*s,z) for z,x,w in sections[4:-3]],.43,sx.champagne)
        sx.wire('Palm fluting',[(x+1.45,(w+.61)*s,z) for z,x,w in sections[7:-5]],.605,sx.onxy)
    sx.loft('Shoulder saddle',[(201,46.8,8,5),(203,46.8,11,8.3),(206,45,13.5,12),(209,43,14.8,15.75),(214,41.4,15.98,18.6),(219,41,16.8,20.2),(224,40.6,16.8,20.9),(229,40.5,16.47,20.5),(234,40.6,15.8,19.6),(238,39.2,14.2,17.15),(242,34.8,12,13.3),(246,31,10.4,10),(249,27,9.3,6.7),(250,26.6,8,5.8)],sx.steel,.732,56,.27)
    for s in (-1,1):
        sx.panel('Teardrop seat',[(208,47),(211,50),(223,53.4),(232,51),(234,43),(233.6,35),(236,28.5),(232,28),(216,33.5),(210,39)],s*13.9,s*16.88,sx.onxy,.48)
        bolt(222,16.88,43,5.92,s,.36)
        sx.wire('Gold seat',[(214,16.88*s,36.1),(220,16.9*s,33.8),(229,16.9*s,31.4)],.37,sx.champagne)
    return list(sx.coll.objects)

def bridge(i,recipe):
    sx.group('3'+str(i)+'   •   725 | '+recipe['title']+' • Coupling')
    q=recipe['projection']
    basis=Matrix.Translation(Vector(recipe['origin'])*.001)@Matrix.Rotation(recipe['angle'],4,'Y')
    def ferrule(name,a,b,r,mat,bv=.34,style=1.0,h=None):
        if h is None:h=r
        c=min(bv,(b-a)*.38)
        rows=[(a+x*c,0,r-y*c,h-y*c) for x,y in [(0,1),(.09,.61),(.31,.28),(.61,.08),(1,0)]]
        rows.extend([(b-x*c,0,r-y*c,h-y*c) for x,y in [(1,0),(.61,.08),(.31,.28),(.09,.61),(0,1)]])
        return sx.loft(name,rows,mat,style,64,0,'coupling')
    ferrule('Throat',-3.2,4.85,15.94,sx.ti,.84,.81,15.62)
    ferrule('Shoulder lip',2.9,5.05,16.42,sx.steel,.47,.83,15.81)
    # V5 already owns a long spine, so it only needs the closing bead. Four other
    # shapes share the same front visual datum, with an individual exposed span.
    if i==5:
        ferrule('Shoulder closure',3.4,q+4.35,14.22,sx.onxy,.42,.85,13.95)
        ferrule('Closure trim',5.11,6.1,14.55,sx.champagne,.19,.85,14.09)
    else:
        ferrule('Coupling neck',3.65,12.5,13.12,sx.onxy,.73)
        ferrule('Collar bezel',6.2,10.6,13.65,sx.steel,.42)
        ferrule('Engraved line',10.9,11.58,13.16,sx.champagne,.13)
        ferrule('Shaft',7,q+2,9.99,sx.steel,.6)
        ferrule('Satin sleeve',12,q-6.6,10.67,sx.ti,.46)
        for k in (0,1):
            off=15+k*2.1
            ferrule('Witness ring',off,off+.85,10.76,sx.onxy,.22)
        ferrule('Shaft shoulder',q-8.8,q-2.7,11.54,sx.onxy,.45)
        ferrule('Datum ring',q-5,q-3.62,11.78,sx.champagne,.25)
        ferrule('Shoulder step',q-3.18,q+1.8,[0,13.7,10.77,10.77,14.41][i],sx.steel,.5)
        if i==1:
            sx.loft('Frame seat',[(q-5,0,11.32,11.45),(q-2,0,12.2,13.38),(q-1,0,13.5,15.4),(q+1.3,0,13.56,15.53),(q+2,0,13.23,15.24)],sx.ti,.674,48,.21)
        for s in (-1,1):
            sx.panel('Shaft key',[(18.2,-1.4),(20,-2.23),(q-12,-2.23),(q-10.6,-1.15),(q-10.6,1.15),(q-12,2.23),(20,2.23),(18.2,1.4)],s*10.28,s*10.74,sx.onxy,.17)
            for k in range(0,int((q-34)/5)):
                xx=22.5+k*5
                sx.wire('Sleeve index',[(xx,s*10.79,-1.13),(xx,s*10.79,1.12 if k%3==0 else .2)],.17,sx.champagne if k%3==0 else sx.ti)
    for o in sx.coll.objects:o.matrix_world=basis@o.matrix_world
    return list(sx.coll.objects)
