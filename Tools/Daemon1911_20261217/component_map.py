"""Record which Source files and animation channels own each renderable piece, without exporting game data."""
from pathlib import Path
import numpy as np,os,sys,struct,json,hashlib,binascii,collections
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
sys.path.insert(0,str(tool.parent/'GModMotion'))
import inventory
prior=json.loads((job/'GMod'/'study.json').read_text())
banks={}
with Path(prior['package']).open('rb') as f:
    meta,index,start=inventory.index(f)
    def member(name):
        p,sz,crc=index[name];f.seek(start+p);v=f.read(sz)
        if len(v)!=sz or (crc and binascii.crc32(v)!=crc):raise ValueError(name)
        return v
    for role in ['receiver','barrel','grip','mag','trigger']:
        stem=prior['model'][:-4] if role=='receiver' else 'models/kyo/att_vm_p55_pi_mike2011_'+role+'_v0_lod0'
        b=member(stem+'.mdl');v=member(stem+'.vvd')
        I=lambda i:struct.unpack_from('<i',b,i)[0]
        if b[:4]!=b'IDST' or v[:4]!=b'IDSV' or b[8:12]!=v[8:12]:raise ValueError(stem)
        names=[]
        for j in range(I(156)):
            p=I(160)+216*j;at=p+I(p)
            names.append(b[at:b.index(b'\0',at)].decode('utf8','replace'))
        vert=np.ndarray((struct.unpack_from('<i',v,16)[0],),dtype=np.uint8,buffer=v,offset=12+struct.unpack_from('<i',v,56)[0],strides=(48,))
        weights={names[ix]:n for ix,n in collections.Counter(vert.tolist()).most_common()}
        banks[role]=dict(path=stem+'.mdl',sha256=hashlib.sha256(b).hexdigest(),primary_vertex_groups=weights)
mapping={'j_slide':'WPN_Slide','j_hammer':'WPN_Hammer','j_barrel':'WPN_Barrel','j_safety':'WPN_Safety','j_mag1':'WPN_SOCKET_Magazine','j_mag2':'D9_MagazineB','j_ammo_01':'D9_DisplayRound','j_follower':'WPN_Follower','j_ammo_02':'WPN_Bullet'}
for i in range(3,9):mapping['j_ammo_%02d'%i]='D9_StackA_%02d'%i
candidates={'bone_fe0c4e40':['D9_GripSafety','rear grip envelope and movement during inspect'],
            'bone_60f0ddf2':['WPN_SlideRelease','lateral receiver lever and motion on some fast reloads'],
            'j_magrel':['WPN_MagRelease','separate grip mesh. Resolve attachment parent and alias j_magrelease'],
            'tag_trigger_attach':['WPN_Trigger','trigger vertex group. Resolve j_trigger chain with active script']}
(job/'ComponentMap.json').write_text(json.dumps(dict(source='mg_iw9_mike2011',modules=banks,targets=mapping,candidates_only=candidates,
    context='Split planning only. Map record transforms through source attachments and layers before applying target rest offsets. Sight variants follow the slide. No animation transfer applied.'),indent=2))
print('Component plan',list(banks))
