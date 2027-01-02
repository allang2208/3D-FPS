"""UE imports original normals and recomputes Mikk tangents for V3.
Keep transforms, topology and authored channels exact. For the regenerated
tangent frame, flag deviations exceeding a signed 16-bit normalized step.
Only an explicit import rule recomputing tangents makes this non-blocking.
"""
from pathlib import Path
import importlib.util,hashlib,json,math
LIMIT=1/32767

def comparison(tool,baseline,new,limit=LIMIT,*,engine_recalculates=False):
    spec=importlib.util.spec_from_file_location('geometry_reader',tool)
    fb=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fb)
    left={};right={}
    first=fb.read_fbx(baseline,left)
    rebuilt=fb.read_fbx(new,right)
    if left.keys()!=right.keys():raise ValueError('Incomplete tangent frame')
    worst=0.
    for channel in left:
        if len(left[channel])!=len(right[channel]):raise ValueError(channel)
        for a,b in zip(left[channel],right[channel]):
            if a.typecode!=b.typecode or len(a)!=len(b):raise ValueError(channel)
            for x,y in zip(a,b):
                error=abs(x-y)
                if not math.isfinite(error)or (not engine_recalculates and error>limit):raise ValueError((baseline,channel,error))
                worst=max(worst,error)
        rebuilt['arrays'][channel]=first['arrays'][channel]
    if first!=rebuilt:
        raise ValueError((baseline,[key for key,entry in first['arrays'].items() if rebuilt['arrays'].get(key)!=entry]))
    return dict(domainSha=hashlib.sha256(json.dumps(first,sort_keys=True).encode()).hexdigest(),
                slots=first['materialSlots'],maxBasisError=worst,limit=limit,recomputedInUE=engine_recalculates,above16bitStep=worst>limit,
                fields=list(first['arrays']))
