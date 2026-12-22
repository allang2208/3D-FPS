"""Render the skinned R6 character using the authored actions. Falling water is a review effect."""
import sys,os,bpy,math
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).parent))
from player import scene as sc,rig,activate,w,table,smooth
import numpy as np,json,random
from math import sin,cos,pi,tau
args=sys.argv[sys.argv.index('--')+1:]
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for dev in prefs.devices:dev.use=dev.type=='OPTIX'
if any(d.use for d in prefs.devices):sc.cycles.device='GPU'
sc.cycles.use_denoising=True;sc.cycles.max_bounces=5;sc.cycles.diffuse_bounces=2
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.026
sc.render.image_settings.file_format='PNG';sc.render.resolution_percentage=100
sc.render.use_persistent_data=True;sc.render.film_transparent=False
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.08
sc.world=bpy.data.worlds.new('Grotto');sc.world.color=(.117,.157,.184)
def material(name,c,r,m=0.):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1.)
    p.inputs['Roughness'].default_value=r;p.inputs['Metallic'].default_value=m;return mat,p
def point(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,power,size,color,target=(0,0,1.1),shape='DISK'):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape=shape;d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);sc.collection.objects.link(o);o.location=loc;point(o,target)
    if shape=='RECTANGLE':d.size_y=size*.18
    return o
area('Choir',(-1.98,-2.2,3.68),204,1.62,(1.,.903,.765))
area('Chapel',(1.7,-2.38,2.),83,2.2,(.62,.82,1.))
area('Spring',(.87,1.55,3.43),282,1.42,(.71,1.,1.))
area('Gilding',(-2.2,1.7,1.54),96,1.52,(1.,.75,.50))
area('Catchlight',(.22,-1.07,3.1),20,.8,(.77,.88,1.),(0,-.36,1.38),'RECTANGLE')
bpy.ops.mesh.primitive_plane_add(size=120,location=(0,0,.012))
pool=bpy.context.object
m,bs=material('Reflecting pool',(.016,.044,.052),.32,.36)
pool.data.materials.append(m);nt=m.node_tree
bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.006
noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=11;noise.inputs['Detail'].default_value=3
coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Object'],noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
cam=bpy.data.objects.new('Gallery',bpy.data.cameras.new('85mm'));sc.collection.objects.link(cam);sc.camera=cam
cam.data.type='ORTHO'
# Thin ballistic jets and downstream droplets. A moving cup gives released particles initial velocity.
water,bs=material('Rills',(.518,.665,.67),.078,.23)
bs.inputs['Transmission Weight'].default_value=.68;bs.inputs['IOR'].default_value=1.333
bs.inputs['Emission Color'].default_value=(.085,.36,.33,1);bs.inputs['Emission Strength'].default_value=.046
jets=[];ripples=[]
def curve(name,r,count):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.bevel_depth=r;data.bevel_resolution=2;data.resolution_u=1
    c=data.splines.new('POLY');c.points.add(count-1)
    o=bpy.data.objects.new(name,data);sc.collection.objects.link(o);data.materials.append(water);return c
for j in range(3):
    jets.append(curve('Rill',.0021,105))
    ripples.append([curve('Ripple',.00093,81) for _ in range(3)])
lamp=area('Reflection on hands',(0,-.37,1.45),1.78,.20,(.27,1.,.98),(0,-.08,1.69))

def emitters():
    rng=random.Random(33201);events=[]
    for event in json.loads((w/'Author/Impacts.json').read_text()):
        f,x,y,z,speed=event
        events.append(('Death',f,x,y,min(.36,speed*.086)))
    events.extend([('Death',60.7,.08,-.21,.133),('Death',68.5,-.14,.038,.21),('Death',85.4,-.78,.088,.26),
        ('Death',91.,-1.02,.032,.132),('Push',8.,-.1,.44,.078),('Push',21.9,.13,.996,.11),('Push',40.8,-.143,.964,.086)])
    fx=[]
    for i,(label,frame,x,y,strength) in enumerate(events):
        # Narrow arcing jets at the two vessel impacts, softer spray at the hip, shoulder and feet.
        drops=[]
        for j in range(int(30+strength*86)):
            u=rng.random()*tau;speed=rng.uniform(.29,1.52);vz=rng.uniform(.41,1.25)*(strength*15.8)**.5
            vel=Vector((cos(u)*speed,sin(u)*speed,vz))
            drops.append((curve('Spray',rng.uniform(.0007,.0026),4),vel,rng.random()*.056))
        fx.append((label,frame,x,y,strength,drops,[curve('Wake',.00162,81) for _ in range(4)]))
    return fx
