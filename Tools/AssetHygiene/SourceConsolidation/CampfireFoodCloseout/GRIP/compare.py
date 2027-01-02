"""Compare generated channels only after the isolated worker has completed."""
from pathlib import Path
import hashlib,json,re,struct,sys
import numpy as np
from scipy.spatial.transform import Rotation as Q
from rebuild import ROOT,DATA,LAMB,BREAD,HERE,check,load,sha

def package(url):
    check(url.startswith('/Game/'),url)
    return ROOT/'Content'/(url[6:].split('.')[0]+'.uasset')

def ref(path):
    return dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path),bytes=path.stat().st_size)

def source(path,terms):
    file=ROOT/'Source/FPSGAME'/path
    lines=file.read_text(encoding='utf-8-sig').splitlines()
    found={k:[i for i,l in enumerate(lines,1)if k in l]for k in terms}
    check(all(found.values()),(path,found))
    return dict(**ref(file),bindings=found)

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

def clips(job,body):
    out={}
    single=load(job/BREAD/'authored.json')
    master=load(ROOT/BREAD/'authored.json')
    duo=load(job/LAMB/'authored_body.json')
    check(single['names']==master['names']==duo['names']and len(duo['names'])==342,'native skeleton')
    check(single['mesh']==master['mesh']==duo['mesh']==body['body_mesh'],'body')
    check(single['clips']['Consume.EatBread']==master['clips']['Consume.EatBread'],'EatBread revision')
    check(duo==load(ROOT/LAMB/'authored_body.json'),'two-hand revision')
    fit=load(job/BREAD/'author-fit.json')
    check(fit['bread']==load(ROOT/BREAD/'author-fit.json')['bread'],'one-hand FK fit')
    check(load(job/LAMB/'body_fit.json')==load(ROOT/LAMB/'body_fit.json'),'two-hand FK fit')
    check(load(ROOT/'SourceAssets/ThirdPersonFoodUpperarmFix20261010/delivery.json')['targeted_source_and_compressed_animation_check_passed'],'upperarm revision')
    receipts={'Consume.EatBread':load(ROOT/BREAD/'assets-saved.json')['clips']['Consume.EatBread'],
              'Consume.EatLargeLamb':load(ROOT/LAMB/'import_receipt.json')['asset']}
    for key,clip,expected in [('Consume.EatBread',single['clips']['Consume.EatBread'],145),('Consume.EatLargeLamb',duo,361)]:
        frames=np.array(clip['frames'])
        check(frames.shape==(expected,342,10)and clip['rate']==60 and np.isfinite(frames).all(),key)
        times=clip['times']
        check(abs((expected-1)/60-times['duration'])<1.e-6,key)
        jason=body['clips'][key];kaitlin=body['body_variants']['kaitlin']['clips'][key]
        check(jason==receipts[key],key)
        check(kaitlin.split('.')[-1]=='K_'+hashlib.sha256(jason.encode()).hexdigest()[:10]+'_'+jason.split('.')[-1],key)
        markers={'Contact':times['contact'],'Release':times['drink_end'],'NativeConsumeArm':0.}
        if key=='Consume.EatLargeLamb':markers['NativeTwoHandConsume']=0.
        packages={}
        for role,path in [('jason',jason),('kaitlin',kaitlin)]:
            p=package(path);live=read_markers(p)
            check(abs(live['duration']-times['duration'])<1e-5 and set(markers)==set(live['markers']),(path,live))
            check(all(abs(live['markers'][k]['seconds']-v)<1.e-5 for k,v in markers.items()),path)
            packages[role]=dict(**ref(p),**live,asset=path)
        out[key]=dict(packages=packages,shape=list(frames.shape),rate=clip['rate'],times=times,
                      float64SHA256=hashlib.sha256(frames.astype('<f8').tobytes()).hexdigest(),
                      frameValuesExact=True,markerTargetSeconds=markers,
                      mounts=clip.get('mounts',clip.get('food_grip_mount')))
    return out

