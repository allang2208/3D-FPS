"""Retain the approved topology and replay the reduction from explicit material streams only."""
from prepare import *
from concurrent.futures import ThreadPoolExecutor
import csv, subprocess, shutil, struct

def stream_data():
    cap=WORK/'Capture'/load(PROOF/'Capture.json')['ticket']
    targets=load(PROOF/'Selection.json')['active']
    source=load(WORK/'Topology/TopologyManifest.json')
    spec=MOTHER/'PanelSources.zip'
    members={}
    with zipfile.ZipFile(spec,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True)as z:
        for q,v in targets.items():
            key=Path(q).name
            for f in (cap/(key+'.src'),WORK/'Topology'/(key+'.idx'),WORK/'Topology'/(key+'.json')):
                members[f.name]=sha(f)
                z.write(f,f.name)
        for f in (WORK/'Topology/TopologyManifest.json',PROOF/'Selection.json',cap/'levels.tsv'):
            members[f.name]=sha(f);z.write(f,f.name)
    save(MOTHER/'PanelSources.json',dict(sha256=sha(spec),members=members))
    for x,h in source['source'].items():
        if members[x]!=h:raise ValueError('Input changed: '+x)
    for x,h in source['indices'].items():
        if members[x+'.idx']!=h:raise ValueError('Output changed: '+x)
    print('Sealed',len(members),spec.stat().st_size,flush=True)

def regenerate(out):
    if not out.is_relative_to(ROOT/'Work') or out.resolve()!=out or out.exists():raise ValueError('Requires unused physical Work folder')
    out.mkdir(parents=True,exist_ok=False)
    archive=MOTHER/'PanelSources.zip'
    read=load(MOTHER/'PanelSources.json')
    if sha(archive)!=read['sha256']:raise ValueError('Source archive changed')
    with zipfile.ZipFile(archive)as z:
        if sorted(z.namelist())!=sorted(read['members']):raise ValueError('Member provenance')
        for leaf,digest in read['members'].items():
            if Path(leaf).name!=leaf:raise ValueError(leaf)
            if leaf.endswith('.src') or leaf=='TopologyManifest.json':
                dest=out/leaf
                with z.open(leaf)as src,dest.open('xb')as f:shutil.copyfileobj(src,f,1024*1024)
                if sha(dest)!=digest:raise ValueError(leaf)
            else:
                with z.open(leaf)as f:
                    if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError(leaf)
    plan=load(out/'TopologyManifest.json')
    if sha(TOOLS/'panels.mjs')!=plan['sourceCode']:raise ValueError('Recipe changed')
    if sha(ROOT/'Tools/WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs')!=plan['meshoptimizer']:raise ValueError('Simplifier changed')
    def process(name):
        program=shutil.which('node')or'node'
        subprocess.run([program,'--max-old-space-size=3072',TOOLS/'panels.mjs',out,out/'Regenerated',name],check=True,cwd=out)
        f=out/'Regenerated'/(name+'.idx')
        digest=sha(f)
        if digest!=plan['indices'][name]:raise ValueError('Unexpected topology output: '+name)
        return name,digest
    with ThreadPoolExecutor(max_workers=2)as pool:
        outputs=dict(pool.map(process,plan['indices']))
    save(out/'Replay.json',dict(inputs=plan['source'],outputs=outputs,archiveSHA=read['sha256'],time=datetime.now().isoformat()))
    print('Independent topology recovery',len(outputs),flush=True)

if __name__=='__main__':
    if sys.argv[1]=='seal':stream_data()
    elif sys.argv[1]=='restore':
        if not re.fullmatch(r'[A-Za-z0-9_-]{3,64}',sys.argv[2]):raise ValueError('Choose an unused Work name')
        regenerate(ROOT/'Work'/sys.argv[2])
    else:raise ValueError('Use seal or restore')
