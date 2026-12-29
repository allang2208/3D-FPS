"""R4. Display-only engraving fields for the Pit Viper game artwork.
The masks, colour and cavity response use the same continuous local coordinates.
No real assembly, collision data or game assets are written.
"""
import bpy,math,json
import numpy as np
import r3_finish as base
from math import cos,sin,pi,sqrt
from pathlib import Path
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from r3_finish import badge, regular, plate, rounded
# Scene-local art coordinates reused by the mask field and all three bevels.
CENTRES=(-49.72,-46.59,-43.46)
MIDDLE=9.005
SLOPE=.592
HALF=2.79
WIDTH=.774
reports={}
def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0,1)
    return u*u*(3-2*u)
def softstep(a,b,x):
    t=max(0.,min(1.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)
def axes(rect,w,h):
    y,z,dy,dz=rect
    u=(np.arange(w,dtype=np.float32)[None,:]+.5)/w
    v=(np.arange(h,dtype=np.float32)[:,None]+.5)/h
    return y+dy*u,z+dz*v
def capsule(u,v,w,h,r):
    a=np.abs(u)-w*.5+r;b=np.abs(v)-h*.5+r
    return np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-r
def word(u,v):
    # Draw a tiny single-stroke VENOM signature as a recessed finish, not a decal.
    letters=[[(0,1),(.50,0),(1,1)],[(1,1),(0,1),(0,0),(1,0),None,(0,.5),(.81,.5)],
             [(0,0),(0,1),(1,0),(1,1)],[(.2,0),(.8,0),(1,.18),(1,.82),(.8,1),(.2,1),(0,.82),(0,.18),(.2,0)],
             [(0,0),(0,1),(.5,.41),(1,1),(1,0)]]
    d=np.ones(np.broadcast_shapes(u.shape,v.shape),dtype=np.float32)*16.
    for i,strokes in enumerate(letters):
        for a,b in zip(strokes,strokes[1:]):
            if a is None or b is None:continue
            dx=(b[0]-a[0])*.735;dy=(b[1]-a[1])*1.22
            x=u-(i-2)*1.205-(a[0]-.5)*.735
            y=v-(a[1]-.5)*1.22
            t=np.clip((x*dx+y*dy)/(dx*dx+dy*dy),0.,1.)
            d=np.minimum(d,np.hypot(x-dx*t,y-dy*t))
    return d
def engraving(Y,Z,mirror):
    # The local cell phase stays constant. Only the amplitude changes towards the perimeter.
    u=Y+SLOPE*(Z-MIDDLE)
    d=np.abs(u-CENTRES[1])
    dz=np.abs(Z-MIDDLE)
    strength=(1.-smooth(4.9,9.65,d))*(1.-smooth(1.95,3.02,dz))
    strength*=smooth(7.97,8.84,Z+.34*np.maximum(0,Y+53.8))
    # Scale-shaped arcs live in the dark background only, under the three channels.
    dist=np.full_like(u,9.)
    for j in range(-5,6):
        row=Z-MIDDLE-j*.746
        idx=((Y-CENTRES[1]-.38*row+.706*(j%2)+.706)%1.412)-.706
        arc=row+.254-.425*(idx/.706)**2
        dist=np.minimum(dist,np.abs(arc))
    lines=1.-smooth(.008,.078,dist)
    shimmer=np.exp(-np.square((dist-.102)/.032))
    inner=np.full_like(d,9.)
    for axis in CENTRES:
        cut=np.maximum((np.abs(u-axis)-WIDTH)/1.162,dz-HALF)
        inner=np.minimum(inner,cut)
    collar=(1.-smooth(.04,.24,inner))
    strength*=smooth(.186,.49,inner)
    # Fade away from the letter block with a soft margin on every side.
    knockout=capsule(Y+37.76,Z-9.04,6.55,2.53,.52)
    strength*=smooth(-.06,.89,knockout)
    strength*=.82
    H=.55-.096*strength*lines+.036*shimmer*strength-.28*collar
    ao=1-.47*strength*lines-.45*collar
    rough=.39+.105*lines*strength-.093*shimmer*strength+.075*collar
    gain=1+.135*shimmer*strength-.145*strength
    # Localize the fine lettering away from the inlays and keep the reverse legible.
    ys=np.flatnonzero(np.abs(Y.ravel()+37.76)<3.26)
    zs=np.flatnonzero(np.abs(Z.ravel()-9.04)<1.05)
    iy,iz=slice(ys[0],ys[-1]+1),slice(zs[0],zs[-1]+1)
    ds=word(mirror*(Y[:,iy]+37.76),Z[iz,:]-9.04)
    v=1.-smooth(.016,.092,ds)
    fillet=np.exp(-((ds-.096)/.023)**2)
    H[iz,iy]-=.365*v
    ao[iz,iy]*=1-.755*v
    rough[iz,iy]+=.14*v-.154*fillet
    gain[iz,iy]+=1.57*fillet-.23*v
    return H,ao,rough,gain
def channel(Y,Z):
    # Brighter centres, deeper mineral ends. Fine transverse etching fades into each cap.
    v=(Z-MIDDLE)/HALF
    u=Y+SLOPE*(Z-MIDDLE)
    cross=u-CENTRES[1]
    cross-=np.round(cross/3.13)*3.13
    motif=np.abs(((v+.044*cross+.043)%.086)-.043)
    amp=smooth(.18,.86,np.abs(v))
    etch=(1-smooth(.004,.019,motif))*amp
    H=.54-.14*etch-.16*np.abs(v)**2
    ao=1.-.30*etch
    rough=.214+.112*np.abs(v)+.116*etch
    gain=(1.02-.92*smooth(.18,1.03,np.abs(v))-.087*etch)*(1.-.23*cross)
    gain=np.maximum(gain,.08)
    return H,ao,rough,gain
def paddle_field(Y,Z):
    # One quiet satin field, with a darkened trailing edge. The five grooves are engraved
    # in this same field, not a pile of inset frames or separate bright inserts.
    z=Z-6.196
    x=Y-1.61+.47*z
    d=np.full(np.broadcast_shapes(x.shape,z.shape),10.,np.float32)
    for j in range(5):
        d=np.minimum(d,capsule(x-(j-2.)*1.87,z,.572,3.30,.284))
    ra=1.-smooth(-.124,.075,d)
    hi=np.exp(-((d-.097)/.052)**2)
    flow=Y+.414*z
    foot=smooth(-8.0,-2.97,flow)
    spring=smooth(-11.99,-7.84,flow)*(1.-smooth(-6.776,-2.70,flow))
    H=.545-.414*ra+.048*hi
    ao=1-.69*ra
    rough=.325+.072*foot+.195*spring+.127*ra-.148*hi
    gain=1.-.538*foot-.104*ra+.16*hi-.282*spring
    return H,ao,rough,gain
def atlas(tag,rect,fn,w,h):
    Y,Z=axes(rect,w,h)
    height,occlusion,roughness,gain=fn(Y,Z)
    table=np.empty((h,w,4),np.float32)
    table[:,:,0]=height;table[:,:,1]=occlusion;table[:,:,2]=roughness;table[:,:,3]=gain*.25
    assert np.isfinite(table).all()
    np.clip(table,0.,1.,out=table)
    reports[tag]={'resolution':[w,h],'layers':'height / cavity / roughness / tint over four',
        'range':[[float(ch.min()),float(ch.max())] for ch in table.transpose(2,0,1)]}
    image=bpy.data.images.new('R4_'+tag,width=w,height=h,alpha=True,float_buffer=True)
    image.colorspace_settings.name='Non-Color';image.alpha_mode='CHANNEL_PACKED'
    image.pixels.foreach_set(table.ravel());image.update()
    if quality:
        target=base.dest/'Relief'
        target.mkdir(exist_ok=True,parents=True)
        image.filepath_raw=str(target/('VB01L_'+tag+'.exr'))
        image.file_format='OPEN_EXR';image.save()
    return image
def finish(m,tag,img,box,depth,neutral=.39,emission=0.):
    # Every response shares ONE lookup. The bump is evaluated on the current
    # prop surface using the same filtered elevation, not a world-space stamp.
    m=m.copy();m.name='R4 / '+tag
    nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
    def node(cls):return nt.nodes.new('ShaderNode'+cls)
    def connect(source,port):nt.links.new(source,port)
    def mathnode(operation,a,b=None):
        n=node('Math');n.operation=operation
        for p,x in enumerate((a,b)):
            if x is None:continue
            if isinstance(x,(float,int)):n.inputs[p].default_value=float(x)
            else:connect(x,n.inputs[p])
        return n.outputs[0]
    def current(port):
        target=bs.inputs[port]
        return target.links[0].from_socket if target.is_linked else target.default_value
    coord=node('TexCoord');sp=node('SeparateXYZ');link(sp,0,coord,'Object')
    u,v,wu,wv=box
    join=node('CombineXYZ')
    for channel,(origin,span) in enumerate([(u,wu),(v,wv)]):
        connect(mathnode('MULTIPLY',mathnode('SUBTRACT',sp.outputs[channel+1],origin),1/span),join.inputs[channel])
    tex=node('TexImage');tex.image=img;tex.extension='EXTEND';tex.interpolation='Linear';tex.label='local phase / H · AO · roughness · tint'
    link(tex,0,join,0);separate=node('SeparateXYZ');link(separate,0,tex,0)
    H,A,R=separate.outputs[:3]
    mult=mathnode('MULTIPLY',tex.outputs['Alpha'],4.)
    gain=mathnode('MULTIPLY',A,mult)
    color=node('VectorMath');color.operation='SCALE'
    if bs.inputs['Base Color'].is_linked:connect(current('Base Color'),color.inputs[0])
    else:color.inputs[0].default_value=tuple(current('Base Color'))[:3]
    connect(gain,color.inputs['Scale']);connect(color.outputs[0],bs.inputs['Base Color'])
    newrough=mathnode('ADD',current('Roughness'),mathnode('SUBTRACT',R,neutral))
    connect(newrough,bs.inputs['Roughness'])
    if emission:
        connect(mathnode('MULTIPLY',gain,emission),bs.inputs['Emission Strength'])
    bump=node('Bump');bump.inputs['Distance'].default_value=depth;bump.inputs['Strength'].default_value=.84
    connect(H,bump.inputs['Height'])
    if bs.inputs['Normal'].is_linked:connect(current('Normal'),bump.inputs['Normal'])
    connect(bump.outputs[0],bs.inputs['Normal'])
    return m
def link(a,i,b,j):
    a.id_data.links.new(b.outputs[j],a.inputs[i])
def ribbon(axis,w,h):
    # Each inset has two parallel straight edges. Only the tiny corner radii curve.
    return rounded([(axis+du-SLOPE*dv,MIDDLE+dv) for du,dv in [(-w,h),(w,h),(w,-h),(-w,-h)]],.086,6)
def inlay():
    host=base.mesh('Chassis')
    rect=(-62.,1.0,32.,16.)
    host_mats={}
    for side in [1,-1]:
        tag='engraving_'+('left' if side==1 else 'right')
        img=atlas(tag,rect,lambda y,z:engraving(y,z,side),2048,1024)
        host_mats[side]=finish(base.lower,tag,img,rect,.213)
    # Limit the effect to the uninterrupted left/right artwork fields.
    start=len(host.data.materials)
    for side in [1,-1]:host.data.materials.append(host_mats[side])
    for f in host.data.polygons:
        if abs(f.normal.x)<.978 or abs(f.center.x)<11.84:continue
        xyz=[host.data.vertices[n].co for n in f.vertices]
        if min(p.y for p in xyz)>-30 or max(p.y for p in xyz)<-60 or max(p.z for p in xyz)<5.68 or min(p.z for p in xyz)>12.26:continue
        f.material_index=start+(1 if f.center.x<0 else 0)
    # The three faces use a single phase, including both transitions to charcoal metal.
    stripe_rect=(-55.,5.,16.,8.)
    img=atlas('stripe',stripe_rect,channel,1536,768)
    mineral=base.surf('Mineral enamel',(.133,.414,.027),.40,.224,.21,.22,(.107,.426,.006,.38))
    enamel=finish(mineral,'broken light',img,stripe_rect,.131,.21,.60)
    dark_rake=base.surf('Satin transition',(.084,.108,.087),.87,.273,.48,.13)
    pts=[]
    for side in [1,-1]:
        def offset(value):
            return lambda y,z:base.sample(host,y,z,side)+value
        for i,axis in enumerate(CENTRES):
            rings=[ribbon(axis,w,h) for w,h in [(.798,HALF),(.751,HALF-.033),(.648,HALF-.127),(.508,HALF-.253),(.436,HALF-.306)]]
            depths=[base.sample(host,p,q,side) for p,q in rings[0]]
            pts.append({'side':side,'bar':i+1,'contact':min(depths)>11.8,'range':max(depths)-min(depths)})
            strip=plate('Satin incision',rings,[offset(-.083),offset(.055),offset(.092),offset(.029),offset(.039)],
                  [base.ink,dark_rake,base.steel,base.midori],side,cap=enamel)
            actual=np.array([(strip.matrix_world@v.co)[1:] for v in strip.data.vertices[-len(rings[-1]):]],dtype=float)
            ctr=actual.mean(axis=0)
            direction=actual[:14].mean(axis=0)-actual[14:].mean(axis=0)
            direction/=np.linalg.norm(direction)
            pts[-1]['centre']=ctr.tolist()
            pts[-1]['axis']=direction.tolist()
    checks=[]
    for s in (1,-1):
        bars=[b for b in pts if b['side']==s]
        axes3=np.array([b['axis'] for b in bars])
        centres=np.array([b['centre'] for b in bars])
        angles=np.rad2deg(np.arctan2(axes3[:,0],-axes3[:,1]))
        pitches=np.diff(centres,axis=0)@np.array([-axes3[0,1],axes3[0,0]])
        checks.append(dict(side=s,angle_spread_deg=float(np.ptp(angles)),pitch_difference_percent=float(abs(np.diff(pitches)[0]/np.mean(pitches))*100)))
    reports['Artwork']={'sampled_edges':pts,'alignment':checks}
    if any(not b['contact'] for b in pts) or any(c['angle_spread_deg']>.005 or c['pitch_difference_percent']>.005 for c in checks):
        raise RuntimeError('Inspect artwork registration before exporting the plate.')
def lever():
    # A single satin ribbon follows the original two heights. No nested picture frames or applique teeth.
    host=base.mesh('Release lever')
    host.data.materials[0]=base.blackChrome
    rect=(-29.,-1.,40.,16.)
    img=atlas('paddle',rect,paddle_field,2048,820)
    satin=base.surf('Olive silk',(.071,.121,.037),.74,.352,.67,.046)
    face=finish(satin,'sweep',img,rect,.395,.325)
    sidecolor=base.surf('Deep olive edge',(.043,.070,.024),.76,.343,.49,.17)
    shoulder=base.surf('Polished shoulder',(.207,.251,.12),.83,.264,.41,.25)
    def limits(y):
        t=softstep(-22.,7.2,y)
        center=6.361-.11*t
        height=4.036-(.972*t)
        if y<-21.96:height=math.sqrt(max(0.001,4.036**2-(y+21.96)**2))
        if y>7.14:height-=1.081-math.sqrt(max(.0001,1.081**2-(y-7.14)**2))
        return center,height
    def depth(y):
        return 11.04+3.525*softstep(-10.86,-3.78,y)-.215*softstep(.21,8.25,y)
    ys=sorted(set([-21.96-4.036*cos(k*pi/64) for k in range(33)]+[-21.96+29.10*i/128 for i in range(1,129)]+[7.14+1.081*sin(k*pi/48) for k in range(1,25)]))
    # Profile columns form a continuous highlight from the thin tail to the ribbed end.
    vertices=[];faces=[];styles=[]
    sections=[(-.001,-.55),(.082,-.212),(.136,-.092),(.211,-.018),(.329,.011),(.54,.030)]
    for i,y in enumerate(ys):
        cy,radius=limits(y)
        tip=max(.0,1-softstep(-26,-25.56,y))+softstep(7.77,8.221,y)
        h=depth(y)-.41*tip
        shrink=min(1.,.78*radius/.54)
        ring=[(cy-radius+shrink*z,h+rel) for z,rel in sections]
        ring+=[(cy+i*min(.45*radius,(radius-.54*shrink)*.5),h+.048) for i in (-1,0,1)]
        ring+=[(cy+radius-shrink*z,h+rel) for z,rel in reversed(sections)]
        n=len(ring);baseidx=len(vertices)
        for z,d in ring:vertices.append((d+depth(y+.414*(z-6.196))-depth(y),y,z))
        if i:
            for k in range(n-1):
                j=baseidx+k
                faces.append((j-n,j,j+1,j-n+1))
                styles.append([1,1,2,2,0,0,0,0,0,0,2,2,1,1][k])
    ob=base.poly('R4 / Satin paddle skin',vertices,faces,face)
    ob.data.materials.append(sidecolor);ob.data.materials.append(shoulder)
    for f,k in zip(ob.data.polygons,styles):
        f.material_index=k;f.use_smooth=True
    # Flush, low-contrast pivot. Single concentric satin disc with a subdued index.
    cy,cz=-21.96,6.361
    plate('Pivot stain',[regular(cy,cz,r,96) for r in (2.07,1.933,1.792,1.646,1.540)],
          [10.98,11.137,11.172,11.105,11.151],[base.ink,shoulder,base.blackChrome,base.oxide],
          1,cap=base.titan)
    cap=rounded(regular(cy,cz,.83,6,.16),.097)
    plate('Index deboss',[cap,base.inset(cap,cy,cz,.81,.81)],[11.186,11.164],[base.blackChrome],1,cap=base.ink)
    plate('Reverse medallion',[regular(-22.066,6.34,r,72) for r in (1.55,1.435,1.302,1.207)],
          [11.36,11.551,11.539,11.568],[base.oxide,shoulder,base.smoke],-1,cap=base.titan)
def design(ctx,production):
    global quality
    quality=production
    base.render_trace=inlay
    base.render_paddle=lever
    base.design(ctx)
    (base.dest/'lockphase.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
    print('PV2ART artwork',reports['Artwork'],flush=True)
