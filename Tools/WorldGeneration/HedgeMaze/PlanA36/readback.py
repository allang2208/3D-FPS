"""Run from Blender after saving to report real source geometry, packed images, and layout references."""
from pathlib import Path
import bpy,bmesh,json,os
from mathutils import Vector
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA36'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36')
result={}
for file in ('HM36_ObsidianSundial','HM36_Court'):
    bpy.ops.wm.open_mainfile(filepath=str(src/(file+'.blend')),load_ui=False)
    dg=bpy.context.evaluated_depsgraph_get()
    models=[obj for obj in bpy.context.scene.objects if obj.type=='MESH' and obj.name.startswith('HM36_')]
    tris=0;edges=0;badfaces=0
    for ob in models:
        mesh=ob.evaluated_get(dg).data
        mesh.calc_loop_triangles()
        tris+=len(mesh.loop_triangles)
        bm=bmesh.new();bm.from_mesh(mesh)
        edges+=sum(1 for edge in bm.edges if not edge.is_manifold)
        for f in bm.faces:
            if f.calc_area()<1e-12:
                badfaces+=1
                print('MICRO',ob.name,f.index,f.calc_area(),[tuple(v.co) for v in f.verts])
        bm.free()
    files=[i for i in bpy.data.images if i.source=='FILE' and i.type=='IMAGE' and i.users>0]
    unresolved=[im.name for im in files if not im.packed_file and not Path(bpy.path.abspath(im.filepath)).exists()]
    pits=[list(obj.location) for obj in bpy.context.scene.objects if obj.name.startswith('SM_HM_A35_CryptBrazier')]
    entry=dict(objects=len(models),triangles=tris,non_manifold_edges=edges,zero_area_faces=badfaces,images=len(files),packed=sum(1 for i in files if i.packed_file),unresolved=unresolved,braziers=pits,active_camera=bpy.context.scene.camera.name)
    result[file]=entry
    print(file,json.dumps(entry))
(batch/'blender-readback.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
