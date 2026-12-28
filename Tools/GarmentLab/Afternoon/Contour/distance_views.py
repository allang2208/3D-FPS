"""Blender comparison of the same authored triangles as the three native levels, using the saved materials."""
import bpy,json,os,sys,runpy
from pathlib import Path
from mathutils import Vector
kit=Path(__file__).resolve().parents[1]
source=Path(os.environ['DN_WORK'])/'Game'
review=Path(os.environ['AF_REVIEW'])/'Distance'
sys.argv=['render_scales','--',str(review)]
stage=runpy.run_path(str(kit/'Shell/render_scales.py'))
sc=stage['sc'];cam=stage['cam']
sc.cycles.samples=6;sc.render.resolution_percentage=100;sc.render.use_persistent_data=False
sc.view_settings.exposure=-.32
for label,power in zip(('key','fill','rim','grazing'),(179,78,170,0)):stage[label].data.energy=power
cam.data.type='ORTHO';cam.data.ortho_scale=2.07;cam.location=(.84,-3.,1.15)
stage['aim'](cam,(0,-.04,.854))
for ob in list(bpy.data.collections['WhiteDragon'].all_objects):
    if ob.type=='MESH' and not ob.name.startswith('WhiteDragon_Meshy'):ob.hide_render=True
for lod,file in enumerate(['WhiteDragon.json','WhiteDragon_LOD1.json','WhiteDragon_LOD2.json']):
    d=json.loads((source/file).read_bytes())
    model=bpy.data.meshes.new('Clothing')
    model.from_pydata([(.01*x,-.01*y,.01*z) for x,y,z in d['positions']],[],d['triangles'])
    model.update()
    obj=bpy.data.objects.new('Authored level',model)
    sc.collection.objects.link(obj)
    for mat in ['Cloth','Findings','Trims','Keratin','Hide','Calfskin']:obj.data.materials.append(bpy.data.materials[mat])
    layer=model.uv_layers.new(name='Warp')
    for poly,slot in zip(model.polygons,d['slots']):
        poly.use_smooth=True
        poly.material_index=slot
        for c in poly.loop_indices:
            u,v=d['uv'][model.loops[c].vertex_index]
            layer.data[c].uv=(u,1-v)
    model.normals_split_custom_set_from_vertices([(x,-y,z)for x,y,z in d['normals']])
    sc.render.resolution_x=460;sc.render.resolution_y=660
    sc.render.filepath=str(review/f'LOD{lod}.png')
    bpy.ops.render.render(write_still=True)
    obj.hide_render=True
