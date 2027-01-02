"""Offline PCM authoring, limited to the existing project's SoundWave assets. No playback or synthesis."""
from pathlib import Path
import sys,os,io,json,hashlib,struct,wave
import numpy as np
def require(test,what):
    if not test:raise ValueError(what)
def hashbytes(b):return hashlib.sha256(b).hexdigest()
def decode_wave(buf):
    require(buf[:4]==b'RIFF'and buf[8:12]==b'WAVE','RIFF')
    p=12;lookup={}
    while p+8<=len(buf):
        name,n=struct.unpack_from('<4sI',buf,p);p+=8
        require(p+n<=len(buf),name);lookup[name]=(p,n);p+=n+(n&1)
    off,_=lookup[b'fmt '];start,size=lookup[b'data']
    typ,ch,hz,bs,step,bits=struct.unpack_from('<HHIIHH',buf,off)
    require(bits==16 and typ in (1,65535) and step==ch*2 and size%step==0,(typ,bits,ch,step,size))
    stream=bytearray(buf)
    if typ==65535:
        parts=np.frombuffer(buf,'u1',count=size,offset=start).reshape(2,-1)
        samp=(parts[1].astype('<u2')<<8)|parts[0]
        diff=samp.reshape(-1,ch);diff[1:]-=np.uint16(128)
        pcm=np.cumsum(diff,axis=0,dtype='<u2').tobytes()
        stream[start:start+size]=pcm
        struct.pack_into('<H',stream,off,1)
    return bytes(stream),dict(channels=ch,rate=hz,frames=size//step,pcm=hashbytes(stream[start:start+size]),offset=start,length=size,format_tag=typ,fmt_offset=off)
def encode_wave(pcm,info):
    if info['format_tag']==1:return pcm
    require(info['format_tag']==65535,'format')
    start,size=info['offset'],info['length']
    raw=np.frombuffer(pcm,'<u2',offset=start,count=size//2).reshape(-1,info['channels'])
    buf=raw.copy()
    buf[1:]=np.diff(raw,axis=0)+np.uint16(128)
    out=bytearray(pcm);struct.pack_into('<H',out,info['fmt_offset'],65535)
    out[start:start+size]=buf.view('u1').reshape(-1,2).T.tobytes()
    return bytes(out)
def export(p):
    man=json.loads((p/'index.json').read_bytes());out={}
    for name,r in man.items():
        original=(p/r['file']).read_bytes()
        b=encode_wave(original,r['shape'])
        require(hashbytes(b)==r['source_sha256'],name)
        pcm,info=decode_wave(b)
        require(info==r['shape']and hashbytes(pcm)==r['sha256'] and pcm==original,name)
        with wave.open(io.BytesIO(pcm),'rb')as w:
            samples=w.readframes(w.getnframes())
            require(w.getframerate()==info['rate']and w.getnchannels()==info['channels']and hashbytes(samples)==info['pcm'],name)
        target=p/'Sound'/r['group']/(Path(r['file']).stem+'.wav')
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open('xb')as f:f.write(pcm)
        require(hashbytes(target.read_bytes())==r['sha256'],target)
        out[name]=info
    with (p/'result.json').open('x')as f:json.dump(out,f,sort_keys=True)
if __name__=='__main__':export(Path.cwd())
