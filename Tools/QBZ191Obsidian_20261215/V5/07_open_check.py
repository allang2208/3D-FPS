import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name/'V5'
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V5'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V5'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

import hashlib
from collections import Counter
bpy.ops.wm.open_mainfile(filepath=str(art/'Blend/QBZ191_Obsidian_V5.blend'))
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
    result['surface_bindings']={}
    for m in mats:
        g=m.node_tree.nodes.get("Principled BSDF")
        nodes=[k for k in m.node_tree.nodes if k.type=='TEX_IMAGE']
        f=[k for k in nodes if '_Finish.png' in k.image.name]
        result['surface_bindings'][m.name]=dict(
          maps=len(nodes), finish_non_color=(len(f)==1 and f[0].image.colorspace_settings.name=='Non-Color'),
          connected=[key for key in ['Base Color','Normal','Roughness','Metallic','Coat Weight','Coat Roughness','Coat Normal','Anisotropic','Tangent'] if g.inputs[key].is_linked],
          resolution=sorted({tuple(k.image.size) for k in nodes}))
    return result
res={'assembly':inspect(src),'libraries':[str(lib.filepath) for lib in bpy.data.libraries],'parts':{},'game_mounts':[]}
rig=bpy.data.objects.get('QBZ191_GameRest')
res['default_camera']=src.camera.name
res['studio_visible']=not next(c for c in bpy.data.collections if c.name.startswith('STUDIO')).hide_viewport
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
