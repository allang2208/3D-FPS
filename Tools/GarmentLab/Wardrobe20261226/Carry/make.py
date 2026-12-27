"""Rebuild only privately named assets. Keep input packages immutable."""
import os,sys,gc,traceback,struct
from pathlib import Path
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jobs import *
ver=os.environ['PG_REVIEW_PASS']
filt=os.environ.get('WARD_FILTER','all')
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(ac/'NativeHost').resolve():raise RuntimeError('Expected private host')
if ver in ['Before','After']:raise RuntimeError(ver)
root=ac/ver
manifest=root/'saved.json'
saved=read(manifest) if manifest.exists() else {}
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
def measure(obj):
    path=cache/'prop_probe.bin'
    if not u.GuardPoseLibrary.dump_wear(obj,str(path)):raise ValueError('static probe')
    with path.open('rb')as file:
        def take(fmt):return struct.unpack('<'+fmt,file.read(struct.calcsize('<'+fmt)))
        magic,bones,count=take('iii');assert bones==0 and count>0
        report=[]
        for i in range(count):
            size,nf,uv,nv,ni,ns=take('f5i')
            file.seek(ns*24,1)
            verts=list(struct.iter_unpack('<fff20x',file.read(nv*32)))
            bad=0
            for a,b,c in struct.iter_unpack('<iii',file.read(ni*4)):
                x,y,z=verts[a];du,v,w=verts[b];p,q,r=verts[c]
                du-=x;v-=y;w-=z;p-=x;q-=y;r-=z
                if (v*r-w*q)**2+(w*p-du*r)**2+(du*q-v*p)**2<1.0e-14:bad+=1
            file.seek(take('i')[0]*12,1)
            report.append([nf,bad])
    return report

def levels(obj,r):
    attempts=[]
    for co in [(1.,.326,.136,.051),(1.,.28,.091,.032),(1.,.232,.078,.026),(1.,.185,.062,.021),(1.,.371,.157,.071)]:
        opt=u.StaticMeshReductionOptions();opt.auto_compute_lod_screen_size=False
        opt.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=x,screen_size=y)for x,y in zip(co,(1.,.38,.16,.063))]
        if S.set_lods(obj,opt)!=len(co):raise ValueError(r['id'])
        trial=measure(obj);attempts.append([co,trial])
        u.log('CARRY_LOD '+r['id']+' '+str(trial))
        if trial[0][1]:break
        if not any(b for n,b in trial)and all(trial[i][0]>trial[i+1][0]for i in range(len(co)-1)):return attempts
    raise RuntimeError(('Static LOD',r['id'],attempts))
def check(row):
    source=row['source'];dest=row['dest']
    if row['source_key']!=key(source)or sha(disk(source))!=row['sha256']:raise ValueError('changed input '+source)
    if row['file']and sha(Path(row['file']))!=row['patch']:raise ValueError('delta '+source)
    if row.get('split')and sha(Path(row['file']+'.split'))!=row['split']:raise ValueError('span topology '+source)
    if dest in saved:
        old=saved[dest]
        if old['source']!=source or old['patch']!=row['patch'] or sha(disk(dest))!=old['sha256']:raise ValueError('stale output '+dest)
        return
    if disk(dest).exists() or E.does_asset_exist(dest):raise RuntimeError('existing package '+dest)
    folder,name=dest.split('.')[0].rsplit('/',1)
    assert folder.startswith((beltdir+'/'+ver+'/',bagdir+'/'+ver+'/'))
    obj=u.load_asset(source)
    if not obj:raise RuntimeError(source)
    new=A.duplicate_asset(name,folder,obj)
    if not new:raise RuntimeError(dest)
    if row['skin']:
        n=u.GuardPoseLibrary.carry_skin(obj,new,row['file'])
        if new.skeleton!=obj.skeleton:raise RuntimeError('Skeleton')
    else:n=u.GuardPoseLibrary.carry_static(new,row['file'])
    if n<0:raise RuntimeError(('repair',source,n))
    if not row['skin']and row['file']and hasattr(u.GuardPoseLibrary,'bake_cargo'):
        u.GuardPoseLibrary.bake_cargo([new])
    if row['skin']:trials=[]
    elif 'AliceBackpack' in row['id']:
        # Legacy Nanite meshes have just the high res source and a single fallback. Preserve both.
        measured=measure(new)
        if any(n<1 or bad for n,bad in measured):raise ValueError(measured)
        trials=[('original',measured)]
    else:trials=levels(new,row)
    if row['kind'].endswith('Harness'):
        surfaces=read(root/'surfaces.json')
        material=list(new.materials)
        entry=surfaces[material[2].material_interface.get_path_name()]
        if sha(disk(entry['ref']))!=entry['sha256']:raise ValueError(entry['ref'])
        material[2].material_interface=u.load_asset(entry['ref'])
        new.set_editor_property('materials',material)
        # The large one-LOD integrated carriers benefit from actual mid and distance models.
        sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
        if row['item']in [bags[1],bags[2]] and sub.get_lod_count(new)==1:
            kind='dense' if row['item']==bags[2]else 'general'
            policy=u.load_asset('/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Policies/DA_Wear_World_'+kind)
            if not policy:raise RuntimeError('Missing clothing distance policy')
            new.set_editor_property('lod_settings',policy)
            if not sub.regenerate_lod(new,3,False,False)or sub.get_lod_count(new)!=3:raise RuntimeError('missing mid or far mesh')
            trials=[('generated',kind)]
    E.set_metadata_tag(new,'CarryBatch',ver)
    E.set_metadata_tag(new,'CarryInput',row['sha256'])
    if not E.save_loaded_asset(new,False):raise RuntimeError('package '+dest)
    saved[dest]=dict(source=source,patch=row['patch'],input_sha256=row['sha256'],id=row['id'],sha256=sha(disk(dest)),count=n,trials=trials)
    save(manifest,saved)
    u.log('CARRY_SAVE '+str(len(saved))+' '+name+' '+str(n))
def main():
    err={}
    for i,r in enumerate(read(root/'jobs.json')):
        if filt!='all'and not any(f in r['id'] or f==r['kind'] for f in filt.split(',')):continue
        if r['dest'] in saved and saved[r['dest']]['patch']==r['patch'] and sha(disk(r['dest']))==saved[r['dest']]['sha256']:continue
        try:check(r)
        except Exception:
            err[r['id']]=traceback.format_exc()
            u.log_warning('CARRY_FAIL '+err[r['id']])
            save(root/'failed.json',err)
            if len(err)>3:break
        if i%3==0:gc.collect();u.GuardPoseLibrary.free_batch()
    save(root/'inventory.json',dict(assets={key(ref):dict(ref=ref,sha256=row['sha256'])for ref,row in saved.items()}))
    save(root/'failed.json',err)
    if err:raise RuntimeError(list(err))
main()
