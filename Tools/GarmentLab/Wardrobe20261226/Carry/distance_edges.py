"""Freeze and clean UE-generated distance levels after actual reload. Originals remain immutable."""
from pathlib import Path
exec(compile(Path(__file__).with_name('make.py').read_text(encoding='utf-8-sig').split('def main():')[0],__file__,'exec'))
def fix():
    proof=read(art/'After/audit.json')
    if not (root/'first_inspection.json').is_file():save(root/'first_inspection.json',proof)
    replace=root/'replacements.json'
    changes=read(replace)if replace.is_file()else {}
    rows={r['id']:r for r in read(root/'jobs.json')}
    for label,issues in proof['errors']:
        if not label.startswith('Web_Portable_Jason_')or not all(err=='degenerate'and index>0 for index,err in issues):raise ValueError((label,issues))
        row=rows[label];ref=row['dest']
        if label in changes:
            if sha(disk(changes[label]['dest']))!=saved[changes[label]['dest']]['sha256']:raise ValueError('conflict')
            continue
        old=saved[ref]
        if old['sha256']!=sha(disk(ref)):raise RuntimeError(label)
        folder=bagdir+'/R1/Distance';name='SK_'+label+'_L'
        path=folder+'/'+name
        if disk(path).exists():raise RuntimeError('existing file '+path)
        obj=u.load_asset(ref)
        asset=A.duplicate_asset(name,folder,obj)
        n=u.GuardPoseLibrary.carry_skin(obj,asset,'')
        if n<1 or obj.skeleton!=asset.skeleton:raise RuntimeError((label,n))
        E.set_metadata_tag(asset,'CarryBatch',ver)
        E.set_metadata_tag(asset,'CarryOriginal',old['sha256'])
        if not E.save_loaded_asset(asset,False):raise ValueError(path)
        new=asset.get_path_name()
        saved[new]=dict(old,previous=ref,previous_sha=old['sha256'],sha256=sha(disk(new)),repaired=n)
        changes[label]=dict(dest=new)
        save(manifest,saved);save(replace,changes)
        u.log('CARRY_EDGE '+label+' '+str(n))
        gc.collect();u.GuardPoseLibrary.free_batch()
fix()
