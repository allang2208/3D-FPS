"""Registration and mechanical compatibility sampling only. No hands, clips or game meshes exported."""
from form import *
import json,struct,hashlib
sys.path.insert(0,str(HERE.parent/'Lockwood300_Ortho_20261227'))
from source import GMA,index,bind,u32,name
from scipy.spatial.transform import Rotation
from math import sqrt
B=np.diag([-1.,-1.,1.])
L=45.757157325744636
OFF=np.array([4.95557833,.00006915,-2.79199955])
def proj(p):return B@(p-OFF)/L
def load(file,tail):
    with file.open('rb') as f:
        _,files,start=index(f);key=next(k for k in files if k.endswith('/'+tail))
        pos,n,_=files[key];f.seek(start+pos);return f.read(n)
def frames(d,seq,jointnames):
    rd=lambda what,at:struct.unpack_from('<'+what,d,at)
    I=lambda at:rd('i',at)[0]
    H=lambda at:rd('H',at)[0]
    desc=I(184)+100*H(seq+I(seq+60))
    sk=I(160);count=I(desc+16);stride=I(desc+84)
    anc=set()
    for j in range(I(156)):
        if name(d,sk+216*j) in jointnames:
            while j>=0 and name(d,sk+216*j)!='tag_sling':
                anc.add(j);j=I(sk+216*j+4)
    def val(at,c,t):
        off=H(at+c*2)
        if not off:return 0
        at+=off
        while True:
            valid,run=rd('BB',at)
            if not run:raise ValueError('invalid RLE')
            if t<run:return rd('h',at+min(t+1,valid)*2)[0]
            at+=2*valid+2;t-=run
    for frame in range(count):
        block,t=divmod(frame,stride) if stride else (0,frame)
        if stride and frame==count-1 and count>stride:block,t=count//stride+1,0
        p=desc+I(desc+I(desc+80)+block*8+4) if stride else desc+I(desc+56)
        tracks={}
        while True:
            j,flag,step=rd('BBH',p)
            tracks[j]=(flag,p+4)
            if not step:break
            p+=step
        poses={};out={}
        for j in sorted(anc):
            bone=sk+j*216;flags,q=tracks.get(j,(0,0))
            xyz=np.array(rd('3f',bone+32));rot=Rotation.from_quat(rd('4f',bone+44))
            if flags&32:
                bits=rd('Q',q)[0];q+=8
                v=np.array([(((bits>>i)&2097151)-1048576)/1048576.5 for i in [0,21,42]])
                rot=Rotation.from_quat([*v,(1-2*(bits>>63))*sqrt(max(0,1-v@v))])
            if flags&2:
                a,b,c=rd('HHH',q);q+=6;v=np.array([a/32768-1,b/32768-1,(c&32767)/16384-1])
                rot=Rotation.from_quat([*v,(1-2*(c>>15))*sqrt(max(0,1-v@v))])
            if flags&8:
                e=rd('3f',bone+60);sc=rd('3f',bone+84)
                rot=Rotation.from_euler('xyz',[e[i]+sc[i]*val(q,i,t) for i in range(3)])
                q+=6
            if flags&1:xyz=np.array(rd('3e',q));q+=6
            if flags&4:xyz+=np.array(rd('3f',bone+72))*[val(q,i,t) for i in range(3)]
            mat=np.eye(4);mat[:3,:3]=rot.as_matrix();mat[:3,3]=xyz
            poses[j]=poses.get(I(bone+4),np.eye(4))@mat
            out[name(d,bone)]=poses[j]
        yield out

