"""Offline same-camera comparisons of the saved character assemblies."""
import bpy,sys,os,math
import numpy as np,json
from pathlib import Path
from mathutils import Vector
tag,*views=sys.argv[sys.argv.index('--')+1:]
review=Path(os.environ['AF_REVIEW'])/tag
review.mkdir(parents=True,exist_ok=True)
sc=bpy.context.scene
sc.render.engine='CYCLES';sc.cycles.samples=5;sc.cycles.max_bounces=4;sc.cycles.use_denoising=True
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB';sc.view_settings.view_transform='AgX'
sc.world=bpy.data.worlds.new('Cool studio')
sc.world.use_nodes=True;sky=sc.world.node_tree.nodes.get('Background')
sky.inputs[0].default_value=(.52,.59,.68,1);sky.inputs[1].default_value=.72
def point(obj,p):obj.rotation_euler=(Vector(p)-obj.location).to_track_quat('-Z','Y').to_euler()
for name,loc,power,color,sz in [('Key',(-2.3,-2.9,3.7),260,(1,.91,.8),2.65),('Fill',(2.5,-2.3,1.9),110,(.77,.86,1),2.18),('Rim',(.6,2.7,3.4),320,(1,.92,.8),2)]:
    l=bpy.data.lights.new(name,'AREA');l.size=sz;l.energy=power;l.color=color
    ob=bpy.data.objects.new(name,l);sc.collection.objects.link(ob);ob.location=loc;point(ob,[0,0,1.1])
cam=bpy.data.objects.new('Fit',bpy.data.cameras.new('Fit'))
sc.collection.objects.link(cam);sc.camera=cam;cam.data.type='ORTHO'
chs=['Traveler','WhiteDragon']
root=Path(os.environ['DN_WORK'])
def apply_frame(key):
    # Evaluate the saved native influences on the same offline animation samples as the triangle audit.
    with np.load(Path(os.environ['AF_REVIEW'])/'poses.npz') as d:pose=d[key]
    names=[b['name']for b in json.loads((root/'Author/rig.json').read_bytes())['bones']]
    for ob in bpy.data.objects:
        if ob.type!='MESH':continue
        if ob.name not in originals:
            v=ob.data.vertices
            p=np.empty(len(v)*3,dtype='f');v.foreach_get('co',p)
            idx={q.index:names.index(q.name)for q in ob.vertex_groups}
            weights=np.array([(pt.index,idx[g.group],g.weight)for pt in v for g in pt.groups],dtype='f')
            originals[ob.name]=(p.reshape(-1,3)*[100,-100,100],weights)
        p,w=originals[ob.name];widx=w[:,0].astype(int)
        v=np.column_stack([p,np.ones(len(p))]);q=np.zeros_like(p)
        np.add.at(q,widx,np.einsum('ijk,ik->ij',pose[w[:,1].astype(int)],v[widx])*w[:,2,None])
        ob.data.vertices.foreach_set('co',np.ascontiguousarray(q*[.01,-.01,.01],dtype='f').ravel());ob.data.update()
originals={}
for view in views:
    for c in chs:bpy.data.collections[c].hide_render=False;bpy.data.collections[c].hide_viewport=False
    pitch={'side':82,'back':180,'front':0,'three':-26,'face':20,'waist':-18,'rear':153}.get(view,0)
    if view.startswith('pose'):
        apply_frame(view[4:])
        pitch=-28
    elif originals:
        for ob in bpy.data.objects:
            if ob.name in originals:
                v=originals[ob.name][0]*[.01,-.01,.01]
                ob.data.vertices.foreach_set('co',np.ascontiguousarray(v,dtype='f').ravel());ob.data.update()
    zoom=view in ('face','waist','rear')
    z={'face':1.43,'waist':1.015,'rear':1.2}.get(view,.88)
    sep=.37 if zoom else .65
    sc.render.resolution_x=1344 if zoom else 1280;sc.render.resolution_y=810 if zoom else 900
    cam.data.ortho_scale=sep*4
    cam.location=(0,-5,z+.12);point(cam,(0,0,z))
    arm=bpy.data.objects['Kaitlin']
    for i,c in enumerate(chs):
        group=bpy.data.collections[c]
        for ob in group.all_objects:
            if ob.type!='MESH':continue
            ob.parent=None;ob.location.x=sep*(2*i-1)
            ob.rotation_euler.z=math.radians(pitch)
    sc.render.filepath=str(review/(view+'.png'))
    bpy.ops.render.render(write_still=True)
