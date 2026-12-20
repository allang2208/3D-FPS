from kin import *
for fn in tmp.glob('*_route.npy'):
    v=np.load(fn)
    v[-1]=v[-2]
    v[-1,:,:3,3]+=[38.,0.,-3.]
    np.save(fn,v)
