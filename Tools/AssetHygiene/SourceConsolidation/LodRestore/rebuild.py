"""Rebuild the accepted R3 geometry, SL12 components and isolated R2 tailoring recovery.
Requires the approved project Python 3.11 environment, Blender 5.1.2 and offline UE codec.
No UE process or installation. All outputs must be under a fresh Work child.
"""
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path

BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def read(p):
    return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb')as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()
def write(p,obj):
    with p.open('x',encoding='utf8')as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
def require(cond,detail):
    if not cond:
        raise RuntimeError(detail)
def take(original,dest,digest):
    require(not dest.exists() and original.resolve()==original,original)
    raw=original.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==digest,original)
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open('xb') as f:
        f.write(raw)
    require(sha(dest)==digest,dest)
def generate(out):
    """Run with no origination paths or previous result folders in tool arguments."""
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','BLENDER','FPS','SL12_'))}
    (out/'Temp').mkdir()
    env.update(TEMP=str(out/'Temp'),TMP=str(out/'Temp'),BLENDER_USER_RESOURCES=str(out/'BlenderUser'))
    records=[]
    def launch(label,*cmd):
        cmd=list(map(str,cmd))
        log=out/(label+'.log')
        with log.open('xb')as file:
            subprocess.run(cmd,cwd=out,env=env,check=True,stdout=file,stderr=subprocess.STDOUT)
        records.append(dict(program=label,arguments=cmd,logHash=sha(log)))
    def blender(label,*args):
        launch(label,BLENDER,'--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','1',*args)
    # The two mesh recipes are pinned by FW-POTION-R01. Rebase only the exported copy.
    for phase in ['R2','R3']:
        src=out/(phase+'.py')
        code=src.read_text('utf-8-sig').splitlines()
        paths={'OUT_DIR':'Meshes'}
        if phase=='R2':
            paths.update(THERMO_BLEND='Thermometer.blend',BUILDABLE_BLEND='Buildable.blend')
        for key,value in paths.items():
            i,=[n for n,s in enumerate(code) if s.startswith(key+' = Path(')]
            code[i]=key+' = Path('+repr(str(out/value))+')'
        entry=out/(phase+'_local.py')
        with entry.open('x',encoding='utf8')as fh:
            fh.write('\n'.join(code)+'\n')
        blender(phase,'--python',entry)
    sys.path.insert(0,str(out/'Channels'))
    import basis
    dest=out/'Approved'
    dest.mkdir()
    for key,row in read(out/'Channels/basis.json').items():
        if not key.startswith('SM_Alchemy'):
            continue
        correction=out/'Channels/Basis'/row['file']
        require(sha(correction)==row['sha256'],correction)
        basis.restore(out/'Meshes'/(key+'.fbx'),correction,dest/(key+'.fbx'))
    require(len(list(dest.glob('*.fbx')))==9,'Nine R3 exports required')
    # The exporter's own card is a production output. The source blend and its embedded scripts stay read-only.
    blender('SL12',out/'Lamp/Searchlight12_Master.blend','--python',out/'Lamp/export_defense.py','--',out/'DefenseR2')
    sys.path.insert(0,str(out/'Reader/FieldWorks'))
    import recover_mesh
    tail=read(out/'Tailoring.json')
    src=out/'Tailoring.uasset'
    require(len(tail)==3,'Three tailoring levels required')
    recovered=[]
    for r in tail:
        require(sha(src)==r['packageHash'],src)
        raw=recover_mesh.read_bulk(src,r['lod'])
        buf,info=recover_mesh.rebuild(raw,r['name'])
        require(info['outputDigest']==r['output'],r['name'])
        with (out/(r['name']+'.glb')).open('xb')as f:
            f.write(buf)
        recovered.append(info)
    write(out/'generation.json',dict(commands=records,tailoring=recovered))



