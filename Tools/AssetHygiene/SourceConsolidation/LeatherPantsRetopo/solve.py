"""Reduce all 14 production meshes. No UE package is loaded or published here."""
from prepare import *
import concurrent.futures
import subprocess
import shutil

def digest_file(folder):
    return {p.name:sha(p) for p in sorted(folder.glob("*.src"))}

def solve(src,dst,name):
    subprocess.run([shutil.which('node') or 'node','--max-old-space-size=3072',
                    TOOLS/'panels.mjs',src,dst,name],check=True)
    return name,load(dst/(name+'.json'))

def reduce(capture,destination):
    target=inventory()
    expected=sorted(Path(q).name for q in target)
    files=sorted(p.stem for p in capture.glob('*.src'))
    if files!=expected:
        raise ValueError((files,expected))
    if destination.resolve()!=destination.absolute() or destination.exists() or not destination.is_relative_to(WORK):
        raise ValueError('Use an empty Work destination')
    destination.mkdir(parents=True)
    digest=digest_file(capture)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        rows=dict(job.result() for job in [pool.submit(solve,capture,destination,p)for p in files])
    if digest!=digest_file(capture):raise ValueError('Capture changed while processing')
    save(destination/'TopologyManifest.json',dict(source=digest,levels=rows,sourceCode=sha(TOOLS/'panels.mjs'),
        meshoptimizer=sha(ROOT/'Tools/WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs'),
        indices={name:sha(destination/(name+'.idx'))for name in files}))
    print('Reduced',len(files),'input streams')

if __name__=='__main__':
    if len(sys.argv)!=3:raise ValueError('capture folder and unused Work leaf required')
    reduce(Path(sys.argv[1]).resolve(),WORK/sys.argv[2])