fx=emitters()
spray=[]
rng=random.Random(483)
for k in range(167):
    spray.append((curve('Overflow | spray',rng.uniform(.0011,.0034),4),
        np.array([rng.uniform(-1.,1.),rng.uniform(-1.,1.),rng.uniform(-1.,1.)]),rng.random()))
def impact(label,f):
    for kind,frame,x,y,sz,drops,waves in fx:
        age=(f-frame)/60. if label==kind else -1
        for c,vel,delay in drops:
            t=age-delay
            alive=0<=t<=vel.z/4.905
            for i,p in enumerate(c.points):
                if not alive:
                    p.radius=0.;p.co=(x,y,-1,1.);continue
                u=max(0.,t-(3-i)*(.0112*max(.17,1.-t*6.)))
                p.co=(x+u*vel.x,y+u*vel.y,.012+vel.z*u-4.905*u*u,1.)
                p.radius=(.2,.49,1.24,.68)[i]
        for j,c in enumerate(waves):
            u=age-j*.074
            for i,p in enumerate(c.points):
                if not 0<u<1.18:p.co=(0,0,-1.,1.);p.radius=0.;continue
                ang=i*tau/80;r=.055+u*(.49+sz)+.012*sin(ang*7+u*7)*math.exp(-u*4)
                p.co=(x+r*cos(ang),y+r*sin(ang),.0127,1.)
                p.radius=.99*(1.-u/1.18)*(1.+.41*sin(6*ang+u*8))
