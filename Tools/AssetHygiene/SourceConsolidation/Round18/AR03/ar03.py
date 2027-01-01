"""M4A1 only. Inventory and staged rebuild. Never update production."""
from pathlib import Path as P
import json,os,sys,re,hashlib,shutil,subprocess
G=P(__file__).resolve().parents[5]
Q=G/'Work/RifleCloseout-20261231-2245/AR03'
D=G/'SourceAssets';T=G/'Tools';C=G/'Source/FPSGAME'; F=P('F:/FPSGAMEData');A=F/'ArtProduction';W=A/'SourceAssets/Weapons'; U=F/'Content';B=U/'Weapons'
MW='M4A1_MW19_20261217';EA='M4EnergyAccelerator_20261213';FR='M4FrostArcane_20261213';TS='M4TacticalSeat_20261219'; FIX='M4FamilyReloadAndTossFix_20261229'
M=W/MW/'R8'; H=W/FIX; J=D/'M4FoldingSights20260909'; E=A/EA/'Source'; L=B/'M4A1_MW19_R8'; V=T/'Weapons'
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def js(p):return json.loads(p.read_text('utf-8-sig'))
def out(n,data):(Q/n).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),'utf8')
def walk(d):
 if d.is_file():yield d;return
 for p in d.rglob('*'):
  if p.lstat().st_file_attributes&1024:raise RuntimeError(p)
  if p.is_file():yield p
def files(dirs):return {p for d in dirs for p in walk(d)}
def scope():
 roots=[A/FR,W/FR,W/EA,A/TS,A/MW,T/FR,T/EA,V/TS,M,J,D/'M4Replacement',D/'M4SuppressedAudio20260921',D/'M4Holographic20260909',D/'M4Muzzles20260910',T/'M4A1_MW19_Game_20261218',T/'M4A1_MW19_GMod_20261217']+[d for d in (A/EA).iterdir() if d.is_dir() and d.name!='Game_R6']
 base=files(roots)
 for d in roots:
  assert d.is_dir() and d.resolve()==d,d
 extras=files([L/'M4A1',L/'Audio',B/'M4/EnergyAccelerator_20261213',B/'M4/FrostArcane_20261213',B/'M4FoldingSights',B/'M4OriginalAudio20260913',B/'M4SuppressedAudio20260921',D/'BareSkinV10_20261226/Master/M4_BareArmsV10.blend',D/'M4M16ReloadGripFix20260925/M4Animations',W/'M4A1DrumAndBoltSlapFix_20261226',V/'M4A1DrumAndBoltSlapFix_20261226',V/FIX])
 for d,patterns in [(B/'M4HK416Replica',['SK_M4_FoldingSights_HK416.uasset','SK_M4_HK416_Skeleton.uasset']),(C/'Weapons',['M4*.h','M4*.cpp','LegendaryIronSightAssets.h','IntegratedMuzzleRules.h','TacticalDeviceComponent.cpp']),(D/'M4HK416Replica20260910',['*.blend','SK_M4_FoldingSights_HK416.fbx','*.json']),(D/'M4HK416AudioEmpty20260909',['M4_EmptyReload_BoltRelease.blend']),(H/'FinalSource/authored_126_npz',['M4*.npz','*.json']),(H/'FinalSource',['*.json','*.py']),(H/'Accepted_Final',['*.json']),(A/EA,['*.json']),(A/EA/'Game_R6',['*.json','*.log']),(T/'AssetPipeline',['*m4*folding*.py','*m4*hk416*.py']),(U/'ColdSteelData',['gunsmith.json','items.json']),(W/'LegendaryIronSightAudit_20261225',['*.json','**/*M4*.*'])]:
  extras.update(p for pat in patterns for p in d.glob(pat) if p.is_file())
 catalog=D/'ProductionMasters_20261228/Editions/M4Collection_20261229.json'
 info=js(catalog)['sources']['M4HK416Replica20260910/M4_HK416_Adapted_Editable.blend']
 extras.update([catalog,D/info['recipe'],*(D/i for i in info['dependencies']),D/'M4HK416Replica20260910/Reference/runtime_poses.json',D/'M4HK416Replica20260910/build_replica.py',D/'ProductionMasters_20261228/SourceRetirement13/M4.json',D/'M4QuickMeleeRefine20260919N/production.json',B/'DroppedMagazines_20261218/SM_DropMag_m4a1.uasset',W/'LegendaryIronSightAudit_20261225/Master/LegendaryIronSights_Master.blend'])
 extras.update((U/'ColdSteelData/Icons').glob('ue_m4a1*.*'))
 extras.update((B/'LegendaryIronSights_20261225/Meshes').glob('SM_M4*.uasset'))
 extras.update((D/'M4M16ReloadGripFix20260925').glob('*.py'))
 extras.update((D/'M4M16ReloadGripFix20260925').glob('*.json'))
 extras.update(p for s in js(Q/'Links/links.json').values() for f in s if f.startswith('F:') and (p:=P(f)).is_file())
 extras-=base
 assert all(p.is_file() and p.resolve()==p for p in extras),[str(p) for p in extras if not p.is_file() or p.resolve()!=p]
 candidate=files([E/'EnergyFinish_R3/Textures_4K',E/'EnergyFinish_R3/M4_Energy_Finish_R3.blend'])
 assert candidate<=base and all(p.stat().st_nlink==1 for p in candidate)
 assert all(not any('EnergyFinish_R3' in x for x in v) for k,v in js(Q/'Links/links.json').items() if '/EnergyFinish_R3/' not in k)
 assert all(a==b for a,b in js(Q/'energy.json').values())
 blocked=files([D/'M4GloveMotion_20261231',D/'M4QuickMeleeRefine20260919N',W/MW/'Game_R6',H,D/'M4M16ReloadGripFix20260925',D/'M4HK416Replica20260910'])
 print('roots',len(roots),'files',len(base|extras),'MiB',sum(p.stat().st_size for p in base|extras)/1048576)
 out('scope.json',dict(gun='M4A1',id='AR03',roots=sorted(roots),extras=sorted(extras),candidates=sorted(candidate),protected=sorted((base|extras|blocked)-candidate)))
