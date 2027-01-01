"""Independent Blender opens of the editable checkout and reconstructed reference, or final checkout."""
from prepare12 import *
import subprocess
from collections import Counter
blender=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def study(g,mode,label='Trial'):
    task=WORK/g
    root=task/(label+'Check')/'SourceAssets'
    index=load(root/indexfile(g))
    require(load(task/(label+'-repacked.json'))=={k:x['original_stream'] for k,x in index['sources'].items()},'stream hashes')
    if mode=='Rebuilt':
        # Reconstitute every input from this checkout alone. Only path rebasing
        # for local nonpacked images is allowed in the independent comparison copy.
        dest=task/mode/'SourceAssets'
        require(not dest.exists(),dest)
        for dep,row in index['shared'].items():savecopy(root/dep,dest/dep,row['sha256'])
        for rel,spec in index['sources'].items():
            p=dest/rel
            rehydrate(root,rel,spec,p)
            if spec.get('rebase'):
                with p.open('r+b') as f:
                    for at,old,new in spec['rebase']:
                        f.seek(at)
                        require(field(f.read(1024),0,1024)==old,rel)
                        f.seek(at);f.write(new.encode().ljust(1024,b'\0'))
    work=task/mode/'SourceAssets'
    for n,r in index['shared'].items(): require(plain(work/n) and sha(work/n)==r['sha256'],n)
    if mode=='Released':
        require(load(work/indexfile(g))['sources']==index['sources'],g)
        after={}
        for rel,row in index['sources'].items():after[rel]=rehydrate(work,rel,row)
        dump(task/'released-streams.json',after)
    checkpaths=set(index['shared'])|set(index['images'])
    for rel in index['sources']:
        # All file links in the scene were screened at planning. Do not expose
        # production or NAS paths as search locations.
        scene=Scene(work/rel)
        item=parse(scene)
        require(not item['risks'],rel)
        for ref in item['libraries']:
            require(ref.startswith('//'),ref)
            dep=((work/rel).parent/ref[2:]).resolve(strict=True)
            require(dep.relative_to(work).as_posix() in index['sources'][rel]['dependencies'],ref)
        for role,name,ref in item['external']:
            require(ref.startswith('//'),ref)
            loc=((work/rel).parent/ref[2:]).resolve(strict=True)
            require(loc.relative_to(work).as_posix() in checkpaths,(rel,ref))
        if mode!='Rebuilt':require(digest(scene.encoded)==index['sources'][rel]['sha256'],rel)
        del scene
    print(now(),g,mode,'preflight',len(index['sources']),flush=True)
    script=Path(__file__).resolve().parent/'inspect12.py'
    log=task/(mode+'-'+time.strftime('%H%M%S')+'.log')
    with log.open('xb') as out:
        subprocess.run([str(blender),'-b','--factory-startup','--disable-autoexec','-t','3','--python-exit-code','31','--python',str(script),'--',str(task),mode,label],cwd=work,stdout=out,stderr=subprocess.STDOUT,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    data=readresults(task,mode)
    raw=log.read_text(encoding='utf-8',errors='replace')
    issues=[line[:180] for line in raw.splitlines() if any(x in line.lower() for x in ('warning','error','missing file','not found','failed to load'))]
    if issues:print('log review',issues[:4])
    require(set(data)==set(index['sources']),mode)
    for s,a in data.items():
        if 'error' in a:print('hold',s,a['error'][:180])
    require(all('error' not in a for a in data.values()),mode)
    if mode!='TrialCheck' and mode!=label+'Check':
        prev=readresults(task,label+'Check')
        diffs=[]
        for rel,s in data.items():
            for key in s['fingerprints']:
                if s['fingerprints'][key]!=prev[rel]['fingerprints'][key]:diffs.append([rel,key])
            if mode=='Rebuilt':require(s['packed']==prev[rel]['packed']+index['sources'][rel]['images'],rel)
        require(not diffs,diffs[:6])
    require(not issues, 'Review Blender log '+str(log))
    print(now(),g,mode,'cold opens',len(data),'images',sum(v['images'] for v in data.values()),flush=True)
def readresults(root,mode):
    return {v['scene']:v for v in map(json.loads,(root/(mode+'.jsonl')).read_text(encoding='utf8').splitlines())}
if __name__=='__main__':
    for g in sys.argv[3:]:
        if sys.argv[1]=='compare':
            study(g,sys.argv[2]+'Check',sys.argv[2])
            study(g,'Rebuilt',sys.argv[2])
        else:study(g,sys.argv[1],sys.argv[2])
