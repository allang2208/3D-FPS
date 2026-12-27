"""Read-only private UE commandlet. Resume by source and package digest, not by name alone."""
import unreal as u
from pathlib import Path
import os,sys,gc,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from carry import *
ver=os.environ['PG_REVIEW_PASS']
record=read(ac/ver/'inventory.json')['assets']
dest=work/'Mesh'
dest.mkdir(parents=True,exist_ok=True)
def one(k,a):
    ref=a['ref']
    sub=dest/k
    meta=sub.with_suffix('.json')
    raw=sub.with_suffix('.bin')
    mask=cache/'Masks'/(k+'.rgba')
    mask.parent.mkdir(exist_ok=True,parents=True)
    warm=meta.exists() and raw.exists() and read(meta)['sha256']==a['sha256']
    if warm and (mask.exists() or read(meta)['type']=='StaticMesh'):return 'reused'
    if meta.exists() and not warm:raise RuntimeError('preserve changed input '+ref)
    if not a['sha256'] or sha(disk(ref))!=a['sha256']:raise ValueError('source changed '+ref)
    obj=u.load_asset(ref)
    if not obj:raise ValueError('missing mesh '+ref)
    skin=isinstance(obj,u.SkeletalMesh)
    if skin:
        if not u.GuardPoseLibrary.mask(obj,str(mask)):raise ValueError('mask '+ref)
        if warm:return 'mask'
    m=obj.materials if skin else obj.static_materials
    row=dict(ref=ref,sha256=a['sha256'],type=obj.get_class().get_name(),skeleton=obj.skeleton.get_path_name() if skin and obj.skeleton else None,materials=[])
    if skin and hasattr(u.GuardPoseLibrary,'cloth_sections'):
        row.update(cloth_sections=u.GuardPoseLibrary.cloth_sections(obj),cloth_assets=len(obj.get_editor_property('mesh_clothing_assets')))
    for mat in m:
        item=mat.material_interface
        base=item.get_base_material() if item else None
        row['materials'].append(dict(slot=str(mat.material_slot_name),asset=item.get_path_name() if item else '',parent=base.get_path_name() if base else ''))
    tmp=sub.with_suffix('.part')
    if not u.GuardPoseLibrary.dump_wear(obj,str(tmp)):raise ValueError('unsupported data '+ref)
    tmp.replace(raw)
    save(meta,row)
    return 'loaded'
def run():
    failed={}
    for i,(k,a) in enumerate(record.items()):
        try:state=one(k,a)
        except Exception:
            state='failure'
            failed[k]=traceback.format_exc()
            u.log_warning('CARRY_FAIL '+a['ref']+' '+failed[k])
            if len(failed)>=12:break
        if i%9==0:
            u.log(f'CARRY_READ {i+1}/{len(record)} {state} '+a['ref'])
            gc.collect()
            (u.GuardPoseLibrary.free_batch() if hasattr(u.GuardPoseLibrary,'free_batch') else u.SystemLibrary.collect_garbage())
    save(art/ver/'capture.json',dict(count=i+1,total=len(record),failed=failed))
    u.log(f'CARRY_CAPTURE {i+1} failures={len(failed)}')
    if failed:raise RuntimeError('see capture.json')
run()
