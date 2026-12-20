"""Read back the R2 scene for a camera-accurate offline review. No .blend writes."""
from pathlib import Path
import sys,json,bpy,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths715 import *
D=job/'Film';D.mkdir(exist_ok=True,parents=True)
plan=json.loads((assets/'Timeline.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(assets/'DW715_Basilisk_R2.blend'),load_ui=False)
sc=bpy.context.scene;sc.frame_set(637);dg=bpy.context.evaluated_depsgraph_get()
rig=sc.objects[model];skin=sc.objects[arms]
mats=[];gun={};names=[]
def points(geo):
    x=np.empty(len(geo.vertices)*3,'f');geo.vertices.foreach_get('co',x)
    return x.reshape(-1,3)
def cm(m):
    a=np.array(m);a[:3,3]*=100;return a
def topology(g):
    g.calc_loop_triangles()
    tri=np.array([v.loops[:] for v in g.loop_triangles],dtype='i')
    idx=np.empty(len(g.loops),'i');g.loops.foreach_get('vertex_index',idx)
    uv=np.zeros((len(idx),2),'f')
    if g.uv_layers.active:g.uv_layers.active.data.foreach_get('uv',uv.ravel())
    no=np.empty((len(idx),3),'f');g.corner_normals.foreach_get('vector',no.ravel())
    return tri,idx,uv,no
for mat in skin.data.materials:
    print('arm',mat.name,mat.diffuse_color[:])
    if mat.node_tree:
        for nd in mat.node_tree.nodes:
            if nd.type=='TEX_IMAGE' and nd.image:
                img=nd.image;print('source',img.name,img.filepath,img.size[:],bool(img.packed_file))
                if img.packed_file:(D/img.filepath.replace(chr(92),'/').split('/')[-1]).write_bytes(img.packed_file.data)
            elif nd.type=='BSDF_PRINCIPLED':print('color',nd.inputs['Base Color'].default_value[:],nd.inputs['Metallic'].default_value,nd.inputs['Roughness'].default_value)
me=skin.data
t,idx,uv,no=topology(me)
upper=np.array([int(skin.vertex_groups[max(v.groups,key=lambda a:a.weight).group].name.startswith(('clavicle','upperarm'))) if v.groups else 0 for v in me.vertices],bool)
sides=np.array([int(skin.vertex_groups[max(v.groups,key=lambda a:a.weight).group].name.endswith('_l')) if v.groups else -1 for v in me.vertices])
mi=np.array([v.material_index for v in me.loop_triangles])
print('skin',len(me.vertices),[(i.name if i else 'None') for i in me.materials],len(t),uv.min(0),uv.max(0),flush=True)
np.savez(D/'hands.npz',tri=t,vi=idx,uv=uv,mid=mi,ma=np.array([m.name for m in me.materials]),side=sides,upper=upper)
for ob in sc.objects:
    if ob.type!='MESH' or ob==skin or ob.hide_render or not len(ob.data.vertices):continue
    group=max(ob.data.vertices[0].groups,key=lambda x:x.weight)
    bone=ob.vertex_groups[group.group].name
    if bone=='WPN_Loader':continue
    if bone not in names:names.append(bone)
    g=ob.data;tr=cm(rig.data.bones[bone].matrix_local.inverted()@rig.matrix_world.inverted()@ob.matrix_world)
    tri,vi,uv,no=topology(g)
    vs=points(g)*100@tr[:3,:3].T+tr[:3,3];ns=no@np.linalg.inv(tr[:3,:3])
    buf=np.column_stack((vs[vi],ns,uv)).astype('f')
    slots=np.array([a.material_index for a in g.loop_triangles])
    for j in np.unique(slots):
        atlas=g.materials[j].name.split('_')[-1]
        if atlas not in mats:mats.append(atlas)
        key='%d_%s'%(names.index(bone),atlas);gun.setdefault(key,[]).append(buf[tri[slots==j].ravel()])
np.savez(D/'metal.npz',**{k:np.vstack(v) for k,v in gun.items()})
print('GUN',names,mats,flush=True)
cams=[sc.camera,next(x for x in sc.objects if x.type=='CAMERA' and x!=sc.camera)]
(D/'scene.json').write_text(json.dumps(dict(names=names,mats=mats,lens=[c.data.lens for c in cams],sensor=[c.data.sensor_width for c in cams],n=len(me.vertices))))
limits={}
for j,c in enumerate(plan['clips']):
    key=c['key'];begin,end=c['start'],c['end'];steps=1
    frames=np.arange(begin,end+1,steps)
    data=np.empty((len(frames),len(me.vertices),3),'f')
    m=np.empty((len(frames),len(names)+2,4,4),'f')
    tr=cm(skin.matrix_world);lenses=[];clear=[]
    for i,f in enumerate(frames):
        sc.frame_set(int(f))
        rigged=rig.evaluated_get(dg)
        data[i]=points(skin.evaluated_get(dg).data)*100@tr[:3,:3].T+tr[:3,3]
        m[i]=[cm(rigged.matrix_world@rigged.pose.bones[n].matrix)for n in names]+[cm(v.evaluated_get(dg).matrix_world)for v in cams]
        lenses.append(float(sc.camera.evaluated_get(dg).data.lens))
        eye=m[i,-2,:3,3];axis=m[i,-2,:3,:3]
        bottom=axis[:,1]-axis[:,2]*(18.*9/16/lenses[-1])
        clear.append(float(((data[i,upper]-eye)@(bottom/np.linalg.norm(bottom))).max()))
    np.savez(D/(key+'.npz'),p=data,m=m,frames=frames,lens=lenses)
    print('PLANE',key,'lens',round(lenses[0],4),'max cm',round(max(clear),4),flush=True)
    limits[key]=dict(first=int(begin),last=int(end),samples=len(frames),max_upper_signed_cm=max(clear),focal=lenses[0])
    print('Clip',key,len(frames),'wpn',np.round(m[0,names.index('WPN_root'),:3,3],1),np.round(m[-1,names.index('WPN_root'),:3,3],1),flush=True)


(D/'framing.json').write_text(json.dumps(limits,indent=2))
