"""Read only X13 Auto's action audio from the user-supplied pistol archive."""
from pathlib import Path
from io import BytesIO
import sys, re, os, json, hashlib, struct, binascii, math
import soundfile as sf
from scipy.signal import resample_poly
import numpy as np

tool=Path(__file__).resolve().parent
project=tool.parents[1]
job=project/'Work'/tool.name
art=Path('F:/FPSGAMEData/ArtProduction')
source=art/'SourceAssets/Weapons'/tool.name
destination='/Game/Weapons/G18/X13Actions_20261218'
sys.path.insert(0,str(tool.parent/'GModMotion'))
from inventory import index,script

def write_once(path,data):
    if path.exists():
        if path.read_bytes()!=data: raise FileExistsError(path)
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as h: h.write(data)

def main():
    job.mkdir(parents=True,exist_ok=True)
    archive=Path(os.environ.get('FPS_GMOD_PISTOLS','E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma'))
    with archive.open('rb') as f:
        meta,entries,begin=index(f)
        def member(key):
            offset,n,crc=entries[key.lower()]
            f.seek(begin+offset)
            data=f.read(n)
            if len(data)!=n or (crc and binascii.crc32(data)!=crc): raise ValueError(key)
            return data
        mdl='models/easy/mw/weapons/vm_iw9_golf18.mdl'
        raw=member(mdl)
        def num(p):return struct.unpack_from('<i',raw,p)[0]
        if raw[:4]!=b'IDST' or num(4)!=49:raise ValueError(mdl)
        registry='lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_golf_plr.all.lua'
        declarations=script(member(registry))
        entries_by_name={}
        for block in re.findall(r'sound\.Add\(\s*\{(.*?)\}\s*\)',declarations,re.S):
            key=re.search(r'name\s*=\s*"([^"]+)"',block)
            paths=re.findall(r'"([^"\n]+\.ogg)"',block)
            if key and paths:entries_by_name[key[1]]=['sound/'+s.lower().lstrip('^*') for s in paths]
        roles=[k+e+m for k in ['reload','inspect'] for e in ['','_empty'] for m in ['','_xmaglrg','_drum']]
        events={}
        for i in range(num(188)):
            base=num(192)+i*212
            p=base+num(base+4)
            role=raw[p:raw.index(b'\0',p)].decode('ascii').lower()
            if role not in roles+['fire_last']:continue
            anim=num(184)+100*struct.unpack_from('<H',raw,base+num(base+60))[0]
            hz=struct.unpack_from('<f',raw,anim+8)[0]
            span=num(anim+16)-1
            cues=[]
            for j in range(num(base+24)):
                p=base+num(base+28)+80*j
                cycle,kind=struct.unpack_from('<fi',raw,p)
                if kind!=5004:continue
                alias=raw[p+12:p+76].split(b'\0')[0].decode('ascii')
                frame=round(cycle*span)
                cues.append(dict(alias=alias,frame=frame,hz=hz,time=frame/hz))
            events[role]=sorted(cues,key=lambda e:e['time'])
        sounds=[]; files={}; paths={}; mapping={}; unresolved=set()
        def register(key,alias,oggpath,kind='Foley'):
            rawdata=member(oggpath)
            write_once(source/'Original'/Path(oggpath).name,rawdata)
            x,hz=sf.read(BytesIO(rawdata),always_2d=True)
            gcd=math.gcd(hz,48000)
            y=resample_poly(x,48000//gcd,hz//gcd,axis=0)
            # Match the shot attack to the actual firing tick. Leave motion Foley intact.
            peak=float(np.max(np.abs(y)))
            onset=int(np.argmax(np.max(np.abs(y),axis=1)>.03*peak))
            trim=max(0,min(onset-72,960)) if kind!='Foley' else 0
            y=y[trim:]
            if trim:y[:24]*=np.linspace(0.,1.,24)[:,None]
            if kind=='Last':
                y=np.pad(y,((round(events['fire_last'][0]['time']*48000),0),(0,0)))
            # Bound closely spaced shots. The ADS takes are true stereo and the
            # suppressor takes are substantially louder than the unsuppressed originals.
            gain=min(1.,.89/max(peak,1e-8))
            gain*=dict(Fire=.82,FireADS=.73,Sup=.53,SupADS=.46).get(kind,1.)
            master=BytesIO()
            sf.write(master,y*gain,48000,format='WAV',subtype='PCM_24')
            name='S_G18_X13_'+key
            path=source/'Masters'/(name+'.wav')
            write_once(path,master.getvalue())
            sounds.append(dict(wav_path=path.as_posix(),destination_path=destination,asset_name=name,
                pitch=1.,volume=1.,compression_type='PCM',loading_behavior='FORCE_INLINE',
                source_provenance='Workshop 3529260905 / mg_iw9_golf18 / '+alias+' / '+oggpath))
            paths[key]=destination+'/'+name+'.'+name
            files[key]=dict(alias=alias,member=oggpath,source_sha256=hashlib.sha256(rawdata).hexdigest(),
                gain=gain,source_hz=hz,frames=len(y),trim_ms=trim/48,peak_sec=np.argmax(np.max(abs(y),axis=1))/48000,
                master_sha256=hashlib.sha256(master.getvalue()).hexdigest())
        # Select the aliases actually used by the installed regular/empty variants.
        for alias in sorted({e['alias'] for r in roles for e in events[r]}):
            if alias.startswith('Viewmodel.'):
                key='Gear'+alias.split('.')[1]
                stub='S_AKM_MW19_Viewmodel_'+alias.split('.')[1]
                paths[key]='/Game/Weapons/AKM_MW19_R1/Audio/'+stub+'.'+stub
            elif alias in entries_by_name:
                key=''.join(w.capitalize() for w in alias.removeprefix('p24_pi_golf17_').split('_'))
                if alias.endswith('inspect_06') or alias.endswith('inspect_07'):
                    # Same master from the preceding G18 draw batch.
                    stub='S_G18_X13_'+('Pull' if alias.endswith('06') else 'Release')
                    paths[key]='/Game/Weapons/G18/X13Equip_20261218/'+stub+'.'+stub
                else:register(key,alias,entries_by_name[alias][0])
            else:
                unresolved.add(alias)
                continue
            mapping[alias]=key
        groups={}
        for group,alias in [('Fire','p24_pi_golf17_fire_plr'),('Sup','p24_pi_golf17_sup_plr'),
            ('FireADS','p24_pi_golf17_fire_plr_ads'),('SupADS','p24_pi_golf17_sup_plr_ads'),
            ('Last','golf_fire_last_mech'),('Press','weap_golf17_fire_first_plr'),('Release','weap_golf17_disconnector_plr')]:
            choices=entries_by_name[alias]
            if group in ('Fire','Sup'):
                # Lua registers 01. The rest are sister takes in the same archive.
                choices=[choices[0].replace('01.ogg',f'{i:02}.ogg') for i in range(1,9)]
            groups[group]=[]
            for i,ogg in enumerate(choices,1):
                key=group+f'{i:02}'
                register(key,alias,ogg,group)
                groups[group].append(key)
        lines=['// Generated from the user-supplied X13 archive by Tools/'+tool.name+'/prepare.py.',
            '// Included once inside G18X13Audio. Frame times refer to the existing 30 Hz takes.']
        for key,path in paths.items():
            lines.append(f'inline constexpr FWave {key} = {{TEXT("X13_{key}"), TEXT("{path}")}};')
        def bank(name,keys):
            lines.append('inline constexpr const FWave* '+name+'[] = {'+', '.join('&'+key for key in keys)+'};')
        bank('All',paths)
        for group,keys in groups.items():bank(group,keys)
        for role in roles:
            drum=role.endswith('_drum'); ext=role.endswith('_xmaglrg')
            inspect=role.startswith('inspect')
            empty='empty' in role
            lines.append('inline constexpr FContact '+''.join(w.capitalize() for w in role.split('_'))+'[] = {')
            for ev in events[role]:
                alias=ev['alias']
                if alias not in mapping:continue
                key=mapping[alias]
                f=ev['frame']
                mag=inspect and key in {'Inspect02','Inspect03','Inspect04','Inspect05','InspectEmpt02',
                    'InspectEmpt05','InspectEmpt08','InspectEmpt09','InspectEmptyDrumMagMvmnt','ReloadXmaglrgMagOut',
                    'ReloadXmaglrgMagIn','ReloadEmptyDrumMagIn','ReloadEmptyDrumMagPullOut'}
                # Actual R2 j_slide excursion on the drum is six frames later than straight magazines.
                if drum and inspect and not empty and f>=71:f+=6
                # The extension's loose magazine starts leaving the well at 9, not at 19.
                goal=None
                if not inspect:
                    if key in {'Reload03','ReloadEmpty02','ReloadDrumMagPullOut','ReloadXmaglrgMagOut','ReloadEmptyXmaglrgMagOut'}:
                        goal=15 if drum else 9 if empty else 18
                    elif key in {'Reload045','ReloadEmpty05','ReloadEmptyDrumMagIn','ReloadXmaglrgMagIn'}:
                        goal=((52 if empty else 56) if drum else (43 if empty else 48) if ext else (26 if empty else 36))
                    elif key=='ReloadEmpty055':goal=73 if drum else 59 if ext else 42
                elif key in {'Inspect05','InspectEmpt09','ReloadXmaglrgMagIn','ReloadEmptyDrumMagIn'}:
                    goal=60 if drum else 113 if empty else 57
                elif key in {'Inspect03','InspectEmpt02','ReloadXmaglrgMagOut','ReloadEmptyDrumMagPullOut'}:goal=12
                lead=files[key]['peak_sec'] if goal is not None else 0.
                gain=.4 if key.startswith('Gear') else 1.
                ev.update(key=key,anchor=goal if goal is not None else f,lead=lead,magazine=mag,gain=gain)
                lines.append('    {&%s, %d.f/30.f, %.6ff, %.2ff, %s},'%(key,ev['anchor'],lead,gain,str(mag).lower()))
            lines.append('};')
        (job/'G18X13Bank.inl').write_text('\n'.join(lines)+'\n')
        info=dict(archive=str(archive),title=meta['title'],model=mdl,model_sha256=hashlib.sha256(raw).hexdigest(),
            sound_script=registry,events=events,waves=files,paths=paths,groups=groups,unresolved=sorted(unresolved))
        write_once(source/'source.json',json.dumps(info,indent=2).encode())
        (job/'spec.json').write_text(json.dumps(dict(sounds=sounds),indent=2))
        print(len(files),'new waves',len(paths)-len(files),'shared',len(roles),'actions',sorted(unresolved))
if __name__=='__main__':main()
