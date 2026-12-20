"""Apply only the ASH-12 report routes, with a per-file patch for restoring the prior bank."""
from pathlib import Path
import sys, subprocess, difflib, json
here=Path(__file__).resolve().parent
root=here.parents[2]
w=root/'Work/ASH12_Oden_Game_20261218/ShotAudio'
saved=json.loads((w/'saved.json').read_text('utf8'))
if len(saved)!=20:raise RuntimeError('Complete the twenty SoundWave imports first')
src=Path('Source/FPSGAME')
gun=src/'Weapons'
old='/Game/Weapons/ASH12/Audio20260919/S_ASH12_Fire'
new='/Game/Weapons/ASH12/Oden_R1/Shots/S_Oden_Fire_01'
def obj(p):return p+'.'+p.split('/')[-1]
changes={}
def modify(rel,edits):
    raw=(root/rel).read_bytes()
    nl=b'\r\n' if b'\r\n' in raw else b'\n'
    result=raw
    for before,after in edits:
        key=before.encode().replace(b'\n',nl)
        replacement=after.encode().replace(b'\n',nl)
        if replacement in result:continue
        if result.count(key)!=1:raise RuntimeError('Resolve concurrent edit in '+str(rel)+' near '+before[:64])
        result=result.replace(key,replacement,1)
    if raw!=result:changes[rel]=(raw,result)
header=gun/'ASH12ShotAudio.h'
content=(here/'ASH12ShotAudio.h.in').read_bytes()
if not (root/header).exists():changes[header]=(None,content)
elif (root/header).read_bytes()!=content: raise RuntimeError('Unexpected header')
modify(gun/'ASH12WeaponAssets.h',[(obj(old),obj(new))])
modify(Path('Content/ColdSteelData/items.json'),[('"fire_sound": "'+obj(old)+'"','"fire_sound": "'+obj(new)+'"')])
modify(gun/'LongGunAudio.cpp',[
 ('#include "ASH12WeaponAssets.h"','#include "ASH12ShotAudio.h"'),
 ('''    else if(D==TEXT("ue_ash12"))
    {
        Out.Normal.Add(Asset(ASH12WeaponAssets::FireSoundPath));
        Add(Out.Suppressed,4,[](int32 N){return FString::Printf(TEXT("/Game/Weapons/ASH12/SuppressedAudio20260920/S_ASH12_Suppressed_%02d"),N);});
    }''','''    else if(D==ASH12WeaponAssets::Definition)
    {
        Add(Out.Normal,ASH12ShotAudio::NormalCount,[](int32 N){return ASH12ShotAudio::Path(false,N);});
        Add(Out.Suppressed,ASH12ShotAudio::SuppressedCount,[](int32 N){return ASH12ShotAudio::Path(true,N);});
    }''')])
modify(src/'Characters/FPSPlayerBodyGunEffects.cpp',[
 ('#include "../Weapons/ASH12Oden.h"','#include "../Weapons/ASH12Oden.h"\n#include "../Weapons/ASH12ShotAudio.h"'),
 ('    for(const auto& S:W.GunSounds)Assets.AddUnique(S.ToSoftObjectPath());','''    // Keep the owner's take in the network allow-list, but preload only
    // its spatial counterpart on receivers. Handling paths pass through.
    const bool bOdenShots=W.GunDefinition==ASH12WeaponAssets::Definition;
    for(const auto& S:W.GunSounds)
        Assets.AddUnique(bOdenShots ? ASH12ShotAudio::WorldPath(S.ToSoftObjectPath()) : S.ToSoftObjectPath());'''),
 ('        auto* Sound=SoundRef.Get();if(!SoundRef.IsNull()&&!Sound)return false;','''        if(Shot && B.Definition.GunDefinition==ASH12WeaponAssets::Definition && !SoundRef.IsNull())
            SoundRef=TSoftObjectPtr<USoundBase>(ASH12ShotAudio::WorldPath(SoundRef.ToSoftObjectPath()));
        auto* Sound=SoundRef.Get();if(!SoundRef.IsNull()&&!Sound)return false;''')])
modify(src/'WorldGeneration/VillageTurretAudio.cpp',[
 ('#include "../Weapons/GunsmithSystem.h"','#include "../Weapons/GunsmithSystem.h"\n#include "../Weapons/ASH12ShotAudio.h"'),
 ('    if(!LongGunAudio::Resolve(D,Bank))return;','''    if(!LongGunAudio::Resolve(D,Bank))return;
    if(D==ASH12WeaponAssets::Definition)
    {
        for(auto& Path:Bank.Normal)Path=ASH12ShotAudio::WorldPath(Path);
        for(auto& Path:Bank.Suppressed)Path=ASH12ShotAudio::WorldPath(Path);
    }''')])
# Regenerate the changed optional preload entry in isolation. Leave all other
# entries at their current versions, even if other features are in production.
reg=src/'Characters/FPSPreloadAssetRegistry.gen.h'
regbytes=(root/reg).read_bytes()
if old.encode() in regbytes:
    sandbox=w/'Registry'
    (sandbox/reg.parent).mkdir(exist_ok=True,parents=True)
    (sandbox/'Input/Weapons').mkdir(exist_ok=True,parents=True)
    (sandbox/'Input/Weapons/CurrentPaths.h').write_bytes(regbytes.replace(old.encode(),new.encode()))
    subprocess.run([sys.executable,'-B',str(root/'Tools/Performance/generate_preload_registry.py'),'--root','Input','--write'],cwd=sandbox,check=True,stdout=subprocess.DEVNULL)
    generated=(sandbox/reg).read_text('utf8')
    line=next(s for s in generated.splitlines() if new in s)
    prior=regbytes.decode('utf8').splitlines(keepends=True)
    nl='\r\n' if b'\r\n' in regbytes else '\n'
    prior=[s for s in prior if old not in s]
    ix=next(i for i,s in enumerate(prior) if 'TEXT("/Game/Weapons/ASH12/' in s and s.rstrip()>line)
    prior.insert(ix,line+nl)
    changes[reg]=(regbytes,''.join(prior).encode())
patch=[]
for rel,(before,after) in changes.items():
    if before is not None:
        original=w/'Before'/rel
        original.parent.mkdir(exist_ok=True,parents=True)
        if not original.exists():original.write_bytes(before)
    snap=w/'After'/rel
    snap.parent.mkdir(exist_ok=True,parents=True)
    snap.write_bytes(after)
    patch.extend(difflib.unified_diff((before or b'').decode('utf8').splitlines(1),after.decode('utf8').splitlines(1),
                  'a/'+rel.as_posix() if before is not None else '/dev/null','b/'+rel.as_posix(),n=2))
if patch:(w/'integration.patch').write_bytes(''.join(patch).encode())
for rel,(before,after) in changes.items():
    dst=root/rel
    if (dst.read_bytes() if dst.exists() else None)!=before:raise RuntimeError('Concurrent edit '+str(dst))
    dst.write_bytes(after)
    print(rel.as_posix())
