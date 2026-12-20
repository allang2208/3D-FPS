from compact import create
from natural import *
for n in NAMES:
    for s in (231,245):
        create(n,s)
        x=np.load(w/f'{n}_B259_100.npz')['x']
        run(n,s,'S'+str(s),x,.26,False)
