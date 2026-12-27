import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from routes import *
rebind=os.environ['PG_REVIEW_PASS']=='Rebind'
version='Before' if rebind else os.environ['PG_REVIEW_PASS']
out2=review/version
workdir=work2/version
workdir.mkdir(parents=True,exist_ok=True)
# Reuse the original MeshDescription reader. Scope the inputs and outputs to this revision.
reader=previous/'read_arms.py'
exec(compile(reader.read_text(encoding='utf8').split('def poses(rig):')[0],str(reader),'exec'))
work=workdir
root=out2
mo=read((batch/'Before/modular_outfits.json') if version=='Before' else batch/(version+'.json'))
items=mo['items']
motions={rig:clips(rig) for rig in paths}
def poses(rig):
    opt=u.AnimPoseEvaluationOptions()
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
    names=[b['name'] for b in read(work/(rig+'_gauntlets.json'))['bones']]
    output={}
    for ref in motions[rig]:
        driver=source(mo,rig,ref)
        opt.optional_skeletal_mesh=u.load_asset(driver)
        clip=u.load_asset(ref)
        if not clip:raise RuntimeError(ref)
        frames=[]
        for i in range(15):
            t=clip.get_play_length()*i/14
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,t,opt)
            if not frames:
                allowed={str(n) for n in u.AnimPoseExtensions.get_bone_names(pose)}
                selected=[n for n in names if n in allowed]
            frames.append([t,[pack(u.AnimPoseExtensions.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in selected]])
        output[ref]=dict(names=selected,frames=frames,source=driver,profile=rig)
    write(work/(rig+'_anim.json'),output)
    return {ref:len(q['frames']) for ref,q in output.items()}
def run_all():
    report=read(out2/'arms_assets.json') if rebind else {}
    for rig in (['Bow','M4'] if rebind else paths):
        row={kind:info(rig,kind) for kind in ('cuirass','gauntlets')}
        if version=='Before':row['samples']=poses(rig)
        else:
            f=rig+'_anim.json'
            (work/f).write_bytes((work2/'Before'/f).read_bytes())
            row['samples']=read(review/'Before/arms_assets.json')[rig]['samples']
        report[rig]=row
        write(out2/'arms_assets.json',report)
        u.log('R2_ARM '+rig+' '+str(row['samples']))
        gc.collect()
        u.SystemLibrary.collect_garbage()
run_all()
