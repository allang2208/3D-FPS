"""Create a blank UE 5.8 content project with just the two registered material dependencies."""
from prepare import *
def start(label):
    permit()
    check(re.fullmatch('Host[0-9]{2}',label),label)
    host=JOB/label
    check(not host.exists()and host.resolve()==host,host)
    meta=load(OUT/'Routing.json')
    for role,row in meta['targets'].items():
        check(sha(P(row['physical']))==row['record']['sha256'],role)
    graph=load(M/KEY/'PackageGraph.json')
    materials={x['material'].split('.')[0]for row in meta['targets'].values()for x in row['record']['slots']}
    deps={k for q in materials for k in graph[q]['uses'] if k.startswith('/Game/')}
    check(len(materials)==2 and len(deps)==3,'Material dependencies changed')
    root=host/'Content'
    donors={}
    for key in sorted(materials|deps):
        p=physical(key);q=root/(key[6:]+'.uasset')
        check(sha(p)==graph[key]['sha256'],key)
        donors[key]=sha(p)
        q.parent.mkdir(parents=True,exist_ok=True)
        with p.open('rb')as f,q.open('xb')as g:shutil.copyfileobj(f,g)
        check(sha(q)==donors[key],q)
    save(host/'Job.json',dict(host=host.as_posix(),group=sha(MASTER/'Game/groups.json'),sources=donors))
    save(host/'Sling.uproject',dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=x,Enabled=True)for x in ['PythonScriptPlugin','EditorScriptingUtilities']]))
    print(host)
if __name__=='__main__':start(sys.argv[1])
