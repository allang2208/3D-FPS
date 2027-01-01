"""CS paper stock and atlas layout retained from CS01-11. Game display geometry only."""
import bpy, math, sys, json, random
from mathutils import Vector, Matrix
from pathlib import Path
from math import sin,cos,pi,radians
from contextlib import contextmanager
game=True
S=.001
V=Vector
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
T=.82
def paper(name,*args,**kw):
    return bpy.data.materials.new(name)
metal=paper
def stock():
    global kraft,cut,recess,pulp,shadow,brass,band,copper,silver,black,oxide,edgeLight,edgeDark
    kraft=paper('Board / natural kraft','#c19a69',coarse=True)
    cut=paper('Board / cut fibre','#d8b788',edge=True,coarse=True)
    recess=paper('Board / pressed score','#825d3d',coarse=True)
    pulp=paper('Insert / dark pressed pulp','#74573e',coarse=True)
    shadow=paper('Insert / inside','#49372b',coarse=True)
    brass=metal('Shell / satin brass','#ac844c','#e8c379',.305,.91)
    band=metal('Shell / drawn lip','#c18e4c','#f1cb88',.26,.91)
    copper=metal('Jacket / burnished copper','#b86743','#eba47a',.276,.91)
    silver=metal('PS / grey tip','#747e82','#cbd2d3',.307,.82)
    black=metal('AP / graphite tip','#151b22','#393e45',.358,.49)
    oxide=metal('Shell / recess','#472e1d','#927349',.51,.72)
    edgeLight=paper('Paper / torn bright fibre','#edd0a2',coarse=True)
    edgeDark=paper('Paper / exposed pulp','#98693e',coarse=True)
def collection(name,parent=None):
    cc=bpy.data.collections.new(name);(parent if parent else scene.collection).children.link(cc)
    return cc
def obj(name,mesh,group,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,mesh);group.objects.link(o)
    if parent is not None:o.parent=parent
    o.location=V(loc)*S
    return o
def pivot(name,g,parent=None,loc=(0,0,0)):
    o=obj(name,None,g,parent,loc)
    o.empty_display_type='PLAIN_AXES';o.empty_display_size=.009
    return o

def meshdata(name,vs,fs,mats,indices,tex=None,smooth=False):
    m=bpy.data.meshes.new(name)
    m.from_pydata([tuple(V(v)*S) for v in vs],[],fs)
    m.update()
    for mat in mats:m.materials.append(mat)
    if tex: layer=m.uv_layers.new(name='CS01_UV')
    for n,p in enumerate(m.polygons):
        p.material_index=indices[n] if isinstance(indices,list) else indices
        if smooth:p.use_smooth=True
        if tex:
            for i,uv in zip(p.loop_indices,tex[n]):layer.data[i].uv=uv
    return m
def bevel(o,r=.15,segments=3):
    if r>0:
        be=o.modifiers.new('Fold | softened edge','BEVEL')
        be.width=r*S;be.segments=segments;be.limit_method='ANGLE';be.angle_limit=radians(26)
        be.harden_normals=True;be.use_clamp_overlap=True
        n=o.modifiers.new('Board | face normals','WEIGHTED_NORMAL');n.keep_sharp=True
    return o

def uv_at(which,u,v):
    if not which:return (.5,.5)
    tx,ty,tw,th=D['panels'][which]
    return ((tx+u*tw)/D['artboard'],1-(ty+v*th)/D['artboard'])
def rect(w,h):return [(0.,0.),(w,0.),(w,h),(0.,h)]
def panel(name,group,parent,origin,U,J,thick,shape,front,back=None,edge=None,art=None,reverse=None,be=.12,frontmap=None,backmap=None,frontOffset=(0.,0.),backOffset=(0.,0.)):
    back=back or kraft;edge=edge or cut
    # Separate outside, laminated paper core and inside. UV belongs to the
    # unfolded panel, not to its screen-space bounding rectangle.
    U,J,K=V(U),V(J),V(thick)
    N=len(shape)
    vs=[x*U+y*J+side*K for side in (0.,1.) for x,y in shape]
    minx=min(x for x,y in shape);maxx=max(x for x,y in shape)
    miny=min(y for x,y in shape);maxy=max(y for x,y in shape)
    def tuv(i,slot,f,off):
        x,y=shape[i%N];u,v=(x-minx)/(maxx-minx),(y-miny)/(maxy-miny)
        if f:u,v=f(u,v)
        return uv_at(slot,u+off[0],v+off[1])
    area=sum(shape[j-1][0]*shape[j][1]-shape[j][0]*shape[j-1][1] for j in range(N))
    ids=list(range(N))
    if U.cross(J).dot(K)*area>0:ids.reverse()
    bottom=[N+i for i in reversed(ids)]
    fs=[ids,bottom];idx=[0,1]
    tex=[[tuv(i,art,frontmap,frontOffset) for i in ids],[tuv(i,reverse,backmap,backOffset) for i in bottom]]
    for a,b in zip(ids,ids[1:]+ids[:1]):
        fs.append([b,a,a+N,b+N]);idx.append(2);tex.append([(0,0),(1,0),(1,1),(0,1)])
    m=meshdata(name,vs,fs,[front,back,edge],idx,tex)
    return bevel(obj(name,m,group,parent,origin),be)
