"""Offline authoring export. Usage: python -B rebuild.py NEW_DIRECTORY [--project PATH]."""
import argparse, hashlib, json, os, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def require(test,why):
    if not test:
        raise RuntimeError(str(why))
def checksum(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def write_json(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        f.write((json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode())
def destination(root,key):
    p=root/key
    require(p.is_relative_to(root) and '..' not in p.parts and p.absolute()==p.resolve(),p)
    p.parent.mkdir(parents=True,exist_ok=True)
    require(not os.path.lexists(p),p)
    return p
def pcm(job,ins,target):
    import io, subprocess, wave
    import soundfile as sf
    import numpy as np
    mode=job['mode']
    p=ins[job['input']]
    if mode=='master':
        # Existing edited master defines the cue. Retain its complete PCM frame range.
        with wave.open(str(p),'rb') as src, wave.open(str(target),'wb') as out:
            out.setparams(src.getparams())
            out.writeframes(src.readframes(src.getnframes()))
    elif mode=='pant':
        import imageio_ffmpeg
        raw=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-i',str(p),
                            '-af','highpass=f=70,lowpass=f=11000,loudnorm=I=-22:TP=-3:LRA=7','-ac','1','-ar','48000','-f','f32le','pipe:1'],
                           stdout=subprocess.PIPE,check=True).stdout
        x=np.frombuffer(raw,dtype='<f4')
        n=3840
        t=np.linspace(0.,1.,n,endpoint=False)
        seam=x[-n:]*(1-t)+x[:n]*t
        loop=np.concatenate((x[n:-n],seam))
        with wave.open(str(target),'wb') as out:
            out.setparams((1,2,48000,0,'NONE','not compressed'))
            out.writeframes((np.clip(loop,-1.,1.)*32767).astype('<i2').tobytes())
    else:
        data,rate=sf.read(p,dtype='float64',always_2d=True)
        if mode=='gate':
            data=data.mean(axis=1)
        elif mode=='inspect':
            n=rate//100
            power=[np.mean(data[i:i+n]**2) for i in range(0,len(data),n)]
            trim=int(np.argmax(power))*n-round(.15*rate)
            if trim>0:
                data=data[trim:].copy()
                fade=round(.005*rate)
                data[:fade]*=np.linspace(0,1,fade)[:,None]
            elif trim<0:
                data=np.pad(data,((-trim,0),(0,0)))
        elif mode=='music':
            peak=float(np.max(np.abs(data)))
            if peak:
                data*=min(1.,(1.-1./8388608)/peak)
        else:
            require(mode=='direct',mode)
        sf.write(target,data,rate,subtype='PCM_24' if mode=='music' else 'PCM_16')
    require(checksum(target)==job['sha256'],f"Different master {target.name}. Preserve approved WAV and verify decoder version.")
    with wave.open(str(target),'rb') as f:
        return dict(rate=f.getframerate(),frames=f.getnframes(),channels=f.getnchannels(),bits=8*f.getsampwidth(),
                    pcmSha256=hashlib.sha256(f.readframes(f.getnframes())).hexdigest())
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--project',type=Path)
    args=parser.parse_args()
    root=args.project.absolute() if args.project else HERE.parents[3]
    directory=args.destination.absolute()
    spec=json.loads((HERE/'index.json').read_bytes())
    require(directory.resolve()==directory and not os.path.lexists(directory) and '..' not in directory.parts,directory)
    require(not any(directory.is_relative_to(root/t) for t in ['Content','SourceAssets','Source','Config','Tools']),directory)
    ins={}
    for name,h in spec['inputs'].items():
        p=root/name
        require(p.is_relative_to(root) and '..' not in p.parts and p.resolve()==p and checksum(p)==h,p)
        ins[name]=p
    directory.mkdir(parents=True)
    handoff=[]
    for job in spec.get('audio',[]):
        p=destination(directory,'Masters/'+job['wave'])
        info=pcm(job,ins,p)
        handoff.append(dict(**job,**info))
    if handoff:
        write_json(destination(directory,'import-settings.json'),handoff)
    if 'materials' in spec:
        import io,struct
        from PIL import Image
        colors={}
        for name,key in spec['art'].items():
            p=ins[key]
            if p.suffix.lower()=='.png':
                with Image.open(p) as src:
                    src.load()
                    pixels=src.convert('RGBA')
                    colors[name]={'width':pixels.width,'height':pixels.height,'pixelsSha256':hashlib.sha256(pixels.tobytes()).hexdigest()}
                    pixels.save(destination(directory,'Textures/'+name),compress_level=6)
            else:
                raw=p.read_text('utf-8-sig')
                require(raw.strip(),key)
                dest=destination(directory,'Shaders/'+name)
                dest.write_bytes(raw.replace('\r\n','\n').encode())
        write_json(destination(directory,'texture-layout.json'),colors)
        bundle=json.loads(ins[spec['materials']].read_bytes())
        for name,record in bundle['options'].items():
            write_json(destination(directory,'Options/'+name+'.json'),record)
        for name,shader in bundle['graphs'].items():
            write_json(destination(directory,'Graphs/'+name+'.json'),shader)
    write_json(destination(directory,'bindings.json'),{'id':spec['id'],'bindings':spec['bindings'],'consumers':spec['consumers']})
    print(spec['id'],len(list(directory.rglob('*'))),'offline output',directory)
if __name__=='__main__':
    main()
