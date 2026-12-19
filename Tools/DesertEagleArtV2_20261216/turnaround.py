"""A few linked render instances, never saved back into the artwork."""
from pathlib import Path
import runpy,bpy
from mathutils import Matrix,Vector
g=runpy.run_path(str(Path(__file__).with_name('studio.py')))
g['framing']('Profile')
sc=bpy.context.scene
meshes=[o for o in sc.objects if o.type=='MESH']
front=Matrix(((0,-1,0),(1,0,0),(0,0,1))).to_4x4()
upper=Matrix(((0,1,0),(0,0,-1),(-1,0,0))).to_4x4()
# Keep all three views at identical scale and share meshes.
for ob in meshes:
    mat=ob.matrix_world.copy()
    for matrix,at in [(upper,(.84,0,0)),(front,(1.735,0,-.112))]:
        inst=ob.copy()
        sc.collection.objects.link(inst)
        inst.matrix_world=Matrix.Translation(at)@matrix@mat
    ob.location+=Vector((-.847,0,-.112))
sc.camera.data.ortho_scale=4.48
sc.render.resolution_x=3000;sc.render.resolution_y=1840
sc.render.filepath=str(g['review']/'ThreeViews.png')
sc.view_settings.exposure=-.37
for o in sc.objects:
    if o.type=='LIGHT' and o.name.startswith('Accent'):o.data.energy*=.4
ramp=sc.world.node_tree.nodes['Studio falloff']
ramp.inputs[3].default_value=2.45;ramp.inputs[4].default_value=1.9
bpy.ops.render.render(write_still=True)
