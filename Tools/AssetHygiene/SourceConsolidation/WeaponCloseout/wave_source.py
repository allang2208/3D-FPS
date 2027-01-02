"""Retain both the source take (when recoverable) and the specific imported PCM."""
from package_info import *
from sound_layers import decode_wave,encode_wave
from blocks import blocks,decode
import numpy as np
import wave,io
def stage():
    base=WORK/'WaveSource/Stage';meta=load(rec('CORE')/'ControlRig/registry.json');rows={}
    for g in CYCLE:
        for n,d in meta[g].items():
            if d['kind']!='SoundWave':continue
            b=disk(n).read_bytes();require(digest(b)==d['package_sha256'],n)
            block,=blocks(b)
            raw=b''.join(decode(b,block));pcm,info=decode_wave(raw)
            require(encode_wave(pcm,info)==raw,n)
            imp,=json.loads(d['tags']['AssetImportData'])
            identical=hashlib.md5(pcm).hexdigest()==imp['FileMD5'].lower()
            q=next((a for a in d.get('source_files',[])if a['registered_match']),None)
            err=0.0;bits=16
            if not identical:
                require(q,n);src=actual(q['author'])
                require(sha(src)==q['sha256']and digest_import(src)==imp['FileMD5'].lower(),src)
                with wave.open(str(src))as f:
                    require(f.getsampwidth()==3 and f.getnframes()==info['frames']and f.getframerate()==info['rate']and f.getnchannels()==info['channels'],n)
                    inp=f.readframes(f.getnframes())
                a=np.frombuffer(inp,'u1').reshape(-1,3);x=a[:,1:].copy().view('<i2').ravel().astype('i4')+a[:,0]/256
                y=np.frombuffer(pcm,'<i2',count=info['length']//2,offset=info['offset']).astype('i4')
                err=float(np.max(np.abs(x-y)));require(err<2.,n)
                bits=24
            target=base/g/(token(n)+'.wav');target.parent.mkdir(exist_ok=True,parents=True)
            if not target.exists():
                with target.open('xb')as f:f.write(pcm)
            require(sha(target)==digest(pcm),target)
            rows[n]=dict(file=target.relative_to(base).as_posix(),sha256=digest(pcm),source_sha256=digest(raw),group=g,shape=info,kind='SoundWave',
                 package_sha=d['package_sha256'],matches_import=identical,import_bits=bits,original=q,max_delta_lsb=err)
    require(len(rows)==69,len(rows));dump(base/'index.json',rows)
    print(len(rows),collections.Counter(v['import_bits']for v in rows.values()),'native files recovered without historical Work',sum(v['original'] is None for v in rows.values()))
if __name__=='__main__':stage()