def rounded(poly,radius,detail=4,points=None):
    out=[]
    for i,p in enumerate(poly):
        P=V(p)
        if points is not None and i not in points:out.append(p);continue
        A=V(poly[i-1]);B=V(poly[(i+1)%len(poly)])
        trim=min(radius,.31*(A-P).length,.31*(B-P).length)
        a=P+(A-P).normalized()*trim;b=P+(B-P).normalized()*trim
        for j in range(detail+1):
            t=j/detail
            out.append(tuple(a*(1-t)**2+P*(2*(1-t)*t)+b*t*t))
    return out

def score(*args):pass
def roll(*args):pass
def insert_mesh():
    # Continuous rectangular seats around the two rows, with light bevels
    # rolling into the dark fibreboard apertures and a deep return wall.
    vs=[];fs=[];idx=[];sides=12 if game else 40
    for j in range(rows):
        for i in range(cols):
            cx=(i-(cols-1)/2)*dx;cy=(j-(rows-1)/2)*dy
            first=len(vs)
            for ring in ([0,2,5] if game else range(6)):
                for k in range(sides):
                    a=2*pi*k/sides
                    co,si=cos(a),sin(a)
                    # A continuous quarter-turn from square into circular recess.
                    l=min((dx/2)/max(1.e-6,abs(co)),(dy/2)/max(1.e-6,abs(si)))
                    radius=l if not ring else min(dx,dy)*(6.01,5.92,5.81,5.77,5.77)[ring-1]/12.5
                    ht=(35.55,35.55,35.49,35.33,35.04,29.85)[ring]*(F/46)
                    vs.append((cx+radius*co,cy+radius*si,ht))
                    if ring:
                        x=len(vs)-1-k-sides+k;y=len(vs)-1-k-sides+(k+1)%sides
                        fs.append([x,y,y+sides,x+sides])
                        idx.append([0,0,1,1,0,2][ring])
    return meshdata('Pulp insert',vs,fs,[pulp,kraft,shadow],idx)

def display(lane):
    # Keep the exact silhouette, mouth band and ink boundary where visible.
    # Back rows have fewer angular samples. The hidden return stops inside the pulp seat.
    cap=[copper,silver,black][meta['t']-1]
    mats=[brass,band,copper,cap,oxide]
    revolver=D['kind'] in ('P','V')
    ring=[(.94,30,0)]
    if revolver:
        ring.extend([(.97,38,0),(.97,39,1),(.86,39.65,4),(.86,40,2)])
        for k in ((9,15,21,25,28) if lane==0 else (12,16,24,28)):
            a=k*pi/56
            ring.append((.51*cos(a)+.35,40+17.6*sin(a),3 if k>14 else 2))
        ring.append((.02,57.86,3))
    else:
        ring.extend([(.948,35.67,0),(.928,35.89,1),(.766,38.97,0),(.738,39.42,1),
                     (.732,43.03,0),(.737,43.57,1),(.68,43.68,0),(.664,43.71,4),(.666,44.12,2)])
        t=meta['t']
        boundary=(45,30,21)[t-1]
        steps={11,22,32,39,44} if lane==0 else {15,30,39,44}
        if boundary<=44:
            steps.discard(min(steps,key=lambda v:abs(v-boundary)))
            steps.add(boundary)
        for k in sorted(steps):
            f=k/44.
            ring.append((.662*(1.-.07*f-.896*f**1.80),44.67+13.2*f,3 if k>=boundary else 2))
    sides=([12,8,8] if revolver else [12,9])[lane]
    if lane>0 and not revolver:
        # One edge at the plated shoulder is sufficient behind the first row.
        ring.pop(1)
    vs=[];fs=[];ix=[]
    for row,(r,h,slot) in enumerate(ring):
        for k in range(sides):
            a=k/sides*2*pi;rad=min(dx,dy)*.4392*r
            vs.append((cos(a)*rad,sin(a)*rad,h*H/62))
            if row:
                lo=(row-1)*sides+k;hi=(row-1)*sides+(k+1)%sides
                fs.append([lo,hi,hi+sides,lo+sides]);ix.append(slot)
    fs.extend([list(reversed(range(sides))),list(range(len(vs)-sides,len(vs)))])
    ix.extend([0,ring[-1][2]])
    m=meshdata('Display row '+str(lane),vs,fs,mats,ix,None,True)
    for k in (-1,-2):m.polygons[k].use_smooth=False
    return m
