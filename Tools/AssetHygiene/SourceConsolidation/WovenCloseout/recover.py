"""Rebuild the woven item family in a new, disposable work directory."""
from pathlib import Path
from datetime import datetime
import sys, hashlib, json, subprocess, os, re, types, array
from PIL import Image, ImageChops, ImageStat
import numpy as np

BLENDER=Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def need(value, message):
    if not value:raise ValueError(message)
def save(f, data):
    with f.open("x",encoding="utf-8") as out:
        json.dump(data,out,indent=2,ensure_ascii=False)
def produce(work):
    root=work.resolve()
    kit=root/'Tools/Items'
    recipe=kit/'ScrollBands/Woven'
    out=root/'Generated'
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','BLENDER','FPS_','CRAFT_'))}
    (root/'Temp').mkdir()
    env.update(BLENDER_USER_RESOURCES=str(root/'User'),TEMP=str(root/'Temp'),TMP=str(root/'Temp'))
    calls=[]
    def run(*argv):
        cmd=list(map(str,argv))
        log=root/('pass-%d.log'%(len(calls)+1))
        start=datetime.now().isoformat()
        with log.open('xb') as output:
            subprocess.run(cmd,cwd=root,env=env,stdout=output,stderr=subprocess.STDOUT,check=True)
        calls.append(dict(command=cmd,start=start,end=datetime.now().isoformat(),logSha256=sha(log)))
    def blender(script,*args):
        run(BLENDER,'-b','--factory-startup','--disable-autoexec','-t','8','--python-exit-code','1','-P',script,'--',*args)
    run(sys.executable,'-I','-B',recipe/'atlas.py',out)
    blender(recipe/'form.py',out)
    blender(recipe/'inventory.py',out)
    blender(kit/'EquipmentBlueprint/Learning/icon.py',out,root/'Learning')
    run(sys.executable,'-I','-B',kit/'AlchemyBlueprint/build_green_scroll_icon.py',out/'Icons',
        root/'Learning/Icons/equipment_craft_plan.png',root/'Green')
    save(root/'production.json',calls)


