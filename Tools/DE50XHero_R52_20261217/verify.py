from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs import *
data=np.load(out/'locked.npz');p=data['p'];m=data['m']
r=audit(p,m,range(len(p)))
(out/'locked_hits.json').write_text(json.dumps(r))
for name in ['idle']:
    a=np.load(out/(name+'.npz'))
    b=audit(a['p'],a['m'],range(len(a['p'])))
    (out/(name+'_hits.json')).write_text(json.dumps(b))
# Linear vertex interpolation for the geometry cache, quaternion interpolation for rigid elements.
from mathutils import Matrix
mx=(m[:-1]+m[1:])*.5
for j in range(len(mx)):
    for i in range(6):
        if np.linalg.norm(m[j,i,:3,0])<.2 or np.linalg.norm(m[j+1,i,:3,0])<.2:
            mx[j,i,:3,:3]=np.eye(3)*.00001
            continue
        q=Matrix(m[j,i]).to_quaternion().slerp(Matrix(m[j+1,i]).to_quaternion(),.5)
        mx[j,i,:3,:3]=np.asarray(q.to_matrix())
sub=audit((p[:-1]+p[1:])*.5,mx,range(len(mx)))
(out/'sub_hits.json').write_text(json.dumps(sub))
print('offending',[(z['frame'],z['hits']) for z in sub if sum(z['hits'])][:20])
