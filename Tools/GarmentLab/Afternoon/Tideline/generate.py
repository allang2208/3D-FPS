"""Local SOMA inbetweens between our own measured, directed phase anchors."""
import os,sys,time,json
from pathlib import Path
import numpy as np
from directions import NAMES,STYLES
folder=Path(os.environ['TIDE_SRC'])
proj=Path(os.environ['TIDE_PROJECT'])
engine_root=Path(os.environ['MOTIONBRICKS_ROOT'])
os.chdir(engine_root)
sys.path[:0]=[str(engine_root),str(proj/'Tools/MotionPipeline'),str(proj/'Tools/Monsters/ChainWatcher')]
# Only the generic analytic SOMA rotation/basis helpers are used from the local workflow.
import step6_generate_lantern_whip_motionbricks as som
from motionbricks.model.soma.engine import MotionBricksSOMAEngine
from motionbricks.model.soma.contract import SOMA_N1_FP16_ONNX_PATH
from motionbricks.model.contract import MODEL_POSES_PER_TOKEN,MODEL_SAMPLE_RATE
from motionbricks.inference.builder import TensorRTBuildOptions
from motionbricks.model.config import MotionBricksInferenceConfig
import motionbricks_bridge as mb
import warp as wp
wp.init();wp.set_device('cuda:0')
sk=mb._load_soma_skeleton()
builder=som.SOMAPoseBuilder(sk)
def construct(g,i):
    a=g['directions'][i]
    lookup={k:j for j,k in enumerate(g['names'].tolist())};p=g['positions'][i]
    def D(k,j):
        vec=p[lookup[j]]-p[lookup[k]]
        return vec[[0,2,1]]/np.linalg.norm(vec)
    spec={'hips_ypr':(-a[3]-22.,2.,0.),'chest_ypr':(-a[4]-22.,a[5]+4.,-a[6]),'head_ypr':(-a[7]-4.,-a[8],-a[9]),
       'root_xz':tuple(p[lookup['pelvis'],:2]/100.),
       'l_foot_yaw':-11.-float(np.clip((g['keys'][i]-g['foot'][0])/(g['foot'][1]-g['foot'][0]),0.,1.))*g['foot'][4],
       'r_foot_yaw':-27.}
    for h in ('l','r'):
        spec[h+'_upper']=D('upperarm_'+h,'lowerarm_'+h)
        spec[h+'_lower']=D('lowerarm_'+h,'hand_'+h)
        spec[h+'_thigh']=D('thigh_'+h,'calf_'+h)
        spec[h+'_shin']=D('calf_'+h,'foot_'+h)
        vec=spec[h+'_lower']-.75*spec[h+'_upper']
        spec[h+'_pole']=tuple(vec/np.linalg.norm(vec))
    return som.build_world_combat_pose(builder,spec)
def run():
    cand=folder/'Candidates'
    results=[]
    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH,build_options=TensorRTBuildOptions(enable_fp16=True)) as engine, wp.ScopedStream(engine.stream):
        ctx=engine.create_input(sk);target=engine.create_input(sk);output=engine.create_output(sk)
        for i in range(4):
            g=np.load(folder/'Guides'/f'g{i}.npz')
            anchors=[construct(g,j) for j in range(len(g['keys']))]
            poses=[];contacts=[];ranges=[];timing=[]
            history=np.repeat(anchors[0][None,:,:],MODEL_POSES_PER_TOKEN,axis=0).copy()
            for j,A in enumerate(anchors[1:]):
                first=time.perf_counter()
                cw=wp.array(history,dtype=wp.transform,device='cuda:0')
                tw=wp.array(A[None,:,:],dtype=wp.transform,device='cuda:0')
                ctx.update_from_poses(cw,stream=engine.stream)
                target.update_from_poses(tw,stream=engine.stream)
                engine.generate_animation(ctx,target,output,config=MotionBricksInferenceConfig(allowed_token_counts=(6,),correct_generated_diff=True))
                engine.synchronize()
                count=int(output.num_frames)
                history=output.poses[count-MODEL_POSES_PER_TOKEN:count].numpy().copy()
                segment=output.poses[:count].numpy().copy()
                fc=output.foot_contacts[:count].numpy().copy()
                ranges.append([sum(map(len,poses)),count]);poses.append(segment);contacts.append(fc)
                timing.append(round((time.perf_counter()-first)*1000,2))
            body=np.concatenate(poses);fc=np.concatenate(contacts)
            aa,tr,joints,err=mb.soma_local_poses_to_smplh22(body,sk)
            stem='Tide_v%02d'%(i+1)
            np.savez_compressed(cand/(stem+'_source.npz'),poses=aa,trans=tr,joints3d=joints,foot_contacts=fc,
                     fps=float(MODEL_SAMPLE_RATE),soma=body,segments=ranges,target_frames=g['keys'],joint_names=np.asarray(mb.SMPLH_BODY_NAMES))
            mb.export_smplh_bvh(aa,tr,cand/(stem+'_source.bvh'),fps=MODEL_SAMPLE_RATE)
            results.append(dict(name=stem,title=NAMES[i],design=STYLES[i],key_frames=g['keys'].tolist(),
                 engine_ms=timing,model_samples=mb.compute_metrics(joints,MODEL_SAMPLE_RATE),source=stem+'_source.npz',roundtrip=float(err)))
            print(stem,ranges,timing,flush=True)
    (folder/'provenance.json').write_text(json.dumps(dict(engine='MotionBricks SOMA FP16 / TensorRT',commercial_clean=True,
        eval_bvh_used=[],reference='R15 in-game idle and hand samples from Carry05, authored constraints and original choreography',
        candidates=results,rate=60,frames=144,phase='Candidate directions, not runtime animation assets',
        source_note='SOMA segments have their native model duration. Timing and physical contact are applied in the candidate tracks.'),ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':run()
