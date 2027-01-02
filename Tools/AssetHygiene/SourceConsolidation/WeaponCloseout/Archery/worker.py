"""Private input-only environment for bow geometry or staff motion."""
import json,os,sys,hashlib,encodings.utf_8_sig,math
from pathlib import Path
import numpy as np
root=Path.cwd().resolve();finish=sys.argv[-1]=='finish';manifest=json.loads((root/('finish.json' if finish else 'allowed.json')).read_bytes())
sys.dont_write_bytecode=True
if manifest['job']=='ST01':
    import scipy.interpolate,scipy.spatial.transform
else:
    import bpy
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
    bpy.context.preferences.filepaths.file_preview_type='NONE'
allowed=[Path(sys.base_prefix).resolve(),Path(sys.executable).resolve().parent]
if manifest['job']!='ST01':allowed.append(Path(bpy.app.binary_path).resolve().parent)
seen=set();denied=[]
def guard(event,args):
    if event in ('os.system','socket.connect','subprocess.Popen'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
    elif not any(p.is_relative_to(a)for a in allowed):
        denied.append(str(p));raise PermissionError(str(p))
def retarget_images():
    if bpy.data.libraries:raise ValueError('unexpected linked scene')
    for im in bpy.data.images:
        if im.packed_file or not im.filepath or im.source!='FILE':continue
        matches=[root/n for n in manifest['files']if Path(n).name.lower()==Path(im.filepath.removeprefix('//')).name.lower()]
        if len(matches)!=1:raise ValueError(('unregistered image',im.name,im.filepath))
        im.filepath=bpy.path.relpath(str(matches[0]));im.reload()
        if im.size[0]<1:raise ValueError(im.name)
sys.addaudithook(guard)
script=root/manifest['script']
if hashlib.sha256(script.read_bytes()).hexdigest()!=manifest['staged']:raise RuntimeError('source changed')
ctx={'__name__':'__main__','__file__':str(script),'retarget_images':retarget_images}
if finish:ctx['manifest']=manifest
exec(compile(script.read_bytes(),str(script),'exec'),ctx)
if denied:raise RuntimeError(denied)
(root/('finish-reads.json' if finish else 'reads.json')).write_text(json.dumps(dict(reads=sorted(seen),denied=denied),indent=1))