def main():
    group=['j_barrel','tag_barrel_attach','j_trigger','tag_trigger_hide','tag_stock_attach','tag_guard_attach','j_safety','j_breakaction','j_ejectorbottom','j_ejectortop']
    report={}
    for archive,tail in [(GMA,'vm_iw9_charlie725.mdl'),(GMA.parents[1]/'3258297368/gmpublisher.gma','c_shot_725.mdl')]:
        d=load(archive,tail);pose=bind(d)
        if tail.startswith('vm'):
            data={}
            for k in group+['tag_sling','j_ammo_01','j_ammo_02','tag_grip_attach']:
                mat=np.linalg.inv(pose[k]);data[k]=proj(mat[:3,3]).tolist()
            data['WPN_SOCKET_Muzzle']=[-.5,0,.06784]
            data['WPN_FrontSight']=[-.488,0,.08725];data['WPN_RearSight']=[.064,0,.08296]
            data['WPN_SOCKET_Eject']=data['j_ejectortop']
            data['WPN_Trigger']=data['j_trigger']
            data['WPN_root']=data['tag_sling']
            data['WPN_Shell']=data['j_ammo_01']
            data['MuzzleLower']=[-.5,0,.04792]
            data['AimGuide']=[-.488,0,.08725]
        check={}
        for k in range(u32(d,188)):
            seq=u32(d,192)+k*212
            key=d[seq+u32(d,seq+4):].split(b'\0')[0].decode('ascii')
            if key not in ['reload','reload_empty','reload_short','reload_fast','reload_fast_empty','reload_empty_fast','fire','fire_last','shoot1','inspect','idle','firemode']:continue
            rows=[]
            for f in frames(d,seq,group):
                delta={j:mat@pose[j] for j,mat in f.items()}
                a=Rotation.from_matrix(delta['j_barrel'][:3,:3]).magnitude()*180/pi
                h=np.linalg.inv(pose['j_barrel'])[:,3]
                err=np.linalg.norm((delta['j_barrel']@h-h)[:3])
                combined=(np.linalg.inv(delta['j_barrel'])@delta['tag_barrel_attach'])
                rows.append([a,err,np.linalg.norm(combined[:3,3]),np.linalg.norm((np.linalg.inv(delta['j_barrel'])@delta['j_ejectortop'])[:3,3])])
            arr=np.array(rows)
            check[key]=dict(base_samples=len(rows),peak_deg=round(arr[:,0].max(),3),return_deg=round(arr[-1,0],3),
                peak_pivot_shift=round(arr[:,1].max(),5),peak_barrel_tag_relative=round(arr[:,2].max(),5),peak_ejector_translation=round(arr[:,3].max(),4),
                auto_layers_not_composed=u32(d,seq+148))
        report[tail]=dict(sha256=hashlib.sha256(d).hexdigest(),base_kinematics=check)
        print(tail,check['reload'])
    paths=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
    presets={}
    for folder,k in [('M870_MW19_GMod_20261221','m870'),('Super90_MW22_20261222','super90')]:
        q=paths/folder/'MannyRig'/('ue_'+k+'_manny_probe.json')
        o=json.loads(q.read_text(encoding='utf-8-sig'));bones=o['bones']
        def bp(b):return np.array(bones[b]['g_pos'])*[.01,-.01,.01]
        scale=L*.0254
        trig=np.array(data['j_trigger'])
        # X on the art board toward the stock corresponds to negative Blender Y on these donor rigs.
        rot=Rotation.from_euler('z',-90,degrees=True).as_matrix()
        T=np.eye(4);T[:3,:3]=rot*scale;T[:3,3]=bp('WPN_Trigger')-T[:3,:3]@trig
        delta={}
        for b in ['WPN_root','WPN_Trigger','WPN_SOCKET_Muzzle','WPN_SOCKET_Eject','WPN_FrontSight','WPN_RearSight']:
            delta[b]=(T[:3,:3]@data[b]+T[:3,3]-bp(b)).tolist()
        presets[k]=dict(mesh=o['mesh'],anchor='WPN_Trigger',art_to_manny_blender=T.tolist(),socket_delta_m=delta)
    packet=dict(points=data,source_rotation=B.tolist(),art_scale=L*.0254,hosts=presets,tests=report)
    (BASE/'Rig.json').write_text(json.dumps(packet,indent=2))
if __name__=='__main__':main()
