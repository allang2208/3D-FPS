"""Invoke the two acquired solver modules offline in one newly created working root."""
import bpy,sys,os,hashlib,json,runpy
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.dont_write_bytecode=True
required=json.loads((ROOT/'sources.json').read_bytes())
allow=Path(bpy.app.binary_path).resolve().parent
seen=set()
attempts=[]
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):
        raise RuntimeError(event)
    if event!='open' or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(ROOT):
        seen.add(p.relative_to(ROOT).as_posix())
    elif not p.is_relative_to(allow):
        attempts.append(str(p))
        raise RuntimeError('Forbidden dependency '+str(p))
def keep_scene(path):
    if bpy.data.libraries or bpy.data.movieclips or bpy.data.sounds or bpy.data.cache_files or bpy.data.volumes:
        raise ValueError(('linked data',path,list(bpy.data.libraries)))
    external=[]
    for x in bpy.data.images:
        if x.source in ('GENERATED','VIEWER') or x.packed_file:continue
        filename=Path(x.filepath).name
        aligned=[n for n in required if Path(n).name.lower()==filename.lower()]
        if len(aligned)!=1:raise ValueError(('unknown external',x.name,x.filepath))
        n=aligned[0]
        original=x.filepath
        x.filepath=bpy.path.relpath(str(ROOT/n))
        x.reload()
        if not x.has_data and x.size[0]<1:raise ValueError(('unreadable',n))
        external.append((x.name,original,n,required[n],list(x.size)))
    if any(x.is_missing for x in bpy.data.objects):raise ValueError(('missing object',path))
    loaded.append(dict(path=path,images=len(bpy.data.images),packed=sum(1 for x in bpy.data.images if x.packed_file),objects=len(bpy.data.objects),external=external))
def open_source(path):
    p=Path(path).resolve(strict=True)
    if not p.is_relative_to(ROOT):raise ValueError(p)
    n=p.relative_to(ROOT).as_posix()
    if n not in required and not n.startswith('SourceAssets/SVDReloadArmPlane20260930/Blends/'):raise ValueError(n)
    if 'FINISHED' not in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False):raise ValueError(n)
    keep_scene(n)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
    previews=bpy.context.preferences.filepaths.bl_rna.properties['file_preview_type'].enum_items.keys()
    if 'NONE' in previews:bpy.context.preferences.filepaths.file_preview_type='NONE'
loaded=[]
modules=['SourceAssets/SVDReloadArmPlane20260930/author_arm.py','SourceAssets/SVDReloadReturn20261001/author_return.py']
sys.addaudithook(guard)
try:
    for f in required:
        if hashlib.sha256((ROOT/f).read_bytes()).hexdigest()!=required[f]:raise ValueError(f)
    for n in modules:
        src=ROOT/n
        namespace={'__name__':'__main__','__file__':str(src),'open_source':open_source}
        exec(compile(src.read_bytes(),str(src),'exec'),namespace)
    if len(loaded)!=20 or attempts:raise ValueError((loaded,attempts))
finally:
    (ROOT/'reads.json').write_text(json.dumps(dict(reads=sorted(seen),loads=loaded,denied=attempts),indent=1))
