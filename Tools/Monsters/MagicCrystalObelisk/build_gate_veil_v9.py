"""Blender background source for the obelisk's folded crystal screen and chipped glass motes."""
from pathlib import Path
import bpy, math, struct
import numpy as np

project = Path(__file__).resolve().parents[3]
out = (project/"Content").resolve().parent/"ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GateVeilV9_20261212"
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length=.01
tau=math.tau

def export(name, verts, faces, colors):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    layer=mesh.color_attributes.new(name="Tint",type="FLOAT_COLOR",domain="POINT")
    for d,c in zip(layer.data,colors):d.color=(*c,1.)
    mesh.color_attributes.active_color=layer
    uv=mesh.uv_layers.new(name="Map")
    for loop in mesh.loops:
        x,y,z=verts[loop.vertex_index]
        uv.data[loop.index].uv=(x*.01+.5,.5+z*.01+y*.001)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(bpy.data.materials.new(name+"_Surface"))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(out/(name+".fbx")),use_selection=True,object_types={'MESH'},
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',
        mesh_smooth_type='FACE',use_tspace=True,use_triangles=True,colors_type='SRGB',bake_anim=False,path_mode='STRIP')
    print("MCO_VEIL_GEOMETRY",name,len(verts),len(faces),flush=True)

# Normalised 100 cm authored bounds. X follows the sweep radius, Y is the
# 10 cm thickness and Z covers -90..360 cm in component space.
vs=[];fs=[];cs=[]
nx,nz=144,18
def fold(t,h):
    return (14*math.sin(tau*(3*t+.14*h)) + 9*math.sin(tau*(8*t-.63*h))+
            4*math.sin(tau*(19*t+.69*h)) + 3*math.sin(tau*(27*t+.08*h)))
for i in range(nx+1):
    t=i/nx
    for j in range(nz+1):
        h=j/nz
        vs.append((100*t-50,fold(t,h),100*h-50))
        cs.append((0.,0.,0.))
        if i and j:
            b=len(vs)-1
            a=b-nz-1
            fs.append((a-1,b-1,b,a))
# Physical prism rims resolve an edge-on view without stacking full transparent planes.
for lane in range(2):
    start=len(vs)
    for i in range(nx+1):
        t=i/nx
        a=tau*t
        height=(18+4*math.sin(a*3)+2*math.sin(a*9+.51)) if lane==0 else (335+10*math.sin(a*2+.84)+4*math.sin(a*7))
        h=(height+90)/450
        for k in range(6):
            angle=k*tau/6
            vs.append((100*t-50,fold(t,h)+17.5*math.cos(angle),100*h-50+.37*math.sin(angle)))
            cs.append((1.,float(lane),(.28,.51,.96,.42,.22,.73)[k]))
        if i:
            for k in range(6):
                j=(k+1)%6
                b=start+i*6
                fs.append((b-6+k,b+k,b+j,b-6+j))
export("SM_MCO_GateVeil",vs,fs,cs)

vs=[(-.5,0.,0.)];cs=[(.03,.08,.22)];fs=[]
for ring,(x,r) in enumerate(((-.21,.38),(.145,.49))):
    for i in range(5):
        a=tau*i/5+ring*.34
        vs.append((x+.09*math.cos(2*a),r*math.sin(a),.72*r*math.cos(a)))
        cs.append((.25+.53*ring,.36+.135*i,.85))
vs.append((.5,.12,-.044));cs.append((1.,1.,1.))
for k in range(5):
    j=(k+1)%5
    fs.extend([(0,k+1,j+1),(j+1,k+1,k+6),(j+1,k+6,j+6),(11,j+6,k+6)])
export("SM_MCO_GateSpall",vs,fs,cs)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"MCO_GateVeil.blend"))

# Seamless, linear field data. R,G = flow vector field; B = shard borders;
# A = faceted cell value. Baked once so no cellular searches run per fragment.
rng=np.random.default_rng(817209)
size=1024
v,u=np.mgrid[:size,:size].astype(np.float32)/size
def field(w,h):
    seed=rng.uniform(-1,1,(h,w)).astype(np.float32)
    x=u*w;y=v*h
    ix=x.astype(np.int32);iy=y.astype(np.int32)
    fx=x-ix;fy=y-iy
    fx=fx*fx*(3.-2.*fx);fy=fy*fy*(3.-2.*fy)
    a=seed[iy,ix]*(1-fx)+seed[iy,(ix+1)%w]*fx
    b=seed[(iy+1)%h,ix]*(1-fx)+seed[(iy+1)%h,(ix+1)%w]*fx
    return (a+(b-a)*fy).astype(np.float32)
r=sum(w*field(f,f) for f,w in [(4,.46),(8,.26),(16,.15),(32,.075),(64,.04),(128,.019)])
g=sum(w*field(f*2,f) for f,w in [(4,.42),(8,.27),(16,.17),(32,.09),(64,.05)])
m=14
x=(u+r*.017)*m
y=(v+g*.017)*m
ix=np.floor(x).astype(np.int32);iy=np.floor(y).astype(np.int32)
seeds=rng.uniform(.06,.94,(m,m,3)).astype(np.float32)
a=np.full_like(r,20);b=a.copy();val=np.zeros_like(r)
for ox in (-1,0,1):
    for oy in (-1,0,1):
        seed=seeds[(iy+oy)%m,(ix+ox)%m]
        dx=ix+ox+seed[:,:,0]-x
        dy=iy+oy+seed[:,:,1]-y
        d=(dx*dx+dy*dy).astype(np.float32)
        val=np.where(d<a,seed[:,:,2],val)
        b=np.minimum(b,np.maximum(a,d))
        a=np.minimum(a,d)
border=np.exp(-31.*np.abs(np.sqrt(b)-np.sqrt(a)))
bgra=np.stack((border,.5+g*.67,.5+r*.67,val),axis=-1)
header=struct.pack("<BBBHHBHHHHBB",0,0,2,0,0,0,0,0,size,size,32,8)
(out/"T_MCO_GateFlow.tga").write_bytes(header+np.rint(255*np.clip(bgra,0.,1.)).astype(np.uint8).tobytes())
print("MCO_GATE_FIELDS",out,flush=True)
