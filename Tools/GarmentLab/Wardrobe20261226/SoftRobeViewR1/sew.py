"""Two independent robe cuts, over the native forearm-only three-layer master."""
from pathlib import Path
import gzip
import json
import math
import runpy
import sys

HERE=Path(__file__).resolve().parent
P=HERE.parents[3]
sys.path.insert(0,str(P/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u

common=runpy.run_path(str(HERE.parent/'BlueMageCuffR2/sew.py'),run_name='robe_sewing_library')
prod=common['PROD']
records=prod/'Wardrobe20261226/SoftRobeViewR1'
records.mkdir(exist_ok=True,parents=True)
master=prod/'MageRobe1PSleeves20261209/Authored'
dest=common['ROOT']+'SoftRobeViewR1/Sleeves'
cfg=json.loads((P/'Content/ColdSteelData/modular_outfits.json').read_bytes())
cuts=[('ue_archmage_robe','archmage','AM',0.52),('ue_observatory_scholar_robe','observatory_scholar','OS',0.87)]

def return_heights(rig,extra_cm):
    # Measure the actual proximal edge of the embroidered band separately
    # on each available arm, including single-hand and shorter native rigs.
    data=json.loads(gzip.decompress((master/(rig+'.json.gz')).read_bytes()))
    band={i for tri,slot in zip(data['triangles'],data['triangle_materials']) if slot==2 for i in tri}
    result={}
    for ch,side in enumerate('lr'):
        points=[data['positions'][i] for i in band if data['colors'][i][ch]>0]
        if not points:continue
        joint='lowerarm_'+side
        elbow=data['bones'][joint]['position']
        hand=data['bones']['hand_'+side]['position']
        axis=[b-a for a,b in zip(elbow,hand)]
        length=math.sqrt(sum(x*x for x in axis))
        boundary=min(sum((p[k]-elbow[k])*axis[k] for k in range(3))/(length*length) for p in points)
        # The wool trim has a stiffer return. Keep more of its support behind
        # the band instead of carrying the seam into the glove articulation.
        result[joint]=boundary-extra_cm/27.3
    return result

for item,group,tag,setback in cuts:
    inputs={}
    parent=common['ROOT']+'SleeveR1/Sleeves/'+group+'/'
    for body in [cfg,*cfg.get('body_variants',{}).values()]:
        for rig,ref in body['items'][item]['rig_meshes'].items():
            if rig in ('Body','Jason','Kaitlin'):continue
            key='SK_WL_'+group+'_'+rig
            if ref!=parent+key+'.'+key:raise RuntimeError('Unrecognized sleeve '+ref)
            inputs[rig]=ref
    saved={}
    for rig in sorted(inputs,key=lambda k:(k not in ('M4','Super90','RuneSword'),k)):
        limits=return_heights(rig,setback)
        saved[rig]=common['make'](rig,inputs[rig],source_dir=common['SOURCE'].parent/group,
            folder=dest,prefix='SK_SoftRobe_'+tag+'_',turnbacks=limits)
        (records/(tag+'_sewn.json')).write_text(json.dumps(saved,indent=2),encoding='utf8')
    u.log('SOFT_ROBE_SLEEVES_SAVED '+group+' '+str(len(saved)))
