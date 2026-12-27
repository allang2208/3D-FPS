"""Create corrected world, owner, shoe-fit and robe-inner variants. Input references stay in place."""
from pathlib import Path
import sys,os,gc,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
jobs=read(root/'jobs.json')
collar_fits=read(source/'WorldR1/Collars/fits.json')
logfile=root/'outcomes.json'
outcomes=read(logfile)if logfile.exists() else {}
static=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
choices={'boots':((1.,.49,.345),(1.,.3,.11)),'general':((1.,.47,.215),(1.,.36,.14)),'dense':((1.,.31,.13),(1.,.41,.16)),'leather':((1.,.21,.075),(1.,.51,.19))}
def label(t):return t['ref'].split('.')[-1]
def one(k,t):
    src=t['ref']
    file=disk(src)
    if sha(file)!=t['sha']:raise RuntimeError('donor changed '+src)
    d=load(src)
    sk=isinstance(d,u.SkeletalMesh)
    folder=dest+('/Fitted' if sk else '/Headwear')
    name=('SK_' if sk else 'SM_')+'WL_'+label(t)[3:36]+'_'+k[:10]
    previous=completed(folder+'/'+name,t['sha'])
    if previous:return dict(state='saved',asset=previous.get_path_name())
    if sk and t['policy']!='sleeve' and d.get_editor_property('mesh_clothing_assets'):
        return dict(state='simulation',note='Keep authored Chaos binding and its topology')
    if sk and d.get_editor_property('morph_targets'):
        return dict(state='morph',note='Keep authored morph deltas')
    obj=A.duplicate_asset(name,folder,d)
    if not obj:raise RuntimeError('duplicate '+src)
    notes=[]
    patch=''
    extra=source/'WorldR1/Collars/secondary.json'
    if extra.exists() and k in read(extra):
        collar_fits[k]=read(extra)[k]
        if 'collar' not in t['why']:t['why'].append('collar')
    if 'collar' in t['why']:
        armature=collar_fits[k]
        f=source/'WorldR1/Collars'/(k+'.fit')
        if armature['donor']!=t['sha'] or sha(f)!=armature['patch']:raise RuntimeError('Changed collar source')
        patch=str(f)
        notes.append(dict(collar=armature))
    mode=t['policy']
    original=[v.material_interface.get_path_name()if v.material_interface else None for v in (d.materials if sk else d.static_materials)]
    if mode in choices:ratios,screens=choices[mode]
    pol=policy('World_'+mode,ratios,screens) if sk and mode in choices else None
    if mode in ('guard','glove'):
        female=t['role'].startswith('Kaitlin/')
        amount=u.GuardPoseLibrary.tailor_distance(obj,mode=='glove',1.77 if female else 2.19,100.98 if female else 100.45)
        if amount<=0:raise RuntimeError(('distance edit',src,amount))
        notes.append(dict(distance=mode,affected=amount))
    elif mode=='sleeve':
        # Previously authored levels do not inherit a new LOD0 section. Keep this duplicate exclusive to view arms.
        obj.set_editor_property('lod_settings',None)
        if not S.remove_lods(obj,[2,1]):raise RuntimeError('Retained imported levels '+src)
        pol=policy('ViewLiner',(1.,.55,.30))
        obj.set_editor_property('lod_settings',pol)
        if not S.regenerate_lod(obj,3,True,False) or S.get_lod_count(obj)!=3:raise RuntimeError('Liner LOD '+src)
        notes.append(dict(rebuilt_liner_levels=[1,2]))
    elif sk or 'surface' in t['why']:
        status=u.GuardPoseLibrary.clean_surface(obj,0,patch,pol)
        if status<0:raise RuntimeError(('mesh description unavailable',src,status))
        notes.append(dict(repairs=status))
    if mode in choices:
        if sk:
            if S.get_lod_count(obj)!=3:raise RuntimeError('LOD '+src)
        else:
            if mode=='dense':ratios=(1.,.27,.095)
            red=u.StaticMeshReductionOptions()
            red.auto_compute_lod_screen_size=False
            red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=v)for f,v in zip(ratios,screens)]
            if static.set_lods(obj,red)!=3:raise RuntimeError('Static LOD '+src)
        notes.append(dict(target=ratios,screens=screens))
    if sk and obj.skeleton!=d.skeleton:raise RuntimeError('skeleton swap '+src)
    updated=[v.material_interface.get_path_name()if v.material_interface else None for v in (obj.materials if sk else obj.static_materials)]
    if original!=updated:raise RuntimeError('slot order changed '+src)
    persist(obj,t['sha'],change='world',source=src,stages=notes,reason=t['why'])
    return dict(state='saved',asset=obj.get_path_name(),stages=notes)
def main():
    failures=[]
    for k,q in sorted(jobs.items(),key=lambda row:(not ('collar' in row[1]['why'] and '/ue_' not in row[1]['role']),row[1]['policy'] not in ('guard','boots'),'/ue_' in row[1]['role'] and not (row[1]['policy']=='glove' and row[1]['role'].endswith(('Jason','Kaitlin','M4'))),row[1]['triangles'][0])):
        only=os.environ.get('WARD_FILTER','all').split(',')
        if 'all' not in only and k not in only and q['role'].split('/')[1] not in only:continue
        if outcomes.get(k,{}).get('state') in ['saved','simulation','morph']:continue
        if sum(1 for f in failures if jobs[f]['policy']==q['policy'])>=2:continue
        try:outcomes[k]=one(k,q)
        except Exception:
            err=traceback.format_exc()
            failures.append(k);outcomes[k]=dict(state='issue',error=err)
            u.log_warning('WARD_WORLD '+err)
        save(logfile,outcomes)
        if len(failures)>=2 and outcomes[k].get('state')=='issue':
            cause=outcomes[k]['error'].splitlines()[-1]
            if 'distance edit' in cause:
                for other,entry in jobs.items():
                    if entry['policy']==q['policy'] and other not in outcomes:outcomes[other]=dict(state='pending')
            elif len(failures)>=4:break
        if len(outcomes)%4==0:gc.collect();(u.GuardPoseLibrary.free_batch() if hasattr(u.GuardPoseLibrary,'free_batch') else u.SystemLibrary.collect_garbage())
    if failures:raise RuntimeError(str(failures))
main()
