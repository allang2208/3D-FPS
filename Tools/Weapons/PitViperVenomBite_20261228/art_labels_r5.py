"""Local material labels for the visual treatment of the front edge, using the saved art cameras."""
import sys,bpy,json
from mathutils import Vector
from pathlib import Path
src,job,out=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
bpy.ops.wm.open_mainfile(filepath=str(job/'Model'/'PitViper2011_VenomBite_R5.blend'),load_ui=False)
sc=bpy.context.scene
cam=bpy.data.objects['06_Flutes']
dg=bpy.context.evaluated_depsgraph_get()
rows={}
for x,y in [(845,288),(853,304),(851,280),(850,271),(803,290),(838,286),(858,296),(830,280),(889,310),(905,332),(838,302),(431,399),(570,361),(801,271),(826,257),(843,265),(867,275)]:
    org=cam.matrix_world@Vector(((x-845)*88/1690,(515-y)*88/1690,0))
    back=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    hit,p,n,i,o,_=sc.ray_cast(dg,org,back)
    if hit and i>=0:
        face=o.data.polygons[i]
        rows[str((x,y))]=[o.name,i,[round(k,3) for k in p],[round(k,2) for k in n],o.data.materials[face.material_index].name]
obj=bpy.data.objects['PV2 / Slide and sights']
rows['spine']={str((x,y)):round(obj.ray_cast(Vector((x,y,56)),Vector((0,0,-1)))[1].z,3) for x in (0,2.75,3.74,4.74) for y in (-80,-78,-75,-66,-54,-47,-43,-41,-39)}
block=bpy.data.objects['PV2 / Factory compensator'].data
rows['overlay']=[[f.index,[list(round(k,3) for k in block.vertices[v].co) for v in f.vertices],int(round(f.normal.y))] for f in block.polygons if abs(f.normal.y)>.999 and abs(f.center.y+144.484)<.015 and max(block.vertices[v].co.z for v in f.vertices)>32]
vid={v.index for v in block.vertices if abs(v.co.y+144.484)<.012 and v.co.z>36.5}
rows['adjacent']=[[f.index,[list(round(k,3) for k in block.vertices[v].co) for v in f.vertices],[round(k,3) for k in f.normal]] for f in block.polygons if vid.intersection(f.vertices)]
(job/'Facets.json').write_text(json.dumps(rows),encoding='utf8')
print('PV2ART fields',len(rows),flush=True)