def carton(tier,meta):
    prefix=meta['id']
    top=collection(prefix+'   |   '+['I   •   FOREST','II   •   STEEL','III   •   OXIDE', 'II B   •   STEEL'][meta['t']-1])
    body=collection(prefix+'  01  /  Carton',top)
    lid=collection(prefix+'  02  /  Tuck lid',top)
    ammo=collection(prefix+'  03  /  Display rows',top)
    root=pivot(prefix+' | '+D['label'],body);root['id']=meta['id']
    root['role']='Sealed game prop'
    root['envelope_mm']=[W,Dp,H]
    root['lid_open_deg']=112.0
    img=None
    paint=paper(prefix+' | ink + letterpress',meta['base'],img)
    dye=paper(prefix+' | folded stock',meta['base'])
    fold=paper(prefix+' | folded shade',meta['dark'])
    mark=lambda n:prefix+' | '+n
    half=W/2; dep=Dp/2
    # Y negative faces the player. Z is up. Every panel has two different
    # printable faces and a material slot for the cut core of the stock.
    wall=rounded(D['outline'],.87,5,[1,2,3,4])
    panel(mark('01 Front thumb opening'),body,root,(-half,-dep,F),X,-Z,T*Y,wall,paint,art='front',be=.125)
    panel(mark('02 Rear identification'),body,root,(half,dep,H),-X,-Z,-T*Y,rect(W,H),paint,art='back',be=.14)
    panel(mark('03 Bottom wrap'),body,root,(-half,dep-T,0),-Y,X,T*Z,rect(Dp-2*T,W),paint,art='floor',be=.12)
    # Additional lip returns make a visible change of paper layer at the corners.
    for sign,desc in [(-1,'left'),(1,'right')]:
        w=Dp-2*T;slant=(H-F)
        points=[(0,slant),(.70*w,0),(w,0),(w,H-T),(0,H-T)]
        wall2=rounded(points,1.42,5,[1])
        func=(lambda u,v:(u,v)) if sign>0 else (lambda u,v:(1-u,v))
        panel(mark('04 '+desc+' raked end'),body,root,(sign*half,-dep+T,H),Y,-Z,-X*sign*T,wall2,paint,art='side',be=.13,frontmap=func)
        for back in (False,True):
            origin=V((sign*(half-T),dep-T-.05 if back else -dep+T+.05,T+.14))
            tall=H-T-.86 if back else F-T-.6
            panel(mark('05 '+desc+' glue tab'),body,root,origin,Y*(-1 if back else 1),Z,X*(-sign*.34),
                  [(0,0),(4.2,1),(4.2,tall-2.),(.55,tall),(0,tall)],kraft,kraft,cut,be=.065)
        score(mark('06 corner score'),body,root,(sign*(half-.14),-dep+.06,.36),(sign*(half-.14),-dep+.06,F-.19),.10,cut)
    # Hinge pivot is local. Its X rotation maps the closed horizontal lid
    # to the 112 degree reference pose. No shear or perspective flip applied.
    hinge=pivot(mark('Lid | horizontal crease | 112 degrees'),lid,root,(0,dep-.52,H-.07))
    hinge.rotation_euler[0]=-radians(D['angle'])
    # At rest the panel goes towards the front (-Y) and its inside faces down.
    V0=-Y;N=-Z
    P=V((0,0,0))
    BT=P+V0*Dp
    panel(mark('07 Cover | printed reverse and liner'),lid,hinge,BT-X*half+N*.38,X,-V0,-N*.76,
          rect(W,Dp),paint,paint,cut,'liner','lid',.13,backmap=lambda u,v:(u,1-v))
    panel(mark('08 Angled tuck tongue'),lid,hinge,BT-X*half+V0*.38-N*.18,X,N,-V0*.76,
          rounded(D['tongue'],.77,4,[2,3,4,5]),paint,kraft,cut,'flap',be=.115)
    roll(mark('09 Hinge | cover'),hinge,lid,P,Y,Z,W-.22,.435,kraft)
    roll(mark('10 Hinge | tongue'),hinge,lid,BT,Y,Z,W-.24,.455,dye)
    for k,vv in enumerate((.87,1.29,Dp-1.22,Dp-.82)):
        score(mark('11 compressed score'),lid,hinge,V0*vv-X*(half-1)+N*.369,V0*vv+X*(half-1)+N*.369,.061,recess if k%2==0 else cut)
    for side,sgn in (('LH',-1),('RH',1)):
        p=P+X*(half*sgn)+N*.382
        # Folding dust ears and their lap folds are separate solids.
        shape=rounded([(x*Dp/30,y*D['flap']/24.284) for x,y in [(0,0),(29.58,0),(29.58,20.82),(27.92,22.28),(10.,17.39),(6.75,16.22),(2.1,6.3)]],1.1,5,[2,3,4,5,6])
        panel(mark('12 Dust wing '+side),lid,hinge,p,V0,N,-X*sgn*.72,shape,dye,kraft,cut,be=.112)
        score(mark('13 Dust wing score'),lid,hinge,p-X*sgn*.72+V0*1.4,p-X*sgn*.72+V0*(Dp-1.1),.11,recess)
        panel(mark('14 Tab reinforcement '+side),lid,hinge,BT-X*(half-.78)*(-sgn)+N*.4,
              -V0,N,-X*sgn*.33,[(x*Dp/30,y*D['flap']/24.284) for x,y in [(.62,0),(4.95,2.5),(4.95,17.5),(.62,20.15)]],kraft,kraft,cut,be=.07)
    # The box is intentionally full, with a visual-only pressed-paper grid.
    obj(mark('15 Pulp seat'),seat,body,root)
    rng=random.Random(7623)
    for j in range(rows):
        sh=display(j)
        for i in range(cols):
            x=(i-(cols-1)/2)*dx+rng.uniform(-.053,.053)
            y=(j-(rows-1)/2)*dy+rng.uniform(-.048,.048)
            item=obj(mark('Inert prop %s%02d'%('ABC'[j],i+1)),sh,ammo,root,(x,y,T+.01))
            item.rotation_euler=(radians(rng.uniform(-.12,.12)),radians(rng.uniform(-.13,.13)),rng.random()*2*pi)
    return root,top