def copy(p,d):
 d.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p,d)
 assert sha(p)==sha(d)
def blender(q,code,args=('--skip-bake',)):
 assert not re.search(r'[EFY]:[\\/]|D:/FPS3D/FPSGAME/(?!Work/)',code,re.I)
 f=q/'offline.py';f.write_text(code,'utf8')
 with (q/'build.log').open('w') as log:
  subprocess.run(['E:/Program Files/Blender Foundation/Blender 5.1/blender.exe','-b','--factory-startup','--disable-autoexec','-t','3','--python-exit-code','1','-P',str(f),'--',*args],cwd=q,stdout=log,stderr=subprocess.STDOUT,check=True,env={**os.environ,'TEMP':str(q),'TMP':str(q),'PYTHONDONTWRITEBYTECODE':'1'})
def frost():
 q=Q/'FrostMesh';q.mkdir()
 p=A/FR/'Contracts/m4_exact_contracts.json';copy(p,q/'Contracts'/p.name)
 code=(T/FR/'step1_author_m4_frost_blender.py').read_text('utf-8-sig').replace(str(A/FR),q.as_posix())
 blender(q,code.split('if SKIP_BAKE:')[0]+'FLIP = np.array'+code.split('FLIP = np.array')[1])
 out('frost.json',{p.name:[sha(p),sha(q/'Exports'/p.name)] for p in (A/FR/'Exports').glob('*.bin')})
