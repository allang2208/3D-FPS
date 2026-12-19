from transfer import *
import shell9
shell9.register()
from contacts6 import grids,project,W,weight,spread
from collision import envelope
from scipy.ndimage import gaussian_filter1d, map_coordinates, maximum_filter1d
digits=['thumb','index','middle','ring','pinky']
chains=[[index[f'{s}_0{j}_l'] for j in range(1,4)] for s in digits]
parts=[wts[:,g].sum(1)>.47 for g in chains]
def sdf(pt,j=3):
    ds,o,h=grids[j]
    return map_coordinates(ds,((pt-o)/h).T,order=1,mode='constant',cval=10.)
def gaps(pt,j=3):
    return np.array([sdf(pt[a],j).min() for a in parts])
def describe(n,path,frames):
    a=np.load(path)
    p=a['p'];m=a['m']
    for i,mag in frames:
        y=xform(p[i],inv(m[i,mag]))
        print(n,i,mag,'gaps',gaps(y).round(2),'centers',np.array([y[mask].mean(0) for mask in parts]).round(1).ravel(),flush=True)
if __name__=='__main__':
    describe('inspect',w8/'inspect.npz',[(i,3) for i in [154,284,370]])
    describe('reload',w7/'reload.npz',[(66,4),(150,4),(150,3),(183,3),(217,3),(240,3)])
    if (work/'empty1.npz').exists():describe('empty',work/'empty1.npz',[(122,3),(159,3)])
