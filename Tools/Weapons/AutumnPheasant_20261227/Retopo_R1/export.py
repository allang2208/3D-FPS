"""Build the independent four-level FBX samples. Material labels mirror the active weapon."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meshlib import *
from mathutils import Vector
def detail(obj,k,L,ratio):
    tmp=obj.copy();tmp.data=obj.data.copy()
    bpy.context.scene.collection.objects.link(tmp)
    d=tmp.modifiers.new('Distance '+str(L),'DECIMATE');d.ratio=ratio;d.use_collapse_triangulate=True
    graph=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(tmp.evaluated_get(graph),depsgraph=graph)
    bpy.data.objects.remove(tmp,do_unlink=True)
    ob=bpy.data.objects.new(keys[k].stem+'_LOD'+str(L),mesh);bpy.context.scene.collection.objects.link(ob)
    return ob
for k in (sys.argv[sys.argv.index('--')+1:] or list(keys)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob=build(k,'lo')
    info=read(fit/'Refined/assemblies.json')['BL01'] if k=='BL01' else read(stock/'stocks.json')['725_xuanyu' if k=='Xuanyu' else 'qr_performance']
    info['distance']=[];info['source_triangles']=info.pop('triangles')
    for i,(ratio,screen) in enumerate([(1,1),(.49,.18),(.195,.065),(.065,.023)] if k!='BL01' else [(1,1),(.49,.093),(.20,.038),(.072,.015)]):
        shape=ob if i==0 else detail(ob,k,i,ratio)
        mesh=shape.data
        if i:
            import bmesh
            bm=bmesh.new();bm.from_mesh(mesh)
            bmesh.ops.dissolve_degenerate(bm,dist=1.e-7,edges=list(bm.edges))
            bmesh.ops.triangulate(bm,faces=list(bm.faces))
            bm.to_mesh(mesh);bm.free();mesh.update()
        residual=mikk(mesh)
        mesh.uv_layers.active_index=0;mesh.uv_layers[0].active_render=True
        bpy.ops.object.select_all(action='DESELECT');shape.select_set(True);bpy.context.view_layer.objects.active=shape
        filename=OUT/'Meshes'/(shape.name+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(filename),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP',use_tspace=True)
        meta=dict(file=filename.name,screen=screen,tri=len(mesh.loop_triangles),vertices=len(mesh.vertices),uvs=[uv.name for uv in mesh.uv_layers],material_faces=np.bincount([p.material_index for p in mesh.polygons],minlength=len(mesh.materials)).tolist(),degenerate_tangent=residual)
        print(k,i,meta,flush=True)
        info['distance'].append(meta)
    write(OUT/'Meshes'/(k+'.json'),info)
