"""CS-01 / WOLF — physical folding carton study. Blender 5.1 background.
The geometry is authored in scene mm, stored in SI. All exposed round shapes
are sealed visual props derived from the illustrated R1 silhouettes only.
"""
import bpy, math, os, sys, json, random, argparse
from mathutils import Vector, Matrix
from pathlib import Path
from math import sin, cos, pi, radians
from contextlib import contextmanager
base=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--art',type=Path,required=True)
ap.add_argument('--views',type=Path,required=True)
ap.add_argument('--shots',nargs='+',default=['Lineup','AP','PS','LP','Macro','Orthographic','Reverse'])
ap.add_argument('--samples',type=int,default=84)
ap.add_argument('--export',action='store_true')
arg=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
arg.art.mkdir(exist_ok=True,parents=True)
arg.views.mkdir(exist_ok=True,parents=True)
D=json.loads((base/'Print/uv.json').read_text(encoding='utf-8'))
S=.001
V=Vector
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
W,Dp,H,F=D['width'],D['depth'],D['height'],D['front']
T=.82
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='CS-01   |   Wolf   /   three printings'
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.0
scene.unit_settings.length_unit='MILLIMETERS'
scene.render.engine='CYCLES'
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.image_settings.color_depth='8'
scene.render.resolution_percentage=100
scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=0.0
scene.cycles.samples=arg.samples
scene.cycles.use_adaptive_sampling=True
scene.cycles.adaptive_threshold=.018
scene.cycles.use_denoising=True
scene.cycles.max_bounces=9
scene.cycles.diffuse_bounces=4
scene.cycles.glossy_bounces=5
scene.cycles.transparent_max_bounces=5
scene.cycles.sample_clamp_indirect=4
scene.cycles.use_light_tree=True
scene.cycles.seed=344
scene.render.image_settings.compression=20
scene.render.use_persistent_data=False
prefs=bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX','CUDA'):
    try:
        prefs.compute_device_type=kind
        prefs.refresh_devices()
        for dev in prefs.devices:dev.use=(dev.type==kind)
        if any(dev.use for dev in prefs.devices):
            scene.cycles.device='GPU'
            break
    except Exception:
        continue
print('CYCLES',scene.cycles.device,[(d.type,d.name) for d in prefs.devices if d.use],flush=True)

def colour(h):
    a=bytes.fromhex(h.strip('#'))
    def v(n):
        c=n/255
        return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
    return tuple(v(n) for n in a)+(1.,)
def material(name):
    m=bpy.data.materials.new(name); m.use_nodes=True
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF');p.location=(790,40)
    nt.nodes.get('Material Output').location=(1100,40)
    return m,nt,p
def node(nt,code,x,y,name=''):
    n=nt.nodes.new('ShaderNode'+code);n.location=(x,y)
    if name:n.label=name
    return n
def link(nt,src,dst):
    if hasattr(src,'is_output'):nt.links.new(src,dst)
    else:dst.default_value=src
def noise(nt,co,x,y,scale,detail=2.0,rough=.69,dist=0.):
    n=node(nt,'TexNoise',x,y,'Physical surface grain')
    link(nt,co,n.inputs['Vector'])
    n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
    n.inputs['Roughness'].default_value=rough;n.inputs['Distortion'].default_value=dist
    return n.outputs['Fac']
def ramp(nt,src,x,y,entries,label=''):
    n=node(nt,'ValToRGB',x,y,label); r=n.color_ramp
    for i,(pos,col) in enumerate(entries):
        e=r.elements[i] if i<2 else r.elements.new(pos)
        e.position=pos;e.color=colour(col) if isinstance(col,str) else (col,col,col,1.)
    link(nt,src,n.inputs[0])
    return n.outputs[0]
def mix(nt,mode,x,y,a,b,fac=1.,label=''):
    n=node(nt,'MixRGB',x,y,label);n.blend_type=mode
    link(nt,fac,n.inputs[0]);link(nt,a,n.inputs[1]);link(nt,b,n.inputs[2]);return n.outputs[0]
