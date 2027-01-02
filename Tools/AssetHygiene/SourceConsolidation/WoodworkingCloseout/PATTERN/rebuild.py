"""Regenerate the woodworking mask and stock data in separate, disposable sessions."""
import subprocess,sys,re,hashlib,json,shutil,datetime,os
from pathlib import Path as P
here=P(__file__).resolve().parent
root=here.parents[4]
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(flag,why):
    if not flag:raise ValueError(why)
def run(tag,stage,label):
    need(tag in ('PATTERN','STOCK')and stage in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,40}',label),'arguments')
    work=root/'Work/WoodStock-01a2cd38'/(tag+'-'+label)
    f=work/'isolated'
    need(not work.exists()and f.resolve()==f,f)
    sub=here.parent/tag
    item=sub/'inputs.json'
    spec=read(item)
    need(spec['id']=='WD-'+tag+'-R01',item)
    programs=[here/'masks.py',here/'rebuild.py',item]
    if tag=='STOCK':programs.extend([sub/'surface.py',sub/'rebuild.py'])
    tools={p.relative_to(root).as_posix():sha(p)for p in programs}
    sources={}
    for ref,h in spec['inputs'].items():
        p=root/ref
        need(sha(p)==h,p)
        sources[p.resolve().as_posix()]=h
    f.mkdir(parents=True)
    for ref in spec['stage']:
        src=root/ref
        dest=f/src.name
        shutil.copyfile(src,dest);need(sha(dest)==spec['inputs'][ref],ref)
    def execute(script,*args):
        subprocess.run([sys.executable,'-I','-B','-X','utf8',str(script),*args],cwd=f,check=True)
    shutil.copyfile(here/'masks.py',f/'masks.py')
    execute(f/'masks.py',tag)
    info=read(f/'masks.json')
    need(len(info)==5 and all(v['connectedComponents']==1 for v in info.values()),info.keys())
    payload=dict(masks=info)
    if tag=='STOCK':
        shutil.copyfile(sub/'surface.py',f/'surface.py')
        execute(f/'surface.py')
        surface=read(f/'surface.json')
        need(len(surface['surfaces'])==6 and all(x['bevelCm']==.045 for x in surface['surfaces'].values()),'stock dimensions')
        for name,h in surface['shaders'].items():
            shader=f/(name+'.hlsl')
            package=root/'Content/Building/WoodworkingSurfaceV2_20261026'/(name+'.uasset')
            need(sha(shader)==h and shader.read_bytes() in package.read_bytes(),package)
            need(name in (f/'WoodworkingWorldView.cpp').read_text(encoding='utf-8-sig'),name)
        payload['surface']=surface
    else:
        for n in ['Content/ColdSteelData/woodworking.json','SourceAssets/WoodworkingOverhaul20261012/create_limb_icon.py']:
            dst=f/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f/dst.name,dst)
        (f/'Content/ColdSteelData/Icons').mkdir()
        execute(f/'SourceAssets/WoodworkingOverhaul20261012/create_limb_icon.py')
        icon='Content/ColdSteelData/Icons/woodworked_bow_limb.png'
        from PIL import Image
        with Image.open(f/icon)as a, Image.open(root/icon)as b:
            need(a.size==b.size==(192,576)and a.convert('RGBA').tobytes()==b.convert('RGBA').tobytes(),'limb artwork')
        payload['limb']=dict(rebuilt=sha(f/icon),approved=sha(root/icon),pixelsExact=True)
    bindings={}
    for file,terms in spec['binding'].items():
        lines=(root/file).read_text(encoding='utf-8-sig').splitlines()
        bindings[file]={term:[i for i,ln in enumerate(lines,1)if term in ln] for term in terms}
        need(all(bindings[file].values()),(file,bindings[file]))
    record=dict(id=spec['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),tools=tools,
               inputs=dict(files=sources),data=payload,bindings=bindings,engineExecuted=False,runtimeTested=False)
    with (work/'evidence.json').open('x',encoding='utf8')as h:json.dump(record,h,indent=2,ensure_ascii=False)
    print('PASS',tag,stage,len(info),len(sources),len(bindings))
if __name__=='__main__':run('PATTERN',*sys.argv[1:])
