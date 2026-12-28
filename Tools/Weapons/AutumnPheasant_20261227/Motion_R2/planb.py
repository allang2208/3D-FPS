"""Reuse the checked-in Super90 hand solver on the established AP R4 grip and right-arm clock."""
from paths import *
import shutil,ast,hashlib
shutil.copyfile(OLD/'source.json',WORK/'source.json')
from solve import *
# Load JUST the pure left-arm planning function, without running any Super90 production entry point.
file=PROJ/'Tools/Super90_MW22_20261222/build_super90_tracks.py'
program=file.read_text(encoding='utf8')
node=next(q for q in ast.parse(program).body if isinstance(q,ast.FunctionDef) and q.name=='build_plan_b_super_sprint')
func=ast.get_source_segment(program,node)
exec(compile(ast.Module(body=[node],type_ignores=[]),str(file),'exec'))
cfg=json.loads((OLD/'config.json').read_text(encoding='utf8'))
cfg['clips']=[r for r in cfg['clips'] if r[0] not in ('melee_miss_03','melee_hit_03')]
(WORK/'config.json').write_text(json.dumps(cfg,ensure_ascii=False),encoding='utf8')
for key,title in cfg['clips']:
    for ext in ('npz','json'):
        fname=key+'.'+ext
        shutil.copyfile(OLD/'Takes'/fname,WORK/'Takes'/fname)
shutil.copyfile(OLD/'Master/Grip.json',FINAL/'Grip.json')
keys=['super_sprint_in','super_sprint_loop','super_sprint_out']
scale=cfg['scale'];flip=F_FLIP
point=np.array(json.loads((ART/HERE.parent.name/'R4/Rig.json').read_text())['points']['tag_sling'])*scale
def read(k):return dict(np.load(OLD/'Takes'/(k+'.npz')))
def local(data):
    # AP tracks are skin-space deformation deltas. Restore centimetre Manny component frames.
    T=len(data['hands'])
    world=np.broadcast_to(G_REF,(T,*G_REF.shape)).copy()
    for j,name in enumerate(V9_BONES):
        a=flip@data['hands'][:,j]@flip
        a[:,:3,3]*=100.
        world[:,UE_IDX[name]]=a@G_REF[UE_IDX[name]]
    g=data['gun'].astype('d')
    g[:,:3,3]=(g[:,:3,3]+g[:,:3,:3]@point)*100
    g[:,:3,:3]*=100.
    world[:,UE_IDX['WPN_root']]=flip@g@flip
    L=world.copy()
    for i,parent in enumerate(UE_PARS):
        if parent>=0:L[:,i]=np.linalg.inv(world[:,parent])@world[:,i]
    return L
clips={k:read(k) for k in keys}
idle=read('idle')
actions,stats,phase=build_plan_b_super_sprint(local(idle)[0],*(local(clips[k]) for k in keys))
left=[i for i,n in enumerate(V9_BONES) if n.endswith('_l')]
def arm_data(k):
    G=fk_ue(actions[k])
    h=clips[k]['hands'].copy()
    for j in left:
        bi=UE_IDX[V9_BONES[j]]
        delta=G[:,bi]@np.linalg.inv(G_REF[bi])
        delta[:,:3,3]/=100
        h[:,j]=flip@delta@flip
    return h
poses={k:arm_data(k) for k in keys}
enter,loop,leave=[poses[k] for k in keys]
# Match existing R4 grip precisely at both ends and reuse the identical stride phase at the wraps.
enter[0,left]=idle['hands'][0,left]
leave[-1,left]=idle['hands'][0,left]
enter[-1,left]=loop[0,left]
loop[-1,left]=loop[0,left]
leave[0,left]=loop[0,left]
for k in keys:
    clips[k]['hands']=poses[k]
    np.savez(WORK/'Takes'/(k+'.npz'),**clips[k])
info=dict(source=str(file.relative_to(PROJ)),function=node.name,sha256=hashlib.sha256(func.encode()).hexdigest(),phase=phase,
          cycle_stats=stats,left_bones=[V9_BONES[j] for j in left],clips=len(cfg['clips']))
(FINAL/'PlanB.json').write_text(json.dumps(info,indent=2))
print(len(left),stats,phase,len(cfg['clips']))
