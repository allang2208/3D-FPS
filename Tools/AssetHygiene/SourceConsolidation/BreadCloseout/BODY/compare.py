"""Read archived revisions and saved import metadata only after the solve exits."""
from pathlib import Path
import re,struct,hashlib
import numpy as np
from scipy.spatial.transform import Rotation as Q
from rebuild import ROOT,NATIVE,UPPER,FINAL,DATA,sha,load,check

# Same UE 5.8 marker layout as CampfireFoodCloseout/GRIP; independent of roast tools.
def read_markers(p):
    b=p.read_bytes()
    i=lambda k:struct.unpack_from('<i',b,k)[0]
    offset=52+20*i(48)
    n=i(offset);offset+=4+(n if n>=0 else -2*n)+4
    count=i(offset);offset=i(offset+4);ns=[]
    check(1<count<99999,(p,count))
    for m in range(count):
        n=i(offset);offset+=4
        end=offset+(n if n>=0 else -2*n)
        ns.append(b[offset:end].decode('latin1' if n>=0 else 'utf-16-le').rstrip('\0'));offset=end+4
    def tag(k,t,n):return struct.pack('<IIIIIIB',ns.index(k),0,ns.index(t+'Property'),0,0,n,0)
    markers={}
    for m in re.finditer(re.escape(tag('MarkerName','Name',8)),b):
        at=m.end();name=ns[i(at)]
        check(i(at+4)==0 and name not in markers,name)
        check(b[at+8:at+33]==tag('Time','Float',4),name)
        t=struct.unpack_from('<f',b,at+33)[0]
        check(b[at+37:at+62]==tag('TrackIndex','Int',4),name)
        markers[name]=dict(seconds=t,index=i(at+62),offset=m.start())
    duration,=[struct.unpack_from('<f',b,m.end())[0]for m in re.finditer(re.escape(tag('SequenceLength','Float',4)),b)]
    return dict(duration=duration,markers=markers)

def helper_edges(before,after,rows):
    names=after['names']
    parents=after['parents']
    ix={n:i for i,n in enumerate(names)}
    helpers=['upperarm_twistCor_02_l','lowerarm_correctiveRoot_l','lowerarm_twist_02_l']
    affected=[ix[n] for n in helpers]
    U,E=ix['upperarm_l'],ix['lowerarm_l']
    pad=ix['thumb_01_side_inn_l']
    component=np.array(after['reference'])
    for j,p in enumerate(parents):
        if p<0:continue
        rot=Q.from_quat(component[p,3:7])
        component[j,:3]=component[p,:3]+rot.apply(component[j,:3]*component[p,7:])
        component[j,3:7]=(rot*Q.from_quat(component[j,3:7])).as_quat()
        component[j,7:]*=component[p,7:]
    pos=component[:,:3];rots=Q.from_quat(component[:,3:7])
    contact=[ix[n+'_l'] for n in ('upperarm','lowerarm','hand','thumb_01','thumb_02','thumb_03','index_03','middle_03','ring_03','pinky_03')]
    for food,key in rows.items():
        def row(src):return next(k for k in src['cases']if k['case']=='unarmed' and k['food']==food)['samples']
        orig=row(before); final=row(after)
        mask=np.asarray([s['weight']>=.999999 for s in final])
        a=np.array([s['world']for s in orig])
        b=np.array([s['world']for s in final])
        diff=np.max(np.abs(a[:,contact]-b[:,contact]))
        w=b[mask]
        upper=Q.from_quat(w[:,U,3:7])*rots[U].inv()
        lower=Q.from_quat(w[:,E,3:7])*rots[E].inv()
        angles=(upper.inv()*lower).as_rotvec()
        maxD,maxR=0.,0.
        for target,alpha in zip(affected,(.30,.35,.85)):
            corr=upper*Q.from_rotvec(angles*alpha)
            d=w[:,E,:3]+corr.apply(pos[target]-pos[E])
            r=corr*rots[target]
            maxD=max(maxD,float(np.max(np.linalg.norm(w[:,target,:3]-d,axis=1))))
            maxR=max(maxR,float(np.degrees(np.max((r.inv()*Q.from_quat(w[:,target,3:7])).magnitude()))))
        offset=Q.from_quat(w[:,parents[pad],3:7]).inv().apply(w[:,pad,:3]-a[mask,pad,:3])
        target=np.array([0.,.1,-.2]if food=='bread'else[0.,0.,0.])
        error=float(np.max(abs(offset-target)))
        check([s['time']for s in orig]==[s['time']for s in final],food)
        check(diff==0 and maxD<.00001 and maxR<.00001 and error<1e-6,(food,diff,maxD,maxR,error))
        key['postPose']=dict(record='2026-10-17 Jason unarmed',samples=len(final),fullBlendSamples=int(mask.sum()),
             helperRotations=helpers,weights=[.3,.35,.85],helperMaxPositionDifferenceCm=maxD,
             helperMaxAngleDifferenceDegrees=maxR,contactBoneDelta=float(diff),thumbPadOffsetCm=target.tolist(),
             thumbPadMaxErrorCm=error)


