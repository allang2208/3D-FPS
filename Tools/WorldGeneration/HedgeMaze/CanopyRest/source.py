import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import *
reset()
for file in sorted((src/'Oak').glob('*.fbx')):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(file),use_custom_normals=True)
    for o in bpy.context.selected_objects:
        if o.type!='MESH':continue
        me=o.data
        print('DONOR',file.stem,o.name,list(np.round(o.dimensions,2)),[m.name for m in me.materials],len(me.vertices),len(me.loop_triangles),[len([f for f in me.polygons if f.material_index==i]) for i in range(len(me.materials))],len(me.uv_layers),flush=True)
reset()
obj=raw()
s=studio()
frame(s.camera,0,9,6.6,(.02,0,1.62))
render(s,work/'Input.png',1280,856,5)
frame(s.camera,90,16,4.1,(0,0,1.7))
render(s,work/'Input_End.png',740,832,4)
frame(s.camera,175,17,6.6,(.02,0,1.62))
render(s,work/'Input_Rear.png',1050,700,4)
