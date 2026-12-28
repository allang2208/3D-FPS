from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import studio as st
from author import rig_scene
from levels import build
st.setup()
rig=rig_scene()
for i,k in enumerate(st.labels):
    mat=bpy.data.materials.new('AP  /  '+k)
    for obj in bpy.context.scene.objects:
        if obj.get('sheet',-1)==i:obj.data.materials.append(mat)
build(rig)
import proof