def bump(nt,p,src,x,y,dist,strength,normal=None):
    n=node(nt,'Bump',x,y,'Microrelief')
    n.inputs['Distance'].default_value=dist*S;n.inputs['Strength'].default_value=strength
    link(nt,src,n.inputs['Height'])
    if normal:link(nt,normal,n.inputs['Normal'])
    link(nt,n.outputs['Normal'],p.inputs['Normal'])
    return n.outputs['Normal']
def paper(name,col,atlas=None,edge=False,coarse=False):
    m,nt,p=material(name)
    m.diffuse_color=colour(col)
    uv=node(nt,'TexCoord',-1240,0)
    co=uv.outputs['Object']
    grain=noise(nt,co,-1020,-260,4850 if not edge else 7200,2.5,.65)
    clouds=noise(nt,co,-1010,40,305,3.8,.73)
    fleck=noise(nt,co,-1020,-520,1840,2.1,.76)
    ink=colour(col)
    if atlas:
        tex=node(nt,'TexImage',-1000,490,'R1 • Flat ink / no perspective')
        tex.image=atlas;tex.interpolation='Linear';tex.extension='EXTEND'
        link(nt,uv.outputs['UV'],tex.inputs[0])
        ink=tex.outputs[0]
        # Occasional pinholes in the dry ink, preserving the original graphic shapes.
        spots=ramp(nt,fleck,-640,-630,[(.68,.0),(.78,.59),(.88,1.)],'Kraft stipple')
        ink=mix(nt,'MIX',-330,426,ink,colour('#bd9b6e'),spots)
        relief=ramp(nt,tex.outputs[0],-605,405,[(.16,.12),(.45,.96)],'Letterpress')
        low=bump(nt,p,relief,95,-394,.047,.32)
    else:low=None
    val=ramp(nt,clouds,-710,3,[(.18,.49 if coarse else .68),(.54,.94),(.82,1.14)],'Board variation')
    ink=mix(nt,'MULTIPLY',-40,280,ink,val,.69)
    fine=ramp(nt,grain,-695,-231,[(.22,.40),(.48,.91),(.73,1.24)])
    ink=mix(nt,'MULTIPLY',235,320,ink,fine,.65 if coarse else .53)
    link(nt,ink,p.inputs['Base Color'])
    p.inputs['Specular IOR Level'].default_value=.26 if atlas else .19
    rough=ramp(nt,fleck,-165,-240,[(.13,.54),(.83,.89)],'Vellum tooth')
    link(nt,rough,p.inputs['Roughness'])
    b=mix(nt,'MIX',-270,-84,grain,fleck,.28)
    bump(nt,p,b,533,-215,.063 if not edge else .083,.40 if atlas else .53,low)
    return m
