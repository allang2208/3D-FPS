from kin import *
for n,c in plan.items():
    f=tmp/(n+'_held.npz');k=c['grip']
    if n in ['super90_0','m870_0','lmg201_0','svch_0']:continue
    if f.exists():continue
    T=np.load(tmp/(k+'_held.npz'))['T'] if (tmp/(k+'_held.npz')).exists() else orient(n)
    np.savez(f,T=T)
Q=np.load(tmp/'m870_0_held.npz')['T']
np.savez(tmp/'super90_0_held.npz',T=Q)
for n in ['lmg201_0','svch_0']:
    P=np.load(tmp/(n+'_held.npz'))['T']
    # Use common finger rotation and the measured thumb clearance for this version.
    held=np.load(tmp/'akm_0_held.npz')['T']
    merged=held.copy()
    merged[17:]=held[0]@np.linalg.inv(P[0])@P[17:]
    np.savez(tmp/(n+'_alt.npz'),T=merged)
