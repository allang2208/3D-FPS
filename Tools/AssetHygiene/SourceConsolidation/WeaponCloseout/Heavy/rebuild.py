"""One independent build per definition. Use -I -B with Python 3.11."""
from pathlib import Path
import sys,json,ast,textwrap,itertools,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from host import *
import factory,tools,assembly
import numpy as np
FISH=tools.FISH
GRIP=FISH+'R81_NaturalFistAndSprint_20261220/solved_r81.json'
GRIPSRC='Tools/WorldGeneration/FishingSystem/fit_fishing_rod_grip_r81.py'
HEADER='Source/FPSGAME/Fishing/FishingRodAuthoredGrip.h'
DATASET='FData/Content/ColdSteelData/'
CFG={'HM01':'warhammer','HM02':'runebound-warhammer','HM03':'thunder-god-hammer','TL01':'axe','TL02':'pickaxe'}
def create_header(d):
    for n in (GRIP,GRIPSRC):copy(d,n)
    # R81's accepted stationary hand is a complete author control. Extract
    # the existing generator only. Do not run its obsolete V9 solver or QA.
    a=load(d/GRIP)
    text=(d/GRIPSRC).read_text(encoding='utf8')
    block=text.split('    if write_header:',1)[1].split('    return payload',1)[0]
    p=np.eye(4);p[:3,3]=a['hand_in_grip']['p']
    env=dict(OUT_HEADER=d/'FishingRodAuthoredGrip.h',READY_ROD_LOC=a['ready_rod_loc'],READY_ROD_ROT=a['ready_rod_rot'],GRIP_Z_IN_ROD=a['grip_z_in_rod'],
             hand_q=a['hand_in_grip']['q'],hand_in_grip=p,local_quats=a['finger_local_rotations'],children=list(a['finger_local_rotations']))
    exec(compile(textwrap.dedent(block),'R81_writer','exec'),env)
    need((d/'FishingRodAuthoredGrip.h').read_text(encoding='utf8')==actual(HEADER).read_text(encoding='utf-8-sig'),HEADER)
    return dict(bones=len(env['children']),frame=a['hand_in_grip'],donor=a['donor'],header=sha(d/'FishingRodAuthoredGrip.h'))
def tables(g):
    if g=='TL03':return [GRIP,GRIPSRC,HEADER,DATASET+'production_tools.json']
    n=CFG[g]
    paths=[n+'-modules.json']
    if g.startswith('TL'):paths.extend(['tool-gunsmith.json','production_tools.json'])
    else:
        paths.extend([n+'-gunsmith.json','items.json','melee-gunsmith.json']+['common-hammer-'+k+'.json'for k in ('grips','heads','pommels','seats')])
        if g=='HM01':paths.append('zhanmadao-modules.json')
    return [DATASET+x for x in paths]
def matrix(g,d):
    if g=='TL03':
        rod=load(d/'rig.json')
        return dict(control=create_header(d),rod=rod)
    for n in tables(g):copy(d,n)
    catalog=d/DATASET
    uid=load(catalog/(CFG[g]+'-modules.json'))['weapon']
    summary,variants=assembly.derive(catalog,uid,CFG[g],g.startswith('TL'))
    dump(d/'assemblies.json',variants)
    return summary
def execute(g,d):
    if g in CFG and g.startswith('HM'):factory.build(g,d)
    else:tools.perform(g,d)
    st=matrix(g,d)
    dump(d/'fit.json',st)
    return st
def replay(g,label):
    doc=load(HERE/(g+'.json'))
    for n,h in doc['sha256'].items():
        need(sha(actual(n))==h,n)
    d=new(label)
    s=execute(g,d)
    need(s==doc['fit'],'fit differs')
    observed=load(d/'verified.json')
    for k,v in doc['geometry'].items():
        now=observed[k]
        if k=='geometry':
            for part in v:need({z:t for z,t in now[part].items()if z!='delta'}=={z:t for z,t in v[part].items()if z!='delta'},part)
        elif k in ('cuts','interface','segments'):need(now==v,k)
        else:need({z:t for z,t in now.items()if z!='delta'}=={z:t for z,t in v.items()if z!='delta'},k)
    print(g,'registered geometry and assemblies recreated',flush=True)
if __name__=='__main__':replay(sys.argv[1],sys.argv[2])
