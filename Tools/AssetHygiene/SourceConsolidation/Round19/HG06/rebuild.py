from pathlib import Path
import json,sys,os,subprocess,shutil,hashlib
R='RSH12ForegripDraw_20261222'
D='DW715_Basilisk_20261219'
dw='SourceAssets/DanWesson715PalmClearance20260915/DanWesson715_PalmClearance_Editable.blend'
sources=['Tools/'+R+'/'+f+'.py' for f in ['author_reverse_holster_r2','export_and_audit_r2','paths']]+['Tools/'+D+'/R2/'+n+'.py' for n in ['game_camera','paths715']]+['Source/FPSGAME/FPSGAMECharacter.h','Source/FPSGAME/FPSGAMECharacterInitialization.cpp','Source/FPSGAME/Characters/FPSPlayerBodyCamera.cpp','Config/DefaultEngine.ini',dw,'SourceAssets/M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs/Manny/RIG_UE5_Manny.blend']
donor=[D+'/R2/'+n+'.npz' for n in ['Actions/draw','Actions/holster','Calibration/target']]
refs=[R+'/R2/'+n for n in ['Timeline.json','RSH12_ForegripDraw_R2.blend']]
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def rebuild(project,weapons,out,blender,overlay=None):
    out.mkdir(parents=True,exist_ok=False)
    a=out/'ArtProduction/SourceAssets/Weapons'
    tool=out/'Tools'/R
    m={}
    for base,staged,files in [(project,out,sources),(weapons,a,donor)]:
        for f in files:
            src=base/f
            if overlay and base==project and (overlay/f).is_file() and Path(f).name in ('author_reverse_holster_r2.py','export_and_audit_r2.py'):
                src=overlay/f
            dst=staged/f
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dst)
            m[f]=sha(dst)
    # Both readers take the approved calibration from this isolated R2 input.
    with (tool/'paths.py').open('a',encoding='utf8') as h:
        h.write("\nproduction=project/'ArtProduction'\nr2_assets=production/'SourceAssets'/'Weapons'/'DW715_Basilisk_20261219'/'R2'\n")
    # Both current readers use the official R2 calibration directly.
    cal=a/donor[2]
    assert cal.is_file()
    assert not (out/'Work'/D/'R2/target.npz').exists()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',FPS_ART_PRODUCTION=str(out/'ArtProduction'))
    subprocess.run([sys.executable,'-E','-B',tool/'author_reverse_holster_r2.py'],env=env,cwd=out,check=True)
    metrics=json.loads((a/refs[0]).read_text())
    prev=json.loads((weapons/refs[0]).read_text())
    diff={k:[prev.get(k),metrics.get(k)] for k in set(prev)|set(metrics) if k!='source_holster' and prev.get(k)!=metrics.get(k)}
    # Only the export section, no gameplay, review images or original script's separate audit.
    text=(tool/'export_and_audit_r2.py').read_text(encoding='utf-8-sig').splitlines(True)
    end=next(i+1 for i,x in enumerate(text) if x.startswith("(work_r2 / 'curves.json').write_text"))
    export=tool/'export_only.py'
    export.write_text(''.join(text[:end])+'\n'+Path(__file__).with_name('compare.inc').read_text(),encoding='utf8')
    subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',export,'--',weapons/refs[1]],cwd=out,env=env,check=True)
    rec=dict(comparison=json.loads((out/'comparison.json').read_text()),reference=sha(weapons/refs[1]),inputs=m,timeline=metrics,changes=diff,outputs={str(p.relative_to(out)):sha(p) for d in [a/R,out/'Work'/R] for p in d.rglob('*') if p.is_file()})
    (out/'evidence.json').write_text(json.dumps(rec,indent=2))
if __name__=='__main__':
    rebuild(*[Path(x).resolve() for x in sys.argv[1:]])