def metal(name,c1,c2,rough,metallic):
    m,nt,p=material(name)
    m.diffuse_color=colour(c2);m.roughness=rough;m.metallic=metallic
    p.inputs['Metallic'].default_value=metallic
    co=node(nt,'TexCoord',-1220,120).outputs['Object']
    # Offset the grain in material space. Each linked prop keeps its own
    # machining marks, independent of camera motion or product placement.
    rn=node(nt,'ObjectInfo',-1530,-380,'Individual surface variation')
    shift=node(nt,'VectorMath',-1350,-200);shift.operation='ADD'
    link(nt,co,shift.inputs[0]);link(nt,rn.outputs['Random'],shift.inputs[1]);co=shift.outputs[0]
    mottled=noise(nt,co,-980,180,385.,4.25,.63)
    v=node(nt,'VectorMath',-1020,-120);v.operation='MULTIPLY'
    v.inputs[1].default_value=(.46,.46,7.0);link(nt,co,v.inputs[0])
    brush=noise(nt,v.outputs[0],-778,-189,1380.,1.4,.6)
    silica=noise(nt,co,-1010,-500,4780.,2.45,.65)
    basecol=ramp(nt,mottled,-518,281,[(.21,c1),(.76,c2)],'Alloy tint')
    tarnish=ramp(nt,silica,-510,-395,[(.23,.37),(.49,.95),(.82,1.08)])
    link(nt,mix(nt,'MULTIPLY',-81,228,basecol,tarnish,.37),p.inputs['Base Color'])
    normal=mix(nt,'MIX',-182,-170,brush,silica,.30)
    rr=mix(nt,'MIX',-428,30,mottled,normal,.46)
    link(nt,ramp(nt,rr,123,34,[(.25,rough-.115),(.74,rough+.12)],'Polish'),p.inputs['Roughness'])
    bump(nt,p,normal,460,-216,.009,.24)
    return m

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
def panel(name,group,parent,origin,U,J,thick,shape,front,back=kraft,edge=cut,art=None,reverse=None,be=.12,frontmap=None,backmap=None,frontOffset=(0.,0.),backOffset=(0.,0.)):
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
def score(name,group,parent,P,Q,r,mat):
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D';curve.bevel_depth=r*S;curve.bevel_resolution=2;curve.use_fill_caps=True
    sp=curve.splines.new('POLY');sp.points.add(1)
    for a,v in zip(sp.points,[P,Q]):a.co=(*tuple(V(v)*S),1.)
    curve.materials.append(mat)
    return obj(name,curve,group,parent)
def fibre(name,g,parent,paths,seed):
    # Minute loose pulp on raw cut edges; no billboard or alpha cut-out.
    R=random.Random(seed)
    vv=[];ff=[];mi=[]
    for A,B,normal in paths:
        P,Q,Away=V(A),V(B),V(normal)
        length=(Q-P).length
        along=(Q-P).normalized()
        for j in range(int(length*1.26)):
            center=P+(Q-P)*R.random()
            z=R.uniform(.045,.22); r=R.uniform(.008,.043)
            i=len(vv); end=center+Away*z+along*R.uniform(-.38,.45)
            side=along.cross(Away).normalized()
            vv.extend((center-along*r,center+along*r,center+side*.032,end))
            ff.extend([(i,i+1,i+3),(i+1,i+2,i+3),(i+2,i,i+3)])
            k=R.choice([0,0,1,2]);mi.extend([k,k,k])
    return obj(name,meshdata(name,vv,ff,[cut,edgeLight,edgeDark],mi),g,parent)

def insert_mesh():
    # Continuous rectangular seats around the two rows, with light bevels
    # rolling into the dark fibreboard apertures and a deep return wall.
    vs=[];fs=[];idx=[];sides=40
    for j in range(2):
        for i in range(10):
            cx=-56.25+i*12.5;cy=(j-.5)*13.5
            first=len(vs)
            for ring in range(6):
                for k in range(sides):
                    a=2*pi*k/sides
                    co,si=cos(a),sin(a)
                    # A continuous quarter-turn from square into circular recess.
                    l=min(6.25/max(1.e-6,abs(co)),6.75/max(1.e-6,abs(si)))
                    radius=(l,6.01,5.92,5.81,5.77,5.77)[ring]
                    ht=(35.55,35.55,35.49,35.33,35.04,29.85)[ring]
                    vs.append((cx+radius*co,cy+radius*si,ht))
                    if ring:
                        x=first+(ring-1)*sides+k;y=first+(ring-1)*sides+(k+1)%sides
                        fs.append([x,y,y+sides,x+sides])
                        idx.append([0,0,1,1,0,2][ring])
    return meshdata('CS01 | twenty recessed seats',vs,fs,[pulp,kraft,shadow],idx)
seat=insert_mesh()

