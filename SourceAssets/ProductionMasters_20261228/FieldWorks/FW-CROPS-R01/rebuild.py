"""Rebuild the current catalog and all production FBX inputs in a new offline tree."""
import sys,json,hashlib,subprocess,shutil
from pathlib import Path

SRC=Path('SourceAssets/CropsV3_20261022')
TOOLS=Path('Tools/Crops')
ART=Path('SourceAssets/ProductionMasters_20261228/FieldWorks/FW-CROPS-R01')
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')


def sha(p):
    with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def load(path):return json.loads(path.read_bytes())


def blender(script,log,binary,flags=()):
    with log.open('xb')as stream:
        subprocess.run([str(binary),'--background','--factory-startup','--disable-autoexec','--threads','4',
                        '--python-exit-code','1','--python',str(script),'--',*flags],check=True,cwd=log.parent,
                       stdout=stream,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))


def create(project,dest,binary=BLENDER):
    if dest.resolve()!=dest.absolute() or dest.exists():raise ValueError('Expected a new physical output directory')
    recipe=load(project/ART/'index.json')
    dest.mkdir(parents=True,exist_ok=False)
    for rel,expected in recipe['inputs'].items():
        p=project/rel
        if p.resolve()!=p or sha(p)!=expected:raise ValueError('Input changed: '+str(p))
        out=dest/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,out)
    root=dest/SRC
    sys.path.insert(0,str(dest/TOOLS))
    from prepare_v3 import unpack
    from install_v3 import make_catalog
    raw=unpack(root/'Packages',root/'Source',recipe['packages'])
    # The original engine's vertex diagnostic, prior to the 20 repairs. Never
    # substitute the final zero-error receipt as input to the actual repair.
    receipts=root/'Receipts'
    shutil.copyfile(receipts/'pre-engine-fix-ue-render-basis.json',receipts/'ue-render-basis.json')
    blender(dest/TOOLS/'repair_lod_basis_v3.py',dest/'lod.log',binary)
    blender(dest/TOOLS/'audit_fbx_v3.py',dest/'derived.log',binary,['--derived'])
    blender(dest/TOOLS/'repair_engine_basis_v3.py',dest/'engine.log',binary)
    blender(dest/TOOLS/'audit_fbx_v3.py',dest/'final.log',binary,['--engine'])
    manifest=load(root/'Source/variant_manifest.json')
    catalog=make_catalog(manifest,load(receipts/'ue-readback.json'))
    (dest/'crop_models_v3.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    audit=load(receipts/'fbx-engine-audit.json')
    if len(audit['meshes'])!=108 or audit['errors'] or len(audit['stage_triplets'])!=12:raise ValueError('Incomplete 3-LOD production mesh set')
    authority={v['id']:v for v in catalog['assets']}
    resolved={v['file']:v for v in audit['meshes']}
    rows=[]
    for item in manifest['assets']:
        lods=[resolved[Path(item[k]).name]for k in ('mesh_file','lod1_file','lod2_file')]
        if [v['triangles']for v in lods]!=authority[item['id']]['triangles_per_lod']:
            raise ValueError('Triangle count changed '+item['id'])
        rows.append(dict(id=item['id'],mesh=authority[item['id']]['mesh'],sources=[v['read_path']for v in lods],
                         triangles=[v['triangles']for v in lods],seed=item['stable_seed']))
    (dest/'production-models.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    return dict(sources=len(raw),publishedPayload=152,models=len(rows),lods=len(resolved),
                repaired=[len(load(receipts/f))for f in ('lod-basis-repairs.json','engine-basis-repairs.json')],
                mapping=sha(dest/'production-models.json'),catalog=sha(dest/'crop_models_v3.json'))


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('new_directory',type=Path)
    cli.add_argument('--blender',type=Path,default=BLENDER)
    args=cli.parse_args()
    project=Path(__file__).resolve().parents[4]
    destination=args.new_directory.absolute()
    if destination.parent!=project/'Work':raise ValueError('Choose a new direct child of Work')
    print(json.dumps(create(project,destination,args.blender),indent=2))