def channels(job,assets):
    current=load(ROOT/DATA/'potion_use_motion.json')
    recipes=load(ROOT/DATA/'campfire-recipes.json')['recipes']
    family=load(job/'Frames/index.json')
    rows={r['output']['item']:r for r in recipes}
    check(len(family)==len(rows)==6 and set(rows)==set(x['item'] for x in family),'six branches')
    check(current['roasted_large_lamb']==load(ROOT/LAMB/'fps_motion.json'),'active exit profile')
    v8=load(ROOT/'SourceAssets/LambGripV8_20261017/candidate_motion.json')
    updated=current['roasted_large_lamb']
    check({k for k,v in updated.items()if v8.get(k)!=v}=={'authoring','keys'},'thumb revision')
    out={}
    for row in family:
        food=row['item'];r=rows[food];profile=current[food]
        t=profile['times'];duration=t['duration']
        both=food=='roasted_large_lamb'
        key='Consume.EatLargeLamb'if both else 'Consume.EatBread'
        check(row['profile']==food==r['presentation']['motionProfile'] and
              row['cooked']==r['presentation']['cookedMesh'] and row['native']==key,food)
        check(both==bool(profile.get('two_handed',False)) and both!=row['postBiteCorrection'],food)
        mesh=package(row['cooked'])
        check(mesh.is_file(),mesh)
        with np.load(job/'Frames'/(food+'.npz'),allow_pickle=False)as f:
            check(all(np.isfinite(arr).all() for arr in f.values()),food)
            grid=f['seconds']
            check(len(grid)==row['sampleCount']and grid[0]==0 and grid[-1]==duration and np.all(np.diff(grid)>0),food)
            check(set(np.round([k['time']for k in profile['keys']],9))<=set(grid),food)
            check(grid[row['contact']]==t['contact']and grid[row['release']]==t['release'],food)
            check(np.max(abs(grid/duration*assets[key]['times']['duration']-f['native_clip_seconds']))<1e-8,food)
            check(np.isclose(f['closure'][row['contact']],1.)and np.isclose(f['arm_layer'][-1],0.),food)
            obj=Q.from_quat(f['food_xyzw'])
            def gap(a,b):return float(np.max(np.linalg.norm(a-b,axis=1)))
            error={'bite':gap(f['food_cm']+obj.apply(profile['bite_in_object']),f['bite_cm'])}
            check(set(row['mounts'])==({'left','right'} if both else {'left'}),food)
            for hand,mount in row['mounts'].items():
                prefix='right_'if hand=='right'else''
                gr=profile[prefix+'grip_in_object'];palm=profile[prefix+'grip_in_palm']
                check(gr==mount['point']and palm==mount['palmOffset'],food)
                error[hand]=gap(f[hand+'_palm_cm']+Q.from_quat(f[hand+'_palm_xyzw']).apply(palm), f['food_cm']+obj.apply(gr))
                fingers=profile[prefix+'digits'];check(len(fingers)==5,food)
                for digit,pose in fingers.items():
                    stem=hand+'_'+digit
                    if 'local_rotations'in pose:
                        q=Q.from_quat(f[stem+'_local_xyzw'][row['contact']])
                        check(float(np.max((q*Q.from_quat(pose['local_rotations']).inv()).magnitude()))<1e-8,food)
                    else:
                        flux=f[stem+'_spread_flex_deg'][row['contact']]
                        check(np.allclose(flux[:,1],pose['flex']) and np.allclose(flux[:,0],np.array(pose['spread'])*(-1 if prefix else 1)),food)
            check(max(error.values())<1e-8,error)
            check(np.max(abs(f['body_bite_offset_cm'][row['contact']]))==0,food)
            check(both==bool(np.all(f['body_bite_offset_cm']==0)),food)
            check(np.isclose(f['body_bite_blend'][row['contact']],1.),food)
            fingerprints={k:hashlib.sha256(f[k].astype('<f8').tobytes()).hexdigest()for k in f.files}
            timings={k:round(v*duration/assets[key]['times']['duration'],8) for k,v in assets[key]['markerTargetSeconds'].items()}
            out[food]=dict(**row,mesh=ref(mesh),intrinsicTimes=t,
                clipMarkerTimesAtNormalSpeed=timings,maxAnalyticalMountErrorsCm=error,channels=fingerprints,
                biteAtContact=f['bite_cm'][row['contact']].tolist(),profileAuthor=profile.get('authoring'),
                gripClockRelease=t['release'],clipReleaseMarksBiteEnd=timings['Release'])
    return out

def compare(job):
    body=load(ROOT/DATA/'player_body.json')
    result=clips(job,body)
    return dict(clips=result,foods=channels(job,result),
        connected=[source('Items/FPSPotionUseComponent.cpp',['Food.MotionProfile','CookedFoodMotions.Find(Definition)','Motion.PrepareFirstPersonFood','Object.TransformPosition(Motion.RightObjectGrip)','CookedFoodMeshes.FindRef(Definition)']),
            source('Items/PotionUseMotion.cpp',['Motion::PrepareFirstPersonFood','BiteFromGrip','ContactBite','CubicInterp','ObjectGripPoint()','FingerClosure']),
            source('Items/PotionArmPose.cpp',['SampleLocalRotation','DesiredPalm']),
            source('Characters/FPSPlayerBodyConsumable.cpp',['Food->CookedMesh','!Food->bTwoHanded','CookedFoodTrajectory']),
            source('Characters/FPSPlayerBodyAnimInstance.cpp',['Consume.EatBread','Consume.EatLargeLamb','Sample=NativeFood?P','ConsumeBiteOffset=FVector(-Offset.Y','NativeTwoHandConsume'])],
        sourceRevision=ref(ROOT/'SourceAssets/ThirdPersonFoodUpperarmFix20261010/delivery.json'),
        supportRevision=ref(ROOT/'SourceAssets/LambGripV8_20261017/candidate_motion.json'),
        limit='Recipe-based targets before IK and collision. No render. No retargeting; both saved UE packages and marker times checked. Native Release ends the bite, not prop visibility.')