def streams(cup,f,label):
    # A falling parcel preserves the origin and velocity it had as it left the lip.
    time=f/60.;count=len(cup)-1
    def at(t):
        u=(t%count if label=='Stun' else min(count-.0001,max(0.,t)))
        i=int(u);v=u-i
        return cup[i]*(1-v)+cup[i+1]*v
    mat=at(f);lamp.location=Vector(mat[:,3])+Vector((0.,0.,.348))
    lamp.data.energy=1.42*(1.-smooth((f-34)/20.) if label=='Death' else 1.)
    for j,theta in enumerate(np.deg2rad([-36.,12.,61.])):
        d=np.array((sin(theta),-cos(theta),0.))
        r=.159/cos((theta+pi/8)%(pi/4)-pi/8)
        pt=d*r+[0,0,.3175]
        previous=None;touch=None
        for i,p in enumerate(jets[j].points):
            u=i/104.;tm=.61*u;birth=f-60*tm
            m=at(birth);v=m[:,:3]@d
            rate=(at(birth+.5)[:,3]-at(birth-.5)[:,3])*60
            q=m[:,:3]@pt+m[:,3]
            flow=1.-smooth((birth-38)/14.) if label=='Death' else 1.
            wave=sin(2*pi*(time*4.-tm*4)+j*2.31)
            launch=.071*(1-math.exp(-tm*47)) if j==0 else .039*(1-math.exp(-tm*29))
            q+=v*(launch+.061*tm)+np.clip(rate,-1.3,1.3)*tm*.55
            q[2]-=4.905*tm*tm
            q[0]+=u*(.0026*wave+.003*sin(34*tm-2*pi*time*5+j))
            q[1]+=u*.0021*sin(14*tm-2*pi*time*4+j)
            if touch is None and q[2]<.012:touch=q.copy()
            p.co=(*q,1)
            thickness=(2.1*math.exp(-u*13)+.54+.29*wave+.65*sin(4.*wave+tm*61)**6)*(1.-.23*u)
            derivative=0. if previous is None else np.linalg.norm(q-previous)
            previous=q.copy()
            # The free stream stops being continuous if its source is moving faster than the fluid.
            torn=1.-smooth((derivative-.014)/.013) if tm<.33 else 1.-smooth((derivative-.041)/.018)
            if label=='Push':
                torn*=1.-smooth((birth-1.)/1.2)*(1.-smooth((birth-12)/3.))
                if birth<2.:torn*=1.-smooth((f-4.)/15.)
            if label=='Death':torn*=1.-smooth((birth-39)/5.)
            p.radius=thickness*flow*torn*(1 if touch is None or q[2]<.014 else 0.)
        if touch is None:touch=q
        for l,ripple in enumerate(ripples[j]):
            phase=(time+l/3.)%1.
            for i,p in enumerate(ripple.points):
                ang=tau*i/80.;r=.011+.137*phase
                p.co=(touch[0]+cos(ang)*r,touch[1]+sin(ang)*r,.01224,1.)
                p.radius=1.1*(1.-phase)*(.59+.38*cos(ang*6+phase))*(1.-smooth((f-67.)/21.) if label=='Death' else 1.)
    # Disconnected droplets have their own ballistic paths, including water already
    # in flight when the nun is shoved, and liquid shed from the tilted cup.
    for k,(drop,scat,rand) in enumerate(spray):
        active=label in ('Hit','Push','Death')
        if label=='Death':birth=33.+rand*18.;angle=.84+scat[0]*.71
        else:birth=2.+rand*13.;angle=(-.628,.209,1.064)[k%3]+.091*scat[0]
        age=(f-birth)/60.
        if active and 0<=age<.65:
            m=at(birth)
            vector=np.array([sin(angle),-cos(angle),0.])
            origin=m[:,:3]@(vector*.164+[0.,0.,.318])+m[:,3]
            if label=='Death':
                v=m[:,:3]@vector*(.43+.24*scat[2])+np.array([.42,-.24,.27])+scat*.36
            else:
                v=m[:,:3]@vector*(.48+.17*scat[2])+np.array([0.,1.43 if label=='Push' else .15,.25])+scat*.52
            q=origin+v*age-[0.,0.,4.905*age**2]
            if q[2]>.01:
                for i,p in enumerate(drop.points):
                    t=max(0.,age-(3-i)*.0019)
                    p.co=(*(origin+v*t-[0.,0.,4.905*t*t]),1)
                    p.radius=(.26,.85,1.,.49)[i]*(1. if label!='Hit' else .63)
                continue
        for p in drop.points:p.radius=0.;p.co=(0,0,-1.,1.)
    impact(label,f)
def place(az,el,span,center,sz):
    cam.data.ortho_scale=span
    azi=math.radians(az);e=math.radians(el)
    cam.location=Vector(center)+Vector((sin(azi)*cos(e),-cos(azi)*cos(e),sin(e)))*5.
    point(cam,center);sc.render.resolution_x,sc.render.resolution_y=sz
def render(f):
    sc.render.filepath=str(f)
    bpy.ops.render.render(write_still=True)

for job in args[1:]:
    n,height,start,end,step,spp,key=job.split(',')
    height=int(height);sc.cycles.samples=int(spp)
    path=w/'Frames'/(key+n);path.mkdir(exist_ok=True,parents=True)
    data=np.load(w/'Author'/(n+'.npz'));cup=data['cup'].copy()
    cup[:,:,3]=(cup[:,:,3]+data['travel'])*.001
    for f in range(int(start),int(end),int(step)):
        activate(n,f+1);rig.location=Vector(data['travel'][f])*.001;bpy.context.view_layer.update()
        if n=='Hit':place(21.,8.,2.21,(0,.04,.954),(round(.81*height),height))
        if n=='Stun':place(-7.,8.,2.155,(0,.028,.91),(round(.78*height),height))
        if n=='Push':place(-43.,9.,2.56,(0,.615,.922),(height,height))
        if n=='Death':
            fall=smooth((f-33.)/63.);rest=smooth((f-87)/75)
            place(-8.+10.*fall,12.+16.*fall+4*rest,2.343+.19*fall-.155*rest,(-.073*fall,-.08-.135*fall,.902-.59*fall-.076*rest),(height,height))
        streams(cup,f,n)
        render(path/('%04d.png'%f))
