from paircheck import *
from fit_scan import run
def sweep(ver):
    for lod in range(4):
        for label in ['rest','Rifle.Idle','Crouch.Idle']:
            path=cache/ver/(label+'_LOD'+str(lod)+'.json')
            full=cache/ver/('simultaneous_'+label+'_LOD'+str(lod)+'.json')
            if not path.exists():run(ver,label,lod)
            if not full.exists():measure(ver,label,lod)
            assert len(read(path))==286 and len(read(full))==728
if __name__=='__main__':sweep(sys.argv[1])
