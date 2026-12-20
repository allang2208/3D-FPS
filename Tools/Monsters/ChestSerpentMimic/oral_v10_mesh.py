"""Replace only the inner back wall and tongue bed on the V9 mesh, retaining its skinned shaft."""
from math import exp,sin,cos,pi
import numpy as np
import bmesh
from detail_v8_anatomy import Sculpt,weights,smooth
from oral_v10_field import wall

def rebuild(obj):
    sc=Sculpt(obj)
    bm=sc.bm
    tongues={g.index for g in obj.vertex_groups if g.name.startswith('tongue_')}
    oral={v for f in bm.faces if f.material_index==2 for v in f.verts}
    shaft={v for v in oral if tongues.intersection(v[sc.dw].keys())}
    # The original palate and lower shelf are independent sheets reaching the back hinge.
    fixed=set()
    todo=[v for v in oral-shaft if v.co.y>-46]
    while todo:
        v=todo.pop()
        if v in fixed:continue
        fixed.add(v)
        todo.extend(edge.other_vert(v) for edge in v.link_edges)
    bmesh.ops.delete(bm,geom=list(oral-shaft-fixed),context='VERTS')
    for v in fixed:
        for lp in v.link_loops:
            uv=lp[sc.uv].uv
            uv.y=.012+.275*uv.y
    # Radius-aware sculpting in rest space: fleshier shoulders, softened centre sulcus.
    # Fade out well before the shared septum and do not touch either fork's weights.
    for v in shaft:
        x,y,z=v.co
        t=(-y-49)/56
        if not 0<t<1:continue
        cx=.52*sin(2*pi*t)-.32*t
        cz=145.2+2.7*sin(pi*t)+2.65*t-.85*sin(3*pi*t)
        rx=9.7-4.75*t+.85*sin(pi*t)
        sx=(x-cx)/rx
        top=smooth(-1,1.1,z-cz)
        blend=smooth(0,.19,t)*(1-smooth(.76,1,t))
        rounded=exp(-((t-.44)/.276)**2)
        mid=exp(-((sx-.043*sin(6*t))/.24)**2)
        pillow=exp(-((abs(sx)-.43)/.29)**2)
        v.co.x+=blend*(.42*sx*rounded+.086*sin(8*t+1.62*sx))
        v.co.z+=blend*((z-cz)*.085*rounded+
            top*(.32*mid+.155*pillow+.083*sin(10*t+4*sx)+.072*cos(7*sx-5*t)))
    bm.normal_update()
    # Object-space unfolding, with a small normal offset to keep coverage at curled edges.
    # No UV cut across the visible dorsum or bifurcation.
    for v in shaft:
        x,y,z=v.co
        nx,ny,nz=v.normal
        u=.839+.0103*(x+.65*nx)
        t=.023+.95*(-y-46.5-.72*ny)/87
        for lp in v.link_loops:lp[sc.uv].uv=(u,t)
    def surface(rows,columns,point):
        grid=[]
        for i in range(rows+1):
            row=[]
            for j in range(columns+1):
                p,uv,w=point(j/columns,i/rows,i,j)
                row.append((sc.vert(p,w),uv))
            grid.append(row)
        for i in range(rows):
            for j in range(columns):
                quad=[grid[i][j],grid[i][j+1],grid[i+1][j+1],grid[i+1][j]]
                sc.face([v for v,t in quad],[t for v,t in quad],2)
    # Non-polar quads across the whole opening, including the deepest part.
    rows,cols=48,76
    yy=wall(np.linspace(-41,41,cols+1)[None,:],np.linspace(134,168,rows+1)[:,None])[0]
    def posterior(u,v,i,j):
        x=82*u-41
        z=134+34*v
        lid=smooth(143.5,159.4,z+.53*sin(.19*x))
        return (x,float(yy[i,j]),z),(.012+.635*u,.345+.639*v),weights('chest_lower','chest_lid',lid)
    surface(rows,cols,posterior)
    # Continuous padding under the sliding tongue; the outer margins sink beneath the gum.
    def bed(u,v,i,j):
        a=2*u-1
        x=a*(18.4-5.8*v)
        y=-87.7+34.4*v
        edge=smooth(.71,1,abs(a))
        left=exp(-((a+.52+.07*sin(5*v))/.225)**2)
        right=exp(-((a-.54-.046*cos(6*v))/.252)**2)
        bulge=sin(pi*v)**.9
        z=134.4+bulge*(6.4+3.93*left+3.5*right+.27*sin(8*a+5*v))-3.7*edge
        return (x,y,z),(.05+.55*u,.042+.194*v),{'chest_lower':1.}
    surface(22,38,bed)
    # The two charts above are wound toward -Y and +Z respectively.
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
