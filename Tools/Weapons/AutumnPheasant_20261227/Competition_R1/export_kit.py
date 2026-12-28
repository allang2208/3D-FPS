"""Write bind-space game meshes. Keep host materials ordered for the UE import pass."""
from pathlib import Path
import bpy,sys,bmesh
sys.path.insert(0,str(Path(__file__).resolve().parent))
from comp import *
import numpy as np
def make(k):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    origin='pM4' if k=='Core' else k
    d=dict(np.load(W/(origin+'-mounted.npz')))
    v,f=d['v'],d['f']
    labels=read(ORIG/(('pQBZ' if k=='SVCH' else origin)+'.json'))['slots']
    dest=OUT/'Meshes'/k;dest.mkdir(parents=True,exist_ok=True)
    name='SM_PerformanceStock' if k in ('SVCH','Core') else qr[k].split('/')[-1]
    m=bpy.data.meshes.new(name)
    m.vertices.add(len(v));m.vertices.foreach_set('co',v.ravel())
    m.loops.add(f.size);m.loops.foreach_set('vertex_index',f.ravel())
    m.polygons.add(len(f));m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    m.update(calc_edges=True)
    for i in range(len(labels)):m.materials.append(bpy.data.materials.new(labels[i] if k=='Core' else 'QR_'+str(i).zfill(2)))
    m.polygons.foreach_set('material_index',d['mat'])
    m.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    for ch,a in d.items():
        if ch.startswith('uv'):
            l=m.uv_layers.new(name='UVMap' if ch=='uv0' else ch,do_init=False)
            l.data.foreach_set('uv',a.ravel())
        if ch.startswith('color'):
            l=m.color_attributes.new(name=ch,type='BYTE_COLOR',domain='CORNER')
            l.data.foreach_set('color',a.ravel())
    m.uv_layers.active_index=0;m.uv_layers[0].active_render=True
    m.update();m.normals_split_custom_set(d['n'].reshape(-1,3))
    # The common 725 donor is trimmed against its own furniture. Preserve
    # the closed host end for receivers which do not enclose that cut.
    row=read(W/(origin+'-fit.json'))
    if row['front']<.0084:
        bm=bmesh.new();bm.from_mesh(m);bm.verts.index_update()
        body_count=int(f[:row['shared']].max()+1)
        edge=[e for e in bm.edges if e.is_boundary and all(v.index<body_count for v in e.verts)]
        if edge:
            added=bmesh.ops.holes_fill(bm,edges=edge,sides=0)['faces']
            uv=bm.loops.layers.uv.active
            for face in added:
                face.material_index=row['slots'][1];face.smooth=False
                for j,loop in enumerate(face.loops):
                    t=2*np.pi*j/len(face.loops)
                    loop[uv].uv=(.52+.002*np.cos(t),.46+.002*np.sin(t))
            bmesh.ops.triangulate(bm,faces=list(added))
            bm.to_mesh(m);m.update()
            # A cap is appended after the original triangles, all authored normals stay intact.
            if len(m.loops)>f.size:
                ns=np.empty(len(m.loops)*3,'f');m.corner_normals.foreach_get('vector',ns)
                faces=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',faces)
                if np.array_equal(faces[:f.size],f.ravel()):
                    ns=ns.reshape(-1,3);ns[:f.size]=d['n'].reshape(-1,3)
                    m.normals_split_custom_set(ns)
        bm.free()
    ob=bpy.data.objects.new(name,m);bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    ob['qr_source']='AutumnPheasant_20261227/Retopo_R1'
    ob['stock_host']=k
    # The FBX reader uses the explicit corner normals and recomputes the tangent on UV0.
    bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP',use_tspace=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(name+'.blend')),compress=True)
    row.update(output=name,slots_original=labels,tri=len(m.loop_triangles))
    write(dest/'host.json',row)
    print('QR_EXPORT',k,len(m.loop_triangles),len(labels),flush=True)
for k in (sys.argv[sys.argv.index('--')+1:] or [*qr,'SVCH']):make(k)
