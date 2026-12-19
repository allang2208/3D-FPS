"""Write only the single user-supplied MDL member, never overwrite another desktop file."""
from pathlib import Path
import struct,hashlib,binascii,sys
archive=Path('E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma')
member='models/zeron/v_decho.mdl'
def read():
    with archive.open('rb') as f:
        def integer(t):
            fmt=struct.Struct('<'+t)
            return fmt.unpack(f.read(fmt.size))[0]
        def string():
            data=bytearray()
            while len(data)<2**20:
                c=f.read(1)
                if not c:raise EOFError()
                if c==b'\x00':return data.decode('utf8','replace')
                data.extend(c)
            raise ValueError('Unexpected archive string')
        if f.read(5)!=b'GMAD\x03':raise ValueError('Not GMAD v3')
        f.seek(21)
        while string():pass
        print('GMA:',string());string();string();integer('I')
        p=0;offset=None
        while integer('I'):
            k=string().replace(chr(92),'/').lower();length=integer('Q');checksum=integer('I')
            if k==member:offset=p;size=length;crc=checksum
            p+=length
        if offset is None or size>archive.stat().st_size:raise ValueError('Missing member')
        f.seek(offset,1)
        b=f.read(size)
        if len(b)!=size or (crc and binascii.crc32(b)!=crc) or b[:4]!=b'IDST':raise ValueError('Bad MDL')
        return b
if __name__=='__main__':
    b=read();folder=Path(sys.argv[1])
    for i in range(100):
        dst=folder/('v_decho.mdl' if not i else 'v_decho_%02d.mdl'%i)
        if dst.exists():
            if dst.is_file() and dst.stat().st_size==len(b) and dst.read_bytes()==b:break
            continue
        with dst.open('xb') as f:f.write(b)
        break
    else:raise FileExistsError
    print(dst,len(b),hashlib.sha256(b).hexdigest())