def sight():
 q=Q/'Sight';q.mkdir()
 for p in [D/'M4Replacement/m4_source_imported.blend',D/'M4HK416AudioEmpty20260909/M4_EmptyReload_BoltRelease.blend',*J.glob('*components.json')]:copy(p,q/p.relative_to(D))
 blender(q,(T/'AssetPipeline/build_m4_folding_sights.py').read_text('utf-8-sig').split('# Actual-mesh')[0].replace(D.as_posix(),q.as_posix()))
 out('sight.json',dict(rebuilt=js(q/J.name/'folding-sights.json'),baseline=js(J/'folding-sights.json')))

def energy():
 q=Q/'Energy';q.mkdir()
 dst=q/EA/'Source/EnergyGame_R6';tmp=q/'tmp'
 tmp.mkdir();(dst/'Export').mkdir(parents=True)
 for p in [E/'EnergyFinish_R4/EA_R4_Construction.blend',E/'EnergyFinish_R5/M4_Energy_Finish_R5.blend',A/FR/'Contracts/m4_exact_contracts.json',*(E/'EnergyGame_R6/Textures').glob('*.png')]:
  copy(p,q/p.relative_to(A))
 for stage in ('geometry','layout','mikk','export'):
  d=q/stage;d.mkdir();p=V/TS/'EnergyGame_R6'/(stage+'.py')
  if stage=='layout':
   copy(p,d/p.name)
   with (d/'build.log').open('w') as log:subprocess.run([sys.executable,'-B','-X','utf8',str(d/p.name),str(dst),str(tmp)],cwd=d,env={**os.environ,'NUMBA_CACHE_DIR':str(tmp),'NUMBA_NUM_THREADS':'3','TEMP':str(tmp),'TMP':str(tmp)},stdout=log,stderr=subprocess.STDOUT,check=True)
  else:blender(d,p.read_text('utf-8-sig'),(str(dst),str(tmp)))
 out('energy.json',{p.name:[sha(p),sha(dst/'Export'/p.name)] for p in (E/'EnergyGame_R6/Export').glob('*')})

def factory():
 q=Q/'Factory';q.mkdir()
 d=D/'M4HK416Replica20260910'
 copy(d/'Reference/runtime_poses.json',q/'Reference/runtime_poses.json')
 code=(d/'build_replica.py').read_text('utf-8-sig').split('# First-person and side')[0].replace(D.as_posix(),(Q/'Sight').as_posix())
 code=code.replace("s=bpy.context.scene;r=", """for i in bpy.data.images:
 if i.source=='FILE' and not i.packed_file:
  print('UNPACKED',i.filepath)
  i.filepath='//no_external_images'
s=bpy.context.scene;r=""")
 blender(q,code)
 out('factory.json',dict(rebuilt=js(q/'build_report.json'),baseline=js(d/'build_report.json')))

def links():
 q=Q/'Links';q.mkdir()
 for p in E.rglob('*.blend'):copy(p,q/p.relative_to(A))
 blender(q,"""import bpy,json
from pathlib import Path
q=Path(__file__).parent
report={}
for p in sorted(q.rglob('*.blend')):
 bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
 report[p.relative_to(q).as_posix()]=[s for s in bpy.utils.blend_paths(absolute=False,packed=False) if s]
(q/'links.json').write_text(json.dumps(report,indent=2),'utf8')
""")

