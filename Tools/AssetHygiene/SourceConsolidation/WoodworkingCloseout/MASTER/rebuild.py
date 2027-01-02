"""Rebuild the master chain without older work copies, maps, UE, or recovery archives."""
from pathlib import Path as P
import sys,hashlib,os,re,subprocess,shutil,json,datetime,zipfile
here=P(__file__).resolve().parent
root=here.parents[4]
src=root/'SourceAssets'
v2,v4,v5,v6,cr=[src/k for k in ['WoodworkingBenchV2','WoodworkingBenchV4','WoodworkingBenchV5Clean20261012','WoodworkingBenchV6Controls20261013','WoodworkingCrystalBench']]
blender=P('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def need(c,detail):
    if not c:raise ValueError(detail)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=2)
def rel(p):return p.relative_to(root).as_posix()
def supply():
    paths=[v4/'GameReady/WoodworkingBench_GameReady.blend',v4/'ProductionRecords/blend_inspection.json',v4/'GameReady/game_manifest.json',
           v5/'rearrange.py',v6/'refine.py',cr/'author.py']
    return paths+sorted((v2/'Input').glob('*.zip'))
def assemble(stage,batch):
    need(stage in ('trial','official') and re.fullmatch('[a-zA-Z0-9_-]{1,40}',batch),'stage and name')
    run=root/'Work/WoodOrigin-01a2cd38'/batch
    need(run.resolve()==run and not run.exists(),run)
    area=run/'isolated'
    pin=read(here/'inputs.json')
    need(pin['authors']=={rel(p):sha(p)for p in supply()},'Authoring version changed')
    inputs={};tools={rel(p):sha(p)for p in [here/'inputs.json',here/'rebuild.py']}
    for p in supply():
        inputs[p.as_posix()]=sha(p)
        target=area/rel(p)
        target.parent.mkdir(parents=True,exist_ok=True)
        if p.name in ['rearrange.py','refine.py']:
            text=p.read_text(encoding='utf-8-sig')
            needle="Path('D:/FPS3D/FPSGAME')"
            need(text.count(needle)==1,p)
            target.write_text(text.replace(needle,'Path(__file__).resolve().parents[2]'),encoding='utf8')
        else:
            shutil.copyfile(p,target)
            need(sha(p)==sha(target),p)
    # The intake directory is named V2, but the retained payload is the V4 core.
    original=area/rel(v4)/'Source'
    members={}
    for p in sorted((area/rel(v2)/'Input').glob('*.zip')):
        with zipfile.ZipFile(p)as z:
            for item in z.infolist():
                q=original/item.filename
                need(q.resolve().is_relative_to(original) and not q.exists(),item.filename)
                if item.is_dir():continue
                q.parent.mkdir(parents=True,exist_ok=True)
                with z.open(item)as a,q.open('xb')as b:shutil.copyfileobj(a,b)
                members[item.filename]=sha(q)
    need(len(members)==34 and read(original/'WoodworkingBench/v4_manifest.json')['version']==4,'V4 intake')
    env=os.environ.copy()
    temp=area/'tmp';temp.mkdir()
    for k in ['TMP','TEMP','TMPDIR','BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS']:env[k]=str(temp)
    env['PYTHONDONTWRITEBYTECODE']='1'
    commands=[]
    def author(name,script,master=None):
        d=area/rel(script)
        (d.parent/'GameReady').mkdir(exist_ok=True)
        args=[str(blender),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','4']
        if master:args.append(str(area/rel(master)))
        args+=['--python-exit-code','2','-P',str(d)]
        with (run/(name+'.log')).open('xb')as log:
            subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,cwd=area)
        commands.append(dict(stage=name,program=rel(script),stagedSHA256=sha(d),log=sha(run/(name+'.log'))))
        print(stage,name,'done',flush=True)
    author('V5',v5/'rearrange.py',v4/'GameReady/WoodworkingBench_GameReady.blend')
    author('V6',v6/'refine.py',v5/'GameReady/WoodworkingBench_CleanLayout.blend')
    author('Crystal',cr/'author.py')
    return run,area,commands,members,inputs,tools
