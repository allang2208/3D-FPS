"""Blender-only worker. Export from approved embedded authoring data, never from a reference FBX."""
import ast,os,sys,hashlib,json
from pathlib import Path
import bpy

SRC_ROOT=Path.cwd().resolve()
if SRC_ROOT.parent.name!='RoastMeat-01a2cd38' or Path(__file__).resolve().parent!=SRC_ROOT:
    raise RuntimeError('Use rebuild.py')
runtime=Path(bpy.app.binary_path).resolve().parent
reads=set()
def guard(name,args):
    if name in ('subprocess.Popen','socket.connect','os.system'):
        raise PermissionError(name)
    if name=='open' and not isinstance(args[0],int):
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(SRC_ROOT):
            reads.add(p.relative_to(SRC_ROOT).as_posix())
        elif not p.is_relative_to(runtime):raise PermissionError(str(p))
sys.addaudithook(guard)
recipe=SRC_ROOT/'author_wildlife_loot_models.py'
fn,=[f for f in ast.parse(recipe.read_text('utf8')).body if isinstance(f,ast.FunctionDef)and f.name=='export_lods']
exec(compile(ast.Module(body=[fn],type_ignores=[]),str(recipe),'exec'))
records={}
for p in sorted((SRC_ROOT/'Blends').glob('*.blend')):
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    if bpy.data.libraries:raise RuntimeError('Linked libraries')
    ob,=[o for o in bpy.context.scene.objects if o.type=='MESH'and not o.hide_render]
    # The author exports before rendering the icon. The saved .blend also
    # has the later lighting world, which otherwise changes FBX AmbientColor.
    bpy.context.scene.world=None
    images={}
    for slot in ob.material_slots:
        for n in slot.material.node_tree.nodes:
            if n.type!='TEX_IMAGE' or n.image is None:continue
            if not n.image.packed_file:raise RuntimeError(n.image.filepath)
            name=Path(n.image.filepath).name
            dest=SRC_ROOT/'Maps'/name
            if dest.parent.resolve()!=SRC_ROOT/'Maps':raise RuntimeError(name)
            raw=n.image.packed_file.data
            with dest.open('xb')as f:f.write(raw)
            images[name]=hashlib.sha256(raw).hexdigest()
            n.image.filepath=str(dest)
    records[p.stem]=dict(name=ob.name,slots=[s.name for s in ob.material_slots],images=images,
        vertices=len(ob.data.vertices),lods=export_lods(ob,p.stem))
with (SRC_ROOT/'generation.json').open('x',encoding='utf8')as stream:
    json.dump(dict(scene=records,pythonPaths=sorted(reads),engine=bpy.app.version_string),stream,indent=2)
