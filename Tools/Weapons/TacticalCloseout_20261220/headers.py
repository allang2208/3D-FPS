from catalog import *
from collections import Counter
import struct
def tags(path):
    with path.open('rb') as stream:b=stream.read(524288)
    def get(i):
        n=struct.unpack_from('<i',b,i)[0];end=i+4+(n if n>0 else -n*2)
        if abs(n)>250000 or end>len(b):raise ValueError(n)
        return b[i+4:end].decode('utf-16le' if n<0 else 'utf8').rstrip(chr(0)),end
    for m in re.finditer(rb'/Script/Engine\.(StaticMesh|SkeletalMesh|Texture2D|Material)\x00',b):
        try:
            _,i=get(m.start()-4)
            count=struct.unpack_from('<i',b,i)[0];i+=4
            if not 3<count<250:continue
            vals={}
            for j in range(count):
                k,i=get(i);v,i=get(i)
                vals[k]=v
            if 'NaniteEnabled' in vals or 'Dimensions' in vals or 'BlendMode' in vals:
                return {k:v for k,v in vals.items() if k not in ('AssetImportData','SourceFile','SourceFiles','MorphTargetNames')}
        except (UnicodeError,ValueError,struct.error):continue
    return {}
if __name__=='__main__':
    ls=read(B/'catalog.json')
    tab={p:tags(C/p) for p in ls};save(B/'saved_tags.json',tab)
    print('no tags',sum(not m for m in tab.values()))
    for k in sorted(set(ls.values())):
        g=[v for p,v in tab.items() if ls[p]==k and 'Triangles' in v]
        if g:print(k,len(g),Counter(v.get('LODs','?') for v in g),Counter(v.get('NaniteEnabled') for v in g),[min(int(z['Triangles']) for z in g),max(int(z['Triangles']) for z in g)])
    print('Skeletal per-host')
    for p,v in tab.items():
        if '/SK_' in p:print(p.split('/')[-1][:-7],v.get('LODs'),v.get('Triangles'))
    print('texture',Counter((v['Dimensions'],v['NeverStream']) for v in tab.values() if 'Dimensions' in v))
