"""Read only X13 Auto's equipment cues from the user-supplied pistol archive."""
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
destination='/Game/Weapons/G18/X13Equip_20261218'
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
            if key and paths:entries_by_name[key[1]]='sound/'+paths[0]
        aliases={'p24_pi_golf17_raise_01':'Raise','p24_pi_golf17_inspect_06':'Pull','p24_pi_golf17_inspect_07':'Release'}
        events={}
        for i in range(num(188)):
            base=num(192)+i*212
            p=base+num(base+4)
            role=raw[p:raw.index(b'\0',p)].decode('ascii').lower()
            if role not in ('draw','draw_first','draw_quick'):continue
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
        sounds=[]
        files=[]
        for alias,key in aliases.items():
            path=entries_by_name[alias]
            ogg=member(path)
            write_once(source/'Original'/Path(path).name,ogg)
            x,hz=sf.read(BytesIO(ogg),always_2d=True)
            g=math.gcd(hz,48000)
            y=resample_poly(x,48000//g,hz//g,axis=0)
            peak=float(np.max(np.abs(y)))
            # Only attenuate overshoots. Do not trim, time stretch or raise the soft draw.
            gain=min(1.,10**(-1./20.)/max(peak,1e-9))
            output=BytesIO()
            sf.write(output,y*gain,48000,format='WAV',subtype='PCM_24')
            name='S_G18_X13_'+key
            master=source/'Masters'/(name+'.wav')
            write_once(master,output.getvalue())
            sounds.append(dict(wav_path=master.as_posix(),destination_path=destination,asset_name=name,
                volume=1.,pitch=1.,compression_type='PCM',loading_behavior='FORCE_INLINE',
                source_provenance=f'Workshop 3529260905 / mg_iw9_golf18 / {alias} / {path}'))
            files.append(dict(asset=name,alias=alias,member=path,source_sha256=hashlib.sha256(ogg).hexdigest(),
                source_hz=hz,frames=len(y),gain=gain,trim_ms=0,master_sha256=hashlib.sha256(output.getvalue()).hexdigest()))
        prior={}
        for key in ['Equip','ChargePull','ChargeRelease']:
            data=(project/'Content/Weapons/G18/Integrated20260929/Audio'/('S_G18_'+key+'.uasset')).read_bytes()
            path=re.search(rb'"RelativeFilename"\s*:\s*"([^"]+\.wav)"',data)
            prior[key]=path[1].decode('utf-8') if path else None
        info=dict(title=meta['title'],archive=str(archive),mdl=mdl,sha256=hashlib.sha256(raw).hexdigest(),registry=registry,
            prior=prior,events=events,sounds=files,shared={'Viewmodel.Small':'/Game/Weapons/AKM_MW19_R1/Audio/S_AKM_MW19_Viewmodel_Small'},
            unresolved_lua=['MW19_P320.'+k for k in ['Raise','Raise_Open','Raise_Clse','Raise_First_End']])
        write_once(source/'source.json',json.dumps(info,indent=2).encode())
        (job/'spec.json').write_text(json.dumps(dict(sounds=sounds),indent=2))
        print(events)
if __name__=='__main__':main()