def cartridge(tier):
    # Single closed, stepped display shell. Only cosmetic surfaces, no bore,
    # interior, primer mechanism or internal operation. Scale follows CS-01 art.
    cap=[copper,silver,black][tier]
    materials=[brass,band,copper,cap,oxide]
    seq=[(.03,.06,0),(.892,.06,0),(.968,.13,0),(.994,.25,1),
         (1,.40,0),(1,1.19,0),(.968,1.34,0),(.859,1.51,4),(.859,2.50,4),
         (.878,2.68,0),(.976,3.28,0),(.994,3.44,0),(.998,3.56,1),
         (.991,4.20,0),(.954,35.44,0),(.948,35.67,0),(.928,35.89,1),
         (.766,38.97,0),(.753,39.10,0),(.738,39.42,1),
         (.732,43.03,0),(.737,43.17,1),(.737,43.57,1),
         (.719,43.67,0),(.68,43.68,0),(.664,43.71,4),
         (.666,44.12,2),(.664,44.38,2),(.654,44.44,4),(.654,44.58,4),(.663,44.67,2)]
    # A softened drawn tip with the ink boundary integral to the shell,
    # eliminating z-fighting against a second decal cylinder.
    for k in range(1,45):
        f=k/44.
        rad=.662*(1.-.07*f-.896*f**1.80)
        region=3 if f>(1.,.665,.455)[tier] else 2
        seq.append((rad,44.67+13.2*f,region))
    seq.append((.011,57.89,seq[-1][-1]))
    vs=[];fs=[];idx=[]
    N=96
    coords=[]
    for row,(r,h,material_id) in enumerate(seq):
        for k in range(N):
            a=k/N*2*pi; rad=5.49*r
            vs.append((cos(a)*rad,sin(a)*rad,h))
            if row:
                lo=(row-1)*N+k;hi=(row-1)*N+(k+1)%N
                fs.append([lo,hi,hi+N,lo+N]);idx.append(material_id)
                u=k/N;u1=(k+1)/N
                coords.append([(u,seq[row-1][1]/58),(u1,seq[row-1][1]/58),(u1,h/58),(u,h/58)])
    for end,ids,mid in [(0,list(reversed(range(N))),0),(1,list(range(len(vs)-N,len(vs))),seq[-1][-1])]:
        fs.append(ids);idx.append(mid)
        coords.append([(.5+vs[k][0]/12,.5+vs[k][1]/12) for k in ids])
    m=meshdata('CS01 | sealed visual | '+D['tiers'][tier]['code'],vs,fs,materials,idx,coords,True)
    for k in (-1,-2):m.polygons[k].use_smooth=False
    return m

def roll(name,parent,group,p,v1,v2,length,r,mat):
    # Paper over a rounded spine, an actual rolled edge at the score.
    vs=[];fs=[]
    for xx in (-length*.5,length*.5):
        for i in range(24):
            a=2*pi*i/24
            vs.append(X*xx+(v1*cos(a)+v2*sin(a))*r)
    for j in range(24):
        k=(j+1)%24;fs.append((j,k,k+24,j+24))
    fs.extend((tuple(reversed(range(24))),tuple(range(24,48))))
    return obj(name,meshdata(name,vs,fs,[mat],0,None,True),group,parent,p)

