"""Materialize reference marks for migration only; the independent production recipes never call this."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine import *
scenes={
'C04':('AbyssalChoirMatriarch',{'BiteRakeV2':'StrikesV2','BiteRakeV3':'StrikesV3','LeftV4':'RakeV4','RightV4':'RakeRightV4'}),
'B10':('ChestSerpentMimic',{'Bite':'Bite_R2','Slam':'V15','Disguise':'V16','Mantle':'V17','Reveal':'V18','V12':'V12','V14':'V14'})
}
def reference(base,kind):
    monster,sub=scenes[kind]
    w=Stage(base/kind,'MO-RETIRE-'+kind+'-R01',monster)
    w.codefiles([])
    for label,folder in sub.items():
        file,=[n for n in w.index['sources'] if n.split('/')[1]==monster and n.split('/')[2].startswith(folder+'_')]
        p=w.seed(file.split('/',2)[2])
        w.execute(label,'inspect',p)
    w.finish({},sub)
if __name__=='__main__':
    d=Path(sys.argv[1])
    for kind in sys.argv[2:]:reference(d,kind)
