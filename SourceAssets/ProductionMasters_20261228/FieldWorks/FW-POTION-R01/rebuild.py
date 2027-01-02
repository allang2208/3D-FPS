"""Regenerate the bench and both generations of active ingredients from pinned sources.
Supply a new project Work child, plus the Blender executable. No publishing or rendering.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys

def sha(file):
    with file.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()

def build(index,work,blender,project):
    spec=json.loads(index.read_bytes())
    if work.exists() or work.resolve()!=work or not work.is_relative_to(project/'Work'):
        raise ValueError('Use a fresh physical directory inside Work')
    work.mkdir(parents=True)
    for key,item in spec['inputs'].items():
        parts=Path(key)
        if parts.is_absolute() or '..' in parts.parts:
            raise ValueError(key)
        origin=project/item['relative']
        if not origin.resolve().is_relative_to(project) or sha(origin)!=item['sha256']:
            raise ValueError('Source drift '+str(origin))
        dest=work/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(origin,dest)
        if sha(dest)!=item['sha256']:raise ValueError(dest)
    def launch(script):
        print(script,flush=True)
        with script.with_suffix('.log').open('xb') as log:
            subprocess.run([str(blender),'--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','1','--python',str(script)],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    for label in ('R2','R3'):
        script=work/(label+'.py')
        code=script.read_text('utf-8-sig')
        rebase={'OUT_DIR':'Meshes'}
        if label=='R2':
            rebase.update(THERMO_BLEND='Thermometer.blend',BUILDABLE_BLEND='Buildable.blend')
        lines=code.splitlines()
        for variable,dest in rebase.items():
            n,=[i for i,s in enumerate(lines)if s.startswith(variable+' = Path(')]
            lines[n]=variable+' = Path('+repr(str(work/dest))+')'
        code='\n'.join(lines)+'\n'
        script.write_text(code,'utf-8')
        launch(script)
    for label in ('V3','V4'):
        folder=work/label
        for sub in ('Authored','Export'):(folder/sub).mkdir()
        manifest=folder/'texture_manifest.json'
        doc=json.loads(manifest.read_bytes())
        doc['assets']={k:v for k,v in doc['assets'].items() if k in spec['ingredients'][label]}
        for asset in doc['assets'].values():
            for slot,name in asset['textures'].items():
                file=folder/'Textures'/Path(name).name
                if not file.is_file():raise ValueError(file)
                asset['textures'][slot]=str(file)
        manifest.write_text(json.dumps(doc,ensure_ascii=False),'utf-8')
        script=folder/'Scripts/author_models.py'
        code=script.read_text('utf-8-sig')
        marker='for key,builder in BUILDERS.items():'
        if code.count(marker)!=1:raise ValueError(script)
        code=code.replace(marker,marker+'\n if key not in H.SPEC["assets"]:continue')
        script.write_text(code,'utf-8')
        launch(script)
    return finalize(work)

def finalize(work):
    kit=Path(__file__).resolve().parent
    sys.path.insert(0,str(kit))
    import basis
    patches=json.loads((kit/'basis.json').read_bytes())
    approved=work/'Approved'
    approved.mkdir(exist_ok=False)
    for name,record in patches.items():
        patch=kit/'Basis'/record['file']
        if sha(patch)!=record['sha256']:raise ValueError('Untrusted channel correction')
        basis.restore(work/'Meshes'/(name+'.fbx'),patch,approved/(name+'.fbx'))
    return {str(p.relative_to(work)):sha(p) for p in sorted(work.rglob('*.fbx')) if p.parent.name!='Meshes'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('blender',type=Path)
    opts=parser.parse_args()
    here=Path(__file__).resolve()
    print(json.dumps(build(here.with_name('index.json'),opts.work.absolute(),opts.blender,here.parents[4]),indent=2))
