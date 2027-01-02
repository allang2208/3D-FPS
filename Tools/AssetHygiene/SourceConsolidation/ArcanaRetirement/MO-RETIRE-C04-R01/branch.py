"""Bake four distinct Choir authoring stages from RigV1 only, including both sides."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine import *
KEY='MO-RETIRE-C04-R01'
def run(dest):
    base=Stage(dest,KEY,'AbyssalChoirMatriarch')
    first=base.seed('RigV1_20261212/Blender/AbyssalChoirMatriarch.blend')
    base.codefiles(['strike_v2.py','strike_v3.py','strike_v4.py','strike_right_v4.py','measure_strikes.py'])
    roles=[('BiteRakeV2','StrikesV2','strike_v2.py','V2'),('BiteRakeV3','StrikesV3','strike_v3.py','V3'),('LeftV4','RakeV4','strike_v4.py','V4'),('RightV4','RakeRightV4','strike_right_v4.py','V4')]
    links=[];generated={}
    for label,folder,script,release in roles:
        g=base.src/(folder+'_20261212')
        for x in ['Blender','FBX','Evidence']:(g/x).mkdir(exist_ok=False,parents=True)
        base.execute(label,script,first,dict(CHOIR_SOURCE=str(g),CHOIR_BATCH=str(g/'Evidence'),CHOIR_WORK=str(g/'Evidence')))
        path=g/'Blender'/('Choir_Strikes_'+release+'.blend')
        links.append(dict(script=script,input=first.relative_to(base.root).as_posix(),output=path.relative_to(base.root).as_posix(),timing=load(g/'Evidence/timing.json')))
        for f in (g/'FBX').glob('*.fbx'):generated[f.name]=f.relative_to(base.root).as_posix()
        first=path
    base.finish(generated,links)
if __name__=='__main__':
    need(sys.argv[2:]==[KEY],sys.argv)
    run(Path(sys.argv[1]))
