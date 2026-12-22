"""Record mesh statistics from the exported index streams, excluding the six simulation-only surfaces."""
from common import *
def asset(s):
    blocks=[]
    for m in s.g['meshes']:
        for q in m['primitives']:
            blocks.append(dict(name=m['name'],material=s.g['materials'][q['material']]['name'],
                vertices=s.g['accessors'][q['attributes']['POSITION']]['count'],triangles=s.g['accessors'][q['indices']]['count']//3))
    return dict(name=Path(s.file.name).name,triangles=sum(i['triangles'] for i in blocks),
                materials=len(s.g['materials']),parts=blocks)
r3=asset(src);r4=asset(InputGLB(e/'DrownedNun_Fitted_R4.glb'));wardrobe=asset(InputGLB(e/'DrownedNun_DressOnly_R4.glb'))
summary=dict(R3=r3,R4=r4,garment=wardrobe,lods=json.loads((a/'lods.json').read_text()),
    reduction_percent=round(100*(1.-r4['triangles']/r3['triangles']),3),budget='dressed visible body and clothing; not proxy geometry',
    rig='temporary fitting from R3; no animation, no automatic UE switching')
(a/'release_metrics.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary['R4'],ensure_ascii=False)); print('reduction %',summary['reduction_percent'])
