"""Compare authoring results only after both producing processes have closed."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode=True
LIB=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(LIB/'BASE'))
from stage import BASE, BODY, ROOT, BLENDER, sha, read, emit, require
from export_equivalence import fbx, glb, LIMITS


def scenes(job):
    for side,src in [('1',BASE), ('2',BODY)]:
        folder=job/('ref'+side)
        folder.mkdir()
        for p in sorted(src.glob('*.blend')):
            out=folder/p.name
            shutil.copyfile(p,out)
            require(sha(out)==sha(p),p)
    # Relative V2 label files are supplied to the comparison reader only.
    textures=job/'ref2/TexturesUE'
    textures.mkdir()
    for p in (job/'V2/TexturesUE').glob('*_BC.png'):
        shutil.copyfile(p,textures/p.name)
    script=LIB/'BASE/capture.py'
    cmd=[str(BLENDER),'-b','-t','1','--factory-startup','--disable-autoexec','--offline-mode',
         '--python-exit-code','9','--python',str(script)]
    with (job/'compare-blends.log').open('xb') as log:
        subprocess.run(cmd,cwd=job,stdout=log,stderr=subprocess.STDOUT,check=True,
                       env={**os.environ,'TEMP':str(job/'tmp'),'TMP':str(job/'tmp'),
                            'BLENDER_USER_RESOURCES':str(job/'profile')},
                       creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    return read(job/'profiles.json')


def canonical(profile):
    result={}
    for collection,objects in profile['collections'].items():
        for obj in objects:
            if 'indexedFaceUV' in obj and 'unorderedEdgePairs' in obj:
                for k in ['edges','corners','faces','uvs','slots','smooth']:
                    obj.pop(k)
        result[collection]=objects
    return profile


def manifest(obj):
    if isinstance(obj,dict):
        return {k:manifest(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return list(map(manifest,obj))
    if isinstance(obj,str) and Path(obj).suffix in ('.blend','.fbx'):
        return Path(obj).name
    return obj


def compare(job):
    require(job.resolve()==job and job.parent == ROOT/'Work/PotGeo-01a2cd38',job)
    status=read(job/'authoring.json')
    require(all(item['exitCode']==0 for item in status['executions']),job)
    profiles=scenes(job)
    for side,src,n,ng,nb,name in [
            ('1',BASE,64,8,4,'manifest.json'),('2',BODY,12,0,5,'manifest_v2.json')]:
        local=job/('V'+side)
        label='BASE' if side=='1' else 'BODY'
        state=dict(id='IT-POT-'+label+'-R01',authoring=status,limits=LIMITS,
                   geometry={},fbx={},glb={},textures={},profileSHA=sha(job/'profiles.json'))
        ref=profiles['ref'+side]
        built=profiles['V'+side]
        require(built.keys()==ref.keys() and len(built)==nb,label)
        for filename,item in built.items():
            stored=ref[filename]
            raw=(item==stored)
            require(canonical(item)==canonical(stored),filename)
            state['geometry'][filename]=dict(
                source=sha(src/filename),generated=sha(local/filename),rawFaceOrder=raw,
                objectsByCollection={k:len(v) for k,v in item['collections'].items()},
                images=item['images'],metadata='positions, indexed winding, face UVs, material slots, '
                'shader parameters, anchors, transforms, units, edge pairs, bevel settings')
        original=read(src/name)
        require(manifest(original)==manifest(read(local/name)),name)
        state['manifest']=original
        for ext,expected,fn in [('fbx',n,fbx),('glb',ng,glb)]:
            source_files={p.name:p for p in (src/'Export').glob('*.'+ext)}
            generated_files={p.name:p for p in (local/'Export').glob('*.'+ext)}
            require(source_files.keys()==generated_files.keys() and len(source_files)==expected,ext)
            for key,p in source_files.items():
                state[ext][key]=fn(p,generated_files[key])
        if side=='1':
            for p in (src/'Textures').glob('*.png'):
                require(sha(p)==sha(local/'Textures'/p.name),p)
                state['textures'][p.name]=sha(p)
            require(len(state['textures'])==3,'cork')
        else:
            for pin in read(local/'high_bevel.json')['sources'].values():
                require(pin['sha256']==sha(src/'Export'/pin['formalFile']),pin['formalFile'])
            state['seams']=[line for line in (job/'body.log').read_text(encoding='utf8',errors='replace').splitlines()
                            if line.startswith('BEVEL_SEAM')]
            require(len(state['seams'])==6,'bevel audit')
        state['maxComponentError']={key:max(stat['maxComponentError'].get(key,0)
                                          for ext in ['fbx','glb'] for stat in state[ext].values())
                                   for key in LIMITS}
        state['arrays']=sum(x['arrays']for x in state['fbx'].values())
        state['exact']=sum(x['exact']for x in state['fbx'].values())
        state['passed']=True
        emit(job/(label+'.json'),state)
        print(label,'accepted',len(built),n,ng,state['arrays'],state['exact'],state['maxComponentError'],flush=True)


if __name__=='__main__':
    compare(ROOT/'Work/PotGeo-01a2cd38'/sys.argv[1])
