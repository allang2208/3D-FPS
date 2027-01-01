"""Compare the withheld three stock review files against the archive on the same dependencies."""
if __name__=='__main__' and '--' in __import__('sys').argv:
    import bpy,json,sys
    from pathlib import Path
    base=Path(sys.argv[-1])
    data=json.loads((base/'Reviews.json').read_bytes())
    def review(p):
        err=''
        try:bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
        except RuntimeError as e:err=str(e)
        def label(x):return x.name if x else ''
        return dict(error=err,collections={x.name:dict(users=x.users,children=sorted(t.name for t in x.children),
                    parentRoot=label(x.override_library.hierarchy_root) if x.override_library else '',
                    reference=label(x.override_library.reference) if x.override_library else '') for x in bpy.data.collections},
                    objects={x.name:[label(x.parent),label(x.override_library.hierarchy_root) if x.override_library else '',label(x.override_library.reference) if x.override_library else ''] for x in bpy.data.objects},
                    scenes={x.name:sorted(t.name for t in x.collection.children)for x in bpy.data.scenes},
                    libraries=sorted((l.filepath,l.is_missing) for l in bpy.data.libraries))
    repeat='LocalReview' in sys.argv
    with (base/('ReviewLocal.jsonl' if repeat else 'Reviews.jsonl')).open('x',encoding='utf8') as f:
        for rel in data:
            for label0 in [('ControlLocal' if repeat else 'Control'),'TrialCheck']:
                state=review(base/label0/'SourceAssets'/rel)
                f.write(json.dumps([rel,label0,state],ensure_ascii=False)+'\n');f.flush()
else:
    from cold9 import *
    if __name__=='__main__':
        g='Furniture';task=WORK/g
        check=task/'TrialCheck'/'SourceAssets';out=task/'Control'/'SourceAssets'
        manifest=originals(g)
        idx=load(check/indexfile(g))
        if 'LocalReview' in sys.argv:
            local=task/'ControlLocal'/'SourceAssets'
            for dep,row in idx['shared'].items():savecopy(check/dep,local/dep,row['sha256'])
            for rel in sorted(REVIEWS):
                s=Scene(out/rel);raw=bytearray(s.raw)
                row=idx['sources'][rel]
                require(digest(raw)==row['original_stream'],rel)
                for at,old,new in row.get('rebase',[]):
                    require(field(raw,at,1024)==old and new.startswith('//'),old)
                    raw[at:at+1024]=new.encode().ljust(1024,b'\0')
                dest=local/rel;dest.parent.mkdir(exist_ok=True,parents=True)
                with dest.open('xb') as f:f.write(raw)
                del s,raw
            with (task/'ReviewLocal.log').open('xb') as log:
                subprocess.run([str(blender),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python',str(Path(__file__).resolve()),'--','LocalReview',str(task)],cwd=local,stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            result={(r,k):v for r,k,v in map(json.loads,(task/'ReviewLocal.jsonl').read_text(encoding='utf8').splitlines())}
            for rel in sorted(REVIEWS):
                ctrl=result[rel,'ControlLocal']
                require(ctrl==result[rel,'TrialCheck'] and 'Missing library override hierarchy root data' in ctrl['error'],rel)
                print(rel,'isolated control: same override failure')
            sys.exit(0)
        dump(task/'Reviews.json',sorted(REVIEWS))
        for dep,row in idx['shared'].items():savecopy(check/dep,out/dep,row['sha256'])
        with zipfile.ZipFile(NAS/g/'Originals.zip') as z:
            for rel in sorted(REVIEWS):
                dest=out/rel
                dest.parent.mkdir(exist_ok=True,parents=True)
                with z.open(rel) as a,dest.open('xb') as b:shutil.copyfileobj(a,b)
                require(sha(dest)==manifest[rel]['sha256']==idx['sources'][rel]['original'],rel)
        with (task/'Reviews.log').open('xb') as log:
            subprocess.run([str(blender),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python',str(Path(__file__).resolve()),'--',str(task)],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        results={(r,k):v for r,k,v in map(json.loads,(task/'Reviews.jsonl').read_text(encoding='utf8').splitlines())}
        for rel in sorted(REVIEWS):
            control=results[rel,'Control'];candidate=results[rel,'TrialCheck']
            print(rel,'same',control==candidate, 'identical fields',[k for k in control if control[k]==candidate[k]])
            require('Missing library override hierarchy root data' in control['error'] and control['error']==candidate['error'],rel)