def export_game():
    # Keep native ink UVs, collapse secondary finishes to padded swatches. One draw per pickup.
    vs=[];fs=[];coords=[];sm=[]
    stock_mats=[kraft,cut,recess,pulp,shadow,brass,band,copper,silver,black,oxide,edgeLight,edgeDark]
    bpy.context.view_layer.update()
    for o in group.all_objects:
        if o.type!='MESH' or 'score' in o.name or 'Hinge' in o.name:continue
        m=o.data
        ofs=len(vs)
        vs.extend([o.matrix_world@v.co for v in m.vertices])
        for p in m.polygons:
            fs.append(tuple(ofs+i for i in p.vertices))
            sm.append(p.use_smooth)
            mat=m.materials[p.material_index]
            if 'letterpress' in mat.name:
                coords.extend(tuple(m.uv_layers.active.data[i].uv) for i in p.loop_indices)
            else:
                ix=stock_mats.index(mat) if mat in stock_mats else 13 if 'folded stock' in mat.name else 14 if 'folded shade' in mat.name else 15
                coords.extend([(.9375,1-(ix+.5)/16)]*len(p.vertices))
    nm='SM_'+meta['id']
    m=bpy.data.meshes.new(nm);m.from_pydata(vs,[],fs);m.update()
    layer=m.uv_layers.new(name='Print')
    for i,uv in enumerate(coords):layer.data[i].uv=uv
    for i,b in enumerate(sm):m.polygons[i].use_smooth=b
    m.materials.append(bpy.data.materials.new('PrintedBoard'))
    o=obj(nm,m,group)
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True);bpy.context.view_layer.objects.active=o
    bpy.ops.export_scene.fbx(filepath=str(out/(nm+'.fbx')),use_selection=True,object_types={'MESH'},
        add_leaf_bones=False,apply_unit_scale=True,bake_anim=False,mesh_smooth_type='FACE',use_triangles=True)


def make(folder,profiles):
    global out,scene,meta,D,W,Dp,H,F,cols,rows,dx,dy,seat,root,group
    out=folder
    for D in profiles['cartons']:
        W,Dp,H,F=D['width'],D['depth'],D['height'],D['front']
        cols,rows=D['cols'],D['rows']
        dx,dy=(W-3)/cols,(Dp-3)/rows
        for tier,meta in enumerate(D['tiers']):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            scene=bpy.context.scene
            scene.unit_settings.system='METRIC'
            stock();seat=insert_mesh()
            root,group=carton(tier,meta)
            export_game()
