"""Author the six fitted modules and their attachment plane contours in isolation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from host import *
from slam import LIB,IDX,deps
from tools import mesh
import numpy as np
HAMMERS={'HM01':'SteelWarhammer20261014','HM02':'RuneboundWarhammer20261022','HM03':'ThunderGodHammer20261028'}
def setup(g):
    family=HAMMERS[g]
    folder='SourceAssets/'+family+'/'
    m=folder+'ModulesV1/'
    script=m+('author_modules.py'if g=='HM01'else 'author_factory.py')
    origin=folder+{'HM01':'SprintDragV1/RigSource/SteelWarhammer_Editable.blend','HM02':'RuneboundWarhammer_Editable.blend','HM03':'ThunderGodHammer_Editable.blend'}[g]
    lib=IDX if g!='HM03' else LIB+'Editions/ThunderGodHammer20261028.json'
    refs=deps(origin,load(actual(lib)))
    refs[script]=script
    return m,script,refs
def unpack(t):
    return {k:[v['pivot_m'],v['rules'],{r['cut']:sorted(sorted(z)for z in r['segments_m'])for r in v['interfaces']}] for k,v in t['parts'].items()}
def compare(g,d):
    m,_,_=setup(g)
    a=load(actual(m+'exports.json'))['parts'];b=load(d/(m+'exports.json'))['parts']
    need(a==b,(g,'exports',a,b))
    x=load(actual(m+'interfaces.json'));y=load(d/(m+'interfaces.json'))
    need(x['cuts']==y['cuts']and unpack(x)==unpack(y),(g,'contours'))
    rows={}
    for part in a:
        file=m+'Export/'+part['mesh']+'.fbx'
        a1,u=mesh(actual(file));a2,v=mesh(d/file)
        need(u==v and set(a1)==set(a2),file)
        count=len(a1)
        for packet in (a1,a2):
            k='/LayerElementNormal/Normals'
            packet[k]=packet[k].reshape(-1,3)[packet.pop(k+'Index')]
        delta={}
        for k in a1:
            need(a1[k].shape==a2[k].shape,(file,k,len(a1[k]),len(a2[k])))
            if not np.array_equal(a1[k],a2[k]):
                diff=float(np.max(abs(a1[k].astype('f8')-a2[k])))
                need(('Tangent'in k or'Binormal'in k or'Normals'in k)and diff<1e-3,(file,k,diff))
                delta[k]=diff
        rows[part['slot']]=dict(arrays=count,triangles=part['triangles'],delta=delta,location_cm=part['location_cm'])
    dump(d/'verified.json',dict(geometry=rows,cuts=x['cuts'],interface=x['interface'],segments={k:{r['cut']:len(r['segments_m'])for r in v['interfaces']}for k,v in y['parts'].items()}))
    print('Factory rebuilt',g,flush=True)
def build(g,d):
    m,s,refs=setup(g)
    staged={k:copy(d,n,k)for k,n in refs.items()}
    staged['tool_driver.py']=copy(d,TOOL+'tool_driver.py','tool_driver.py')
    staged['caps.py']=copy(d,TOOL+'caps.py','caps.py')
    staged['caps.json']=copy(d,TOOL+g+'.caps.json','caps.json')
    dump(d/'staged.json',staged);dump(d/'scripts.json',[s])
    blender(d,'tool_driver.py',g)
    need(all(sha(d/n)==h for n,h in staged.items()),'input drift')
    compare(g,d)
def capture(g):
    m,_,_=setup(g);config=load(actual(m+'interfaces.json'))
    rows={}
    for q in load(actual(m+'exports.json'))['parts']:
        f=m+'Export/'+q['mesh']+'.fbx';a,u=mesh(actual(f))
        s=q['slot'];ss=a['/LayerElementSmoothing/Smoothing']
        t=a['/PolygonVertexIndex'].copy().reshape(-1,3);t[:,2]=-t[:,2]-1
        vv=a['/Vertices'].reshape(-1,3);pivot=config['parts'][s]['pivot_m']
        rows[s]=[]
        for i in np.flatnonzero(ss==0):
            cuts=[config['cuts'][c['cut']] for c in config['parts'][s]['interfaces']]
            ring=[(axis,value)for axis,value in cuts if (abs(vv[t[i],axis]+pivot[axis]-value)<.000003).all()]
            need(len(ring)==1,s);rows[s].append([int(i),t[i].tolist(),*ring[0]])
    with (HERE/(g+'.caps.json')).open('x',encoding='utf8')as f:json.dump(rows,f,separators=(',',':'))
if __name__=='__main__':build(sys.argv[1],new(sys.argv[2]))
