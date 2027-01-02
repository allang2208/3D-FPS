"""Local build driver, copied into an empty private root by rebuild.py."""
import sys,os,json,hashlib,runpy
from pathlib import Path
root=Path.cwd().resolve()
if root.name!='private' or root.parents[2].name!='BookFolio-01a2cd38':
    raise RuntimeError(root)
tag,mode=sys.argv[-2:]
tools=root/'Tools/Items/EquipmentBlueprint'
folio=root/'SourceAssets/Items/EquipmentBlueprint'
closed=folio/'20261212-V1'
opened=folio/'20261212-OpenCase'
table=folio/'20261215-Snipers'
observed=set()
rejected=[]
info=dict(stage=mode,operation=tag)
libraries=[Path(sys.base_prefix).resolve(),Path(sys.executable).resolve().parent]
if tag!='stocks':
    import bpy,bmesh
    libraries.append(Path(bpy.app.binary_path).resolve().parent)
    info['blender']=bpy.app.version_string
    bpy.context.preferences.filepaths.save_version=0
else:
    import cv2,numpy,PIL
    info.update(opencv=cv2.__version__,numpy=numpy.__version__,pillow=PIL.__version__)

def watch(event,args):
    if event in ('subprocess.Popen','socket.connect','os.system'):
        rejected.append(event);raise PermissionError(event)
    if event!='open' or not args or isinstance(args[0],int):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(root):
        observed.add(p.relative_to(root).as_posix())
    elif not any(p.is_relative_to(q) for q in libraries):
        rejected.append(str(p));raise PermissionError(p)

sys.addaudithook(watch)
def script(file,src):
    sys.argv=[str(file),'--',str(src)]
    runpy.run_path(str(file),run_name='__main__')
def load(path):
    if not path.resolve().is_relative_to(root):raise RuntimeError(path)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    if bpy.data.libraries:raise RuntimeError('external library')
    info['master']=path.relative_to(root).as_posix()

def scene():
    # Appended IDs are local. Some Blender versions keep a zero-user
    # library placeholder until the next reload.
    info['appendSources']=[]
    for lib in bpy.data.libraries:
        origin=Path(bpy.path.abspath(lib.filepath)).resolve()
        if not origin.is_relative_to(root) or list(lib.users_id):raise RuntimeError((origin,lib.users_id))
        info['appendSources'].append(origin.relative_to(root).as_posix())
    result={}
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH':continue
        m=ob.data
        result[ob.name]=dict(vertices=len(m.vertices),faces=len(m.polygons),triangles=sum(len(p.vertices)-2 for p in m.polygons),
                uv=[u.name for u in m.uv_layers],materials=[mat.name for mat in m.materials],position=list(ob.location))
    info['objects']=result
    info['images']={im.name:dict(packed=bool(im.packed_file),digest=hashlib.sha256(im.packed_file.data).hexdigest() if im.packed_file else None)
                    for im in bpy.data.images if im.source=='FILE'}
if tag=='stocks':
    sys.argv=['stocks.py',str(closed)]
    runpy.run_path(str(tools/'stocks.py'),run_name='__main__')
elif tag=='closed':
    if mode=='trial':
        script(tools/'folio.py',closed)
    else:
        load(closed/'EquipmentBlueprint.blend')
        raw=(tools/'folio.py').read_text(encoding='utf8')
        from math import pi
        from mathutils import Matrix
        rootpath=closed
        env=dict(bpy=bpy,pi=pi,Matrix=Matrix,book='EquipmentBlueprint',fbx=closed/'FBX',
                 scene=bpy.context.scene,picture=bpy.data.materials['M_EquipmentDraft_Plate'],
                 slots=[bpy.data.materials.new(n) for n in ('Binding','Plate')])
        env['fbx'].mkdir()
        exec(raw[raw.index('def activate('):raw.index('def combine(')]+raw[raw.index('def export('):raw.index('groups=[]')],env)
        for lod in range(3):
            group=bpy.data.collections[f'LOD{lod}']
            env['group']=group
            group.hide_viewport=group.hide_render=False
            bpy.context.view_layer.update()
            env['export'](group.objects[0],lod)
            group.hide_viewport=group.hide_render=True
    scene()
elif tag=='portable':
    load(closed/'EquipmentBlueprint.blend')
    raw=(tools/'portable.py').read_text(encoding='utf8')
    exec(raw[raw.index('for c in bpy.context.scene'):],dict(bpy=bpy,root=closed))
    scene()
elif tag=='open':
    if mode=='trial':
        script(tools/'Reader/case.py',root)
    else:
        load(opened/'OpenCase.blend')
        raw=(tools/'Reader/case.py').read_text(encoding='utf8')
        exec(raw[raw.index('bpy.ops.object.join()'):raw.index('recipe = dict')],dict(bpy=bpy,bmesh=bmesh,name='SM_EquipmentDraft_Open',dest=opened))
    scene()
elif tag=='puzzle':
    if mode=='trial':
        script(tools/'Pages/Snipers/pieces.py',table)
    else:
        load(table/'FolioPuzzle.blend')
        directory=table/'Mesh'
        directory.mkdir()
        raw=(tools/'Pages/Snipers/pieces.py').read_text(encoding='utf8')
        command=raw[raw.index('bpy.ops.export_scene.fbx('):raw.index('    ob.location=')]
        for ob in bpy.context.scene.objects:
            if ob.type!='MESH':continue
            bpy.ops.object.select_all(action='DESELECT')
            ob.select_set(True)
            bpy.context.view_layer.objects.active=ob
            position=ob.location.copy()
            ob.location=(0,0,0)
            bpy.context.view_layer.update()
            exec(command,dict(bpy=bpy,directory=directory,name=ob.name))
            ob.location=position
    scene()
else:raise RuntimeError(tag)
info.update(files=sorted(observed),rejected=rejected)
if rejected:raise PermissionError(rejected)
with (root/(tag+'.json')).open('x',encoding='utf8')as f:json.dump(info,f,ensure_ascii=False,indent=2)