def carton(tier,meta):
    prefix='CS01_'+meta['code']
    top=collection(prefix+'   |   '+['I   •   FOREST','II   •   STEEL','III   •   OXIDE'][tier])
    body=collection(prefix+'  01  /  Carton',top)
    lid=collection(prefix+'  02  /  Tuck lid',top)
    ammo=collection(prefix+'  03  /  Two rows',top)
    root=pivot(prefix+' | WOLF',body);root['id']=meta['id']
    root['role']='Sealed game prop, CS-01'
    root['envelope_mm']=[128.,30.,62.]
    root['lid_open_deg']=112.0
    img=bpy.data.images.load(str(base/'Print'/(prefix+'.png')))
    img.name=prefix+' | master print - 4K'
    img.colorspace_settings.name='sRGB'
    img.pack()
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
    for k,vv in enumerate((.87,1.29,28.78,29.18)):
        score(mark('11 compressed score'),lid,hinge,V0*vv-X*63+N*.369,V0*vv+X*63+N*.369,.061,recess if k%2==0 else cut)
    for side,sgn in (('LH',-1),('RH',1)):
        p=P+X*(half*sgn)+N*.382
        # Folding dust ears and their lap folds are separate solids.
        shape=rounded([(0,0),(29.58,0),(29.58,20.82),(27.92,22.28),(10.,17.39),(6.75,16.22),(2.1,6.3)],1.1,5,[2,3,4,5,6])
        panel(mark('12 Dust wing '+side),lid,hinge,p,V0,N,-X*sgn*.72,shape,dye,kraft,cut,be=.112)
        score(mark('13 Dust wing score'),lid,hinge,p-X*sgn*.72+V0*1.4,p-X*sgn*.72+V0*28.9,.11,recess)
        panel(mark('14 Tab reinforcement '+side),lid,hinge,BT-X*(half-.78)*(-sgn)+N*.4,
              -V0,N,-X*sgn*.33,[(.62,0),(4.95,2.5),(4.95,17.5),(.62,20.15)],kraft,kraft,cut,be=.07)
    # The box is intentionally full, with a visual-only pressed-paper grid.
    obj(mark('15 Pulp seat 10 x 2'),seat,body,root)
    sh=cartridge(tier)
    rng=random.Random(7623)
    for j in range(2):
        for i in range(10):
            x=-56.25+i*12.50+rng.uniform(-.053,.053)
            y=(j-.5)*13.5+rng.uniform(-.048,.048)
            item=obj(mark('Inert prop %s%02d'%('AB'[j],i+1)),sh,ammo,root,(x,y,T+.01))
            item.rotation_euler=(radians(rng.uniform(-.12,.12)),radians(rng.uniform(-.13,.13)),rng.random()*2*pi)
    # Edges: fibre grain crosses the die-cut, distinctly different from
    # scratches in the ink. Material texture is unaffected by camera angle.
    paths=[]
    for pt,q in zip(D['outline'][:5],D['outline'][1:6]):
        paths.append(((pt[0]-half,-dep+.31,F-pt[1]),(q[0]-half,-dep+.31,F-q[1]),(0,-.2,1)))
    for sgn in (-1,1):
        paths.append(((sgn*63.62,-dep+T,F),(sgn*63.62,-dep+T+.7*(Dp-2*T),H),(0,-.3,1)))
    fibre(mark('16 Thumb cut / edge fibres'),body,root,paths,2418+tier)
    fibre(mark('17 Tongue / edge fibres'),lid,hinge,
          [(BT+N*(D['flap']-.18)-X*61,BT+N*(D['flap']-.18)+X*61,N)],2001+tier)
    return root,top

variants={}
for tier,meta in enumerate(D['tiers']):
    variants[meta['code']]=carton(tier,meta)
studio=collection('STUDIO | Cycles softboxes and sweep')
stage=paper('Stage / charcoal microtexture','#32383d')
pl=meshdata('Cyclorama',[(-5500,-5500,-.028),(5500,-5500,-.028),(5500,5500,-.028),(-5500,5500,-.028)],[(0,1,2,3)],[stage],0)
floor=obj('Sweep',pl,studio)
world=scene.world=bpy.data.worlds.new('Neutral soft studio')
world.use_nodes=True
bg=world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.71,.765,.88,1)
bg.inputs[1].default_value=.32

def aim(o,target):
    o.rotation_euler=(V(target)*S-o.location).to_track_quat('-Z','Y').to_euler()
def lamp(name,loc,to,w,h,watts,col):
    d=bpy.data.lights.new(name,'AREA')
    d.shape='RECTANGLE';d.size=w*S;d.size_y=h*S;d.energy=watts;d.color=col
    ob=obj(name,d,studio,None,loc);aim(ob,to)
    return ob
