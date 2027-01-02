"""Rebuild the two leaf assets from approved current sources in a fresh Work directory."""
import argparse, hashlib, json, subprocess, sys, os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
ID='SC-LEAVES-R01'
RECIPE=ROOT/'SourceAssets/ProductionMasters_20261228/BoundaryCloseout'/ID/'index.json'
READER=HERE.parents[1]/'WeaponCloseout/blocks.py'

def digest(f):
    with f.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()

def need(ok, data):
    if not ok:
        raise ValueError(data)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('workspace',type=Path,help='New subdirectory under FPSGAME/Work')
    cli.add_argument('--export',action='store_true',help='Write reconstructed TGA and UE per texture')
    args=cli.parse_args()
    out=args.workspace.absolute()
    need(out.resolve()==out and out.is_relative_to(ROOT/'Work') and not out.exists(),out)
    job=json.loads(RECIPE.read_bytes())
    need(job['id']==ID and job['reader']==digest(READER) and job['engine']==digest(HERE/'build_texture.py'),'reader or authoring script changed')
    jobFiles=[(RECIPE,digest(RECIPE)),(READER,job['reader']),(HERE/'build_texture.py',job['engine'])]
    for n,k in job['textures'].items():
        src=ROOT/'Content'/k['relative']
        need(n==src.name and src.resolve()==Path(k['physical']) and src.stat().st_nlink==1,src)
        jobFiles.append((src,k['sha256']))
    out.mkdir(parents=True)
    stage=out/'Inputs';stage.mkdir()
    sources=[]
    for p,wanted in jobFiles:
        need(digest(p)==wanted,p)
        dest=stage/p.name
        with p.open('rb')as source,dest.open('xb')as target:
            while part:=source.read(2**20):
                target.write(part)
        need(digest(dest)==wanted and digest(p)==wanted,p)
        sources.append(dict(path=p.as_posix(),physical=p.resolve().as_posix(),sha256=wanted))
    env={key:os.environ[key]for key in ['SYSTEMROOT','WINDIR','TMP','TEMP','FPSGAME_ENGINE_ROOT']if key in os.environ}
    cmd=[sys.executable,'-I','-B','-X','utf8',stage/'build_texture.py',stage/'index.json',out]
    if args.export:cmd.append('--export')
    result=subprocess.run(cmd,check=True,cwd=stage,env=env,capture_output=True,text=True,encoding='utf8')
    record=json.loads(result.stdout)
    need(record['verified']and len(record['outputs'])==2 and all(v['exact']for v in record['outputs']),'incomplete rebuild')
    for p,wanted in jobFiles:
        need(digest(p)==wanted,p)
    record.update(id=ID,sources=sources,root=out.as_posix())
    receipt=out/'Output.json'
    with receipt.open('x',encoding='utf8')as f:
        json.dump(record,f,ensure_ascii=False,indent=2)
    print(receipt)

if __name__=='__main__':
    try: main()
    except subprocess.CalledProcessError as ex:
        print(ex.stderr,file=sys.stderr)
        raise
