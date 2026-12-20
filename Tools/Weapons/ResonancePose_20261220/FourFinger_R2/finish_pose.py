from hold import *
for n in NAMES:
    for key in (259,274):
        base=np.load(w/f'{n}_C{key}_100.npz')['x']
        run(n,key,'T'+str(key),base,.62,False)
