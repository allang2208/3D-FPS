import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name/'V4'
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V4'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V4'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

import hashlib
from collections import Counter
bpy.ops.wm.open_mainfile(filepath=str(art/'Blend/QBZ191_Obsidian_V4.blend'))
src=bpy.context.scene
def inspect(sc):
    geo=[(o.name,o) for o in sc.objects if o.type=='MESH' and not o.get('reference_only') and not o.name.startswith('FIT')]
    mats={m for n,o in geo for m in o.data.materials if m}
    images={n.image for m in mats for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
    result={'meshes':len(geo),'triangles':sum(len(o.data.loop_triangles) for n,o in geo),'material_count':len(mats),'packed':{i.name:int(len(i.packed_files)) for i in images},
        'nonlocal':[n for n,o in geo if o.library or o.data.library],
        'unmapped':[n for n,o in geo if not o.data.uv_layers],
        'invalid_mesh':[n for n,o in geo if o.data.validate(verbose=False)],
        'nodes':[n for n,o in geo]}
    return result
res={'assembly':inspect(src),'libraries':[str(lib.filepath) for lib in bpy.data.libraries],'parts':{},'game_mounts':[]}
rig=bpy.data.objects.get('QBZ191_GameRest')
res['armature']=rig.name
res['bone_count']=len(rig.data.bones)
res['missing_bones']=[o.name for o in src.objects if o.get('GAME_BIND') and not rig.data.bones.get(o['GAME_BIND'])]
res['game_mounts']=[o.name for o in src.objects if o.type=='EMPTY' and o.name.startswith('Anchor')]
for p in sorted((art/'Parts').glob('OBS*.blend')):
    with bpy.data.libraries.load(str(p),link=False) as (a,b):
        b.scenes=list(a.scenes)
    s=b.scenes[0]
    res['parts'][p.name]=inspect(s)
    print(p.name,len(s.objects),res['parts'][p.name]['triangles'])
res['triangle_sum']=sum(a['triangles'] for a in res['parts'].values())
print('REOPEN',res['assembly']['triangles'],res['triangle_sum'],len(res['assembly']['packed']),res['libraries'],res['missing_bones'],res['assembly']['invalid_mesh'],res['assembly']['nonlocal'])
(wk/'reopen.json').write_text(json.dumps(res,indent=2,ensure_ascii=False),encoding='utf-8')
