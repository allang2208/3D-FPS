"""Transport R3 contacts with the unmodified V5 camera-space gun matrix.
Metres for FBX channels, centimetres for armature-space IK. No side phase edits.
"""
from pathlib import Path
import os,sys,json,hashlib,shutil
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
sys.path.insert(0,str(tool.parent/'DualPistolWhip_20261217'))
from rig import decode,inv,norm,unit,mat,aim,at,Rot
from pack import channel,relative
r3=job.parent/'PistolFamily_20261217'
tags=('M1911','PitViper2011','DesertEagle')
inputs={}
def signature(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def transfer(tag,side,kind):
    native=np.load(job/(side+'_source.npz'))
    idx=native['names'].tolist().index
    drive=native[kind].astype('d')
    # Remove only float roundoff in the rigid source axes. Retain every
    # elbow stroke and the 0.045-cycle gun follow present in the V5 sample.
    drive[:,:,:3,:3]=Rot.from_matrix(drive[:,:,:3,:3].reshape(-1,3,3)).as_matrix().reshape(drive.shape[:2]+(3,3))
    source=r3/tag/side/(kind+'.npz')
    skeleton=np.load(r3/tag/'rig.npz');names=skeleton['names'].tolist();find=names.index
    parents=np.array([find(k) if k else -1 for k in skeleton['parents']])
    rest=skeleton['rest'].astype('d');clip=np.load(source)
    reference=decode(clip['channels'].astype('d'),rest,parents)
    frame=np.arange(len(drive),dtype='d')*(len(reference)-1)/(len(drive)-1)
    dest=np.repeat(reference[0:1],len(drive),axis=0)
    # Resolve by bone name, since WPN_root is under ik_hand_gun for the
    # original Pit Viper, and directly under VM_Root on N9 and DE-50X.
    g=find('WPN_root')
    root=drive[:,idx('WPN_root')]
    attached=[i for i,name in enumerate(names) if name.startswith(('WPN_','N9_','DE_')) or
        (name.endswith('_'+side) and name.split('_')[0] in ('hand','index','middle','pinky','thumb','ring'))]
    offsets=inv(reference[:,g])[:,None]@reference[:,attached]
    dest[:,attached]=root[:,None]@at(offsets,frame)
    dest[:,g]=root
    def joint(name):return find(name+'_'+side)
    def old(name):return drive[:,idx(name+'_'+side)]
    upper,lower,wrist=map(joint,['upperarm','lowerarm','hand'])
    dest[:,joint('clavicle')]=old('clavicle')
    # V5 shoulder and elbow plane, target segment lengths. Project the old
    # elbow onto the intersection of the two spheres around shoulder/wrist.
    shoulder=old('upperarm')[:,:3,3].copy()
    elbow=old('lowerarm')[:,:3,3]
    end=dest[:,wrist,:3,3]
    A=norm(rest[upper,:3,3]-rest[lower,:3,3]);B=norm(rest[lower,:3,3]-rest[wrist,:3,3])
    line=unit(end-shoulder)
    gap=norm(end-shoulder)
    shoulder+=line*(gap-np.clip(gap,abs(A-B)+.005,A+B-.005))[:,None]
    span=norm(end-shoulder)
    proj=(A*A-B*B+span*span)/(2*span)
    hint=elbow-shoulder
    pole=unit(hint-line*np.sum(hint*line,axis=1)[:,None])
    elbow_fit=shoulder+line*proj[:,None]+pole*np.sqrt(np.maximum(0.,A*A-proj*proj))[:,None]
    armrot=aim(elbow-old('upperarm')[:,:3,3],elbow_fit-shoulder)[:,:3,:3]
    fore=aim(old('hand')[:,:3,3]-elbow,end-elbow_fit)[:,:3,:3]
    # The retargeted palm differs by a few degrees. Distribute axial roll
    # along the forearm, leaving the wrist, pad and all digits in R3 contact.
    axis=unit(end-elbow_fit)
    delta=dest[:,wrist,:3,:3]@(fore@old('hand')[:,:3,:3]).transpose(0,2,1)
    angle=(Rot.from_matrix(delta).as_rotvec()*axis).sum(1)
    roll=lambda w:Rot.from_rotvec(axis*(w*angle)[:,None]).as_matrix()
    dest[:,upper]=mat(armrot@old('upperarm')[:,:3,:3],shoulder)
    dest[:,lower]=mat(roll(.20)@fore@old('lowerarm')[:,:3,:3],elbow_fit)
    for base,target in [('upperarm',upper),('lowerarm',lower)]:
        for suffix in ['_twist_01','_twist_02']:
            name=base+suffix;bone=joint(name)
            local=inv(old(base))@old(name)
            dest[:,bone]=dest[:,target]@local
            if base=='lowerarm':
                amount=np.clip(norm(local[:,:3,3])/B,0.,1.)
                dest[:,bone,:3,:3]=roll(.80*amount)@dest[:,bone,:3,:3]
    # Single periodic endpoint; nearest key for the categorical visibility
    # scales. No edit to magazine, follower or last-round mechanical state.
    dest[-1]=dest[0]
    scales=clip['scales'][np.rint(frame).astype(int)].copy();scales[-1]=scales[0]
    local=inv(relative(rest,parents))@relative(dest,parents)
    values=channel(local);values[:,:,:3]*=.01
    path=job/tag/side;path.mkdir(exist_ok=True,parents=True)
    np.savez(path/(kind+'.npz'),channels=values,fps=120,scales=scales,weights=np.empty((len(drive),0)))
    inputs['/'.join((tag,side,kind))]=dict(reference=source.relative_to(project).as_posix(),sha256=signature(source),side=side,hz=120,frames=len(drive),phase_offset=0)
    print('Baked V5 with R3 contact',tag,side,kind,len(drive),flush=True)
for tag in tags:
    for side in ('r','l'):
        for kind in ['sprint','sprint_empty']:transfer(tag,side,kind)
    shutil.copyfile(r3/tag/'rig.npz',job/tag/'rig.npz')
(job/'contact_input.json').write_text(json.dumps(inputs,indent=2))
