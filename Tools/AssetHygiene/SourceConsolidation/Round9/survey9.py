"""Only parse authorized AKM scene members. Keep shared data and non-AKM consumers immutable."""
from r9 import *
from scenes import parse,Scene,blocks,field
from routes9 import donors
from collections import Counter
def originals(g):
    require(g in GROUPS,g)
    for key in ('','inputs-'):
        local=REC/g
        stamp=load(local/(key+'verified.json'))
        require(stamp['batch']==BATCH and sha(local/(key+'manifest.json'))==stamp['manifestSHA256'],g)
    return load(REC/g/'manifest.json')
def structured(s):
    obj=parse(s)
    other=[]
    for code,i_type,ptr,i,n,count in blocks(s.raw):
        if code in (b'OB\0\0',b'ME\0\0',b'IM\0\0',b'AC\0\0',b'AR\0\0',b'MA\0\0',b'GR\0\0',b'LI\0\0'):
            label=field(s.raw,i+42,256)
            if any(x in label.upper() for x in ('A762','QBZ191','SK_M4_CANDIDATE','A_M4_EXTCONTACT','A_M4_RELOAD')):other.append(label)
    obj['risks']=[x for x in obj['risks'] if not isinstance(x,str) or 'A762' in x.upper()]+other
    return obj
def examine(g):
    rows=originals(g);result={};held=donors()
    for rel,row in rows.items():
        if not rel.endswith('.blend'):continue
        why=''
        if not selected(g,rel):why='outside AKM section'
        elif rel in held:why='direct A762 input'
        elif row['links']!=1:why='shared object'
        elif row['bytes']<1048576:why='small component'
        elif 'Wood051_2K-JPG' in rel:why='original supplier'
        if why:
            result[rel]=dict(images=[],actions=[],risks=[why],external=[],libraries=[],excluded=[])
            continue
        p=base(g)/rel
        require(plain(p) and all(row[k]==v for k,v in ident(p).items()),p)
        try:s=Scene(p)
        except Exception as e:
            result[rel]=dict(images=[],actions=[],risks=[str(e)],external=[],libraries=[],excluded=[]);continue
        require(digest(s.encoded)==row['sha256'],p)
        info=structured(s)
        result[rel]=info
        del s
    dump(REC/g/'survey.json',result)
    print(g,len(result),'reviewed',sum(bool(v['images']) for v in result.values()),'images',sum(len(x['images']) for x in result.values()),'external',sum(len(x['external']) for x in result.values()),'libs',sum(bool(x['libraries']) for x in result.values()),'protected',Counter(str(v['risks'][0])[:48]for v in result.values() if v['risks']).most_common(9),flush=True)
if __name__=='__main__':
    for group in sys.argv[1:]:examine(group)
