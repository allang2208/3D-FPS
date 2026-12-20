from field import *
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d as gf
T=P/'Tools/S12K_AKM_20261219';W=P/'Work'/T.name
sys.path.insert(0,str(T))
import fit as old
from fit import chain,vec,inv,unit,length,ramp,mix,solve,pack,in_frame,names,parents
sk=read(O/'skin.json')
assert sk['names']==names
hh='hand_l';root='WPN_root';mag='WPN_SOCKET_Magazine'
families=['base','angled','vertical','tactical_vertical','canted','prism']
digits=['thumb','index','middle','ring','pinky']
fingers=[n for n in names if n.endswith('_l') and n.split('_')[0] in digits]
left=[n for n in names if n.endswith('_l') and (n in fingers or 'arm' in n or n in ('hand_l','ik_hand_l','clavicle_l'))]
fields={}
def field(name):
 if name not in fields:fields[name]=Field(name)
 return fields[name]
def source(k,bank='R1'):
 return np.fromfile(O/bank/(k+'.bin'),'<f').reshape(-1,len(names),10).astype(float)
def track(k):
 with np.load(W/'Tracks'/(k+'.npz')) as a:return np.concatenate([a[n] for n in ('pos','rot','scl')],axis=-1).astype(float)
def local(p,r,b=hh,k=root):
 return in_frame(p,r,b,k),inv(r[k])@r[b]
class Skin:
 def __init__(self,step=1,arm=False):
  data=list(sk['skin']['vertices'].values());bn=[b['name'] for b in sk['bones']]
  dominant=np.array([bn[max(v['w'],key=lambda x:x[1])[0]]for v in data])
  idx=np.where(np.isin(dominant,[hh]+fingers+([n for n in left if 'arm' in n] if arm else [])))[0][::step]
  self.group=dominant[idx];self.count=len(idx)
  In={}
  for i,j in enumerate(idx):
   for k,w in data[j]['w']:
    if w>1e-6:In.setdefault(bn[k],[]).append((i,data[j]['p'],w))
  self.influences={}
  for k,ar in In.items():
   ix,x,w=zip(*ar);ref=np.array(sk['reference'][k]);pts=(np.array(x)-ref[:3])@R.from_quat(ref[3:7]).as_matrix()
   self.influences[k]=np.array(ix),pts,np.array(w)
 def skin(self,p,r,space=root):
  count=len(p[hh]);out=np.zeros((count,self.count,3))
  for n,(i,x,w) in self.influences.items():
   loc,rot=local(p,r,n,space)
   out[:,i]+=((x@inv(rot))+loc[:,None,:])*w[None,:,None]
  return out
 def at(self,a,space=root):
  return self.skin(*chain(a)[:2],space)
def metric(d):
 return dict(max_mm=round(max(0.,-10*float(d.min())),2),deep=int((d<-.10).sum()),touch=int((abs(d)<.15).sum()))
def report(hand,pts,name):
 d=field(name)(pts)
 print(name,metric(d),{g:[round(-10*float(d[hand.group==g].min()),1),int((d[hand.group==g]<-.1).sum())] for g in np.unique(hand.group) if d[hand.group==g].min()<-.08})
if __name__=='__main__':
 hand=Skin()
 for f in families:
  pts=hand.at(source('idle' if f=='base' else 'grip_'+('vertical' if f=='tactical_vertical' else f)))[0]
  print(f,end=' ');report(hand,pts,'fore')
  if f!='base':report(hand,pts,f)
 for k,frm in [('reload_drum',90),('reload_empty_drum',80)]:
  pts=hand.at(source(k)[frm*2:frm*2+1],mag)[0];print(k,end=' ');report(hand,pts,'drum')
