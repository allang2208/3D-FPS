"""Bind R4/R5 final steel maps with the approved geometry. Do not regenerate atlas UVs."""
import sys,bpy,json
from pathlib import Path
d=Path.cwd()
root=d/'SourceAssets/OneHandAxe20261101/BladeVariants20261102'
sys.path.insert(0,str(d/'SourceAssets/KukriComponentVariants20261026'))
from asset_tools import export
import runpy
profile=runpy.run_path(str(Path(__file__).with_name('shape_state.py')))['profile']
out={}
for label in ('SwiftCrescent','HeavyCleaver','FoldedArc'):
    r4=label=='SwiftCrescent'
    p=root/('CrescentReferenceR4_20261104'if r4 else 'ContinuousBladesR5_20261104')
    holder=p/'FactoryFinish20261104' if r4 else p/label
    model=(p if r4 else p/'Geometry')/(label+'_Editable.blend')
    entry=json.loads((p/(label+'.json')).read_bytes())
    bpy.ops.wm.open_mainfile(filepath=str(model),load_ui=False,use_scripts=False)
    if bpy.data.libraries:raise ValueError(model)
    obj=bpy.data.objects[entry['object']]
    parts=profile(obj.data)
    material=obj.data.materials[0]
    for role,path in entry['textures'].items():
        image=bpy.data.images.load(str(holder/'Textures'/Path(path).name),check_existing=False)
        image.colorspace_settings.name='sRGB' if role=='BaseColor'else'Non-Color'
        image.pack()
        node=next(n for n in material.node_tree.nodes if n.type=='TEX_IMAGE'and n.image and role in n.image.name)
        node.image=image
    material['material_source']='Original M_TacticalHatchet body and cutting edge PBR'
    obj['material_revision']='factory_finish_20261104'
    bpy.context.preferences.filepaths.save_version=0
    dest=d/'Products';dest.mkdir(exist_ok=True)
    scene=dest/(label+'_Editable.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(scene))
    export(obj,dest/Path(entry['fbx']).name)
    bpy.ops.wm.open_mainfile(filepath=str(scene),load_ui=False,use_scripts=False)
    if profile(bpy.data.objects[entry['object']].data)!=parts:raise ValueError(label)
    out[label]=parts
(d/'bound.json').write_text(json.dumps(out,indent=1))