def compare(job,refs):
    def pin(rel):
        p=ROOT/rel
        refs[p.resolve().as_posix()]=sha(p)
        return p
    def src(rel):return load(pin(rel))
    def package(url):
        check(url.startswith('/Game/'),url)
        return pin('Content/'+url[6:].split('.')[0]+'.uasset')
    def code(rel,*keys):
        lines=pin(rel).read_text(encoding='utf-8-sig').splitlines()
        results={k:[i for i,v in enumerate(lines,1) if k in v] for k in keys}
        check(all(results.values()),(rel,results))
        return dict(file=rel,anchors=results)
    labels={'bread':'Consume.EatBread','baguette_bread':'Consume.EatBaguette'}
    generated=job/NATIVE/'authored.json'
    check(sha(generated)==sha(pin(NATIVE+'authored.json')),'Native motion hash')
    check(load(job/NATIVE/'author-fit.json')==src(NATIVE+'author-fit.json'),'Native solver report')
    authored=load(generated)
    body=src(DATA+'player_body.json')
    recipes=src(DATA+'items.json')
    fps=src(DATA+'potion_use_motion.json')
    check(body['body_mesh']==authored['mesh'] and len(authored['names'])==342,'skeleton')
    check(set(authored['clips'])==set(labels.values()),'clips')
    retarget='SourceAssets/KaitlinPlayer20261023/'
    pairs=src(retarget+'retargeted_assets.json')
    mapping=src(retarget+'retargeted_clips.json')
    recorded=src(retarget+'RuntimeRecipes/player_body_kaitlin.json')
    native=src(NATIVE+'assets-saved.json')
    diag=src(UPPER+'diagnosis.json')
    saved=src(UPPER+'after-saved-poses.json')
    check(src(UPPER+'delivery.json')['targeted_source_and_compressed_animation_check_passed'] and diag['passed'] and all(diag['checks'].values()),'10 October repair')
    grade=src(FINAL+'delivery.json')
    check(not grade['animation_assets_changed'] and not grade['first_person_changed'],'pose revision')
    def picked(name,food):
        return next(x for x in src(FINAL+name+'.json') if x['food']==food and x['case']=='unarmed')
    outputs={}
    for food,key in labels.items():
        clip=authored['clips'][key]
        times=clip['times']
        frame=np.array(clip['frames'],dtype='<f8')
        check(clip['food']==food and times==fps[food]['times'] and times['duration']==recipes[food]['useDuration'],food)
        check(frame.shape==((145 if food=='bread' else 163),342,10) and clip['rate']==60 and np.isfinite(frame).all(),food)
        check(len(frame)-1==round(times['duration']*60),food)
        jason=body['clips'][key]
        kaitlin=body['body_variants']['kaitlin']['clips'][key]
        check(jason==native['clips'][key]==saved[key]['asset'],jason)
        check(kaitlin==pairs[jason]==mapping[key]==recorded['clips'][key],kaitlin)
        check(kaitlin.split('.')[-1]=='K_'+hashlib.sha256(jason.encode()).hexdigest()[:10]+'_'+jason.split('.')[-1],kaitlin)
        check(saved[key]['metrics']==diag['after'][key],food)
        expected={'Contact':times['contact'],'Release':times['drink_end'],'NativeConsumeArm':0.}
        packages={}
        for role,url,bone in [('Jason',jason,b'SKM_Jason_body_Skeleton'),('Kaitlin',kaitlin,b'metahuman_base_skel')]:
            path=package(url)
            raw=path.read_bytes()
            live=read_markers(path)
            check(url.split('.')[0].encode()in raw and bone in raw,url)
            check(abs(live['duration']-times['duration'])<1e-5 and set(expected)==set(live['markers']),url)
            check(all(abs(live['markers'][k]['seconds']-v)<1e-5 for k,v in expected.items()),url)
            if role=='Jason':check(sha(generated).encode()in raw,'SourceHash '+key)
            packages[role]=dict(package=url,sha256=sha(path),skeleton=bone.decode(),**live)
        graph=picked('final_graph_comparison_final',food)
        thumb=picked('thumb_skin_final',food)['sides']['l']['worst']
        check(graph['elbow_folds_after']['l']==0 and thumb[1]==0,food)
        outputs[food]=dict(nativeClip=key,rate=clip['rate'],shape=list(frame.shape),times=times,sourceMatch=True,
             frameDataHash=hashlib.sha256(frame.tobytes()).hexdigest(),motionPackages=packages,
             handMount=clip['food_grip_mount'],contactPoint=clip['contact_point'],
             prop=recipes[food]['world_mesh'],propSHA256=sha(package(recipes[food]['world_mesh'])),
             elbowReceipt=graph,historicalThumbFolds=thumb[1],upperArmBefore=diag['before'][key],upperArmAfter=diag['after'][key])
    helper_edges(src(FINAL+'graph_before.json'),src(FINAL+'graph_final.json'),outputs)
    linked=[
        code('Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.cpp',
             'Consume.EatBread','Consume.EatBaguette','Sample=NativeFood?P','NativeConsumeArm',
             'thumb_01_side_inn_l','FVector(0,.1,-.2)*ConsumeWeight','upperarm_twistCor_02'),
        code('Source/FPSGAME/Characters/FPSBodyConsumePose.inl','CorrectConsumeElbows(Pose)',
             'if(!bConsumeFood||!bConsumeNativeArm)return;','Shares[3]={Side==0?.1f:.3f,Side==0?.5f:bConsumeTwoHands?.8f:.35f,Side==0?.875f:bConsumeTwoHands?.75f:.85f}'),
        code('Source/FPSGAME/Characters/FPSPlayerBodyConsumable.cpp','SM_Bread.SM_Bread','SM_Baguette.SM_Baguette','Bounds.Origin+FVector(0,0,Bounds.BoxExtent.Z)'),
        code('Tools/PlayerBody/save_food_native20261010.py','NativeConsumeArm','SourceHash'),
        code('Tools/PlayerBody/repair_food_upperarm20261010.py','upperarm_l','after-saved-poses')]
    return dict(nativePayloadSHA256=sha(generated),fitSHA256=sha(job/NATIVE/'author-fit.json'),clips=outputs,consumerLines=linked,
       boundaries='Independent 60 Hz local Jason tracks. Kaitlin saved pair mapping, package and timing only. Archived unarmed Jason samples for 20261017 helper corrections, no gameplay or network acceptance.')
