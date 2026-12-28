from pathlib import Path
import sys, numpy as np,json
sys.path.insert(0,str(Path(__file__).parent))
from env import *
def vectorized(d):
    v=np.array(d,dtype=np.float64)
    w,x,y,z=v[...,3:7].T
    t=np.zeros((*v.shape[:-1],4,4));t[...,3,3]=1;t[...,:3,3]=v[...,:3]*10
    rot=np.stack([1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),
                  2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),
                  2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)],axis=-1).reshape(*v.shape[:-1],3,3)
    t[...,:3,:3]=rot*v[...,None,7:]
    return t
def read(hand):return json.loads((out/('poses_'+hand+'.json')).read_text())
def xf(d,name,bones=None):
    frames=d['clips'][name]['poses'];bones=bones or list(d['ref'].keys())
    return {b:vectorized([v[b] for v in frames])@np.linalg.inv(vectorized(d['ref'][b])) for b in bones}
def relative(xf):
    inv=np.linalg.inv(xf['WPN_root'])
    return {k:inv@v for k,v in xf.items()}
if __name__=='__main__':
    for hand in ['solo','r','l']:
        d=read(hand)
        for cl in d['clips']:
            t=relative(xf(d,cl,['WPN_root','WPN_Barrel','WPN_SOCKET_Magazine','WPN_Slide','DE_MagazineB','hand_l','hand_r']))
            print(hand,cl,len(t['WPN_root']),'slideY',t['WPN_Slide'][:,1,3].min().round(2),t['WPN_Slide'][:,1,3].max().round(2),'barrel',np.abs(t['WPN_Barrel']-np.eye(4)).max().round(4))
            if 'reload' in cl:
                for k in ['WPN_SOCKET_Magazine']+(['DE_MagazineB'] if hand=='solo' else []):
                    x=np.linalg.norm(t[k][:,:3,3],axis=1)
                    print('  ',k,[(i,round(float(x[i])),round(float(t[k][i,0,0]),1)) for i in range(0,len(x),15)])