def evidence():
 prev=js(D/'ProductionMasters_20261228/SourceRetirement13/M4.json')
 r8={i['path']:sha(M/i['path'])==i['sha256'] if (M/i['path']).is_file() else None for i in js(M/'Files.json')['files']}
 reload={}
 for k,x in js(H/'Accepted_Final/accepted_manifest.json')['files'].items():
  if '/M4A1/' in k:
   f=x['label']+'.npz'
   reload[k]=dict(official=sha(U/k),accepted=x['sha256'],source=sha(H/'FinalSource/authored_126_npz'/f),previous=prev['sources']['Tracks/'+f]['hash'])
 model=next(i for i in js(U/'ColdSteelData/gunsmith.json')['weapons'] if i['id']=='ue_m4a1')
 scans={}
 for p in [C/n for n in ['FPSGAMECharacterInitialization.cpp','FPSGAMECharacterProfile.cpp','Characters/FPSPlayerBodyGunEffects.cpp','UI/ColdSteelPickupWeapon.cpp','UI/ColdSteelWeaponIcons.cpp','WorldGeneration/VillageTurretAudio.cpp','WorldGeneration/VillageTurretWeaponStats.cpp','Weapons/LongGunAudio.cpp','Weapons/M4FrostArcane.cpp','Weapons/M4FoldingSights.cpp','Weapons/WeaponMagazineDrop.cpp','Weapons/LegendaryIronSightAssets.h','Weapons/M4A1MW19Assets.h','Weapons/IntegratedMuzzleRules.h','Weapons/TacticalDeviceComponent.cpp']]:
  scans[str(p)]={n:x.strip() for n,x in enumerate(p.read_text('utf-8-sig').splitlines(),1) if re.search('ue_m4a1|M4Energy|M4Frost|M4A1MW19|M4FoldingSights|M4_FoldingSights|M4A1_MW19',x)}
 paths={}
 for p in [C/'Weapons'/n for n in ['M4EnergyAccelerator.h','M4FrostArcane.h','LegendaryIronSightAssets.h']]:
  for a in re.findall(r'/Game/(Weapons/[^".]+)\.',p.read_text('utf-8-sig')):
   if 'M4' in a:paths[a]=sha(U/(a+'.uasset')) if (U/(a+'.uasset')).is_file() else None
 s=js(Q/'scope.json')
 inv={str(p):sha(p) for p in files([L/'M4A1',L/'Audio',H/'FinalSource/authored_126_npz']) if p.suffix=='.uasset' or p.name.startswith('M4A1')}
 out('bindings.json',dict(r8=r8,reload=reload,gunsmith=model,code=scans,paths=paths,inventory=inv,candidates={f:sha(P(f)) for f in s['candidates']}))
 print('R8',len(r8),[k for k,v in r8.items() if not v][:12],'reload',len(reload),sum(x['official']==x['accepted'] and x['source']==x['previous'] for x in reload.values()),'packages',len(paths),[k for k,v in paths.items() if not v],'candidates',len(s['candidates']),sum(P(f).stat().st_size for f in s['candidates']))
 print('Gunsmith',str(model['options'])[:240])

def profiles():
 m=js(U/'ColdSteelData/modular_outfits.json');v=js(D/'BareSkinV10_20261226/source_index.json')['targets']
 data={}
 for name,d in {'default':m,**m['body_variants']}.items():
  obj=data[name]={'profiles':{},'items':{},'paths':{}}
  for k,t in d['profiles'].items():
   if not k.startswith('/Game/Weapons/M4') or 'SK_M4_' not in k:continue
   obj['profiles'][k]={a:t.get(a) for a in ['rig_profile','base','gloves','native_bare_arms','separate_gloves']}
   assert k.split('.')[0] in v and t['base'].split('.')[0] in v and t['rig_profile']=='M4'
  for k,t in d['items'].items():
   if t.get('slot')==3:obj['items'][k]={i:t.get(i,{}).get('M4') for i in ('rig_meshes','skin_meshes')}
  for t in [*obj['profiles'].values(),*obj['items'].values()]:
   for path in t.values():
    if isinstance(path,str) and path.startswith('/Game/'):obj['paths'][path]=sha(U/(path[6:].split('.')[0]+'.uasset'))
  assert len(obj['profiles'])==3
 out('profiles.json',data)
def repeat():
 global Q
 original=Q
 Q=Q/'Repeat'
 Q.mkdir()
 copy(original/'scope.json',Q/'scope.json')
 sight();factory();frost();energy();profiles()
if __name__=='__main__':
 actions={'scope':scope,'sight':sight,'factory':factory,'frost':frost,'energy':energy,'links':links,'profiles':profiles,'evidence':evidence,'repeat':repeat}
 for arg in sys.argv[1:]:actions[arg]()
