"""Use the selected mixed single-action prints, excluding comparison-only layers."""
from pathlib import Path
import argparse,hashlib,shutil,json
import soundfile as sf

ROOT = "PriestessGuardSet20261222"
BATCH = "AudioR2_20261229"
PACKAGE = "/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Audio/R2"
CUES = "Idle Alert IdleToWalk WalkToRun RunToWalk WalkToIdle StepBack Walk1 Walk2 Walk3 Walk4 Run1 Run2 Run3 Run4 Thrust Sweep Chop ChargeThrust Whirlwind ThrustHit SweepHit ChopHit ChargeHit SpinHit1 SpinHit2 HitA HitB HitToStun StunIn Stun StunOut StunToDown Knockdown GetUp Death DeathDown Drop DropDown".split()
sha = lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def release(base):
    source=base/"ArtProduction/SourceAssets/Characters"/ROOT/"Audio"
    src=source/"Attack_R2_20261229"
    out=source/BATCH
    dst=out/"FinalMasters"
    dst.mkdir(exist_ok=True,parents=True)
    (base/"ArtProduction"/ROOT/"Stage5Lord"/BATCH).mkdir(exist_ok=True,parents=True)
    timeline=json.loads((src/"timeline.json").read_bytes())
    groups=timeline["picks"]
    contact=dict(ThrustHit="Thrust",SweepHit="Sweep",ChopHit="Chop",ChargeHit="ChargeThrust",
                 SpinHit1="Whirlwind",SpinHit2="Whirlwind")
    items=[];records=[]
    for cue in CUES:
        group=groups.get(contact.get(cue,cue),"A")
        f=src/"Candidates"/group/(group+"_"+cue+".wav")
        name="SW_PG_"+cue
        target=dst/(name+".wav")
        if target.exists() and sha(target)!=sha(f):
            raise FileExistsError(target)
        if not target.exists():shutil.copyfile(f,target)
        info=sf.info(target)
        loop=cue in ("Idle","Stun")
        items.append(dict(asset_name=name,destination_path=PACKAGE,wav_path=target.as_posix(),looping=loop,
                      compression_type="PCM",loading_behavior="FORCE_INLINE",source_provenance=f.relative_to(source).as_posix()))
        records.append(dict(cue=cue,source=f.relative_to(source).as_posix(),frames=info.frames,rate=info.samplerate,
                            loop=loop,sha256=sha(target),package=PACKAGE+"/"+name))
    p=dict(batch=BATCH,selection=groups,role_mapping=records,recipe=sha(Path(__file__)),parent_sha256=sha(src/"provenance.json"),
           parent="Attack_R2_20261229/provenance.json",timing="Attack_R2_20261229/motion.json",
           body="Audition_R1_20261229/mix.json",armor="SourceAssets/HeavyArmorFoley20261201/Masters",
           notes="Exact selected PCM24. R2 group A also stores all shared cues. Do not layer wind or armour solos again.")
    for filename,data in [("provenance",p),("import_spec",dict(sounds=items))]:
        (out/(filename+".json")).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")
    print(len(items),"masters",groups,dst)
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--data-root",type=Path,required=True)
    release(ap.parse_args().data_root.resolve())
