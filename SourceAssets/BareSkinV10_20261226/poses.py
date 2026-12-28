"""Read native, local data-model pose keys, never a compressed fallback pose."""
from pathlib import Path
import sys,json,struct
import unreal as u
R=Path(__file__).resolve().parent
W=R.parents[1]/'Work'/R.name
data=json.loads((W/'layout.json').read_text())
def mesh(stem):
    return u.load_asset(next(i['pk'] for i in data.values() if stem in i['pk']))
Q=u.GeometryScript_MeshQueries
def geo(m):
    dm,_=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(m,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    return dm
# Carry all original secondary UV channels along with the canonical skin on old-atlas replacements.
donor=geo(mesh('/BarePalmV7/M4/SK_M4_BareArmsV7'))
count=Q.get_num_uv_sets(donor)
_,ids,_=Q.get_all_triangle_indices(donor,False)
with (W/'channels.bin').open('wb') as f:
    for ti in range(len(u.GeometryScript_List.convert_triangle_list_to_array(ids))):
        row=[]
        for h in range(min(4,count)):
            a,b,c,ok=Q.get_triangle_u_vs(donor,h,ti)
            row.extend([a.x,a.y,b.x,b.y,c.x,c.y])
        row+=[0.]*(24-len(row))
        f.write(struct.pack('<24f',*row))
print('BARE10 aux',count,flush=True)
sources=[
 ('SK_M4_FoldingSights_HK416','M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_',['idle','aim_idle','inspect','reload','reload_empty']),
 ('SK_FrontierBow_Apex_Manny','FrontierBow_Apex_20261222/Animations/A_FrontierApex_',['Idle','Draw','Hold','Inspect','Release']),
 ('SK_FrontierBow_Apex_Manny','BowApexRetarget_20261223/Dark/A_DarkApex_',['Idle','Draw','Hold']),
 ('SK_FrontierBow_Apex_Manny','BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_',['Idle','Draw','Hold']),
 ('SK_M870_MW19_Manny','M870_MW19_20261222/Animations/A_M870_MW19_',['idle','inspect','aim_idle']),
 ('SK_Super90_MW19_Manny','Super90_MW22_20261222/Animations/A_Super90_MW22_',['idle','inspect','aim_idle']),
 ('SK_RuneSword_Arms','AzureRunesword20260913/A_RuneSword_',['Idle'])]
folder=W/'poses';folder.mkdir(exist_ok=True)
for stem,prefix,actions in sources:
    m=mesh(stem)
    _,bones=u.GeometryScript_BoneWeights.get_all_bones_info(geo(m))
    bones=sorted(bones,key=lambda b:b.index)
    names=[str(b.name) for b in bones]
    for action in actions:
        pk='/Game/Weapons/'+prefix+action
        if not u.EditorAssetLibrary.does_asset_exist(pk):continue
        seq=u.load_asset(pk)
        dmi=seq.get_editor_property('data_model_interface')
        fps=dmi.get_frame_rate()
        end=dmi.get_number_of_keys()-1
        frames={}
        count=31 if 'reload' in action or 'nspect' in action else 9
        for k in sorted(set(round(i*end/(count-1)) for i in range(count))):
            t=k*fps.denominator/fps.numerator
            transforms=u.AnimationLibrary.get_bone_poses_for_time(seq,names,t,False,m)
            comp=[];row={}
            for b,local in zip(bones,transforms):
                tr=local if b.parent_index<0 else local.multiply(comp[b.parent_index])
                comp.append(tr)
                p=tr.translation;q=tr.rotation
                row[str(b.name)]=[p.x,p.y,p.z,q.x,q.y,q.z,q.w]
            frames[k]=row
        (folder/(pk.split('/')[-1]+'.json')).write_text(json.dumps(dict(mesh=m.get_path_name().split('.')[0],pk=pk,frames=frames)))
        print('BARE10 clip',pk,len(frames),flush=True)
(W/'poses.done').write_text('complete')