def run(stage,batch):
    import importlib.util
    path=here.parent/'MODEL/rebuild.py'
    plug=importlib.util.spec_from_file_location('wdmodel',path)
    model=importlib.util.module_from_spec(plug);plug.loader.exec_module(model)
    folder,area,commands,members,inputs,tools=assemble(stage,batch)
    for p in [path,model.FBX/'compare.py',model.LIB/'blocks.py',model.LIB/'mesh_layers.py']:
        tools[rel(p)]=sha(p)
    def pin(p):
        inputs[p.resolve().as_posix()]=sha(p)
        return p
    for f,h in members.items():need(sha(pin(v4/'Source'/f))==h,f)
    # Compare the original V2 branch separately. The similarly named intake
    # archives contain V4 and cannot be used to overwrite the older project.
    legacy={p.relative_to(v2).as_posix():sha(pin(p))for p in (v2/'Source').rglob('*')if p.is_file()}
    need(legacy['Source/WoodworkingBench/WoodworkingBench_Editable.blend']!=members['WoodworkingBench/WoodworkingBench_Editable.blend'],'legacy identity')
    audits={}
    for v in [v5,v6,cr]:
        p=pin(v/('geometry-export.json'if v==cr else 'layout_manifest.json'))
        saved=read(p)
        rebuilt=read(area/rel(p))
        need(rebuilt['blade_pivot_cm']==[86.5,0,88.8],v.name)
        diffs={}
        for old,fresh in zip(saved['meshes'],rebuilt['meshes'],strict=True):
            if v==cr and fresh['name']=='SM_WoodworkingSawBlade':
                need(fresh.pop('shared') and fresh.pop('source_dir')==rel(v6/'GameReady'),fresh)
            if v==v6 and old!=fresh:
                # Only the unpublished historical LOD2 reduction can differ
                # by one face. It is not an input to the crystal-drive parts.
                prev=old['lod_triangles'];new=fresh['lod_triangles']
                need(prev[:2]==new[:2] and abs(prev[2]-new[2])<=1 and not old['name'].endswith('Blade'),fresh)
                diffs[old['name']]=dict(recorded=prev,generated=new)
                fresh['lod_triangles']=prev
        need(saved==rebuilt,v.name)
        audits[v.name]=dict(pivot=saved['blade_pivot_cm'],changedHistoricalReduction=diffs,source=saved['source'],receipt=sha(p))
    dest=area/rel(cr)/'GameReady'
    need(not list(dest.glob('*SawBlade*.fbx')),'independent blade duplication')
    contract=read(pin(cr/'export-contract.json'))
    models={}
    for n in model.NAMES:
        for lod,reference in enumerate(contract[n]['files']):
            p=pin(cr/reference)
            filename=p.name
            geo,r=model.contrast(dest/filename,p,lod,n,contract[n]['material_slots'])
            models[filename]=r
    need(len(models)==6 and sum(x['arrayCount']for x in models.values())==618,models.keys())
    for f in contract['SM_WoodworkingSawBlade']['files']:
        p=pin((cr/f).resolve())
        need(p.parent==v6/'GameReady',p)
    palette=pin(root/'Content/Building/Voxels/Rounded/DA_VoxelBuildPalette.uasset')
    reg=read(pin(v6/'registration.json'))
    need(reg['mesh'].encode()in palette.read_bytes(),reg['mesh'])
    need(all(k in reg for k in ['mesh','body_mesh','blade_mesh']),reg.keys())
    notes=pin(cr/'Review_E_20261125.md')
    need('未改现用网格' in notes.read_text(encoding='utf-8-sig'),notes)
    proof=dict(id='WD-MASTER-R01',stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
               inputs=dict(files=inputs),tools=tools,versionHistory=audits,chain=commands,
               v4ArchiveMembers=members,v2Separate=legacy,models=models,
               roles={k:reg[k]for k in ['mesh','body_mesh','blade_mesh']},rendered=False,runtimeTested=False)
    save(folder/'evidence.json',proof)
    print('PASS',stage,len(members),len(models),audits[v6.name]['changedHistoricalReduction'],flush=True)
if __name__=='__main__':run(*sys.argv[1:])
