"""Extract all sparse grip layers including dynamically selected family variants."""
from pathlib import Path
import unreal as u,json,struct
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
D=P/'Work/BareSkinV10_20261226/ActionAudit'
reg=u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
paths=set((D/'profiles.txt').read_text().splitlines())
for data in reg.get_assets_by_class(u.TopLevelAssetPath('/Script/FPSGAME','WeaponGripProfile'),True):
    if str(data.package_name).startswith('/Game/'):paths.add(str(data.package_name))
root=D/'grips';root.mkdir(exist_ok=True)
rows=[]
for i,path in enumerate(sorted(paths)):
    profile=u.load_asset(path)
    if not profile or profile.get_class().get_name()!='WeaponGripProfile':continue
    fam=str(profile.get_editor_property('family'))
    for ci,c in enumerate(profile.get_editor_property('clips')):
        a=c.get_editor_property('base')
        retained=c.get_editor_property('retained')
        seq=retained or a
        p=seq.get_path_name().split('.')[0] if seq else ''
        base=a.get_path_name().split('.')[0] if a else ''
        pk='P%04d_%04d'%(i,ci)
        row=dict(id=pk,profile=path,family=fam,base=base,playback=p,retained=bool(retained),duration=c.get_editor_property('duration'),bones=[])
        with (root/(pk+'.bin')).open('wb') as f:
            for t in c.get_editor_property('tracks'):
                n=str(t.get_editor_property('bone')).lower()
                times=list(t.get_editor_property('times'));values=list(t.get_editor_property('values'))
                if len(times)==0 or len(values)!=10*len(times):raise ValueError((path,ci,n))
                row['bones'].append([n,len(times)])
                f.write(struct.pack('<%df'%len(times),*times));f.write(struct.pack('<%df'%len(values),*values))
        rows.append(row)
    if i%10==0:print('V10 profiles',i,len(rows),flush=True);u.SystemLibrary.collect_garbage()
(D/'grips.json').write_text(json.dumps(rows))
print('V10 profiles done',len(paths),len(rows),flush=True)