def setup_lights(wide=False):
    for o in list(studio.objects):
        if o.type=='LIGHT':bpy.data.objects.remove(o,do_unlink=True)
    target=(0,0,46)
    mul=1.52 if wide else 1.
    def light(name,xyz,w,h,power,col):
        loc=V(target)+(V(xyz)-V(target))*mul
        return lamp(name,loc,target,w*mul,h*mul,power*mul**2,col)
    light('01 / Octa - parchment key',(-196,-225,320),260,265,1.68,(1.,.90,.79))
    light('02 / Camera fill',(180,-300,148),255,220,.84,(.78,.885,1.))
    light('03 / Silver line - rim',(110,140,275),275,75,1.98,(.95,.97,1.))
    light('04 / Long return - brass',(-188,-46,108),38,173,.30,(1.,.83,.58))
    light('05 / Blue edge strip',(253,64,116),48,225,.45,(.77,.855,1.))
    light('06 / Overhead wash',(-30,-10,450),470,320,.70,(1.,.97,.92))
def cam(label,target,az,el,lens,span,size,orth=False,depth=0):
    data=bpy.data.cameras.new(label)
    data.sensor_fit='HORIZONTAL';data.sensor_width=36
    data.lens=lens;data.clip_start=.002;data.clip_end=90.
    az,el=radians(az),radians(el)
    normal=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    offset=lens*span/36
    pos=V(target)+normal*offset
    o=obj(label,data,studio,None,pos);aim(o,target)
    if orth:data.type='ORTHO';data.ortho_scale=span*S
    if depth:
        data.dof.use_dof=True;data.dof.focus_distance=offset*S;data.dof.aperture_fstop=depth;data.dof.aperture_blades=9
    o['w'],o['h']=size
    return o
def shoot(o):
    scene.camera=o
    scene.render.resolution_x=o['w'];scene.render.resolution_y=o['h']
    scene.render.filepath=str(arg.views/('CS01_'+o.name+'.png'))
    print('SHOT',o.name,scene.render.filepath,flush=True)
    bpy.ops.render.render(write_still=True)
def show_single(code):
    for k,(root,group) in variants.items():
        group.hide_render=(code!=k)
        root.location=(0,0,0);root.rotation_euler.z=0.
def lineup():
    for i,(key,(root,g)) in enumerate(variants.items()):
        root.location=V(((i-1)*151,0,0))*S
        root.rotation_euler.z=radians(-25.0)
        g.hide_render=False
    scene.camera=allcam;scene.render.resolution_x=allcam['w'];scene.render.resolution_y=allcam['h']

allcam=cam('Lineup',(1.8,4,45.3),0,29.7,176,477,(3840,1410))
hero={key:cam(key,(1.1,4.1,43.9),29,30.8,158,161,(2048,1860)) for key in variants}
macro=cam('Macro',(-7,-6,46.9),16,19.5,104,102,(2304,1320),depth=30)
ortho=cam('Orthographic',(.0,5.25,44.1),29,29,147,151,(1840,1696),orth=True)
reverse=cam('Reverse',(0,4.1,49.8),-151,29,155,162,(1800,1660))
setup_lights(True)
lineup()
scene['CS-01']='COLD STEEL   |   WOLF   |   presentation models only'
scene['master']='AmmoCartonCAD_20261231 / R1'
scene['photography']='Lineup: 176 mm. Product: 158 mm perspective. CAD match: orthographic 29/29.'
scene.render.filepath='//CS01_Lineup.png'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v3=area.spaces.active;v3.clip_start=.0002
            v3.region_3d.view_distance=.46
            v3.region_3d.view_location=V((0,0,.05))
            v3.region_3d.view_perspective='CAMERA'
            v3.overlay.show_overlays=False
            v3.shading.color_type='TEXTURE'
if arg.export:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(arg.art/'CS01_Wolf_762.blend'),compress=True,relative_remap=False)
# Each shot is rendered from the same editable scene and linked prop meshes.
if 'Lineup' in arg.shots:shoot(allcam)
setup_lights(False)
for key,cc in hero.items():
    if key in arg.shots:
        show_single(key)
        shoot(cc)
for key,cc,choice in [('Macro',macro,'AP'),('Orthographic',ortho,'AP'),('Reverse',reverse,'PS')]:
    if key in arg.shots:
        show_single(choice)
        shoot(cc)
print('CS01 | finished: '+', '.join(arg.shots),flush=True)
