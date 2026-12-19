"""Read small animation configuration fields from the mounted Workshop archives in memory."""
from pathlib import Path
import os,struct,re,sys,hashlib
work=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
lib=Path(os.environ.get('FPS_GMOD_WORKSHOP','E:/SteamLibrary/steamapps/workshop/content/4000'))
def lua(a):
    with (lib/str(a)/'gmpublisher.gma').open('rb') as f:
        def S():
            b=bytearray()
            while len(b)<1024*1024:
                c=f.read(1)
                if not c:raise ValueError('invalid entry')
                if c==b'\0':return b.decode('utf8','replace')
                b.extend(c)
            raise ValueError('string')
        def n(fmt):return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))[0]
        if f.read(5)!=b'GMAD\x03':raise ValueError('archive format')
        f.seek(21)
        while S():pass
        print('package',a,S())
        S();S();n('I')
        entries={};pos=0
        while n('I'):
            k=S();length=n('Q');n('I')
            if k.endswith('.lua'):entries[k]=(pos,length)
            pos+=length
        base=f.tell()
        for name,(offset,length) in entries.items():
            if length>2000000:continue
            f.seek(base+offset);yield name,f.read(length).decode('utf8','replace').replace('\r','')
if __name__=='__main__':
    for a in [2459720887,3529121373,3529260905]:
        for name,source in lua(a):
            if len(sys.argv)>1:
                if not re.search(sys.argv[1],name):continue
                print(name)
                for j,line in enumerate(source.splitlines()):
                    if re.search(sys.argv[2],line,re.I):print(j+1,line[:235].strip())
            elif re.search(r'(function\s+SWEP[:.](Reload\b|CalcView\b|PlayAnimation\b|GetViewModel\b)|GetViewModel\(\):GetSequence|function.+:.*(CameraShake|GetReloadAnimation))',source) or ('mg_iw9_decho/' in name):print(name)
