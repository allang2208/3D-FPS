"""Read-only topology inventory for the active authoring sources. No scene, asset or render saves."""
import bpy,os,json,collections
from pathlib import Path
here=Path(__file__).resolve().parent
base=Path(os.environ.get('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name
result={}
for key in ('Game_R14/P18_BodyModules','Game_R14/P18_Launcher','Game_R1/Optic/P18_Optic','Game_R4/P18_Tracker',
            'Game_R9/Motion/SM_P18_PortCollar','Game_R9/Motion/SM_P18_PortMount','Game_R9/Motion/SM_P18_PortReady',
            'Game_R6/Motion/SM_P18_Carrier','Model_R5/P18_Finish'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(base/(key+'.blend'))) as (a,b):
        b.objects=a.objects
    rows=[]
    for ob in b.objects:
        if not ob or ob.type!='MESH':continue
        m=ob.data
        m.calc_loop_triangles()
        indices=set()
        zero=duplicates=0
        materials=collections.Counter()
        for tri in m.loop_triangles:
            vs=tuple(sorted(tri.vertices))
            if vs in indices:duplicates+=1
            indices.add(vs)
            if tri.area==0:zero+=1
            materials[tri.material_index]+=1
        rows.append(dict(name=ob.name,verts=len(m.vertices),poly=len(m.polygons),tri=len(m.loop_triangles),zero=zero,
            repeated=duplicates,mat={m.materials[i].name if i<len(m.materials) and m.materials[i] else str(i):v for i,v in materials.items()},
            modifiers=[s.type for s in ob.modifiers],render=not ob.hide_render))
    rows.sort(key=lambda it:-it['tri'])
    result[key]=rows
    print('AUTHOR',key,len(rows),sum(q['tri'] for q in rows),sum(q['zero'] for q in rows),sum(q['repeated'] for q in rows),[(q['name'],q['tri'])for q in rows[:4]])
(base/here.name/'source-topology.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),'utf8')
