"""Create new, isolated felling geometry from the accepted FBX or editable log.
Usage: python -B rebuild.py --output Work/NEW_FOLDER --blender /path/to/blender
"""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def prepare(index,root,project,external,only=()):
    if root.resolve()!=root or root.exists():raise ValueError('Use a new physical work folder')
    root.mkdir(parents=True,exist_ok=False)
    for job in index['jobs']:
        if only and job['name'] not in only:continue
        work=root/job['name']
        for name,info in job['inputs'].items():
            dst=work/name
            src=(project if info['host']=='Project' else external)/info['source']
            if dst.resolve()!=dst or not dst.is_relative_to(work) or src.resolve()!=src:raise ValueError(name)
            if sha(src)!=info['sha256']:raise ValueError(f'Changed source {src}')
            dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,dst)
            if sha(dst)!=info['sha256']:raise ValueError(dst)
        (work/'cut-job.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),'utf-8')
def produce(work,blender):
    job=json.loads((work/'cut-job.json').read_bytes())
    for f,info in job['inputs'].items():
        if sha(work/f)!=info['sha256']:raise ValueError(f)
    opts=[]
    if 'species' in job:
        opts=['--','--manifest',str(work/'static_trees_manifest.json'),'--work-dir',str(work),'--only',','.join(job['species'])]
    cmd=[str(blender),'--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','1','--python',str(work/job['tool']),*opts]
    with (work/'blender.log').open('xb') as log:
        subprocess.run(cmd,cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    data=work/job['delivery']
    return {p.name:sha(p)for p in sorted(data.glob('*'))if p.is_file()}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--blender',required=True,type=Path)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--only',nargs='*',default=[])
    args=ap.parse_args()
    here=Path(__file__).resolve().parent
    index=json.loads((here/'index.json').read_bytes())
    project=here.parents[3]
    outside=(project/'Content').resolve().parent
    out=args.output.absolute()
    if project/'Work' not in out.parents or '..'in out.parts or not set(args.only)<=set(j['name']for j in index['jobs']):raise ValueError('Unknown scope or output path')
    prepare(index,out,project,outside,args.only)
    for job in index['jobs']:
        if not args.only or job['name']in args.only:
            print(job['name'],json.dumps(produce(out/job['name'],args.blender.absolute())))
if __name__=='__main__':main()
