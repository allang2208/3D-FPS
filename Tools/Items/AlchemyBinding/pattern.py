"""Unfold the external cover for edge tooling, keeping the author's UV islands."""
import bpy,sys,json
from pathlib import Path
root=Path(sys.argv[sys.argv.index('--')+1])
root.mkdir(parents=True,exist_ok=True)
base=Path(__file__).resolve().parents[3]/'SourceAssets/SpellbookEvildeer20261009'
bpy.ops.wm.open_mainfile(filepath=str(base/'Spellbook_Alchemy.blend'))
mesh=bpy.data.objects['SM_Spellbook_Alchemy_Closed'].data
mesh.calc_loop_triangles()
triangles=[]
for tri in mesh.loop_triangles:
    points=[]
    for index in tri.loops:
        points.append([*mesh.vertices[mesh.loops[index].vertex_index].co,*mesh.uv_layers.active.data[index].uv])
    triangles.append(points)
(root/'cover_pattern.json').write_text(json.dumps(triangles),encoding='utf8')
print('Cutting pattern',len(triangles),'triangles')
for j in range(3):
    p=[v.co[j] for v in mesh.vertices]
    print(j, min(p),max(p))
for poly in sorted(mesh.polygons,key=lambda f:-f.area)[:12]:
    print('surface',round(poly.area,2),[round(j,2) for j in poly.center],[round(j,2) for j in poly.normal],[[round(v,3) for v in mesh.uv_layers.active.data[i].uv] for i in poly.loop_indices][:4])