def comparison(out,art,profile):
    from PIL import Image,ImageChops,ImageStat
    import numpy as np
    sys.path.insert(0,str(out/'Channels'))
    sys.path.insert(0,str(out/'Reader'))
    from compare_exports import compare
    from compare_fbx import geom
    alchemy=art/profile['alchemySource']
    lights=art/profile['lampSource']
    def decoded(p):
        tables,channels,slots=geom(p)
        points=channels['Vertices'][0].reshape(-1,3)
        raw=channels['PolygonVertexIndex'][0]
        require(np.array_equal(np.flatnonzero(raw<0),np.arange(2,len(raw),3)),p.name)
        f=points[np.where(raw<0,~raw,raw).reshape(-1,3)]
        area=np.linalg.norm(np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]),axis=1)
        return dict(rawTriangles=len(f),zeroArea=int((area==0).sum()),materialOrder=slots)
    results={}
    for name,signature in profile['inputs'].items():
        lamp=name.startswith('SM_SL12_')
        base=(lights if lamp else alchemy)/name
        require(sha(base)==signature,base)
        new=out/('DefenseR2' if lamp else 'Approved')/name
        measured=compare(base,new,out/'Reader')
        require(not measured['changedDomains'],(name,measured['changedDomains']))
        for channel,difference in measured['maxPerChannel'].items():
            require(difference<={'Normals':2e-6,'Tangents':1e-5,'Binormals':1e-5}.get(channel,0),(name,channel,difference))
        measured.update(decoded(base))
        measured.update(producedSha256=sha(new),referenceSha256=signature)
        key=base.stem.split('_LOD')[0]
        level=0 if lamp else int(base.stem[-1])
        measured['approvedUETriangles']=profile['parts'][key]['levels'][level]
        results[name]=measured
    require(len(results)==13,'Expected nine R3 and four searchlight FBX')
    require(read(out/'DefenseR2/defense_parts.json')==read(lights/'defense_parts.json'),'Searchlight material or pivot mismatch')
    def pivots(p):
        return {q['name']:q['pivot_ue'] for q in read(p)['parts']}
    markers=pivots(alchemy/'centrifuge_parts_manifest.json')
    require(markers==pivots(out/'Meshes/centrifuge_parts_manifest.json'),'Centrifuge pivot difference')
    artfile=lights/'Searchlight12.jpg'
    photo=out/'DefenseR2'/artfile.name
    with Image.open(artfile)as a,Image.open(photo)as b:
        require(a.size==b.size==(672,322),'Workshop card dimensions')
        delta=ImageChops.difference(a.convert('RGB'),b.convert('RGB'))
        card={'meanError':ImageStat.Stat(delta).mean,'size':a.size,'reference':sha(artfile),'render':sha(photo)}
    return dict(fbx=results,card=card,pivots=markers,profile=profile['parts'],generated=read(out/'generation.json'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[4]
    here=Path(__file__).resolve().parent
    art=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction')).resolve()
    master=project/'SourceAssets/ProductionMasters_20261228/LodRestore'
    out=args.output.absolute()
    require(out.resolve()==out and out.is_relative_to(project/'Work') and not out.exists(),'Choose a fresh Work subdirectory')
    out.mkdir(parents=True)
    ingredients=[]
    for label in ('FW-POTION-R02','VM-DEFENSE-SL12-R02','FW-STATIONS-LOD-R02'):
        recipe=read(master/(label+'.json'))
        require(recipe['id']==label,label)
        for path,digest in recipe['tools'].items():
            require(sha(project/path)==digest,path)
        ingredients.append(recipe['inputs'])
        for entry in recipe['inputs']:
            rel=Path(entry['dest'])
            require(not rel.is_absolute() and '..' not in rel.parts,rel)
            take(Path(entry['file']),out/rel,entry['sha256'])
        if label=='FW-STATIONS-LOD-R02':
            write(out/'Tailoring.json',recipe['tailoring'])
    write(out/'inputs.json',ingredients)
    generate(out)
    report=comparison(out,art,read(here/'profiles.json'))
    write(out/'verified.json',report)
    print('Rebuilt and compared',len(report['fbx']),'exports and three tailoring LODs in',out)

if __name__=='__main__':
    main()
