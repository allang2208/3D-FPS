"""Sample only the art-directed R8/R9 math. No map load, player simulation or game config."""
import ast, math, json, hashlib
from pathlib import Path
from types import SimpleNamespace

tools=Path(__file__).resolve().parents[1]
batch=Path('F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226')
batch.mkdir(exist_ok=True,parents=True)
sources={}
def definitions(file,names,scope):
    path=tools/file
    sources[file]=hashlib.sha256(path.read_bytes()).hexdigest()
    tree=ast.parse(path.read_text(encoding='utf-8-sig'),str(path))
    tree.body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
    if set(names)!={n.name for n in tree.body}:raise RuntimeError(file)
    exec(compile(tree,str(path),'exec'),scope)

def take(miss):
    sink=SimpleNamespace(set_scalar_parameter_value=lambda *args:None)
    scope=dict(math=math,sin=math.sin,exp=math.exp,pi=math.pi,hands=[(None,None,sink)]*2)
    definitions('R9Live/pose.py',('smooth','bell','lerp','wrap','action','near_wrap','lerp3','arrive'),scope)
    scope['original']=scope['wrap']
    scope.update(wrap=scope['near_wrap'],place=scope['arrive'],stage=lambda t,**data:data)
    frames=[]
    for j in range(257):
        t=j/120.
        poses=[]
        def collect(view,index,p,alpha,flash):
            x,y,z,size,curl,sweep,slope,twist=p
            if size!=.559 or index!=len(poses):raise ValueError('Hand geometry changed')
            poses.append(dict(offset=[x,y,z],angles=[sweep,slope,twist],curl=curl,alpha=alpha,flash=flash))
        scope.update(base_place=collect,moment=t)
        cam=scope['action'](t,miss)
        # The studio's smoothstep starts at 0.999 s. An interpolator could
        # borrow a fraction of the kick from frame 120 just before contact.
        # Keep warning hand positions, but start all hit motion after closure.
        if j<=120:
            cam.update(pull=0.,side=0.,dip=0.,roll=0.,pitch=0.,sway=0.,kick=0.,
                       fov=75.-1.1*scope['bell'](t,.81,.13),shade=.20*scope['bell'](t,.87,.14))
            for p in poses:p['flash']=0.
        if len(poses)!=2:raise ValueError('Only the two-hand take is supported')
        frames.append(dict(poses=poses,pull=[-cam['pull'],-cam['side'],-cam['dip']],
                tilt=[cam['roll'],cam['pitch'],cam['sway']],vertical_fov=cam['fov'],shade=cam['shade'],kick=cam['kick']))
    return frames
out={'grip_frames':take(False),'escape_frames':take(True),'sources':sources,'rate':120}
(batch/'frames.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False))
print('R9 baked',len(out['grip_frames']),len(out['escape_frames']),flush=True)