def fbx(path):
    # Use Blender's binary reader. Do not resolve image paths or load embedded scripts.
    if 'io_scene_fbx' not in sys.modules:
        addon = types.ModuleType('io_scene_fbx')
        addon.__path__ = [str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
        sys.modules['io_scene_fbx'] = addon
    from io_scene_fbx.parse_fbx import parse
    doc,version=parse(str(path))
    nodes={n.id:n for n in doc.elems}
    names={0:'Root'}
    arrays,attributes={},[]
    def walk(node,key):
        for j,value in enumerate(node.props):
            if isinstance(value,array.array):
                arrays[f'{key}:{j}']=np.asarray(value)
            else:
                attributes.append((key,j,node.props_type[j],value))
        for n,child in enumerate(node.elems):
            walk(child,key+'/'+child.id.decode()+'@'+str(n))
    walk(nodes[b'GlobalSettings'],'global')
    for j,ob in enumerate(nodes[b'Objects'].elems):
        names[ob.props[0]]=(ob.id,*ob.props[1:])
        if ob.id in (b'Model',b'Geometry',b'Material',b'NodeAttribute'):
            for n,child in enumerate(ob.elems):
                walk(child,str(j)+'/'+child.id.decode()+'@'+str(n))
    links=[(x.props[0],names[x.props[1]],names[x.props[2]],*x.props[3:]) for x in nodes[b'Connections'].elems]
    return (version,list(names.values()),links,attributes),arrays

def compare_model(source, rebuilt, meta):
    approved = read(source/meta)
    need(approved==read(rebuilt/meta),meta)
    result=[]
    for lod in approved['lods']:
        name = lod.get('fbx') or lod['file']
        p,q=source/name,rebuilt/name
        fixed,a=fbx(p)
        new,b=fbx(q)
        need(fixed==new and a.keys()==b.keys() and len(a)>0, name+' FBX layout')
        diffs={}
        counts={}
        for key,x in a.items():
            y=b[key]
            field=key.split('/')[-1].split('@')[0]
            need(x.dtype==y.dtype and x.shape==y.shape, key)
            if not np.array_equal(x,y):
                error=float(np.max(np.abs(x.astype('f8')-y)))
                need(error<={'Normals':2e-6,'Tangents':1e-5,'Binormals':1e-5}.get(field,0),(q,key,error))
                diffs[key]=error
            counts[key]={'count':int(x.size),'reference':hashlib.sha256(x.tobytes()).hexdigest(),
                         'produced':hashlib.sha256(y.tobytes()).hexdigest()}
        result.append(dict(file=name,triangles=lod['triangles'],reference=sha(p),generated=sha(q),
                           layout=True,arrays=counts,maxComponentDifferences=diffs))
    need(len(result)==3,meta)
    return result

def verify(work, production, recipe, catalog, registry):
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from visuals import collect, publish
    expected=collect(catalog,recipe)
    originals=production/'MagicScroll/20261212-Woven'
    result={'generated':read(work/'production.json'),'fbx':compare_model(originals,work/'Generated','geometry.json'),
            'maps':{},'icons':{},'groups':expected,'ingredients':read(work/'inputs.json')}
    for f in sorted((work/'Generated/Textures').glob('*.png')):
        need(sha(f)==sha(originals/'Textures'/f.name),f)
        with Image.open(f) as im:
            need(im.size==(2048,2048),im.size)
            mask=None if f.stem.endswith('_N') else im.getchannel('A').getextrema()
            if mask is not None:need(mask[0]<mask[1],mask)
        result['maps'][f.name]=dict(sha256=sha(f),alpha=mask)
    need(len(result['maps'])==3,'Three textures required')
    for name,spec in recipe['dyes'].items():
        src=production/spec['source']
        folder={'CraftIvory':'Learning/Icons','AlchemyGreen':'Green'}.get(name,'Generated/Icons')
        generated=work/folder/src.name
        need(sha(src)==spec['sha256'],src)
        with Image.open(src) as a, Image.open(generated) as b:
            need(a.size==b.size==(512,1024) and a.mode==b.mode=='RGBA',name)
            diff=ImageChops.difference(a,b)
            high=[x[1] for x in diff.getextrema()]
            sums=ImageStat.Stat(diff).sum
            need(high[3]==0 and max(high)<=2 and sum(sums)<=1000,(name,high,sums))
        result['icons'][name]=dict(approved=sha(src),candidate=sha(generated),maxError=high,
                                   totalError=sums,color=spec['color'],drawing=spec['ink'])
    data=work/'Restore/Content/ColdSteelData'
    data.mkdir(parents=True)
    # No live catalog is installed or rewritten; include only the selected entries.
    selected={x['id']:catalog[x['id']] for branch in expected.values() for x in branch}
    save(data/'items.json',selected)
    need(publish(data,production,recipe,True)==expected,'Restored item map differs')
    for spec in recipe['dyes'].values():
        need(sha(data/spec['runtime'])==spec['sha256'],spec)
    paths=re.findall(r'TEXT\("([^"]+)"\)',registry.read_text(encoding='utf8'))
    required={'/Game/Items/MagicScroll/Woven/MI_'+name for name in expected}
    required.add('/Game/Items/MagicScroll/Woven/SM_WovenScroll')
    need({s for s in paths if s.startswith('/Game/Items/MagicScroll/Woven/')}==required,'Registry membership changed')
    result['preload']=sorted(required)
    save(work/'result.json',result)
    return result


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--items',type=Path,default=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items'))
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[4]
    editions=project/'SourceAssets/ProductionMasters_20261228/WovenEditions'
    meta=read(editions/'manifest.json')
    work=args.output.resolve()
    for root in (project/'Tools',project/'SourceAssets',project/'Content',args.items):
        need(not work.is_relative_to(root.resolve()),'Choose a separate work directory')
    work.mkdir(parents=True,exist_ok=False)
    selected={}
    need(len(meta['editions'])==7, 'Incomplete branch index')
    for name,expected in meta['editions'].items():
        path=editions/(name+'.json')
        need(sha(path)==expected,name)
        branch=read(path)
        need(branch['id']==name,name)
        for entry in branch['files']:
            rel=Path(entry['path'])
            need(not rel.is_absolute() and '..' not in rel.parts,rel)
            p=project/rel
            need(p.resolve()==p and sha(p)==entry['sha256'],p)
            if entry['kind']=='producer':
                staged=work/rel
                staged.parent.mkdir(parents=True,exist_ok=True)
                with staged.open('xb') as out:out.write(p.read_bytes())
                need(sha(staged)==entry['sha256'],p)
                selected[rel.as_posix()]=sha(staged)
    save(work/'inputs.json',selected)
    produce(work)
    verify(work,args.items.resolve(),read(Path(__file__).with_name('import_recipe.json')),
           read(project/'Content/ColdSteelData/items.json'),project/'Source/FPSGAME/Characters/FPSPreloadAssetRegistry.gen.h')
    print('Rebuilt 3 mesh levels, 3 maps, 5 icons and the Woven catalog:',work/'result.json')


if __name__=='__main__':
    main()
