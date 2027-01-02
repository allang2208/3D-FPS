"""Record the approved R2/R3 object, action and mesh profiles. This is for comparison only."""
import sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from branch import *
def baseline(dest):
    job=Job(dest);catalog=read(ROOT/LIB)
    for label,n in [('R2',R2),('R3',R3)]:
        row=catalog['sources'][n.removeprefix('SourceAssets/')]
        job.take(n,h=row['sha256'])
        p=job.take('SourceAssets/'+row['recipe'],h=row['recipe_sha256'])
        info=json.loads(zlib.decompress(p.read_bytes()))
        for _,tex,*tail in info['images']:job.take('SourceAssets/'+tex,h=Path(tex).stem)
        for key in row['dependencies']:
            st=catalog['shared'][key];job.take('SourceAssets/'+st['source'],'SourceAssets/'+key,st['sha256'])
        job.produce(label,'inspect',n)
    job.finish(dict(edition=sha(ROOT/LIB)))
if __name__=='__main__':baseline(Path(sys.argv[1]))
