"""Export the four approved editable harvest masters to a new offline folder."""
import bpy,sys,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=HERE.parents[1]
if '--' not in sys.argv or len(sys.argv)!=sys.argv.index('--')+2:
    raise RuntimeError('Use FieldWorks/FW-PLOTS-R01/rebuild.py for isolated generation')
ROOT=Path(sys.argv[-1]).absolute()
if ROOT.resolve()!=ROOT or ROOT.exists() or ROOT.name!='Harvest' or ROOT.parent!=Path.cwd():
    raise RuntimeError('Expected a new independent working directory')
if (P/'FPSGAME.uproject').is_file() and (not ROOT.parent.is_relative_to(P/'Work') or ROOT.parent==P/'Work'):
    raise RuntimeError('Use a new child directory under Work')
ROOT.mkdir()
for d in ('Models','Blends'):(ROOT/d).mkdir()
meta=json.loads((P/'SourceAssets/ProductionMasters_20261228/FieldWorks/FW-PLOTS-R01/index.json').read_bytes())
SRC=HERE.parent/'CropsV3_20261022/Source/Textures'
manifest=dict(asset_root='/Game/Items/CropHarvest20261111',units='centimeters',assets=[],runtime_tested=False,source=meta['source'],license_reference=meta['license_reference'])
for kind in ['Carrot','Tomato','Potato','Wheat']:
    filename='Harvest_'+kind+'.blend'
    bpy.ops.wm.open_mainfile(filepath=str(HERE/'Blends'/filename),load_ui=False)
    if bpy.data.libraries:raise ValueError('External library in master')
    for img in bpy.data.images:
        if img.source!='FILE' or not img.filepath or img.packed_file:continue
        in_file=SRC/Path(bpy.path.abspath(img.filepath)).name
        if not in_file.is_file():raise FileNotFoundError(in_file)
        img.filepath=str(in_file)
        img.pack()
    o=bpy.data.objects['SM_Harvest_'+kind]
    slots=[m.name for m in o.data.materials]
    dims=[v*100 for v in o.dimensions]
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Blends'/filename))
    tris=[];files=[]
    for lod,ratio in [(0,1),(1,.5),(2,.22)]:
        dup=o.copy();dup.data=o.data.copy();bpy.context.collection.objects.link(dup)
        bpy.ops.object.select_all(action='DESELECT');dup.select_set(True);bpy.context.view_layer.objects.active=dup
        if lod:
            m=dup.modifiers.new('AuthoredLOD','DECIMATE');m.ratio=ratio;bpy.ops.object.modifier_apply(modifier=m.name)
        m=dup.modifiers.new('ExportTriangles','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=m.name)
        dup.data.calc_loop_triangles()
        tris.append(len(dup.data.loop_triangles))
        out=ROOT/'Models'/f'Harvest_{kind}_LOD{lod}.fbx'
        bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',
                                 global_scale=1,apply_unit_scale=True,bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',use_tspace=True)
        files.append(out.relative_to(ROOT).as_posix())
        bpy.data.objects.remove(dup,do_unlink=True)
    manifest['assets'].append(dict(id=kind.lower(),name=o.name,files=files,triangles=tris,dimensions_cm=dims,material_slots=slots,
                                   description=meta['descriptions'][kind.lower()],sha256=hashlib.sha256((ROOT/files[0]).read_bytes()).hexdigest()))
(ROOT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
