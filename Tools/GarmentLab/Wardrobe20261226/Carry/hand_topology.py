"""Export raw saved positions and triangle indices for the paired offline mesh viewer."""
from hand_base import *
import metrics as mm
import base64,numpy as np
def encode(a):
    buf=np.ascontiguousarray(a)
    return base64.b64encode(buf.tobytes()).decode('ascii')
def data(a):
    return dict(p=encode(a['v'].astype('<f4')),t=encode(a['t'].astype('<u2')),s=encode(mm.slots(a).astype('u1')))
def main():
    report=[]
    actual=read(pictures/'cold.json')
    for item in read(pictures/'index.json'):
        if item['kind']!='web':continue
        k=item['key']
        assert sha(hand/'Cold'/(k+'.bin'))==actual[k]['geometry']
        original=mm.unpack(k,True)[1]
        updated=mm.unpack(k,folder=hand/'Cold')[1]
        assert len(updated[0]['v'])==len(original['v'])and len(updated[0]['t'])==len(original['t']) and not read(pictures/'verified.json')[k]['issues']
        v=original['v']
        center=(v.max(0)+v.min(0))*.5
        radius=float(np.max(np.linalg.norm(v-center,axis=1)))
        report.append(dict(id=k,name=item['name'],note=item['note'],center=center.tolist(),radius=radius,layers=[data(original),*(data(q)for q in updated)]))
    assert len(report)==14
    template=(tools/'hand_topology.html').read_text(encoding='utf-8-sig')
    (pictures/'topology.html').write_text(template.replace('__MESHES__',json.dumps(report,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')),encoding='utf-8')
if __name__=='__main__':main()
